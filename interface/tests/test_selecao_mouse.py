import unittest
from types import SimpleNamespace

from periferic import controle
from periferic.backend import BackendHid
from test_hid import HidFalso
from test_logitech import Aparelho, Hid


def hero():
    return [dict(vendor_id=0x046d, product_id=0xc08b, product_string="G502 HERO",
                 usage_page=page, usage=usage, path=path, bus_type=1, container_id="usb1")
            for page, usage, path in [(1, 2, b"mouse"), (0xff00, 1, b"curto"),
                                      (0xff00, 2, b"longo")]]


@unittest.skipUnless(controle.runtime() and controle.instalado(), "Registro local ausente")
class Selecao(unittest.TestCase):
    def test_m719_ordem_independente(self):
        for pid in (0xfa7e, 0xfab0):
            itens = [dict(d, product_id=pid) for d in HidFalso().enumerate()[:2]]
            interfaces = controle.descritores(SimpleNamespace(colecoes=itens))
            self.assertEqual(controle.selecionar(interfaces[::-1]), "m719")
            self.assertIsNone(controle.selecionar(interfaces + interfaces[:1]))

    def test_hero_le_dpi_sem_gravar(self):
        # O aparelho simulado acusa qualquer comando que não seja uma consulta.
        hid = Hid(0xc08b, {1: Aparelho({0x2201: {1: [0, 0, 100, 0xe0, 50, 0x3e, 0x80], 2: [0, 3, 0x20]},
                                       0x8070: {}})}, receptor=False)
        hid.enumerate = hero
        backend = BackendHid(hid)
        info, = backend.listar()
        self.assertEqual(info.driver, "logitech_hidpp")
        self.assertFalse(hid.envios)
        estado = backend.estado(info.id)
        self.assertEqual(estado.dpi, 800)
        self.assertNotIn("dpi", estado.capacidades)
        self.assertEqual(estado.dpi_opcoes[-1], 16000)
        self.assertEqual(estado.detectados, {"dpi", "iluminacao"})
        self.assertTrue(hid.envios)
        self.assertFalse(hid.abertos)

    def test_sem_selecao_ambigua(self):
        itens = hero()
        for grupo in (itens[:-1], itens + [dict(itens[-1], path=b"outro")],
                      [dict(d, bus_type=2) for d in itens],
                      [dict(d, product_string="Outro modelo") for d in itens]):
            hid = HidFalso()
            hid.enumerate = lambda: grupo
            info, = BackendHid(hid).listar()
            self.assertNotEqual(info.driver, "logitech_hidpp")
            self.assertFalse(hid.envios)
