import subprocess
import sys
import unittest
from pathlib import Path
from uuid import uuid4

from ui.instancia import Instancia


class TestInstancia(unittest.TestCase):
    def setUp(self):
        self.nome = "OpenPeriferic-teste-" + uuid4().hex
        self.principal = Instancia(self.nome)
        self.addCleanup(self.principal.pedido.unlink, missing_ok=True)
        self.addCleanup(self.principal.fechar)

    def processo(self, codigo):
        return subprocess.Popen([sys.executable, "-c",
            f"from ui.instancia import Instancia; i=Instancia({self.nome!r}); " + codigo],
            cwd=Path(__file__).resolve().parents[1], stdout=subprocess.PIPE, text=True)

    def test_varias_aberturas(self):
        self.assertTrue(self.principal.iniciar())
        pedidos = []
        self.principal.abrir.connect(lambda: pedidos.append(True))
        processos = [self.processo("raise SystemExit(int(i.iniciar()))") for _ in range(5)]
        for p in processos:
            with p:
                self.assertEqual(p.wait(timeout=15), 0)
        self.principal.verificar()
        self.principal.verificar()
        self.assertEqual(pedidos, [True])

    def test_reinicio(self):
        self.assertTrue(self.principal.iniciar())
        with self.processo("print('ok',flush=True); raise SystemExit(int(not i.iniciar(True)))") as p:
            self.assertEqual(p.stdout.readline().strip(), "ok")
            self.principal.fechar()
            self.assertEqual(p.wait(timeout=10), 0)
        self.assertFalse(self.principal.pedido.exists())

    def test_queda(self):
        with self.processo("import os; os._exit(int(not i.iniciar()))") as p:
            self.assertEqual(p.wait(timeout=10), 0)
        self.assertTrue(self.principal.iniciar())
