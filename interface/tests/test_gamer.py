import os
import unittest
from unittest.mock import Mock, call
from tempfile import TemporaryDirectory

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QSettings
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QApplication
from contrato import BackendSimulado
from periferic.remapeamento import CODIGOS, Motor
from ui.teclado import Teclado


class TestGamer(unittest.TestCase):
    def setUp(self):
        self.m = Motor()
        self.m.gamer = True
        self.m.enviar = Mock(return_value=True)

    def test_funcoes(self):
        for i, tecla in enumerate("1234567890-=", 1):
            self.assertTrue(self.m.evento(58, False))
            self.assertTrue(self.m.evento(CODIGOS[tecla], False))
            self.assertTrue(self.m.evento(58, True))
            self.assertTrue(self.m.evento(CODIGOS[tecla], True))
            destino = CODIGOS[f"F{i}"]
            self.m.enviar.assert_has_calls([call(destino, False), call(destino, True)])

    def test_digitacao(self):
        self.assertFalse(self.m.evento(2, False))
        self.m.evento(58, False)
        for tecla in "1QWERT":
            self.assertFalse(self.m.evento(CODIGOS[tecla], False))
            self.assertFalse(self.m.evento(CODIGOS[tecla], True))
        self.m.enviar.assert_not_called()

    def test_pausa_libera_tecla(self):
        self.m.evento(58, False)
        self.m.evento(2, False)
        self.m.parar()
        self.m.enviar.assert_called_with(59, True)
        self.assertFalse(self.m.gamer)
        self.assertFalse(self.m.evento(58, False))

    def test_bandeja_e_desconexao(self):
        app = QApplication.instance() or QApplication([])
        with TemporaryDirectory() as pasta:
            cfg = QSettings(pasta+"/teste.ini", QSettings.IniFormat)
            pausa = QAction()
            tela = Teclado(cfg, pausa, False)
            info = next(i for i in BackendSimulado().listar() if i.tipo == "teclado")
            avisos = []
            tela.desconectado.connect(avisos.append)
            tela.selecionar(info)
            tela.motor = self.m
            self.m.api = Mock()
            self.m.hook = 1
            tela.atualizar()
            pausa.trigger()
            self.assertFalse(self.m.gamer)
            self.m.hook = 1
            self.m.gamer = True
            tela.verificar_conexao([info])
            self.assertFalse(avisos)
            tela.verificar_conexao([])
            tela.verificar_conexao([])
            self.assertEqual(len(avisos), 1)
            self.assertIn("Fn + R", avisos[0])
            self.assertFalse(self.m.gamer)
            tela.deleteLater()
            app.processEvents()
