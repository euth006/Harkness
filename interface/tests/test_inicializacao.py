import sys
import unittest
from unittest.mock import Mock, patch

import elevacao
from ui.creditos import avisos


class Inicializacao(unittest.TestCase):
    def setUp(self):
        dll = self.enterContext(patch.object(elevacao.ctypes, "windll", Mock(), create=True))
        self.shell = dll.shell32
        self.shell.IsUserAnAdmin.return_value = False
        self.shell.ShellExecuteW.return_value = 33
        self.enterContext(patch.object(sys, "argv", ["main.py"]))

    def test_ja_elevado(self):
        self.shell.IsUserAnAdmin.return_value = True
        self.assertFalse(elevacao.solicitar("main.py"))
        self.shell.ShellExecuteW.assert_not_called()

    def test_reinicio_empacotado(self):
        sys.argv.extend(["--aguardar-reinicio", "--outro"])
        with patch.object(sys, "frozen", True, create=True):
            self.assertTrue(elevacao.solicitar("main.py"))
        args = self.shell.ShellExecuteW.call_args.args
        self.assertEqual(args[1], "runas")
        self.assertEqual(args[3], "--aguardar-reinicio --elevacao-solicitada")

    def test_cancelar_sem_repetir(self):
        self.shell.ShellExecuteW.return_value = 5
        with self.assertRaises(SystemExit):
            elevacao.solicitar("main.py")
        sys.argv.append("--elevacao-solicitada")
        with self.assertRaises(SystemExit):
            elevacao.solicitar("main.py")
        self.shell.ShellExecuteW.assert_called_once()

    def test_creditos(self):
        texto = avisos()
        for origem in ("OpenMouse", "BatteryHub", "ResetExplode", "Mirract", "MIT License"):
            self.assertIn(origem, texto)
