import unittest

from periferic.quadro import pacote, validar
from periferic.hid_io import Canal


class HidFalso:
    def __init__(self, respostas=()):
        self.respostas = list(respostas)
        self.envios = []
        self.abertos = []

    def enumerate(self):
        return [dict(vendor_id=v, product_id=p, usage_page=u, usage=a, path=u)
                for v,p,u,a in [(0x25a7,0xfa7e,0xff02,1),(0x25a7,0xfa7e,0xff01,0),
                                (0x373b,0x11cb,0xff02,2),(0x25a7,0xfa70,1,6)]]

    def device(self):
        hid = self

        class Dispositivo:
            def open_path(self, path):
                self.path = path
                hid.abertos.append(self)

            def close(self):
                hid.abertos.remove(self)

            def write(self, b):
                hid.envios.append(("output", self.path, b))
                return len(b)

            def send_feature_report(self, b):
                hid.envios.append(("feature", self.path, b))
                return len(b)

            def read(self, tamanho, timeout):
                return hid.respostas.pop(0) if hid.respostas else []

        return Dispositivo()


class Transporte(unittest.TestCase):
    def test_vetores(self):
        self.assertEqual(pacote(4,b""), bytes.fromhex("08 04"+" 00"*14+" 49"))
        self.assertEqual(pacote(1,bytes.fromhex("172a3d50")),
                         bytes.fromhex("08 01 00 00 00 04 17 2a 3d 50"+" 00"*6+" 7a"))

    def test_bloqueio(self):
        for cmd in (7, 8, 9, 255):
            with self.assertRaises(ValueError):
                pacote(cmd,b"")

    def test_checksum(self):
        self.assertIsNone(validar(bytes([9])+bytes(16),9))

    def test_abertura_parcial(self):
        hid = HidFalso()
        with self.assertRaises(OSError):
            with Canal(hid,hid.enumerate()[:1],False):
                self.fail()
        self.assertFalse(hid.abertos)
