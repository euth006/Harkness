"""O iniciador de verdade, com aplicativos falsos que abrem, quebram ou travam."""
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/"tools"))

FALSO = r'''
using System; using System.IO; using System.Threading;
class Falso {
    static int Main(string[] a) {
        string pasta = AppDomain.CurrentDomain.BaseDirectory.TrimEnd('\\');
        string raiz = Path.GetDirectoryName(Path.GetDirectoryName(pasta));
        File.AppendAllText(Path.Combine(raiz, "abertos.log"), Path.GetFileName(pasta) + "|" + string.Join("|", a) + "\n");
        string modo = File.ReadAllText(Path.Combine(pasta, "modo.txt"));
        if (modo == "quebra") return 3;
        if (modo == "ocupado") return 0;
        if (modo == "trava") { Thread.Sleep(30000); return 0; }
        Thread.Sleep(300);
        if (modo == "abre") File.WriteAllText(Path.Combine(raiz, "atual.txt"), Path.GetFileName(pasta));
        Thread.Sleep(modo == "fica" ? 4000 : 300);
        return 0;
    }
}'''


@unittest.skipUnless(sys.platform == "win32", "O iniciador é do Windows")
class Iniciador(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from preparar_iniciador import compilar
        base = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.addClassCleanup(base.cleanup)
        base = Path(base.name)
        (base/"falso.cs").write_text(FALSO, "utf-8")
        cls.falso = compilar(base/"falso.exe", base/"falso.cs", None).read_bytes()
        cls.iniciador = compilar(base/"Harkness.exe").read_bytes()

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.raiz = Path(tmp.name)/"Pasta com espaço"
        self.raiz.mkdir()
        (self.raiz/"Harkness.exe").write_bytes(self.iniciador)

    def versao(self, numero, modo="abre"):
        pasta = self.raiz/"versoes"/numero
        pasta.mkdir(parents=True)
        (pasta/"OpenPeriferic.exe").write_bytes(self.falso)
        (pasta/"modo.txt").write_text(modo)

    def escrever(self, nome, texto):
        (self.raiz/nome).write_text(texto)

    def ler(self, nome):
        arquivo = self.raiz/nome
        return arquivo.read_text().strip() if arquivo.exists() else None

    def abrir(self, *args, prazo=20):
        # Como num duplo clique: o terminal desliga os avisos de erro do Windows, e o Explorador não.
        r = subprocess.run([str(self.raiz/"Harkness.exe"), "--sem-aviso", f"--prazo={prazo}", *args], timeout=12,
                           creationflags=0x04000000)
        fim = time.monotonic()+5
        while not self.ler("abertos.log") and time.monotonic() < fim:
            time.sleep(.05)
        time.sleep(.2)
        self.assertEqual(r.returncode, 0)
        return [l.split("|") for l in (self.ler("abertos.log") or "").splitlines()]

    def test_abre_a_versao_atual_com_os_argumentos(self):
        self.versao("2.0.1")
        self.versao("2.0.2")
        self.escrever("atual.txt", "2.0.1")
        self.assertEqual(self.abrir("--exploder", "duas palavras"), [["2.0.1", "--exploder", "duas palavras"]])

    def test_nova_que_abre_passa_a_ser_a_atual(self):
        self.versao("2.0.9")
        self.versao("2.0.10")
        self.escrever("atual.txt", "2.0.9")
        self.escrever("nova.txt", "2.0.10\r\n")
        self.assertEqual([v for v, *_ in self.abrir()], ["2.0.10"])
        self.assertEqual(self.ler("atual.txt"), "2.0.10")
        self.assertIsNone(self.ler("nova.txt"))
        self.assertTrue((self.raiz/"versoes"/"2.0.9").is_dir())  # Quem apaga é o aplicativo já aberto.

    def test_nova_que_quebra_volta_para_a_anterior(self):
        self.versao("2.0.1")
        self.versao("2.0.2", "quebra")
        self.escrever("atual.txt", "2.0.1")
        self.escrever("nova.txt", "2.0.2")
        self.assertEqual([v for v, *_ in self.abrir()], ["2.0.2", "2.0.1"])
        self.assertEqual((self.ler("atual.txt"), self.ler("nova.txt"), self.ler("recusada.txt")), ("2.0.1", None, "2.0.2"))
        (self.raiz/"abertos.log").unlink()
        self.assertEqual([v for v, *_ in self.abrir()], ["2.0.1"])

    def test_nova_que_trava_e_encerrada_e_volta(self):
        self.versao("2.0.1")
        self.versao("2.0.2", "trava")
        self.escrever("atual.txt", "2.0.1")
        self.escrever("nova.txt", "2.0.2")
        self.assertEqual([v for v, *_ in self.abrir(prazo=2)], ["2.0.2", "2.0.1"])
        self.assertEqual(self.ler("recusada.txt"), "2.0.2")

    def test_executavel_estragado_volta(self):
        self.versao("2.0.1")
        self.versao("2.0.2")
        (self.raiz/"versoes"/"2.0.2"/"OpenPeriferic.exe").write_bytes(b"isto nao e um programa")
        self.escrever("atual.txt", "2.0.1")
        self.escrever("nova.txt", "2.0.2")
        self.assertEqual([v for v, *_ in self.abrir()], ["2.0.1"])
        self.assertEqual(self.ler("recusada.txt"), "2.0.2")

    def test_primeira_vez_volta_para_a_mais_nova_das_antigas(self):
        """Quem vem da 2.0.1 ainda não tem atual.txt."""
        self.versao("1.0.9")
        self.versao("1.0.17")
        self.versao("2.0.2", "quebra")
        self.escrever("nova.txt", "2.0.2")
        self.assertEqual([v for v, *_ in self.abrir()], ["2.0.2", "1.0.17"])

    def test_anterior_ainda_aberta_nao_reprova_a_nova(self):
        self.versao("2.0.1", "fica")
        self.versao("2.0.2", "ocupado")
        self.escrever("atual.txt", "2.0.1")
        p = subprocess.Popen([str(self.raiz/"versoes"/"2.0.1"/"OpenPeriferic.exe")])
        self.addCleanup(p.wait)
        time.sleep(.3)
        self.escrever("nova.txt", "2.0.2")
        self.assertEqual([v for v, *_ in self.abrir()], ["2.0.1", "2.0.2"])
        self.assertEqual((self.ler("nova.txt"), self.ler("recusada.txt")), ("2.0.2", None))

    def test_texto_estranho_nao_sai_da_pasta(self):
        self.versao("2.0.1")
        self.escrever("atual.txt", r"..\..\fora")
        self.escrever("nova.txt", r"C:\Windows")
        self.assertEqual([v for v, *_ in self.abrir()], ["2.0.1"])


if __name__ == "__main__":
    unittest.main()
