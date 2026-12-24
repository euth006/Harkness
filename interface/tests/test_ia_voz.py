import hashlib
import io
import os
import subprocess
import sys
import tempfile
import time
import unittest
import zipfile
from array import array
from pathlib import Path
from unittest.mock import patch

from periferic import ia_voz as iv
from periferic.deteccao import BLOCO

QUADRO = iv.CABECALHO.size+2*BLOCO
FALSA = """
import sys
from periferic.ia_voz import CABECALHO, PRONTA, RESULTADO
e, s, n = sys.stdin.buffer, sys.stdout.buffer, 0
s.write(CABECALHO.pack(PRONTA, 0)+bytes(960)); s.flush()
while len(q := e.read(CABECALHO.size+960)) == CABECALHO.size+960:
    n += 1
    if n == LIMITE: sys.exit(3)
    if not CABECALHO.unpack_from(q)[0]: sys.exit(PAUSA) if PAUSA else None; continue
    s.write(CABECALHO.pack(RESULTADO, CABECALHO.unpack_from(q)[1])+q[CABECALHO.size:]); s.flush()
"""


# Em outro processo, porque a biblioteca toma conta da saída de erros. Mostra, antes e depois de um engasgo e de mais
# de 10 s de som, quantas centenas de amostras a voz está fora do lugar.
ENGASGO = """
import io, os, sys, time
from array import array
from math import pi, sin
from periferic import ia_voz as iv
N = iv.BLOCO
f = iv.DeepFilter(sys.argv[1])
atraso, k, feitos = iv.ATRASO+f.aquecer(), 0, []
pendentes = [None]*atraso
def som(k):
    # Sílabas de tamanhos diferentes, para só encaixar em um lugar.
    return array("h", (int(6000*max(0, sin(2*pi*(i/N+i*i/9e9)/23))**2*sum(sin(2*pi*140*h*i/48000)/h for h in range(1, 9)))
                       for i in range(k*N, k*N+N)))
def passar(n):
    global k
    for _ in range(n):
        fora, mudou = f.rodar(som(k).tobytes(), 100)
        pendentes.append(k)
        feitos.append((pendentes.pop(0), array("h", fora)))
        pendentes[:0] = [None]*mudou
        k += 1
        time.sleep(.003)
def medir():
    par = [(n, s) for n, s in feitos[-120:] if n is not None]
    e = [abs(x) for n, _ in par for x in som(n)]
    s = [abs(x) for _, b in par for x in b]
    e, s = ([sum(v[i:i+24]) for i in range(0, len(v), 24)] for v in (e, s))
    melhor = max(range(-60, 61), key=lambda q: sum(s[i+q]*e[i] for i in range(80, len(e)-80)))
    print(round(melhor*24/240), flush=True)
passar(200); medir()
while not (mudou := f.engasgar()): pass
pendentes[:0] = [None]*mudou
passar(1150); medir()
os._exit(0)
"""


def esperar(condicao, s=15):
    fim = time.monotonic()+s
    while not condicao() and time.monotonic() < fim:
        time.sleep(.01)
    return condicao()


