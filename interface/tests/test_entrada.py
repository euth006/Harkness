"""A cobertura da entrada de página nunca pode ficar presa sobre a página."""
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QStackedWidget, QVBoxLayout, QWidget

from ui import movimento


class Cobertura(unittest.TestCase):
    def setUp(self):
        self.app = QApplication.instance() or QApplication([])
        self.enterContext(patch.object(movimento, "_windows", True))
        self.w = QWidget()
        self.pilha = QStackedWidget()
        self.pilha.addWidget(QWidget())
        QVBoxLayout(self.w).addWidget(self.pilha)
        self.w.resize(400, 300)
        self.w.show()
        self.e = movimento.Entrada(self.pilha)

    def tearDown(self):
        self.w.close()

    def test_termina_sozinha(self):
        self.e.iniciar()
        QTest.qWait(40)
        self.assertTrue(self.e.isVisible())
        QTest.qWait(400)
        self.assertTrue(self.e.isHidden())

    def test_a_pagina_nao_e_redesenhada_a_cada_quadro(self):
        class Pagina(QWidget):
            vezes = 0

            def paintEvent(self, _):
                self.vezes += 1
        pagina = Pagina()
        self.pilha.addWidget(pagina)
        self.pilha.currentChanged.connect(lambda _: self.e.iniciar())
        self.pilha.setCurrentWidget(pagina)
        QTest.qWait(400)
        self.assertTrue(self.e.isHidden())
        self.assertEqual(pagina.vezes, 2)  # A foto da entrada e a página pronta.

    def test_sem_pagina_a_cobertura_sai(self):
        self.e.iniciar()
        self.pilha.removeWidget(self.pilha.currentWidget())
        QTest.qWait(40)
        self.assertTrue(self.e.isHidden())

    def test_pagina_escondida_no_meio(self):
        self.e.iniciar()
        QTest.qWait(80)
        self.assertTrue(self.e.isVisible())
        self.pilha.hide()  # O Qt faz isto ao encaixar o 3D na janela.
        self.pilha.show()
        QTest.qWait(20)
        self.assertTrue(self.e.isHidden())
        self.e.iniciar()
        QTest.qWait(40)
        self.assertTrue(self.e.isVisible())


if __name__ == "__main__":
    unittest.main()
