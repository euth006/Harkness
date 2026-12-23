import unittest
from array import array
from math import pi, sin
from random import Random

from periferic.fluxo import Fila, media, para_flutuante, para_mono, repetir
from periferic.voz import PRESETS, Voz


def tom(n, inicio=0):
    return array("h", (int(9000*sin(2*pi*200*(inicio+i)/48000)) for i in range(n)))


class FilaDeAudio(unittest.TestCase):
    def rodar(self, ppm, bloco=480, fase=240, segundos=30, oscila=20, **k):
        """Dois aparelhos com relógios próprios e chegada irregular. Devolve a fila, a maior quebra na onda e o atraso em ms."""
        r, hora = Random(1), [0.]
        f = Fila(relogio=lambda: hora[0]/48000, **k)
        passos = [(i*bloco+abs(r.gauss(0, oscila)), 0) for i in range(segundos*48000//bloco)]
        passos += [(i*bloco*(1+ppm/1e6)+fase+abs(r.gauss(0, oscila)), 1) for i in range(segundos*48000//bloco)]
        posto, ouvido, atrasos = 0, array("h"), []
        onda = tom(48000+bloco)  # 200 Hz repete a cada segundo sem emenda.
        for hora[0], tira in sorted(passos)[:-10]:  # No fim da lista, um dos dois já parou.
            if tira:
                ouvido.frombytes(f.tirar(bloco))
                atrasos.append(hora[0]+bloco-(posto-len(f)))
            else:
                i = posto % 48000
                f.por(onda[i:i+bloco].tobytes())
                posto += bloco
        som, fim = ouvido[48000:], atrasos[len(atrasos)//2:]
        return f, max(abs(a-2*b+c) for a, b, c in zip(som, som[1:], som[2:])), sum(fim)/len(fim)/48

    def test_espera_a_folga_e_depois_entrega_na_ordem(self):
        f = Fila(folga=100)
        self.assertEqual(f.tirar(50), bytes(100))
        f.por(array("h", range(1, 201)).tobytes())
        saida = array("h", f.tirar(50))
        self.assertEqual((len(saida), saida[0]), (50, 0))  # O começo entra suave, sem estalo.
        self.assertEqual(array("h", f.tirar(50)).tolist(), list(range(51, 101)))

    def test_firme_nunca_corta_e_quase_nao_mexe_no_som(self):
        for ppm, fase in ((0, 5), (0, 240), (50, 470), (-100, 5), (100, 240), (300, 0)):
            with self.subTest(ppm=ppm, fase=fase):
                f, quebra, atraso = self.rodar(ppm, fase=fase, firme=True)
                self.assertEqual(f.cortes, 0)
                self.assertLess(quebra, 60)
                self.assertLess(f.corrigidos/3000, .02+abs(ppm)*.0008)
                self.assertLess(atraso, 24)

    def test_rapida_corta_no_maximo_uma_vez(self):
        """Começa no menor atraso possível. Se os relógios se afastarem, passa a ser firme."""
        for ppm in (-300, -50, 0, 50, 300):
            with self.subTest(ppm=ppm):
                f, _, atraso = self.rodar(ppm, bloco=144, fase=72, oscila=8)
                self.assertLessEqual(f.cortes, int(ppm != 0))
                self.assertLess(atraso, 9 if ppm else 6)

    def test_falta_de_som_deixa_a_fila_firme(self):
        f = Fila(folga=96)
        f.por(tom(300).tobytes())
        f.tirar(144)
        f.tirar(144)
        self.assertEqual(f.cortes, 0)
        self.assertEqual(len(f.tirar(144)), 288)
        self.assertEqual(f.cortes, 1)
        self.assertTrue(f.firme)

    def test_atraso_grande_e_descartado(self):
        f = Fila(folga=96)
        f.por(tom(48000).tobytes())
        f.tirar(144)
        self.assertLess(len(f), 480)

    def test_conversoes(self):
        som = array("f", [.5, .5, -1, -1, 2, 2, 1, 0]).tobytes()
        self.assertEqual(para_mono(som, 2).tolist(), [16384, -32768, 32767, 16384])
        self.assertEqual(array("f", para_flutuante(array("h", [16384, -32768]).tobytes(), 2)).tolist(), [.5, .5, -1, -1])

        self.assertEqual(media(array("h", [10, 30, -4, -8]), 2).tolist(), [20, -6])
        self.assertEqual(array("h", repetir(array("h", [7, -7]).tobytes(), 2)).tolist(), [7, 7, -7, -7])

    def test_som_baixo_e_arredondado_sem_vies(self):
        som = array("f", [.6/32768, -.6/32768, .4/32768, -.4/32768]).tobytes()
        self.assertEqual(para_mono(som, 1).tolist(), [1, -1, 0, 0])

    def test_voz_em_blocos_curtos_igual_aos_longos(self):
        """Com 3 ms por bloco, o volume de uma voz grave oscila e não pode abrir e fechar o filtro."""
        som = array("h", (int(1200*sin(2*pi*90*i/48000)) for i in range(48000)))
        for perfil in ("Discord", "Jogos"):
            niveis = []
            for bloco in (480, 144):
                v, saida = Voz(48000), array("h")
                for i in range(0, 48000-bloco, bloco):
                    saida.frombytes(v.processar(som[i:i+bloco].tobytes(), PRESETS[perfil])[0])
                fim = saida[24000:47000]
                niveis.append((sum(x*x for x in fim)/len(fim))**.5)
            self.assertAlmostEqual(niveis[0]/niveis[1], 1, delta=.05)


if __name__ == "__main__":
    unittest.main()
