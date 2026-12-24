import unittest
from array import array
from math import pi, sin

from periferic.deteccao import BLOCO
from periferic.limpeza import GUARDA, PAUSA, Limpeza

ATRASO = GUARDA*BLOCO


class IaFalsa:
    """Responde na hora com metade do volume, para dar para reconhecer o que passou por ela."""
    def __init__(self):
        self.pronta, self.responde, self.recebidos, self.feitos = True, True, [], {}

    def mandar(self, n, som, modo):
        self.recebidos.append((n, modo))
        if self.responde:
            self.feitos[n] = array("h", (x//2 for x in som))

    def colher(self, n):
        return self.feitos.pop(n & 0xffffffff, None)


class IaAtrasada(IaFalsa):
    """Como a de verdade: só devolve um bloco depois de receber mais três."""
    def mandar(self, n, som, modo):
        self.recebidos.append((n, modo))
        self.fila = getattr(self, "fila", [])+[(n, som)]
        if len(self.fila) > 3:
            pronto, som = self.fila.pop(0)
            self.feitos[pronto] = array("h", (x//2 for x in som))


class DetectorFalso:
    estado, espera = "espera", 100

    def __init__(self):
        self.voz = False

    def ouvir(self, som):
        return self.voz


class Base(unittest.TestCase):
    def setUp(self):
        self.ia, self.det = IaFalsa(), DetectorFalso()
        self.l = Limpeza(self.ia, self.det)

    def passar(self, valor, blocos, voz=None, modo="forte", tamanho=BLOCO, portao=False):
        if voz is not None:
            self.det.voz = voz
        fora = array("h")
        for _ in range(blocos*BLOCO//tamanho):
            r = self.l.processar(array("h", [valor]*tamanho), modo, portao)
            self.assertEqual(len(r), tamanho)
            fora.extend(r)
        return fora


class Som(Base):
    def test_atraso_fixo_e_som_inteiro(self):
        self.ia.pronta = False
        som = array("h", (i % 30000 for i in range(BLOCO*20)))
        fora = array("h")
        for k in range(0, len(som), BLOCO):
            fora.extend(self.l.processar(som[k:k+BLOCO], "forte"))
        self.assertEqual(fora[:ATRASO], array("h", bytes(2*ATRASO)))
        self.assertEqual(fora[ATRASO:], som[:-ATRASO])

    def test_blocos_de_qualquer_tamanho(self):
        self.ia.pronta = False
        for tamanho in (128, 144, 441, 480, 1056):
            self.l = Limpeza(self.ia, self.det)
            som, fora = array("h", (1+i % 30000 for i in range(BLOCO*40))), array("h")
            for k in range(0, len(som), tamanho):
                parte = som[k:k+tamanho]
                r = self.l.processar(parte, "forte")
                self.assertEqual(len(r), len(parte))
                fora.extend(r)
            comeco = next(i for i, x in enumerate(fora) if x)
            self.assertLess(comeco, ATRASO+BLOCO)
            self.assertEqual(fora[comeco:], som[:len(som)-comeco], tamanho)

    def test_fala_sai_tratada(self):
        self.assertEqual(set(self.passar(1000, 20, voz=True)[-BLOCO:]), {500})

    def test_40_ms_antes_da_fala_tambem_vao_para_a_ia(self):
        self.passar(100, 20, voz=False)
        self.assertEqual(self.ia.recebidos, [])
        self.passar(1000, 1, voz=True)
        self.assertEqual([n for n, _ in self.ia.recebidos], [16, 17, 18, 19, 20])

    def test_nada_vai_duas_vezes_para_a_ia(self):
        self.passar(100, 10, voz=False)
        self.passar(1000, 3, voz=True)
        self.passar(100, 2, voz=False)
        self.passar(1000, 5, voz=True)
        numeros = [n for n, _ in self.ia.recebidos]
        self.assertEqual(numeros, sorted(set(numeros)))

    def test_na_pausa_o_ruido_sai_reduzido_e_a_ia_para(self):
        for modo in ("suave", "forte"):
            self.ia.recebidos.clear()
            fora = self.passar(10000, 20, voz=False, modo=modo)
            self.assertEqual(self.ia.recebidos, [])
            self.assertAlmostEqual(fora[-1], 10000*PAUSA[modo], delta=1)

    def test_fim_da_fala_nao_solta_ruido_sem_tratar(self):
        self.l = Limpeza(IaAtrasada(), self.det)
        self.passar(8000, 30, voz=True)
        fora = self.passar(8000, 20, voz=False)
        self.assertLessEqual(max(fora), 4000)
        self.assertAlmostEqual(fora[-1], 8000*PAUSA["forte"], delta=1)
        enviados = len(self.l.ia.recebidos)
        self.passar(8000, 20, voz=False)
        self.assertEqual(len(self.l.ia.recebidos), enviados)  # E a IA descansa.

    def test_original_alinhado_para_comparar(self):
        self.passar(1000, 20, voz=True)
        self.assertEqual(self.l.original, array("h", [1000]*BLOCO))
        self.assertEqual(set(self.passar(1000, 1)), {500})


class Falhas(Base):
    def test_ia_carregando_a_voz_passa_igual(self):
        self.ia.pronta = False
        self.assertEqual(set(self.passar(1000, 20, voz=True)[-BLOCO:]), {1000})
        self.assertEqual(set(self.passar(1000, 20, voz=False)[-BLOCO:]), {1000})
        self.assertEqual(self.ia.recebidos, [])

    def test_ia_que_para_de_responder_nao_emudece(self):
        self.passar(1000, 20, voz=True)
        self.ia.responde = False
        fora = self.passar(1000, 10)
        self.assertGreaterEqual(min(fora), 500)
        self.assertEqual(set(fora[-BLOCO:]), {1000})

    def test_trocas_sem_estalo(self):
        fora = self.passar(0, 10, voz=False)
        for voz, responde in ((True, True), (True, False), (True, True), (False, True)):
            self.ia.responde = responde
            self.det.voz = voz
            fora.extend(self.passar(8000, 12))
        # Só a própria entrada tem um degrau, no começo da fala.
        degraus = [i for i in range(1, len(fora)) if abs(fora[i]-fora[i-1]) > 60]
        self.assertLessEqual(len(degraus), 1, [(i, fora[i-1], fora[i]) for i in degraus[:5]])

    def test_limpar_nao_deixa_resto_da_fala_anterior(self):
        self.passar(9000, 20, voz=True)
        self.l.limpar()
        self.assertEqual(set(self.passar(0, 20, voz=False)), {0})


class Portao(Base):
    """Sem IA: abre com a voz e abaixa o som nas pausas."""
    def setUp(self):
        super().setUp()
        self.ia.pronta = False

    def test_fala_passa_igual_e_pausa_abaixa(self):
        self.assertEqual(set(self.passar(1000, 20, voz=True, portao=True)[-BLOCO:]), {1000})
        for modo in PAUSA:
            self.assertAlmostEqual(self.passar(10000, 20, voz=False, modo=modo, portao=True)[-1], 10000*PAUSA[modo], delta=1)
        self.assertEqual(self.ia.recebidos, [])

    def test_40_ms_antes_da_fala_saem_abertos(self):
        self.passar(0, 20, voz=False, portao=True)
        self.passar(4000, 4, voz=False, portao=True)  # Consoante fraca, que o detector ainda não viu.
        fora = self.passar(4000, 10, voz=True, portao=True)
        comeco = fora.index(next(x for x in fora if x > 3900))
        self.assertLessEqual(comeco, 2*BLOCO)

    def test_fecha_mais_rapido_que_a_ia(self):
        self.passar(0, 1, portao=True)
        com_portao = self.det.espera
        self.ia.pronta = True
        self.passar(0, 1, portao=True)
        self.assertLess(com_portao, self.det.espera)


class Uso(Base):
    def test_conta_quanto_tempo_a_ia_trabalhou(self):
        self.assertEqual(self.l.ativa, 0)
        self.passar(0, 75, voz=False)
        self.passar(1000, 25, voz=True)
        self.assertAlmostEqual(self.l.ativa, .25, delta=.05)


if __name__ == "__main__":
    unittest.main()
