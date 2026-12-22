import json
import unittest
from collections import Counter

from periferic import base, transportes


class Transportes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = base.validar(base.EMBUTIDA.read_bytes())["dispositivos"]
        cls.t = transportes.todos(cls.db)

    def test_exemplos_conhecidos(self):
        for pid, esperado in {
                "25a7:fa7e": "Híbrido: USB e sem fio", "25a7:fab0": "Híbrido: USB e sem fio",
                "373b:11cb": "Híbrido: P2, sem fio e Bluetooth", "3151:502d": "USB",
                "1532:0084": "USB", "1532:007b": "Híbrido: USB e sem fio",
                "1532:0083": "Híbrido: sem fio e Bluetooth", "1532:0270": "Interno do notebook",
                "1b1c:1b64": "Híbrido: USB, sem fio e Bluetooth", "1b1c:1b5d": "USB",
                "3434:0280": "Híbrido: USB e Bluetooth", "3434:0100": "USB",
                "046d:4079": "Híbrido: USB e sem fio", "046d:c08d": "Híbrido: USB e sem fio",
                "045e:0202": "Não informada", "046d:4074": "Sem fio", "046d:c08b": "USB", "046d:4082": "Híbrido: sem fio e Bluetooth",
                "046d:c50a": "Sem fio", "054c:0ce6": "Híbrido: USB e Bluetooth", "05ac:030d": "Bluetooth",
                "05ac:0236": "Interno do notebook", "045e:0040": "USB"}.items():
            with self.subTest(pid=pid, nome=self.db[pid]["modelo"]):
                self.assertEqual(transportes.descrever(self.t[pid]), esperado)

    def test_toda_a_base_tem_valores_conhecidos(self):
        self.assertEqual(self.t.keys(), self.db.keys())
        for pid, tipos in self.t.items():
            self.assertLessEqual(set(tipos), set(transportes.NOMES), pid)
        self.assertFalse([d["modelo"] for p, d in self.db.items() if not self.t[p] and d["modelo"] != "Xbox Controller"])

    def test_nome_sem_fio_nunca_vira_so_usb(self):
        for pid, d in self.db.items():
            if transportes.RADIO.search(d["modelo"]):
                self.assertNotIn(self.t[pid], ((), ("usb",)), d["modelo"])

    def test_variantes_do_mesmo_modelo_concordam(self):
        por_modelo = {}
        for pid, d in self.db.items():
            por_modelo.setdefault((d["marca"], d["modelo"]), set()).add(self.t[pid])
        self.assertFalse({k: v for k, v in por_modelo.items() if len(v) > 1})
