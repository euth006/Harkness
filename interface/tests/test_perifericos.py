import os
import unittest
from unittest.mock import patch
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from PySide6.QtWidgets import QApplication, QPushButton
from contrato import BackendSimulado
from periferic.backend import BackendHid
from periferic.remapeamento import validar_mouse
from ui.janela import Janela
from ui.ponteiro import aplicar
from test_hid import HidFalso
from test_backend import resposta


class Perifericos(unittest.TestCase):
    def test_windows(self):
        with patch("ui.ponteiro.sistema") as spi:
            aplicar((10,3,500,(0,0,0)),(10,3,500,False))
            spi.assert_not_called()
            aplicar((10,3,500,(0,0,0)),(12,5,400,True))
            self.assertEqual([c.args[0] for c in spi.call_args_list],[0x71,0x69,0x20,4])

    def test_atalhos(self):
        self.assertEqual(validar_mouse({"Voltar":"Copiar","Central":"Desativar botão"}),{4:(29,46),3:()})

    def test_atk_raw(self):
        hid = HidFalso([resposta(4,55,0,15,12,rid=8)])
        hid.enumerate = lambda: []
        b = BackendHid(hid)
        b.inventario_windows = True
        raw = dict(vendor_id=0x373b,product_id=0x11cb,usage_page=0xff02,usage=2,raw_path="atk")
        with patch("periferic.backend.raw_input",return_value=[raw]):
            info, = b.listar(rapido=True)
            with patch("periferic.drivers.atk_serial.localizar",return_value=None), patch("periferic.bateria_windows.propriedade",return_value=None), patch("periferic.bateria_windows.padrao",return_value=None):
                self.assertIsNone(b.estado(info.id).bateria_percent)
            self.assertFalse(hid.envios)

    def test_teclado(self):
        b = BackendHid(HidFalso())
        b.inventario_windows = True
        raw = dict(vendor_id=0x25a7,product_id=0xfa70,usage_page=0xff01,usage=0,raw_path="gb68")
        with patch("periferic.backend.raw_input",return_value=[raw]):
            b.listar(rapido=True)
        with patch("periferic.bateria_windows.propriedade",return_value=68):
            self.assertEqual(b.estado("25a7:fa70").bateria_percent,68)
        with patch("periferic.bateria_windows.propriedade",return_value=None), patch("periferic.bateria_windows.padrao",side_effect=PermissionError()):
            self.assertIsNone(b.estado("25a7:fa70").bateria_percent)
        self.assertFalse(b._hid.envios)

    def test_lateral(self):
        app = QApplication.instance() or QApplication([])
        j = Janela(BackendSimulado(),True)
        j.pool.waitForDone()
        app.processEvents()
        for ativo in (False,True):
            j.preferencias.salvar("categorizar",ativo)
            categorias = [r for r in j.trilha.rotulos if r.recolhivel]
            self.assertEqual(bool(categorias),ativo)
            self.assertTrue(all(f"dev:{i.id}" in j.trilha.itens for i in j.infos))
            if ativo:
                for r in categorias:
                    r.setChecked(False)
                    self.assertTrue(r.itens and all(w.isHidden() for w in r.itens))
                    r.setChecked(True)
                    self.assertTrue(all(not w.isHidden() for w in r.itens))
        j.abrir_mapa("mouse","25a7:fa7e")
        self.assertTrue(j.mapeamentos.mouse.numeros["Avançar"].text().startswith("04"))
        j.timer.stop()
        j.bandeja.hide()
        j.deleteLater()
