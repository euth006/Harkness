"""Troca de áreas na barra lateral e roda do mouse, na janela inteira."""
import os
import time
import unittest
os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PySide6.QtCore import QPoint, QPointF
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (QApplication, QComboBox, QLabel, QPlainTextEdit, QScrollArea, QSlider, QSpinBox,
                               QVBoxLayout, QWidget)
from PySide6.QtCore import Qt

app = QApplication.instance() or QApplication([])
from contrato import BackendSimulado
from ui import rolagem
from ui.janela import Janela


def girar(s):
    fim = time.monotonic()+s
    while time.monotonic() < fim:
        app.processEvents()
        time.sleep(.002)


class Roda(unittest.TestCase):
    def setUp(self):
        rolagem.instalar()
        self.area = QScrollArea()
        corpo = QWidget()
        v = QVBoxLayout(corpo)
        self.barra, self.combo, self.numero, self.texto = QSlider(Qt.Horizontal), QComboBox(), QSpinBox(), QPlainTextEdit("a\n"*60)
        self.barra.setValue(50)
        self.combo.addItems("abcdef")
        self.combo.setCurrentIndex(3)
        self.numero.setValue(50)
        self.texto.setFixedHeight(120)
        for w in (self.barra, self.combo, self.numero, self.texto):
            v.addWidget(w)
        fim = QLabel("fim")
        fim.setFixedHeight(2000)
        v.addWidget(fim)
        self.area.setWidget(corpo)
        self.area.setWidgetResizable(True)
        self.area.resize(400, 400)
        self.area.show()
        girar(.05)

    def tearDown(self):
        self.area.close()

    def roda(self, w, dy=-120):
        p = w.mapTo(self.area, w.rect().center())
        QTest.wheelEvent(self.area.windowHandle(), QPointF(p), QPoint(0, dy))

    def test_ajustes_nao_mudam_e_a_pagina_rola(self):
        vb = self.area.verticalScrollBar()
        for w in (self.barra, self.combo, self.numero):
            girar(.4)
            vb.setValue(0)
            self.roda(w)
            girar(.25)
            self.assertGreater(vb.value(), 0, type(w).__name__)
        self.assertEqual((self.barra.value(), self.combo.currentIndex(), self.numero.value()), (50, 3, 50))

    def test_ida_e_volta(self):
        vb = self.area.verticalScrollBar()
        for _ in range(5):
            self.roda(self.area.viewport())
        girar(.3)
        self.assertEqual(vb.value(), 5*QApplication.wheelScrollLines()*vb.singleStep())
        for _ in range(5):
            self.roda(self.area.viewport(), 120)
        girar(.3)
        self.assertEqual(vb.value(), 0)

    def test_lista_interna(self):
        vb, interna = self.area.verticalScrollBar(), self.texto.verticalScrollBar()
        girar(.4)
        self.roda(self.texto)
        girar(.25)
        self.assertEqual(vb.value(), 0)
        self.assertGreater(interna.value(), 0)
        interna.setValue(interna.maximum())
        self.roda(self.texto)
        girar(.25)
        self.assertGreater(vb.value(), 0)


class Areas(unittest.TestCase):
    def test_lista_da_area_ativa_sempre_visivel(self):
        j = Janela(BackendSimulado(), True)
        j.resize(1200, 760)
        j.show()
        girar(.3)
        lat = j.lateral
        try:
            for espera in (.5, 0, .03, .5, .1, 0, .5):
                for area in ("exp", "per"):
                    lat.definir_area(area)
                    girar(espera)
                    self.assertTrue(lat.rolagens[area].isVisible(), (espera, area))
                girar(.5)
                self.assertEqual(lat.rolagens["per"].x(), 0)
                self.assertFalse(lat.rolagens["exp"].isVisible())
        finally:
            j.backend.fechar()
            j.bandeja.hide()
            j.hide()


if __name__ == "__main__":
    unittest.main()
