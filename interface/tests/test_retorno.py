"""Resposta às ações: som de função aplicada, aviso, luz na borda e peças que esticam."""
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch
import wave

os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PySide6.QtCore import QCoreApplication, QEvent, QRect
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPushButton, QWidget

from contrato import BackendSimulado
from ui import avisos_sonoros, movimento
from ui.avisos_sonoros import APLICADO
from ui.janela import Janela
from ui.retorno import Aviso, Brilho, feito, painel_de
from ui.widgets import Painel, Segmentado


class Base(unittest.TestCase):
    def setUp(self):
        self.app = QApplication.instance() or QApplication([])
        self.enterContext(patch.object(movimento, "_windows", True))


class Pecas(Base):
    def setUp(self):
        super().setUp()
        self.w = QWidget()
        self.w.resize(500, 300)
        self.w.show()

    def tearDown(self):
        self.w.close()

    def test_som_curto_e_mais_baixo_que_o_de_conexao(self):
        def ler(p):
            with wave.open(str(p)) as som:
                dados = memoryview(som.readframes(som.getnframes())).cast("h")
                return som.getnframes()/48000, max(map(abs, dados)), abs(dados[-1])
        with TemporaryDirectory() as tmp:
            a, b = Path(tmp)/"a.wav", Path(tmp)/"b.wav"
            avisos_sonoros.sintetizar_aplicado(a)
            avisos_sonoros.sintetizar(b, True)
            (tempo, pico, resto), (_, conexao, _) = ler(a), ler(b)
        self.assertLess(tempo, .3)
        self.assertLess(pico, conexao*.7)
        self.assertGreater(pico, 2000)
        self.assertLess(resto, 60)  # Termina no silêncio, sem estalo.

    def test_aviso_novo_nao_some_com_o_relogio_do_antigo(self):
        a = Aviso(self.w)
        a.fim.setInterval(120)
        a.mostrar("Primeiro")
        QTest.qWait(80)
        a.mostrar("Segundo", "certo")
        QTest.qWait(80)
        self.assertTrue(a.isVisible())
        self.assertEqual((a.text(), a.saindo), ("Segundo", False))
        QTest.qWait(500)
        self.assertTrue(a.isHidden())

    def test_aviso_sem_animacao(self):
        with patch.object(movimento, "_windows", False):
            a = Aviso(self.w)
            a.mostrar("Pronto", "certo")
            self.assertEqual((a.presenca.valor, a.traco.valor), (1, 1))
            a.sair()
            self.assertTrue(a.isHidden())

    def test_luz_da_borda(self):
        p = Painel("Teste", self.w)
        p.setGeometry(20, 20, 400, 200)
        p.show()
        luz = Brilho.passar(p)
        self.assertIsNone(Brilho.passar(p))  # Uma por vez.
        area = sum(r.width()*r.height() for r in luz.borda())
        self.assertLess(area, 400*200*.06)
        self.assertFalse(luz.borda().contains(QRect(60, 60, 200, 80)))
        QTest.qWait(800)
        self.assertIsNone(p.findChild(Brilho))
        with patch.object(movimento, "_windows", False):
            self.assertIsNone(Brilho.passar(p))

    def test_luz_some_com_a_pagina(self):
        p = Painel("Teste", self.w)
        p.show()
        Brilho.passar(p)
        p.hide()
        QTest.qWait(30)
        self.assertIsNone(p.findChild(Brilho))

    def test_painel_de_fora(self):
        fora = Painel("Fora", self.w)
        dentro = fora.add(Painel("Dentro"))
        b = dentro.add(QPushButton("Aplicar"))
        self.assertIs(painel_de(b), fora)
        self.assertIsNone(painel_de(self.w))
        feito(b)  # Fora do aplicativo não há a quem confirmar.

    def test_peca_estica_e_assenta(self):
        s = Segmentado([("a", "Primeiro"), ("b", "Segundo"), ("c", "Terceiro")], "a")
        s.show()
        self.app.processEvents()
        for ida, volta in (("a", "c"), ("c", "a")):
            de, ate = s.botoes[ida].geometry(), s.botoes[volta].geometry()
            s.grupo.setExclusive(False)
            for b in s.botoes.values():
                b.setChecked(b is s.botoes[volta])
            s.grupo.setExclusive(True)
            s.movimento.stop()
            s.de = s.de.__class__(de)
            s.movimento.valor = .5
            meio = s._peca()
            self.assertGreater(meio.width(), max(de.width(), ate.width())*1.3)
            self.assertTrue(s.rect().contains(meio.toAlignedRect()))
            s.movimento.valor = 1.
            self.assertEqual(s._peca().toRect(), ate)
        s.close()


