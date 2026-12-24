import sys
import unittest
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from PySide6.QtCore import QSettings

import elevacao
from ui.creditos import avisos


class Inicializacao(unittest.TestCase):
    def setUp(self):
        dll = self.enterContext(patch.object(elevacao.ctypes, "windll", Mock(), create=True))
        self.shell = dll.shell32
        self.shell.IsUserAnAdmin.return_value = False
        self.shell.ShellExecuteW.return_value = 33
        self.enterContext(patch.object(sys, "argv", ["main.py"]))
        self.pasta = self.enterContext(TemporaryDirectory())
        self.cfg = QSettings(self.pasta+"/teste.ini", QSettings.IniFormat)
        self.enterContext(patch.object(elevacao, "configuracoes", lambda: self.cfg))

    def test_abre_sem_pedir_administrador(self):
        self.assertFalse(elevacao.sempre())
        self.assertFalse(elevacao.ao_iniciar())
        self.shell.ShellExecuteW.assert_not_called()

    def test_opcao_fica_guardada(self):
        elevacao.definir_sempre(True)
        self.cfg.sync()
        self.cfg = QSettings(self.pasta+"/teste.ini", QSettings.IniFormat)
        self.assertTrue(elevacao.sempre())
        elevacao.definir_sempre(False)
        self.assertFalse(elevacao.sempre())

    def test_sempre_pede_ao_iniciar(self):
        elevacao.definir_sempre(True)
        self.assertTrue(elevacao.ao_iniciar())
        self.assertEqual(self.shell.ShellExecuteW.call_args.args[1], "runas")

    def test_ja_elevado(self):
        elevacao.definir_sempre(True)
        self.shell.IsUserAnAdmin.return_value = True
        self.assertFalse(elevacao.ao_iniciar())
        self.shell.ShellExecuteW.assert_not_called()

    def test_reinicio_empacotado(self):
        elevacao.definir_sempre(True)
        sys.argv.extend(["--aguardar-reinicio", "--exploder", "--outro"])
        with patch.object(sys, "frozen", True, create=True):
            self.assertTrue(elevacao.ao_iniciar())
        self.assertEqual(self.shell.ShellExecuteW.call_args.args[3], "--aguardar-reinicio --exploder --elevacao-solicitada")

    def test_negar_abre_sem_administrador(self):
        elevacao.definir_sempre(True)
        self.shell.ShellExecuteW.return_value = 5
        self.assertFalse(elevacao.ao_iniciar())
        self.shell.ShellExecuteW.assert_called_once()

    def test_nao_pede_em_ciclo(self):
        elevacao.definir_sempre(True)
        sys.argv.append("--elevacao-solicitada")
        self.assertFalse(elevacao.ao_iniciar())
        self.shell.ShellExecuteW.assert_not_called()

    def test_codigo_aberto_reabre_o_main(self):
        self.assertTrue(elevacao.pedir("--exploder"))
        args = self.shell.ShellExecuteW.call_args.args[3]
        self.assertIn("main.py", args)
        self.assertTrue(args.endswith("--exploder --elevacao-solicitada"))

    def test_creditos(self):
        texto = avisos()
        for origem in ("OpenMouse", "BatteryHub", "ResetExplode", "Mirract", "MIT License"):
            self.assertIn(origem, texto)
