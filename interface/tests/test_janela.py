import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtWidgets import QApplication
from contrato import BackendSimulado
from ui.janela import Janela


class Interface(unittest.TestCase):
    def test_fundo_e_visao_geral(self):
        app = QApplication.instance() or QApplication([])
        b = BackendSimulado()
        w = Janela(b, True)
        try:
            w.timer.stop()
            w.animacoes = True
            w.show()
            w.pool.waitForDone()
            app.processEvents()
            self.assertIs(w.pilha.currentWidget(), w.home)
            self.assertEqual(len(w.home.blocos), len(w.infos))
            w.trilha.itens["dev:25a7:fa7e"].click()
            pagina = w.pagina_disp
            self.assertIs(w.pilha.currentWidget(), pagina)
            self.assertIn(f"{pagina.estado.bateria_percent}%", pagina.leituras["bateria"].valor_texto)
            w.fundo.grab()
            quadro = w.fundo.nitido.cacheKey()
            w.fundo.grab()
            self.assertEqual(w.fundo.nitido.cacheKey(), quadro)
            from PySide6.QtGui import QEnterEvent
            from PySide6.QtCore import QPointF
            pos = QPointF(5,5)
            alvo = w.home.procurar
            app.sendEvent(alvo, QEnterEvent(pos,pos,pos))
            realce = alvo._realce
            realce.movimento.setCurrentTime(realce.movimento.duration())
            self.assertGreater(realce.intensidade, 0)
            app.sendEvent(alvo, QEvent(QEvent.Leave))
            realce.movimento.setCurrentTime(realce.movimento.duration())
            self.assertTrue(realce.isHidden())
            w.resize(900, 600)
            app.processEvents()
            w.fundo.grab()
            w.fundo._refazer()
            self.assertEqual(w.fundo.nitido.size(), w.fundo.size())
            self.assertTrue(w.lateral.compacta)
            self.assertLessEqual(w.area.geometry().right(), w.fundo.width())
            for aba in ("desempenho", "botoes", "luz", "bateria", "avancado", "geral"):
                w.trilha.itens[f"dev:25a7:fa7e/{aba}"].click()
                self.assertEqual(pagina.aba, aba)
                self.assertIs(pagina.pilha.currentWidget(), pagina.paginas[aba])
                self.assertEqual(w.trilha.atual.chave, f"dev:25a7:fa7e/{aba}")
            w.resize(1390, 855)
            app.processEvents()
            self.assertFalse(w.lateral.compacta)
        finally:
            w.bandeja.hide()
            w.deleteLater()
            QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete)
            b.fechar()

    def test_abertura_deixa_para_depois_o_que_nao_aparece(self):
        """Os filtros em Python recebem cada evento da montagem: ligados antes dela, custavam 0,5 s."""
        from PySide6.QtWidgets import QPushButton
        from unittest.mock import patch
        app = QApplication.instance() or QApplication([])
        ordem, estilo = [], QApplication.setStyleSheet
        with patch("ui.dicas.instalar", lambda: ordem.append("dicas")), patch("ui.rolagem.instalar", lambda: ordem.append("roda")), \
                patch.object(QApplication, "setStyleSheet", lambda a, t: (ordem.append("estilo"), estilo(a, t))):
            w = Janela(BackendSimulado(), True)
        try:
            w.pool.waitForDone()
            app.processEvents()
            self.assertEqual(ordem, ["estilo", "dicas", "roda"])
            self.assertFalse(w.compartilhar.findChildren(QPushButton))
            w.mostrar_config()
            self.assertEqual([b.text() for b in w.compartilhar.findChildren(QPushButton)], ["Copiar chave", "Visualizar alterações"])
            self.assertTrue(w.compartilhar.chave.toPlainText().startswith("OP1."))
            w.mostrar_config()
            self.assertEqual(len(w.compartilhar.findChildren(QPushButton)), 2)
        finally:
            w.bandeja.hide()
            w.deleteLater()
            QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)

    def test_reconectar(self):
        app = QApplication.instance() or QApplication([])
        b = BackendSimulado()
        w = Janela(b, True)
        try:
            w.pool.waitForDone()
            app.processEvents()
            infos = b.listar()
            estados = {i.id:b.estado(i.id) for i in infos if i.suportado}
            for _ in range(2):
                w._aplicar(([], {}))
                self.assertIs(w.pilha.currentWidget(),w.home)
                QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete)
                w._aplicar((infos,estados))
                QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete)
                for id in estados:
                    w.mostrar_dispositivo(id)
                    self.assertIs(w.pilha.currentWidget(),w.pagina_disp)
        finally:
            w.timer.stop()
            w.bandeja.hide()
            w.deleteLater()
            QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete)
            b.fechar()
