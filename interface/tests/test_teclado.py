import os
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QSettings
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QApplication
from periferic.remapeamento import Motor, validar
from ui.teclado import Teclado


class TestMotor(unittest.TestCase):
    def test_repeticao_e_pausa(self):
        motor = Motor()
        motor.mapa = validar({"Caps": "CtrlE", "A": "CtrlE"})
        motor.enviar = Mock(return_value=True)
        self.assertFalse(motor.evento(49, False))
        self.assertFalse(motor.evento(58, True))
        for scan in [58, 58, 30]:
            self.assertTrue(motor.evento(scan, False))
        self.assertTrue(motor.evento(58, True))
        self.assertEqual(motor.enviar.call_count, 3)
        motor.parar()
        motor.enviar.assert_called_with(29, True)
        self.assertFalse(motor.pressionadas)

    def test_falha_preserva_original(self):
        motor = Motor()
        motor.mapa = validar({"Caps": "Esc"})
        motor.enviar = Mock(return_value=False)
        self.assertFalse(motor.evento(58, False))
        self.assertFalse(motor.evento(58, True))

    def test_invalidas(self):
        for regras in [{"A":"A"}, {"Fn":"A"}, {"A":None}, []]:
            with self.assertRaises(ValueError):
                validar(regras)

    @unittest.skipUnless(sys.platform == "win32", "Windows")
    def test_eventos_windows_sem_tocar_no_teclado(self):
        import ctypes as c
        api = Mock()
        api.SendInput.return_value = 1
        api.CallNextHookEx.return_value = 0
        api.SetWindowsHookExW.return_value = 123
        motor = Motor()
        with patch.object(c, "WinDLL", return_value=api):
            motor.iniciar({"Caps": "↑"})
            ev = (c.c_ulong * 6)(20, 58, 16)
            self.assertEqual(motor.callback(0, 256, c.addressof(ev)), 0)
            api.SendInput.assert_not_called()
            for flags in [0, 128]:
                ev[2] = flags
                self.assertEqual(motor.callback(0, 256, c.addressof(ev)), 1)
                _, entrada, tamanho = api.SendInput.call_args.args
                self.assertEqual(tamanho, 40 if c.sizeof(c.c_void_p)==8 else 28)
                tecla = entrada._obj.dados.tecla
                self.assertEqual((tecla.scan, tecla.flags), (72, 11 if flags else 9))
            motor.parar()
            api.UnhookWindowsHookEx.assert_called_once_with(123)


class TestEditor(unittest.TestCase):
    def test_perfil(self):
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as pasta:
            cfg = QSettings(pasta + "/perfil.ini", QSettings.IniFormat)
            pausa = QAction()
            tela = Teclado(cfg, pausa, False)
            self.assertEqual(len(tela.teclas), 68)
            self.assertFalse(tela.teclas["Fn"].isEnabled())
            tela.teclas["Caps"].click()
            tela.destino.setCurrentText("Esc")
            tela.salvar.click()
            self.assertTrue(tela.ativar.isEnabled())
            outra = Teclado(cfg, QAction(), False)
            self.assertEqual(outra.regras, {"Caps":"Esc"})
            self.assertIsNone(outra.motor.hook)
            outra.remover.click()
            self.assertFalse(outra.regras)
            sim = Teclado(cfg, QAction(), True)
            sim.destino.setCurrentText("F1")
            sim.salvar.click()
            self.assertFalse(sim.ativar.isEnabled())
            self.assertEqual(cfg.value("gb68/regras"), "{}")
