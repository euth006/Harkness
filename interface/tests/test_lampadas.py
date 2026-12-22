"""Leitura do padrão de iluminação do Windows (HID LampArray) com aparelho simulado."""
import unittest
from unittest.mock import patch

from contrato import EstadoDispositivo, InfoDispositivo
from periferic.drivers import harknessu, lampadas, teclado


class Hid:
    def __init__(self):
        self.pedidos, self.abertos = [], 0

    def device(self):
        return self

    def open_path(self, path):
        assert path == b"luz"
        self.abertos += 1

    def close(self):
        self.abertos -= 1

    def get_feature_report(self, numero, tamanho):
        self.pedidos.append((numero, tamanho))
        return list(bytes([numero]) + (104).to_bytes(2, "little")
                    + b"".join(n.to_bytes(4, "little") for n in (440000, 135000, 20000, 1, 33000)))
    # Sem write nem send_feature_report: qualquer envio quebra o teste.


class Lampadas(unittest.TestCase):
    def consultar(self, *, tipo="teclado", bus=1, valores=None, **k):
        hid, estado = Hid(), EstadoDispositivo("a")
        info = InfoDispositivo("a", "", "Teste", tipo, 0x1234, 1, True, **k)
        itens = [dict(usage_page=0x59, usage=1, path=b"luz", bus_type=bus)]
        padrao = {3: 104, 7: 1, 8: 33000} if valores is None else valores
        with patch.object(teclado, "consultar_padrao"), \
                patch.object(lampadas, "relatorio", return_value=(9, 23)) as r, \
                patch.object(lampadas, "valores", return_value=padrao):
            for _ in range(2):
                harknessu.consultar(hid, info, itens, estado)
        self.assertEqual(hid.abertos, 0)
        return hid, estado, r

    def test_mostra_o_que_o_aparelho_informa(self):
        hid, e, _ = self.consultar()
        self.assertEqual(e.tecnicos, {"Iluminação Dinâmica": "104 luzes", "Atualização das luzes": "a cada 33 ms"})
        self.assertIn("iluminacao", e.detectados)
        self.assertNotIn("iluminacao", e.capacidades)
        self.assertEqual(hid.pedidos, [(9, 23)], "Os dados não mudam e só são lidos uma vez")

    def test_uma_luz(self):
        self.assertEqual(self.consultar(valores={3: 1})[1].tecnicos, {"Iluminação Dinâmica": "1 luz"})

    def test_sem_luz_nao_declara_o_recurso(self):
        e = self.consultar(valores={3: 0})[1]
        self.assertEqual((e.tecnicos, e.detectados), ({}, set()))

    def test_conflito_nao_abre_o_aparelho(self):
        self.assertEqual(self.consultar(conflitos=("x",))[0].pedidos, [])

    def test_aparelho_sem_o_padrao_nao_e_aberto(self):
        with patch.object(lampadas, "relatorio") as r:
            lampadas.consultar(Hid(), [dict(usage_page=1, usage=6, path=b"t")], EstadoDispositivo("a"))
        r.assert_not_called()


if __name__ == "__main__":
    unittest.main()
