import os
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QEvent, QPoint, QSettings
from PySide6.QtGui import QHelpEvent
from PySide6.QtWidgets import QApplication, QWidget, QPushButton, QLabel
from ui.comportamento import Comportamento
from ui.dicas import descricao, instalar, PREFERENCIAS
from ui.widgets import Chave


class Dicas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        instalar()

    def test_chaves_e_rotulos(self):
        janela = QWidget()
        janela._cfg = QSettings("OpenPeriferic", "TesteDicas")
        painel = Comportamento(janela)
        chaves = painel.findChildren(Chave)
        textos = {l.toolTip() for l in painel.findChildren(QLabel)}
        self.assertEqual({c.toolTip() for c in chaves}, set(PREFERENCIAS.values()))
        for c in chaves:
            self.assertTrue(c.toolTip())
            self.assertIn(c.toolTip(), textos)

    def test_evento_e_barra_compacta(self):
        b = QPushButton("", objectName="nav")
        b.setToolTip("Configurações")
        e = QHelpEvent(QEvent.ToolTip, QPoint(2, 2), QPoint(4, 4))
        with patch("ui.dicas.QToolTip.showText") as mostrar:
            QApplication.sendEvent(b, e)
            mostrar.assert_called_once()
            self.assertIn("aparência", mostrar.call_args.args[1])
        self.assertEqual(b.toolTip(), "Configurações")

    def test_estado_e_dica_existente(self):
        b = QPushButton("Ativar perfil")
        self.assertIn("Windows", descricao(b))
        b.setText("Pausar perfil")
        self.assertIn("Interrompe", descricao(b))
        b.setToolTip("Detalhe do driver")
        self.assertEqual(descricao(b), "")
