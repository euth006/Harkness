"""Trocar de aparelho reaproveita a tela já montada, e a janela inteira usa um 3D só."""
import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QStackedWidget
from shiboken6 import isValid

from contrato import BackendSimulado
from ui.imagens import fotos
from ui.janela import Janela
from ui.mouse3d import Mouse3D, guardar_vista

M719, VIPER = "25a7:fa7e", "1532:0078"


def limpar():
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)


class Telas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.w = Janela(BackendSimulado(), True)
        cls.addClassCleanup(cls.fechar)
        cls.w.timer.stop()
        cls.w.pool.waitForDone()
        cls.app.processEvents()
        cls.fone = next(i.id for i in cls.w.infos if i.tipo == "headset" and i.id in cls.w.estados)

    @classmethod
    def fechar(cls):
        cls.w.bandeja.hide()
        cls.w.deleteLater()
        limpar()

    def setUp(self):
        for id in list(self.w.paginas_disp):
            self.w._descartar_pagina(self.w.paginas_disp.pop(id))
        self.w.backend.permitir_escrita = False
        limpar()
        infos, estados = list(self.w.infos), dict(self.w.estados)
        self.addCleanup(lambda: (self.w.__dict__.update(infos=infos, estados=estados)))

    def abrir(self, id, aba="geral"):
        self.w.mostrar_dispositivo(id, aba)
        limpar()
        return self.w.pagina_disp

    def test_voltar_a_um_aparelho_usa_a_mesma_tela(self):
        mouse, fone = self.abrir(M719, "luz"), self.abrir(self.fone)
        self.assertTrue(isValid(mouse))
        self.w.estados[M719].bateria_percent = 41
        self.assertIs(self.abrir(M719), mouse)
        self.assertIs(self.w.pilha.currentWidget(), mouse)
        self.assertEqual(mouse.aba, "geral")
        self.assertIn("41%", mouse.leituras["bateria"].valor_texto)
        self.assertIs(self.abrir(self.fone), fone)

    def test_audio_acompanha_o_headset_na_volta(self):
        fone = self.abrir(self.fone, "eq")
        self.abrir(M719)
        self.assertTrue(all(self.w.pa_audio.indexOf(p) >= 0 for p in self.w.paineis_audio))
        self.assertIs(self.abrir(self.fone, "audio"), fone)
        self.assertIs(fone.pilha.currentWidget(), self.w.paineis_audio[0])

    def test_permissao_vale_para_a_tela_guardada(self):
        mouse = self.abrir(M719)
        self.abrir(self.fone)
        self.w.backend.permitir_escrita = True
        self.assertTrue(self.abrir(M719).desbloquear.isChecked())
        self.abrir(self.fone)
        self.w.backend.permitir_escrita = False
        self.assertFalse(self.abrir(M719).desbloquear.isChecked())
        self.assertFalse(self.w.backend.permitir_escrita)
        self.assertIs(self.w.pagina_disp, mouse)

    def test_guarda_so_as_ultimas_e_solta_quem_saiu_do_pc(self):
        from contrato import EstadoDispositivo, InfoDispositivo
        novos = [f"1234:000{n}" for n in range(1, 6)]
        for n, id in enumerate(novos, 1):
            self.w.infos.append(InfoDispositivo(id, "Marca", f"Modelo {n}", "mouse", 0x1234, n, True))
            self.w.estados[id] = EstadoDispositivo(id)
        telas = [self.abrir(id) for id in novos]
        self.assertEqual([isValid(t) for t in telas], [False, True, True, True, True])
        del self.w.estados[novos[3]]
        self.abrir(M719)
        self.assertFalse(isValid(telas[3]))

    def test_leitura_que_termina_com_a_tela_guardada_libera_o_botao(self):
        mouse, respostas = self.abrir(M719), []
        antes, self.w.executar = self.w.executar, lambda fn, ok=None, erro=None: respostas.append(ok)
        mouse.informacoes.ler()
        self.w.executar = antes
        self.abrir(self.fone)
        respostas[0]()
        self.assertTrue(mouse.informacoes.botao.isEnabled())


