import os
import sys
import ctypes as c
import unittest
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from PySide6.QtWidgets import QApplication
from contrato import BackendSimulado, ErroDispositivo
from periferic import controle
from periferic.backend import BackendHid
from periferic.remapeamento import Motor, validar_mouse, botao_mouse
from test_hid import HidFalso
from ui.janela import Janela


class TestPerfis(unittest.TestCase):
    def test_botoes(self):
        self.assertEqual(botao_mouse(0x20b,65536),(4,False))
        self.assertEqual(botao_mouse(0x20c,131072),(5,True))
        self.assertIsNone(botao_mouse(0x201,0))
        for regras in [{"Esquerdo":"A"},{"Central":"Clique central"},{"Voltar":"Fn"}]:
            with self.assertRaises(ValueError):
                validar_mouse(regras)

    @unittest.skipUnless(sys.platform=="win32","Windows")
    def test_mouse_sintetico(self):
        api = Mock()
        api.SendInput.return_value = 1
        api.CallNextHookEx.return_value = 0
        api.SetWindowsHookExW.return_value = 42
        m = Motor()
        with patch.object(c,"WinDLL",return_value=api):
            m.iniciar({"Voltar":"A","Central":"Clique avançar"},mouse=True)
            self.assertEqual(api.SetWindowsHookExW.call_args.args[0],14)
            evento = (c.c_uint * 8)(0,0,65536,1)
            self.assertEqual(m.callback(0,0x20b,c.addressof(evento)),0)
            api.SendInput.assert_not_called()
            evento[3] = 0
            self.assertEqual(m.callback(0,0x20b,c.addressof(evento)),1)
            self.assertEqual(api.SendInput.call_args.args[1]._obj.dados.tecla.scan,30)
            self.assertEqual(m.callback(0,0x20c,c.addressof(evento)),1)
            self.assertEqual(m.callback(0,0x207,c.addressof(evento)),1)
            m.parar()
            solta = api.SendInput.call_args.args[1]._obj.dados.mouse
            self.assertEqual((solta.flags,solta.dados),(256,2))
            self.assertFalse(m.pressionadas)

    def test_confirmacao(self):
        b = BackendHid(HidFalso())
        b.controle_ativo = True
        with self.assertRaises(ErroDispositivo):
            b.definir_botao(controle.M719,"Back (5)","Key 1")
        for acao in ("Key 1","Key 2"):
            self.assertEqual(controle.confirmar({"buttons":{"Back (5)":acao}},
                "button",["Back (5)","Key 1"],None),acao=="Key 1")

    def test_interface(self):
        app = QApplication.instance() or QApplication([])
        w = Janela(BackendSimulado(),True)
        try:
            w.pool.waitForDone()
            app.processEvents()
            w.abrir_mapa("mouse",controle.M719)
            editor = w.mapeamentos.mouse
            self.assertEqual(editor.botao.findText("Left (1)"),-1)
            self.assertEqual(editor.guia.nomes[6],"Clique triplo")
            self.assertEqual(editor.guia.previa,("#5dde89","Static",50))
            editor.botao.setCurrentText("Back (5)")
            editor.acao.setCurrentIndex(editor.acao.findData("Key 2"))
            editor.gravar.click()
            w.pool.waitForDone()
            app.processEvents()
            self.assertEqual(w.estados[controle.M719].botoes["Back (5)"],"Key 2")
            self.assertEqual(editor.guia.nomes[5],"Key 2")
            editor.campos["Voltar"].setCurrentText("Esc")
            self.assertFalse(editor.ativar.isEnabled())
            w.abrir_mapa("teclado")
            self.assertEqual(w.mapeamentos.tipo,"teclado")
            w._aplicar(([],{}))
            self.assertIsNone(editor.id)
            self.assertFalse(editor.ativar.isEnabled())
        finally:
            w.timer.stop()
            w.bandeja.hide()
            w.backend.fechar()
            w.deleteLater()
