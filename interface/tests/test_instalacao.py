import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from periferic import instalacao as i


class Instalacao(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.raiz = self.tmp/"app"
        for v in ("1.0.17", "2.0.1", "2.0.2"):
            self.criar(v)

    def criar(self, versao):
        pasta = self.raiz/"versoes"/versao
        (pasta/"_internal").mkdir(parents=True)
        (pasta/"OpenPeriferic.exe").write_text("x")
        (pasta/"_internal"/"dados").write_text("x")

    def em(self, versao):
        """O aplicativo instalado, aberto a partir da pasta desta versão."""
        exe = str(self.raiz/"versoes"/versao/"OpenPeriferic.exe")
        for alvo in (patch.object(sys, "frozen", True, create=True), patch.object(sys, "executable", exe)):
            alvo.start()
            self.addCleanup(alvo.stop)

    def versoes(self):
        return sorted(p.name for p in (self.raiz/"versoes").iterdir())

    def test_nova_confirmada_apaga_as_antigas(self):
        self.em("2.0.2")
        (self.raiz/"atual.txt").write_text("2.0.1")
        (self.raiz/"nova.txt").write_text("2.0.2")
        (self.raiz/"recusada.txt").write_text("2.0.2")
        self.assertTrue(i.confirmar())
        self.assertEqual((self.raiz/"atual.txt").read_text(), "2.0.2")
        self.assertFalse((self.raiz/"nova.txt").exists() or (self.raiz/"recusada.txt").exists())
        self.assertEqual(len(self.versoes()), 3)
        i.limpar()
        self.assertEqual(self.versoes(), ["2.0.2"])
        self.assertTrue((self.raiz/"versoes"/"2.0.2"/"_internal"/"dados").exists())

    def test_nada_e_apagado_antes_de_confirmar(self):
        self.em("2.0.2")
        (self.raiz/"atual.txt").write_text("2.0.1")
        (self.raiz/"nova.txt").write_text("2.0.2")
        i.limpar()
        self.assertEqual(len(self.versoes()), 3)

    def test_primeira_vez_vinda_da_2_0_1(self):
        self.em("2.0.2")
        self.assertTrue(i.confirmar())
        self.assertEqual((self.raiz/"atual.txt").read_text(), "2.0.2")

    def test_nova_que_espera_o_reinicio_fica(self):
        self.em("2.0.1")
        (self.raiz/"atual.txt").write_text("2.0.1")
        (self.raiz/"nova.txt").write_text("2.0.2")
        self.assertTrue(i.confirmar())
        i.limpar()
        self.assertEqual(self.versoes(), ["2.0.1", "2.0.2"])
        self.assertTrue((self.raiz/"nova.txt").exists())

    def test_versao_antiga_aberta_por_fora_nao_toma_o_lugar(self):
        self.em("2.0.1")
        (self.raiz/"atual.txt").write_text("2.0.2")
        self.assertFalse(i.confirmar())
        i.limpar()
        self.assertEqual((self.raiz/"atual.txt").read_text(), "2.0.2")
        self.assertEqual(len(self.versoes()), 3)

    def test_so_apaga_pastas_de_versao(self):
        self.em("2.0.2")
        fora = self.tmp/"meus arquivos"
        fora.mkdir()
        (fora/"foto").write_text("x")
        (self.raiz/"versoes"/"minhas coisas").mkdir()
        self.criar("2.0.0.apagar")  # Sobra de uma limpeza interrompida.
        subprocess.run(["cmd", "/c", "mklink", "/J", str(self.raiz/"versoes"/"9.9.9"), str(fora)], check=True, capture_output=True)
        i.confirmar()
        i.limpar()
        self.assertEqual(self.versoes(), ["2.0.2", "9.9.9", "minhas coisas"])
        self.assertTrue((fora/"foto").exists())

    @unittest.skipUnless(sys.platform == "win32", "Arquivo em uso é coisa do Windows")
    def test_versao_ainda_aberta_fica_inteira(self):
        self.em("2.0.2")
        i.confirmar()
        with (self.raiz/"versoes"/"2.0.1"/"_internal"/"dados").open():
            i.limpar()
            self.assertEqual(self.versoes(), ["2.0.1", "2.0.2"])
            self.assertTrue((self.raiz/"versoes"/"2.0.1"/"OpenPeriferic.exe").exists())
        i.limpar()
        self.assertEqual(self.versoes(), ["2.0.2"])

    def test_codigo_fonte_nao_mexe_em_nada(self):
        self.assertIsNone(i.raiz())
        self.assertFalse(i.confirmar())
        i.limpar()
        self.assertEqual(len(self.versoes()), 3)

    def test_cache_refeito_so_quando_a_versao_muda(self):
        local = self.tmp/"OpenPeriferic"
        for p in ("cache/fotos/a.png", "cache/qmlcache/b.qmlc", "IA/modelo", "HarknessHIDLib/dados"):
            (local/p).parent.mkdir(parents=True, exist_ok=True)
            (local/p).write_text("x")
        self.em("2.0.2")
        with patch.dict(os.environ, LOCALAPPDATA=str(self.tmp)):
            i.renovar_cache()
            self.assertEqual([p.name for p in (local/"cache").iterdir()], ["versao.txt"])
            self.assertTrue((local/"IA/modelo").exists() and (local/"HarknessHIDLib/dados").exists())
            (local/"cache/novo").write_text("x")
            i.renovar_cache()
            self.assertTrue((local/"cache/novo").exists())


if __name__ == "__main__":
    unittest.main()
