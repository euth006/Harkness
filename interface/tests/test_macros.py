"""Macros do mouse pelo Windows: validação, execução sem tecla presa, gravação e uso na tela."""
import ctypes
import os
import sys
import threading
import time
import unittest
from unittest.mock import Mock, patch
os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

app = QApplication.instance() or QApplication([])
from contrato import BackendSimulado
from periferic.macros import PREFIXO, Macro, validar
from periferic.remapeamento import CODIGOS, Motor, validar_mouse
from ui.janela import Janela

A, B = CODIGOS["A"], CODIGOS["B"]


def macro(modo="vezes", vezes=1, passos=None):
    return {"passos": passos or [["A", False, 0], ["A", True, 5]], "modo": modo, "vezes": vezes}


def esperar(condicao, prazo=2):
    fim = time.monotonic()+prazo
    while not condicao() and time.monotonic() < fim:
        time.sleep(.005)
    return condicao()


class Validacao(unittest.TestCase):
    def test_aceita(self):
        self.assertEqual(validar(macro()), macro())
        validar(macro(passos=[["CtrlE", False, 0], ["Clique esquerdo", False, 10], ["Clique esquerdo", True, 10], ["CtrlE", True, 0]]))

    def test_recusa(self):
        for ruim in (None, {}, {**macro(), "passos": []}, macro("sempre"), macro(vezes=0), macro(vezes=101), macro(vezes=True),
                     macro(passos=[["Nada", False, 0], ["Nada", True, 0]]),
                     macro(passos=[["A", False, 0]]),                                       # ficaria presa
                     macro(passos=[["A", True, 0]]),
                     macro(passos=[["A", False, 0], ["A", False, 0], ["A", True, 0]]),
                     macro(passos=[["A", False, -1], ["A", True, 0]]),
                     macro(passos=[["A", False, 0], ["A", True, 10001]]),
                     macro(passos=[["A", False, 0], ["A", True, 0]]*101)):
            with self.subTest(ruim=str(ruim)[:60]), self.assertRaises(ValueError):
                validar(ruim)

    def test_regra_do_mouse(self):
        m = {PREFIXO+"x": Macro(macro())}
        self.assertEqual(validar_mouse({"Voltar": PREFIXO+"x"}, m), {4: m[PREFIXO+"x"]})
        with self.assertRaises(ValueError):
            validar_mouse({"Voltar": PREFIXO+"x"})


class Execucao(unittest.TestCase):
    def setUp(self):
        self.enviados = []
        self.motor = Motor()
        self.motor.enviar = lambda c, solta: self.enviados.append((c, solta)) or True

    def usar(self, dado):
        self.m = Macro(dado)
        self.motor.mapa = {4: self.m}
        return self.m

    def test_vezes(self):
        m = self.usar(macro(vezes=3))
        self.assertTrue(self.motor.evento(4, False))
        self.assertTrue(self.motor.evento(4, True))
        self.assertTrue(esperar(lambda: not m.rodando))
        self.assertEqual(self.enviados, [(A, False), (A, True)]*3)

    def test_segurar_repete_e_termina_a_volta(self):
        m = self.usar(macro("segurar"))
        self.motor.evento(4, False)
        self.assertTrue(esperar(lambda: len(self.enviados) >= 6))
        self.motor.evento(4, True)
        self.assertTrue(esperar(lambda: not m.rodando))
        self.assertEqual(len(self.enviados) % 2, 0)
        self.enviados.clear()
        self.motor.evento(4, False)  # Um toque curto executa pelo menos uma vez.
        self.motor.evento(4, True)
        self.assertTrue(esperar(lambda: not m.rodando and len(self.enviados) >= 2))

    def test_alternar(self):
        m = self.usar(macro("alternar"))
        self.motor.evento(4, False)
        self.motor.evento(4, True)
        self.assertTrue(esperar(lambda: len(self.enviados) >= 6))
        self.motor.evento(4, False)
        self.motor.evento(4, True)
        self.assertTrue(esperar(lambda: not m.rodando))

    def test_pausar_no_meio_solta_tudo(self):
        m = self.usar(macro(passos=[["A", False, 0], ["B", False, 0], ["B", True, 9000], ["A", True, 0]]))
        self.motor.evento(4, False)
        self.assertTrue(esperar(lambda: len(self.enviados) == 2))
        inicio = time.monotonic()
        self.motor.parar()
        self.assertLess(time.monotonic()-inicio, 1)
        self.assertFalse(m.rodando)
        self.assertEqual(self.enviados, [(A, False), (B, False), (B, True), (A, True)])

    def test_envio_recusado_encerra(self):
        m = self.usar(macro("alternar"))
        self.motor.enviar = lambda *_: False
        self.motor.evento(4, False)
        self.assertTrue(esperar(lambda: not m.rodando))

    def test_botao_ja_apertado_antes_de_ativar_e_liberado(self):
        self.usar(macro())
        self.assertFalse(self.motor.evento(4, True))
        self.assertEqual(self.enviados, [])

    def test_nao_trava_o_gancho(self):
        self.usar(macro(passos=[["A", False, 0], ["A", True, 500]]))
        inicio = time.monotonic()
        self.motor.evento(4, False)
        self.assertLess(time.monotonic()-inicio, .1)
        self.motor.parar()
        self.assertFalse([t for t in threading.enumerate() if t.name == "macro"])


