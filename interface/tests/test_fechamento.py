import os
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QCoreApplication, QEvent, QSettings, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget
from contrato import BackendSimulado
from ui import fechamento
from ui.comportamento import Comportamento
from ui.janela import Janela


class Fechamento(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.b = BackendSimulado()
        cls.w = Janela(cls.b, True)
        cls.w.timer.stop()

    @classmethod
    def tearDownClass(cls):
        cls.w.bandeja.hide()
        cls.w.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        cls.b.fechar()

    def setUp(self):
        self.w.preferencias.fechar.setCurrentIndex(0)
        self.w.ao_fechar, self.w.fim_sessao = "perguntar", 0
        self.w.showNormal()
        for alvo, nome, valor in ((self.w.bandeja, "isVisible", True), (self.w, "sair", None)):
            p = patch.object(alvo, nome, return_value=valor)
            setattr(self, nome, p.start())
            self.addCleanup(p.stop)
        self.addCleanup(lambda: self.pergunta() and self.pergunta().reject())

    def pergunta(self):
        return next((c for c in self.w.findChildren(fechamento.Pergunta) if c.isVisible()), None)

    def escolher(self, modo, lembrar=False):
        self.w.close()
        caixa = self.pergunta()
        caixa.lembrar.setChecked(lembrar)
        caixa.opcoes[modo].click()
        self.assertIsNone(self.pergunta())

    def test_pergunta_antes_e_cancelar_mantem_aberto(self):
        self.w.close()
        self.assertEqual(list(self.pergunta().opcoes), ["sair", "minimizar", "segundo_plano"])
        QTest.keyClick(self.pergunta(), Qt.Key_Escape)
        self.assertIsNone(self.pergunta())
        self.assertTrue(self.w.isVisible())
        self.assertFalse(self.w.isMinimized())
        self.sair.assert_not_called()

    def test_cada_escolha(self):
        self.escolher("minimizar")
        self.assertTrue(self.w.isMinimized())
        self.sair.assert_not_called()
        self.w.showNormal()
        self.escolher("segundo_plano")
        self.assertTrue(self.w.isHidden())
        self.sair.assert_not_called()
        self.w.show()
        self.escolher("sair")
        self.sair.assert_called_once()
        self.assertEqual(self.w.ao_fechar, "perguntar")  # Sem marcar, vale só desta vez.

    def test_lembrar_nao_pergunta_de_novo_e_aparece_nas_configuracoes(self):
        self.escolher("segundo_plano", lembrar=True)
        self.assertEqual(self.w.preferencias.fechar.currentData(), "segundo_plano")
        self.w.show()
        self.w.close()
        self.assertIsNone(self.pergunta())
        self.assertTrue(self.w.isHidden())

    def test_mudar_nas_configuracoes(self):
        caixa = self.w.preferencias.fechar
        caixa.setCurrentIndex(caixa.findData("sair"))
        self.w.close()
        self.sair.assert_called_once()

    def test_sem_bandeja_nao_esconde_a_janela(self):
        self.isVisible.return_value = False
        self.w.ao_fechar = "segundo_plano"
        self.w.close()
        self.assertTrue(self.w.isVisible())
        self.assertEqual(list(self.pergunta().opcoes), ["sair", "minimizar"])

    def test_ja_minimizada_pergunta_em_vez_de_nao_fazer_nada(self):
        self.w.ao_fechar = "minimizar"
        self.w.showMinimized()
        self.w.close()
        self.assertFalse(self.w.isMinimized())
        self.assertIsNotNone(self.pergunta())

    def test_desligar_o_windows_nao_pergunta(self):
        self.w._sessao_terminando()
        self.w.close()
        self.assertIsNone(self.pergunta())
        self.assertTrue(self.w.isHidden())


class Encerramento(unittest.TestCase):
    def test_escolha_fica_guardada(self):
        QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as pasta:
            for guardado, lido in (("nada", "perguntar"), ("minimizar", "minimizar")):
                j = QWidget()
                j.modo_simulado = False
                j._cfg = QSettings(pasta+"/x.ini", QSettings.IniFormat)
                j._cfg.setValue("interface/ao_fechar", guardado)
                painel = Comportamento(j)
                self.assertEqual(j.ao_fechar, lido)
                painel.fechar.setCurrentIndex(painel.fechar.findData("sair"))
                self.assertEqual((j.ao_fechar, j._cfg.value("interface/ao_fechar")), ("sair", "sair"))
                j._cfg.sync()

    def test_depois_de_sair_o_fechamento_e_aceito(self):
        QApplication.instance() or QApplication([])
        w = Janela(BackendSimulado(), True)
        w.show()
        with patch("ui.janela.QApplication.quit") as quit:
            w.sair()
            quit.assert_called_once()
            self.assertTrue(w.close())
            quit.assert_called_once()
        w.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)


if __name__ == "__main__":
    unittest.main()
