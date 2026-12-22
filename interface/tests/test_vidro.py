"""Vidro fosco: a luz atravessa as peças, nada é redesenhado à toa e há saída sem transparência."""
import os
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QCoreApplication, QEvent, QPoint, QRectF
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication

from contrato import BackendSimulado
from ui import tema, vidro
from ui.janela import Janela
from ui.lateral import Item, Trilha
from ui.widgets import Painel


class Luz(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_luz_proporcional(self):
        for w, h in ((900, 600), (1390, 855), (2560, 1400)):
            img = vidro.desenhar_luz(w, h)
            tons = [img.pixelColor(x, y) for x in range(0, img.width(), 9) for y in range(0, img.height(), 9)]
            self.assertTrue(any(c.blue() > 180 for c in tons), (w, h))
            self.assertTrue(any(c.lightness() < 12 for c in tons), (w, h))

    def test_luz_refeita_ao_aumentar(self):
        f = vidro.Fundo()
        f.resize(900, 600)
        f.show()
        f.grab()
        f.resize(1390, 855)
        f.grab()
        esticada = f.nitido.toImage()
        f._refazer()
        novo = vidro.Fundo()
        novo.resize(1390, 855)
        novo._desenhar()
        self.assertEqual(f.nitido.toImage(), novo.nitido.toImage())
        self.assertNotEqual(esticada, novo.nitido.toImage())
        self.assertFalse(f.refazer.isActive())
        f.close()

    def test_desfoque_sem_moldura(self):
        img = QImage(400, 300, QImage.Format_ARGB32_Premultiplied)
        img.fill(QColor("#808080"))
        foto = vidro.desfocar(img, 24)
        for x, y in ((0, 0), (foto.width()-1, foto.height()-1), (foto.width()//2, foto.height()//2)):
            self.assertAlmostEqual(foto.pixelColor(x, y).lightness(), 128, delta=4)

    def test_painel_deixa_a_luz_passar(self):
        base = vidro.Fundo()
        base.resize(900, 600)
        base.fundo = base
        p = Painel()
        p.setParent(base)
        p.setGeometry(0, 0, 900, 600)
        with patch.object(vidro, "_ligado", True):
            com = base.grab().toImage()
        with patch.object(vidro, "_ligado", False):
            sem = base.grab().toImage()
        azul = lambda im: max(im.pixelColor(x, y).blue()-im.pixelColor(x, y).green() for x in range(40, 860, 20) for y in range(40, 560, 20))
        self.assertGreater(azul(com), 40)
        self.assertLess(azul(sem), 12)
        base.deleteLater()

    def test_fundo_claro_escurece_o_veu(self):
        t = vidro.Tras(None)
        self.assertEqual(t.claridade(QRectF(0, 0, 50, 50)), 0)
        t.img, t.area = QImage(100, 100, QImage.Format_RGB32), QRectF(0, 0, 400, 400)
        t.img.fill(QColor("white"))
        self.assertGreater(t.claridade(QRectF(100, 100, 200, 200)), .95)
        t.img.fill(QColor("black"))
        self.assertLess(t.claridade(QRectF(100, 100, 200, 200)), .05)


class Barra(unittest.TestCase):
    def test_grupo_nao_estica(self):
        app = QApplication.instance() or QApplication([])
        t = Trilha()
        g = t.grupo(Item("pai", "Mouse"), [Item(f"pai/{n}", n, sub=True) for n in ("Resumo", "Botões")], True)
        t.item(Item("fim", "Ferramentas"))
        t.resize(256, 1200)
        t.show()
        app.processEvents()
        self.assertEqual(g.height(), g.item.height()+g.total)
        self.assertEqual(t.itens["fim"].y(), g.geometry().bottom()+1)
        t.close()


class Menu(unittest.TestCase):
    def setUp(self):
        self.app = QApplication.instance() or QApplication([])
        self.b = BackendSimulado()
        self.w = Janela(self.b, True)
        self.w.show()
        self.w.pool.waitForDone()
        self.app.processEvents()

    def tearDown(self):
        self.w.timer.stop()
        self.w.bandeja.hide()
        self.w.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        self.b.fechar()

    def abrir(self, n):
        bloco = self.w.home.blocos[n]
        bloco.abrir_menu(QPoint(300, 200))
        return bloco.aberto

    def test_secoes(self):
        for n, secoes in ((0, {"Desempenho": "desempenho", "Botões": "botoes", "Iluminação": "luz", "Bateria": "bateria"}),
                          (1, {"Áudio": "audio", "Microfone": "mic", "Equalizador": "eq", "Bateria": "bateria"})):
            for texto, aba in secoes.items():
                self.w.mostrar_home()
                m = self.abrir(n)
                self.assertTrue(m.isVisible())
                next(o for o in m.opcoes if o.text() == texto).click()
                self.assertEqual(self.w.pagina_disp.aba, aba)

    def test_valores_e_teclado(self):
        valores = {o.text(): o.valor_texto for o in self.abrir(0).opcoes}
        self.assertEqual((valores["Desempenho"], valores["Bateria"]), ("1.600 DPI", "70%"))
        nomes = [o.text() for o in self.abrir(2).opcoes]
        self.assertEqual(nomes, ["Visão geral", "Identificação", "Atualizar dispositivos"])

    def test_aviso_unico(self):
        self.w.mostrar_dispositivo("25a7:fa7e")
        antes = self.w.avisos_ligados
        self.abrir(0).aviso.chave.alternar()
        for valor in (self.w.avisos_ligados, self.w.pagina_config.chave.ligado, self.w.pagina_disp.ch_aviso.ligado):
            self.assertEqual(valor, not antes)


if __name__ == "__main__":
    unittest.main()