class NoAplicativo(Base):
    def setUp(self):
        super().setUp()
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

    def test_quando_o_som_toca(self):
        self.sons.aplicado()
        self.sons.tocar.assert_not_called()  # Simulação é muda.
        opcoes = self.w.notificacoes.opcoes
        with patch.object(self.w.notificacoes, "gravar"):
            for o, v in (("geral", True), ("somAplicado", True), ("transmissao", False), ("jogos", False)):
                opcoes[o].setChecked(v)
            self.w.modo_simulado = False
            self.sons.aplicado()
            self.sons.aplicado()  # Logo em seguida: soa como um só.
            self.sons.tocar.assert_called_once_with(APLICADO)
            self.sons.ultimo = 0.
            opcoes["somAplicado"].setChecked(False)
            self.sons.aplicado()
            self.w.modo_simulado = True
        self.sons.tocar.assert_called_once()

    def test_gravar_no_mouse_confirma_uma_vez(self):
        self.w.feito = Mock()
        info = next(i for i in self.w.infos if "polling" in self.w.estados[i.id].capacidades)
        self.w.mostrar_dispositivo(info.id)
        self.w.instantaneo = True
        self.w.monitor.ajustar(info.id, self.b.definir_polling, (500,))
        for _ in range(100):
            self.w.pool.waitForDone(50)
            QTest.qWait(20)
            if self.w.feito.called:
                break
        self.w.feito.assert_called_once()

    def test_falha_nao_confirma(self):
        self.w.feito = Mock()
        info = next(i for i in self.w.infos if "polling" in self.w.estados[i.id].capacidades)
        self.w.mostrar_dispositivo(info.id)
        self.w.instantaneo = True
        def definir_polling(*_):
            raise OSError("falhou")
        self.w.monitor.ajustar(info.id, definir_polling, (500,))
        for _ in range(100):
            self.w.pool.waitForDone(50)
            QTest.qWait(20)
            if self.w.principal.aviso.tipo == "erro":
                break
        self.assertEqual(self.w.principal.aviso.tipo, "erro")
        self.w.feito.assert_not_called()

    def test_nenhuma_peca_vira_janela_solta(self):
        soltas = []
        real = QWidget.setVisible
        def ver(w, sim):
            if sim and w.isWindow():
                soltas.append((type(w).__name__, w.objectName()))
            real(w, sim)
        with patch.object(QWidget, "setVisible", ver):
            outra = Janela(self.b, True)
            outra.desenvolvimento = True
            outra.pool.waitForDone()
            self.app.processEvents()
            outra.mostrar_dispositivo(outra.infos[0].id)
            outra.abrir_mapa("mouse")
            self.app.processEvents()
        outra.timer.stop()
        outra.bandeja.hide()
        outra.deleteLater()
        self.assertEqual(soltas, [])

    def test_som_da_lista_de_eventos(self):
        p = self.w.preferencias
        self.assertEqual((p.evento.count(), len(p.arquivos)), (8, 8))
        p.tocar(APLICADO, True)
        self.sons.tocar.assert_called_once_with(APLICADO)


if __name__ == "__main__":
    unittest.main()
