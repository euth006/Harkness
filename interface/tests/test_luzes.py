"""Luzes do fundo e som de abertura: param quando devem e nunca tocam na simulação."""
import os
import unittest
import wave
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtWidgets import QApplication

from contrato import BackendSimulado
from ui import avisos_sonoros, movimento, vidro
from ui.janela import Janela


class Luzes(unittest.TestCase):
    def setUp(self):
        self.app = QApplication.instance() or QApplication([])
        self.base = vidro.Fundo()
        self.base.fundo = self.base
        self.base.resize(1390, 855)
        self.luzes = self.base.luzes
        patch.object(movimento, "_windows", True).start()
        self.acordada = patch.object(self.luzes, "_acordada", return_value=True).start()
        self.addCleanup(patch.stopall)
        self.addCleanup(self.base.deleteLater)

    def test_parada_igual_ao_fundo_original(self):
        antes = self.base.grab().toImage()
        self.luzes.presenca = 1.
        self.luzes._refazer()
        self.assertNotEqual(self.base.grab().toImage(), antes)
        with patch.object(movimento, "_windows", False):
            self.luzes.conferir()
        self.assertFalse(self.luzes.relogio.isActive())
        self.assertEqual(self.base.grab().toImage(), antes)

    def test_redesenha_so_um_trecho(self):
        self.luzes.presenca = 1.
        for tempo in range(0, 40, 4):
            self.luzes.tempo = tempo
            self.luzes._refazer()
            cobre = sum(r.intersected(self.base.rect()).width()*r.intersected(self.base.rect()).height() for r in self.luzes.area)
            self.assertLess(cobre, .4*1390*855)

    def test_luz_continua_azul_atras_do_vidro(self):
        self.luzes.presenca = 1.
        self.luzes.tempo = 5
        self.luzes._refazer()
        img = self.base.grab().toImage()
        for b, r in self.luzes.nitidas:
            c = r.center()
            if self.base.rect().contains(c):
                cor = img.pixelColor(c)
                self.assertGreaterEqual(cor.blue(), cor.red())
                self.assertLess(cor.red()-cor.green(), 40)

    def test_para_fora_de_foco_e_no_exploder(self):
        self.luzes.conferir()
        self.assertTrue(self.luzes.relogio.isActive())
        self.luzes.presenca = 1.
        self.acordada.return_value = False
        self.luzes._avancar()
        self.assertFalse(self.luzes.relogio.isActive())
        self.assertEqual(self.luzes.presenca, 1.)
        self.acordada.return_value = True
        self.luzes.calar(True)
        for _ in range(200):
            self.luzes.antes -= 1
            self.luzes._avancar()
        self.assertEqual((self.luzes.presenca, self.luzes.relogio.isActive()), (0, False))
        self.luzes.calar(False)
        self.assertTrue(self.luzes.relogio.isActive())

    def test_abertura_termina(self):
        self.luzes.abrir()
        self.assertEqual(self.luzes.abertura, 0)
        for _ in range(60):
            self.luzes.antes -= 1
            self.luzes._avancar()
        self.assertIsNone(self.luzes.abertura)

    def test_pc_lento_recebe_menos_quadros(self):
        from ui import luzes
        self.luzes.conferir()
        with patch.object(luzes, "perf_counter", side_effect=(100., 100.025)):
            self.luzes._avancar()
        self.assertEqual(self.luzes.relogio.interval(), 150)
        with patch.object(luzes, "perf_counter", side_effect=(101., 101.3)):
            self.luzes._avancar()
        self.assertEqual(self.luzes.relogio.interval(), luzes.QUADRO_MAX_MS)

    def test_foto_sem_luzes(self):
        limpa = vidro.foto(self.base).toImage()
        self.luzes.presenca = 1.
        self.luzes._refazer()
        self.assertEqual(vidro.foto(self.base).toImage(), limpa)
        self.assertEqual(self.luzes.presenca, 1.)


class Abertura(unittest.TestCase):
    def setUp(self):
        self.app = QApplication.instance() or QApplication([])
        self.b = BackendSimulado()
        self.w = Janela(self.b, True)
        self.w.pool.waitForDone()
        self.app.processEvents()
        self.sons = self.w.notificacoes.sons
        self.sons.tocar = Mock()

    def tearDown(self):
        self.w.timer.stop()
        self.w.bandeja.hide()
        self.w.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        self.b.fechar()

    def test_arquivo(self):
        with wave.open(str(avisos_sonoros.ARQUIVO_ABERTURA)) as som:
            self.assertEqual((som.getframerate(), som.getsampwidth()), (48000, 2))
            self.assertLess(som.getnframes()/48000, 3)

    def test_quando_toca(self):
        self.w.abertura()
        self.sons.tocar.assert_not_called()
        self.w.modo_simulado = True
        opcoes = self.w.notificacoes.opcoes
        for o, v in (("geral", True), ("somAbertura", True), ("transmissao", False), ("jogos", False)):
            opcoes[o].setChecked(v)
        self.w.modo_simulado = False
        with patch.object(self.w.notificacoes, "gravar"):
            self.w.abertura()
            self.sons.tocar.assert_called_once_with(avisos_sonoros.ABERTURA)
            self.w.restaurar()
            opcoes["somAbertura"].setChecked(False)
            self.w.abertura()
            opcoes["somAbertura"].setChecked(True)
            opcoes["transmissao"].setChecked(True)
            with patch.object(avisos_sonoros, "transmitindo", return_value=True):
                self.w.abertura()
        self.w.modo_simulado = True
        self.sons.tocar.assert_called_once()


if __name__ == "__main__":
    unittest.main()
