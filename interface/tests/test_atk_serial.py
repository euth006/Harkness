import unittest
from unittest.mock import patch
from periferic.drivers import atk_serial
from periferic.backend import BackendHid
from test_hid import HidFalso


class N9(unittest.TestCase):
    def test_nivel(self):
        for dado, esperado in [(70,(70,False)), (0x80+42,(42,True)), (0,(0,False))]:
            self.assertEqual(atk_serial.decodificar(bytes([4,0,3,0,dado])),esperado)

    def test_invalido(self):
        for pacote in ([],[4,0,3,0],[4,0,4,0,90],[4,0,3,0,110]):
            with self.assertRaises(ValueError):
                atk_serial.decodificar(bytes(pacote))

    def test_preferencia_serial(self):
        h=HidFalso()
        b=BackendHid(h)
        b.inventario_windows=True
        with patch.object(atk_serial,"localizar",return_value="COM3"), patch.object(atk_serial,"consultar") as ler:
            e=b.estado("373b:11cb")
            ler.assert_called_once_with("COM3",e)
            self.assertFalse(h.envios)