@unittest.skipIf(os.environ.get("QT_QPA_PLATFORM") == "offscreen", "o 3D precisa de uma tela")
class Um3D(unittest.TestCase):
    def setUp(self):
        self.app = QApplication.instance() or QApplication([])
        ficha = SimpleNamespace(modelo="Razer Viper", modelo3d=None, foto=None, especificacoes={})
        self.enterContext(patch.object(fotos(), "perfis", {VIPER: ficha}))
        self.w = QStackedWidget()
        self.w.setGeometry(-3000, 100, 1000, 640)
        self.a, self.b, self.outro = Mouse3D(M719), Mouse3D(M719, iluminacao=True), Mouse3D(VIPER)
        for p in (self.a, self.b, self.outro):
            self.w.addWidget(p)
        self.w.show()
        self.addCleanup(self.fechar)
        self.pronto(self.a)

    def fechar(self):
        self.w.close()
        self.w.deleteLater()
        limpar()

    def pronto(self, p):
        for _ in range(300):
            if p.quick and all(p.quick.rootObject().property(k) for k in ("bound", "settled")):
                return p.quick.rootObject()
            QTest.qWait(20)
        self.fail("o 3D não ficou pronto")

    def pecas(self, p):
        v = p.quick.rootObject().property("manifest")
        return len(v.toVariant() if hasattr(v, "toVariant") else v)

    def test_mesmo_mouse_passa_de_tela_sem_recarregar(self):
        vista, raiz = self.a.quick, self.a.quick.rootObject()
        self.a.clicar(4)
        self.b.iluminar("#ff0000", "Static", 50)
        self.b.prop("speed", 2)
        self.w.setCurrentWidget(self.b)
        self.assertIs(self.b.quick, vista)
        self.assertIsNone(self.a.quick)
        self.assertTrue(vista.isVisible() and self.b.espera.isHidden())
        self.assertTrue(raiz.property("bound"))
        self.assertEqual([raiz.property(k) for k in ("selected", "effect", "brightness", "speed")], [0, "Static", .5, 2])
        self.w.setCurrentWidget(self.a)
        self.assertEqual([raiz.property(k) for k in ("selected", "effect", "speed")], [4, "Off", 1])

    def test_a_posicao_escolhida_volta_com_a_tela(self):
        raiz = self.a.quick.rootObject()
        inicio = raiz.property("angle")
        raiz.clickButton(4)
        girado = raiz.property("angle")
        self.assertNotEqual(girado, inicio)
        self.w.setCurrentWidget(self.b)
        self.assertEqual((raiz.property("angle"), raiz.property("focused")), (inicio, 0))
        self.w.setCurrentWidget(self.a)
        self.assertEqual((raiz.property("angle"), raiz.property("focused")), (girado, 4))

    def test_outro_mouse_troca_o_modelo_na_mesma_vista(self):
        vista, antes = self.a.quick, self.pecas(self.a)
        self.w.setCurrentWidget(self.outro)
        raiz = self.pronto(self.outro)
        self.assertIs(self.outro.quick, vista)
        self.assertFalse(raiz.property("whiteShell"))
        self.assertNotEqual(self.pecas(self.outro), antes)
        escolhas = []
        self.a.escolhido.connect(lambda n: escolhas.append("a"))
        self.outro.escolhido.connect(lambda n: escolhas.append("outro"))
        raiz.clickButton(1)
        self.assertEqual(escolhas, ["outro"])

    def test_descartar_a_tela_nao_apaga_a_vista(self):
        vista = self.a.quick
        guardar_vista(self.a)
        self.w.removeWidget(self.a)
        self.a.deleteLater()
        limpar()
        self.assertTrue(isValid(vista))
        self.w.setCurrentWidget(self.b)
        self.pronto(self.b)
        self.assertIs(self.b.quick, vista)


if __name__ == "__main__":
    unittest.main()
