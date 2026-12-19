"""Testes da prateleira de dispositivos, adaptada do OpenMouse. AGPL-3.0."""
import os
import unittest
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from PySide6.QtWidgets import QApplication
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
        self.assertEqual(len(home.paradas),3)
        self.assertTrue(home.proximo.isEnabled())
        self.assertFalse(home.blocos[2].acao.isEnabled())
        eventos = []
        home.abrir.connect(eventos.append)
        home.buscar.connect(lambda:eventos.append("buscar"))
        home.blocos[0].acao.click()
        home.passo(1)
        home.anim.setCurrentTime(home.anim.duration())
        self.assertEqual(home.indice,1)
        home.blocos[-1].acao.click()
        home.definir([],{})
        app.processEvents()
        self.assertFalse(home.proximo.isVisible())
        home.blocos[0].acao.click()
        self.assertEqual(eventos,["25a7:fa7e","buscar","buscar"])
        home.close()
        home.deleteLater()
