"""Barra recolhida: nenhum botão some sem aviso e as seções continuam ao alcance."""
import os
import time
import unittest
os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PySide6.QtWidgets import QApplication

app = QApplication.instance() or QApplication([])
from contrato import BackendSimulado
from ui.janela import Janela

M719 = "25a7:fa7e"


def girar(s):
    fim = time.monotonic()+s
    while time.monotonic() < fim:
        app.processEvents()
        time.sleep(.002)


class Recolhida(unittest.TestCase):
    categorizar = True  # O padrão do aplicativo. A preferência salva neste PC não pode decidir o teste.

    @classmethod
    def setUpClass(cls):
        cls.j = Janela(BackendSimulado(), True)
        cls.j.categorizar = cls.categorizar
        cls.j._refazer_lateral()
        cls.j.resize(1280, 820)
        cls.j.show()
        cls.j.pool.waitForDone()
        girar(.2)
        cls.lat = cls.j.lateral
        cls.trilha, cls.area = cls.lat.trilhas["per"], cls.lat.rolagens["per"]

    @classmethod
    def tearDownClass(cls):
        cls.j.backend.fechar()
        cls.j.bandeja.hide()
        cls.j.hide()

    def setUp(self):
        self.j.resize(1280, 820)
        self.j.mostrar_dispositivo(M719, "avancado")
        self.lat.recolher(False, animar=False)
        girar(.4)

    def dentro(self, item):
        y = item.mapTo(self.area.viewport(), item.rect().topLeft()).y()
        return item.isVisible() and y >= 0 and y+item.height() <= self.area.viewport().height()

    def test_todos_os_botoes_cabem(self):
        self.lat.recolher(True, animar=False)
        girar(.4)
        principais = [i for i in self.trilha.itens.values() if not i.sub]
        self.assertEqual([i.chave for i in principais if not self.dentro(i)], [])
        self.assertFalse(any(i.isVisible() for i in self.trilha.itens.values() if i.sub))
        # A guia repousa no aparelho, porque a seção aberta está escondida.
        self.assertIs(self.trilha.alvo(), self.trilha.itens["dev:"+M719])
        self.lat.recolher(False, animar=False)
        girar(.4)
        self.assertTrue(self.trilha.itens["dev:"+M719+"/avancado"].isVisible())
        self.assertIs(self.trilha.alvo(), self.trilha.itens["dev:"+M719+"/avancado"])

    def test_recolher_vale_para_lista_refeita(self):
        self.lat.recolher(True, animar=False)
        self.j._estrutura = None
        self.j._refazer_lateral()
        girar(.3)
        self.assertFalse(any(i.isVisible() for i in self.trilha.itens.values() if i.sub))

    def test_clique_recolhido_oferece_as_secoes(self):
        self.lat.recolher(True, animar=False)
        self.j._clique(M719)
        menu = self.j.menu_secoes
        nomes = {a.text(): a for a in menu.actions()}
        self.assertIn("Botões", nomes)
        nomes["Botões"].trigger()
        menu.close()
        self.assertEqual(self.j.pagina_disp.aba, "botoes")

    def test_sem_espaco_mostra_que_ha_mais(self):
        self.j.resize(900, 600)
        girar(.5)
        barra = self.area.verticalScrollBar()
        barra.setValue(0)
        girar(.05)
        self.assertTrue(self.lat.abaixo.isVisible())
        self.assertFalse(self.lat.acima.isVisible())
        for _ in range(10):
            if not self.lat.abaixo.isVisible():
                break
            self.lat.abaixo.click()
            girar(.4)
        self.assertEqual(barra.value(), barra.maximum())
        self.assertTrue(self.dentro(self.trilha.itens["livro"]))
        self.assertTrue(self.lat.acima.isVisible())

    def test_lista_refeita_nao_mexe_na_rolagem(self):
        self.j.resize(1280, 600)
        girar(.5)
        barra = self.area.verticalScrollBar()
        self.assertGreater(barra.maximum(), 20)
        barra.setValue(barra.maximum())
        antes = barra.value()
        self.j._estrutura = None
        self.j._refazer_lateral()
        girar(.5)
        self.assertEqual(barra.value(), antes)


class RecolhidaSemCategorias(Recolhida):
    categorizar = False


if __name__ == "__main__":
    unittest.main()