class Arquivo(unittest.TestCase):
    def setUp(self):
        p = tempfile.TemporaryDirectory()
        self.addCleanup(p.cleanup)
        self.dados = b"ia de mentira"*1000
        soma = hashlib.sha256(self.dados).hexdigest()
        zipado = io.BytesIO()
        with zipfile.ZipFile(zipado, "w") as z:
            z.writestr("pacote/rn.dll", self.dados)
            z.writestr("pacote/outro.py", "nada")
        self.pacote = zipado.getvalue()
        base = dict(titulo="x", artigo="a", url="https://exemplo/x", soma=soma, total=len(self.dados), motor=None)
        modelos = {"deepfilter": iv.Modelo(arquivo="df.dll", tamanho=len(self.dados), pacote=soma, membro=None, **base),
                   "rnnoise": iv.Modelo(arquivo="rn.dll", tamanho=len(self.pacote), membro="pacote/rn.dll",
                                        pacote=hashlib.sha256(self.pacote).hexdigest(), **base)}
        for nome, valor in (("PASTA", Path(p.name)/"IA"), ("MODELOS", modelos)):
            troca = patch.object(iv, nome, valor)
            troca.start()
            self.addCleanup(troca.stop)

    def baixar(self, dados, modelo="deepfilter"):
        self.passos = []
        with patch.object(iv, "urlopen", lambda *a, **k: io.BytesIO(dados)):
            iv.baixar(modelo, self.passos.append)

    def test_baixa_confere_e_guarda(self):
        self.assertFalse(iv.presente("deepfilter"))
        self.baixar(self.dados)
        self.assertTrue(iv.presente("deepfilter"))
        self.assertFalse(iv.presente("rnnoise"))
        self.assertEqual(iv.reconhecer(iv.arquivo("deepfilter")).arquivo, "df.dll")
        self.assertEqual(self.passos[-1], 100)

    def test_arquivo_trocado_cortado_ou_grande_e_recusado(self):
        for ruim in (b"x"*len(self.dados), self.dados[:-1], self.dados+b"x"):
            with self.assertRaises(ValueError):
                self.baixar(ruim)
            self.assertFalse(iv.presente("deepfilter"))
            self.assertEqual(list(iv.PASTA.iterdir()), [])

    def test_de_um_pacote_so_a_biblioteca_e_guardada(self):
        self.baixar(self.pacote, "rnnoise")
        self.assertTrue(iv.presente("rnnoise"))
        self.assertEqual([x.name for x in iv.PASTA.iterdir()], ["rn.dll"])
        self.assertEqual(iv.arquivo("rnnoise").read_bytes(), self.dados)

    def test_mudanca_depois_de_baixado_e_percebida(self):
        self.baixar(self.dados)
        iv.arquivo("deepfilter").write_bytes(b"y"*len(self.dados))
        self.assertIsNone(iv.reconhecer(iv.arquivo("deepfilter")))


class FiltroFalso:
    """Como a biblioteca: devolve o som com dois blocos de atraso e um a mais a cada tropeço."""
    def __init__(self, tropecos=()):
        self.fila, self.tropecos = [bytes(2*BLOCO)]*iv.ATRASO, tropecos
        self.n, self.limites = 0, []

    def rodar(self, pcm, limite):
        self.fila.append(pcm)
        self.limites.append(limite)
        fora = self.fila.pop(0)
        self.n += 1
        if self.n in self.tropecos:
            self.fila.insert(0, bytes(2*BLOCO))
        return fora, int(self.n in self.tropecos)


