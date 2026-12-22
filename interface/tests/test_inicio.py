"""Testes da lista de dispositivos, adaptada do OpenMouse. AGPL-3.0."""
import os
import unittest
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from PySide6.QtWidgets import QApplication,QPushButton
from contrato import BackendSimulado
from ui.inicio import PaginaHome


class TesteInicio(unittest.TestCase):
    def test_navegar_e_buscar(self):
        app = QApplication.instance() or QApplication([])
        home = PaginaHome()
        b = BackendSimulado()
        infos = b.listar()
        home.resize(650,600)
        home.show()
        home.definir(infos,{i.id:b.estado(i.id) for i in infos if i.suportado})
        app.processEvents()
        self.assertEqual(len(home.blocos),3)
        self.assertFalse(home.blocos[2].disponivel)
        self.assertTrue(home.blocos[0].lado.isHidden())
        self.assertIn("42%",home.sub.text())
        eventos = []
        home.abrir.connect(eventos.append)
        home.buscar.connect(lambda:eventos.append("buscar"))
        home.blocos[0].click()
        home.procurar.click()
        home.definir([],{})
        app.processEvents()
        self.assertFalse(home.procurar.isVisible())
        self.assertTrue(home.vazio.isVisible())
        next(b for b in home.vazio.findChildren(QPushButton)).click()
        self.assertEqual(eventos,["25a7:fa7e","buscar","buscar"])
        home.close()
        home.deleteLater()