@unittest.skipUnless(sys.platform == "win32", "Windows")
class Envio(unittest.TestCase):
    def test_clique_esquerdo_e_tecla_chegam_ao_windows(self):
        """Com o Windows simulado: nada é clicado de verdade."""
        api, vistos = Mock(), []
        api.SetWindowsHookExW.return_value = 42

        def enviar(n, entrada, _):
            e = entrada._obj
            vistos.append((e.dados.mouse.flags, e.dados.mouse.dados) if e.tipo == 0 else (e.dados.tecla.scan, e.dados.tecla.flags))
            return n
        api.SendInput.side_effect = enviar
        m = Macro(macro(passos=[["Clique esquerdo", False, 0], ["Clique esquerdo", True, 0], ["A", False, 0], ["A", True, 0]]))
        motor = Motor()
        with patch.object(ctypes, "WinDLL", return_value=api):
            motor.iniciar({"Voltar": PREFIXO+"x"}, mouse=True, macros={PREFIXO+"x": m})
            evento = (ctypes.c_uint*8)(0, 0, 65536, 0)
            self.assertEqual(motor.callback(0, 0x20b, ctypes.addressof(evento)), 1)
            self.assertTrue(esperar(lambda: not m.rodando))
            motor.parar()
        self.assertEqual(vistos, [(2, 0), (4, 0), (30, 8), (30, 10)])


class Tela(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.j = Janela(BackendSimulado(), True)
        cls.j.show()
        cls.j.pool.waitForDone()
        app.processEvents()
        cls.j.abrir_mapa("mouse", "25a7:fa7e")
        cls.ed = cls.j.mapeamentos.mouse
        cls.p = cls.ed.macros

    @classmethod
    def tearDownClass(cls):
        cls.j.backend.fechar()
        cls.j.bandeja.hide()
        cls.j.hide()

    def tecla(self, scan, solta=False, repetida=False, tecla=Qt.Key_A):
        t = QEvent.KeyRelease if solta else QEvent.KeyPress
        app.sendEvent(self.p.area, QKeyEvent(t, tecla, Qt.NoModifier, scan, 0, 0, "", repetida))

    def gravar(self, nome):
        self.p.lista.setCurrentIndex(0)
        self.p.nome.setText(nome)
        self.p.gravar.click()
        self.tecla(29, tecla=Qt.Key_Control)
        self.tecla(46, tecla=Qt.Key_C)
        self.tecla(46, repetida=True, tecla=Qt.Key_C)
        self.tecla(46, True, tecla=Qt.Key_C)
        self.tecla(29, True, tecla=Qt.Key_Control)
        self.p.gravar.click()

    def test_gravar_usar_e_excluir(self):
        self.gravar("Copiar rápido")
        self.assertEqual([p[:2] for p in self.p.area.passos],
                         [["CtrlE", False], ["C", False], ["C", True], ["CtrlE", True]])
        self.p.intervalo.setValue(25)
        self.p.salvar.click()
        dado = self.p.macros["Copiar rápido"]
        self.assertEqual([p[2] for p in dado["passos"]], [0, 25, 25, 25])
        campo = self.ed.campos["Voltar"]
        campo.setCurrentIndex(campo.findData(PREFIXO+"Copiar rápido"))
        self.assertEqual(self.ed.regras["Voltar"], PREFIXO+"Copiar rápido")
        self.p.lista.setCurrentIndex(self.p.lista.findData("Copiar rápido"))
        self.p.excluir.click()
        self.assertNotIn("Voltar", self.ed.regras)
        self.assertEqual(campo.findData(PREFIXO+"Copiar rápido"), -1)

    def test_tab_mouse_e_perda_de_foco(self):
        self.p.lista.setCurrentIndex(0)
        self.p.gravar.click()
        self.tecla(15, tecla=Qt.Key_Tab)
        self.tecla(15, True, tecla=Qt.Key_Tab)
        QTest.mouseClick(self.p.area, Qt.LeftButton)
        self.tecla(0x11d, tecla=Qt.Key_Control)  # Ctrl direito, solto só depois de sair da área.
        self.p.area.encerrar()
        self.assertFalse(self.p.gravar.isChecked())
        self.assertEqual([p[:2] for p in self.p.area.passos],
                         [["Tab", False], ["Tab", True], ["Clique esquerdo", False], ["Clique esquerdo", True],
                          ["CtrlD", False], ["CtrlD", True]])

    def test_nao_salva_sem_nome_ou_passos(self):
        self.p.lista.setCurrentIndex(0)
        self.p.nome.setText("Vazia")
        self.assertFalse(self.p.salvar.isEnabled())
        self.gravar("")
        self.assertFalse(self.p.salvar.isEnabled())

    def test_ativar_leva_as_macros_ao_motor(self):
        self.gravar("Usada")
        self.p.salvar.click()
        self.ed.campos["Avançar"].setCurrentIndex(self.ed.campos["Avançar"].findData(PREFIXO+"Usada"))
        with patch.object(self.ed.motor, "iniciar") as iniciar, patch.object(self.j, "modo_simulado", False):
            self.ed.alternar()
        self.assertEqual(list(iniciar.call_args.kwargs["macros"]), [PREFIXO+"Usada"])
        self.ed.restaurar()

    def test_perfil_com_macro_apagada_mantem_o_resto(self):
        self.assertEqual(self.ed.aproveitar({"Voltar": PREFIXO+"sumiu", "Central": "Esc"}), {"Central": "Esc"})


if __name__ == "__main__":
    unittest.main()