class Atendimento(unittest.TestCase):
    def rodar(self, filtro, n):
        entrada = io.BytesIO(b"".join(iv.CABECALHO.pack(iv.MODOS["suave" if k % 2 else "forte"], k)
                                      + array("h", [k+1]*BLOCO).tobytes() for k in range(n)))
        saida = io.BytesIO()
        codigo = iv.atender(entrada, saida, filtro, espera=0)
        bruto, feitos = saida.getvalue(), []
        for k in range(0, len(bruto), QUADRO):
            tipo, numero = iv.CABECALHO.unpack_from(bruto, k)
            if tipo == iv.RESULTADO:
                feitos.append((numero, array("h", bruto[k+iv.CABECALHO.size:k+QUADRO])[0]))
        return codigo, feitos, len(bruto)//QUADRO

    def test_resultado_sai_com_o_numero_certo(self):
        codigo, feitos, quadros = self.rodar(FiltroFalso(), 10)
        self.assertEqual(codigo, 0)
        self.assertEqual(feitos, [(k, k+1) for k in range(8)])
        self.assertEqual(quadros, 10)  # Todo pedido tem resposta, mesmo sem som pronto.

    def test_tropeco_nao_desalinha(self):
        _, feitos, _ = self.rodar(FiltroFalso({4}), 12)
        self.assertEqual(feitos, [(k, k+1) for k in range(9)])

    def test_na_pausa_recomeca_so_se_o_atraso_cresceu(self):
        pausa = iv.CABECALHO.pack(0, 0)+bytes(2*BLOCO)
        fala = iv.CABECALHO.pack(100, 1)+bytes(2*BLOCO)
        for tropecos, esperado in (((), 0), ({2}, iv.RENOVAR)):
            saida = io.BytesIO()
            codigo = iv.atender(io.BytesIO(fala*4+pausa+fala), saida, FiltroFalso(tropecos))
            self.assertEqual(codigo, esperado)
            self.assertEqual(len(saida.getvalue())//QUADRO, 4 if tropecos else 5)  # A pausa não tem resposta.

    def test_atrasada_demais_sai_para_recomecar(self):
        codigo, _, _ = self.rodar(FiltroFalso({3, 5, 7}), 20)
        self.assertEqual(codigo, iv.ATRASADA)

    def test_intensidade_de_cada_modo(self):
        f = FiltroFalso()
        self.rodar(f, 2)
        self.assertEqual(f.limites, [100, 12])


class Conversa(unittest.TestCase):
    def abrir(self, limite=0, pausa=0):
        self.avisos = []
        ia = iv.Ia(self.avisos.append, [sys.executable, "-c", FALSA.replace("LIMITE", str(limite)).replace("PAUSA", str(pausa))])
        self.addCleanup(ia.fechar)
        ia.definir("deepfilter")
        return ia

    def test_liga_trata_e_desliga(self):
        ia = self.abrir()
        self.assertTrue(esperar(lambda: ia.pronta))
        som = array("h", [7]*BLOCO)
        ia.mandar(41, som, "forte")
        self.assertTrue(esperar(lambda: 41 in ia.feitos))
        self.assertEqual(ia.colher(41), som)
        self.assertIsNone(ia.colher(41))
        ia.definir(None)
        self.assertTrue(esperar(lambda: ia.estado == "desligada" and ia.proc is None))
        self.assertEqual([a["ia"] for a in self.avisos], ["carregando", "pronta", "desligada"])

    def test_trocar_de_ia_recomeca_com_a_outra(self):
        ia = self.abrir()
        self.assertTrue(esperar(lambda: ia.pronta))
        antes = ia.proc
        ia.definir("rnnoise")
        self.assertFalse(ia.pronta)
        self.assertTrue(esperar(lambda: ia.pronta and ia.proc is not antes))
        self.assertIsNotNone(antes.poll())
        self.assertEqual([a["ia"] for a in self.avisos], ["carregando", "pronta"]*2)

    def test_trocas_seguidas_nao_contam_como_queda(self):
        ia = self.abrir()
        for modelo in ("rnnoise", "deepfilter")*4:
            self.assertTrue(esperar(lambda: ia.pronta))
            ia.definir(modelo)
        self.assertTrue(esperar(lambda: ia.pronta))
        self.assertNotIn("erro", [a["ia"] for a in self.avisos])

    def test_queda_recomeca_sozinha(self):
        ia = self.abrir(limite=3)
        self.assertTrue(esperar(lambda: ia.pronta))
        for k in range(3):
            ia.mandar(k, array("h", bytes(960)), "forte")
        self.assertTrue(esperar(lambda: [a.get("ia") for a in self.avisos].count("pronta") == 2))

    def test_quedas_seguidas_viram_erro_ate_ligar_de_novo(self):
        self.avisos = []
        ia = iv.Ia(self.avisos.append, [sys.executable, "-c", "raise SystemExit(1)"])
        self.addCleanup(ia.fechar)
        ia.definir("deepfilter")
        self.assertTrue(esperar(lambda: ia.estado == "erro"))
        self.assertFalse(ia.pronta)
        self.assertEqual([a["ia"] for a in self.avisos], ["carregando", "erro"])
        ia.definir(None)
        ia.definir("deepfilter")
        self.assertTrue(esperar(lambda: [a["ia"] for a in self.avisos].count("erro") == 2))

    def test_atrasada_e_avisada_com_o_nome(self):
        ia = self.abrir(limite=2)  # FALSA sai com 3, o código de quem se atrasou.
        self.assertTrue(esperar(lambda: ia.pronta))
        self.assertEqual(ia.lentas(), set())
        for k in range(2):
            ia.mandar(k, array("h", bytes(960)), "forte")
        self.assertTrue(esperar(lambda: {"lenta": "deepfilter"} in self.avisos))
        self.assertEqual(ia.lentas(), {"deepfilter"})
        with patch.object(iv, "monotonic", lambda: time.monotonic()+iv.DESCANSO+1):
            self.assertEqual(ia.lentas(), set())

    def test_renovar_nas_pausas_nao_conta_como_queda(self):
        self.abrir(pausa=iv.RENOVAR)
        self.assertTrue(esperar(lambda: [a["ia"] for a in self.avisos].count("pronta") == iv.QUEDAS+1))
        self.assertNotIn("erro", [a["ia"] for a in self.avisos])

    def test_travada_e_encerrada_sem_prender_o_som(self):
        travada = FALSA.replace("while len", "import time; time.sleep(60)\nwhile len").replace("LIMITE", "0").replace("PAUSA", "0")
        self.avisos = []
        ia = iv.Ia(self.avisos.append, [sys.executable, "-c", travada])
        self.addCleanup(ia.fechar)
        ia.definir("deepfilter")
        self.assertTrue(esperar(lambda: ia.pronta))
        inicio = time.perf_counter()
        for k in range(200):
            ia.mandar(k, array("h", bytes(960)), "forte")
        self.assertLess(time.perf_counter()-inicio, .5)
        self.assertTrue(esperar(lambda: [a["ia"] for a in self.avisos].count("carregando") == 2))


class Verdadeiras(unittest.TestCase):
    """Só roda com as IAs que já foram baixadas. HARKNESS_IA aponta outra pasta."""
    def caminho(self, modelo):
        pasta = os.environ.get("HARKNESS_IA")
        caminho = Path(pasta)/iv.MODELOS[modelo].arquivo if pasta else iv.arquivo(modelo)
        if not caminho.is_file():
            self.skipTest("A IA não foi baixada.")
        return caminho

    def test_engasgo_nao_tira_a_voz_do_lugar(self):
        """A biblioteca aumentava o atraso e, 10 s depois, dizia ter voltado sem voltar. A voz ia ficando fora do lugar."""
        r = subprocess.run([sys.executable, "-c", ENGASGO, str(self.caminho("deepfilter"))], capture_output=True, timeout=60)
        self.assertEqual(r.stdout.split(), [b"0", b"0"], r.stderr.decode(errors="replace")[-800:])

    def tratar(self, modelo):
        from random import Random
        ia = iv.Ia(lambda _: None, iv.comando(self.caminho(modelo)))
        self.addCleanup(ia.fechar)
        ia.definir(modelo)
        self.assertTrue(esperar(lambda: ia.pronta, 30))
        r, fora = Random(1), {}
        for k in range(100):
            ia.mandar(k, array("h", (int(r.gauss(0, 600)) for _ in range(BLOCO))), "forte")
            time.sleep(.01)
            fora.update({n: s for n in range(k+1) if (s := ia.colher(n))})
        self.assertGreater(len(fora), 90)
        self.assertLess(max(map(abs, fora[90])), 300)

    def test_deepfilter(self):
        self.tratar("deepfilter")

    def test_rnnoise(self):
        self.tratar("rnnoise")


if __name__ == "__main__":
    unittest.main()
