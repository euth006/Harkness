"""Administrador opcional: o app avisa, a pessoa decide e ninguém fica preso na pergunta."""
import os
import unittest
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QSettings, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel

import elevacao
from contrato import BackendSimulado
from ui import administrador
from ui.janela import Janela


class Administrador(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Montar a janela inteira leva segundos: todos os testes usam a mesma.
        cls.app = QApplication.instance() or QApplication([])
        cls.w = Janela(BackendSimulado(), True)
        cls.w.timer.stop()
        cls.w.pool.waitForDone()
        cls.painel = cls.w.findChild(administrador.PainelAdministrador)

    @classmethod
    def tearDownClass(cls):
        cls.w.pool.waitForDone()
        cls.w.bandeja.hide()
        cls.w.close()
        cls.w.deleteLater()
        cls.app.processEvents()

    def setUp(self):
        self.cfg = QSettings(self.enterContext(TemporaryDirectory())+"/teste.ini", QSettings.IniFormat)
        self.enterContext(patch.object(elevacao, "configuracoes", lambda: self.cfg))
        self.elevado = self.enterContext(patch.object(elevacao, "elevado", return_value=False))
        self.pedir = self.enterContext(patch.object(elevacao, "pedir", return_value=True))
        # A janela simulada não lê aparelhos, mas aqui passa pelo mesmo caminho da real. Nada vai para as preferências da pessoa.
        for nome, valor in (("_cfg", self.cfg), ("modo_simulado", False), ("sem_admin", False), ("pergunta_admin", None),
                            ("abrir_exploder", Mock()), ("voltar_perifericos", Mock()), ("sair", Mock())):
            self.enterContext(patch.object(self.w, nome, valor))
        self.painel.lista = None
        self.painel.chave.definir(False)
        self.painel.atualizar()
        self.addCleanup(lambda: self.w.pergunta_admin and self.w.pergunta_admin.close())

    def entrar(self):
        self.w.lateral.area_mudou.emit("exp")
        return self.w.pergunta_admin

    def test_pergunta_antes_do_exploder(self):
        d = self.entrar()
        self.assertTrue(d.isVisible())
        self.w.abrir_exploder.assert_not_called()
        self.pedir.assert_not_called()

    def test_elevado_ou_simulado_entra_direto(self):
        self.elevado.return_value = True
        self.assertIsNone(self.entrar())
        self.w.abrir_exploder.assert_called_once()
        self.elevado.return_value, self.w.modo_simulado = False, True
        self.assertIsNone(self.entrar())
        self.assertEqual(self.w.abrir_exploder.call_count, 2)

    def test_so_desta_vez(self):
        self.entrar().vez.click()
        self.pedir.assert_called_once_with("--aguardar-reinicio", "--exploder")
        self.w.sair.assert_called_once()
        self.assertFalse(elevacao.sempre())

    def test_sempre(self):
        self.entrar().sempre.click()
        self.w.sair.assert_called_once()
        self.assertTrue(elevacao.sempre())

    def test_entrar_sem_e_nao_repetir(self):
        self.entrar().sem.click()
        self.w.abrir_exploder.assert_called_once()
        self.assertIsNone(self.entrar())
        self.assertEqual(self.w.abrir_exploder.call_count, 2)
        self.pedir.assert_not_called()

    def test_negado_continua_na_pergunta(self):
        self.pedir.return_value = False
        d = self.entrar()
        d.sempre.click()
        self.assertTrue(d.isVisible())
        self.assertFalse(d.negado.isHidden())
        self.w.sair.assert_not_called()
        self.assertFalse(elevacao.sempre())
        d.sem.click()
        self.w.abrir_exploder.assert_called_once()

    def test_esc_volta_aos_perifericos(self):
        QTest.keyClick(self.entrar(), Qt.Key_Escape)
        self.w.voltar_perifericos.assert_called_once()
        self.w.abrir_exploder.assert_not_called()
        self.assertIsNotNone(self.entrar())

    def test_atualizacao_em_andamento_nao_reinicia(self):
        with patch.object(self.w.atualizador, "instalando", True):
            self.entrar().vez.click()
        self.pedir.assert_not_called()
        self.w.sair.assert_not_called()

    def test_configuracoes_mostram_o_que_falta(self):
        p = self.painel
        self.assertFalse(p.chave.ligado)
        p.chave.alternar(False)
        self.assertTrue(elevacao.sempre())
        self.assertFalse(p.reabrir.isHidden())
        self.assertIsNone(p.lista)
        p.chave.alternar(False)
        self.assertFalse(elevacao.sempre())
        self.assertTrue(p.reabrir.isHidden())
        self.assertTrue(p.lista.isVisible())
        texto = " ".join(l.text() for l in p.lista.findChildren(QLabel))
        for parte, detalhe in administrador.SEM_ADMINISTRADOR:
            self.assertIn(parte, texto)
            self.assertIn(detalhe, texto)
        p.lista.close()

    def test_reabrir_pelas_configuracoes(self):
        p = self.painel
        p.chave.alternar(False)
        p.reabrir.click()
        self.pedir.assert_called_once_with("--aguardar-reinicio")
        self.w.sair.assert_called_once()


if __name__ == "__main__":
    unittest.main()
