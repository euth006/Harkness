"""Leitura de bateria descrita pela ficha da HarknessHIDLib."""
from copy import deepcopy
import unittest

from contrato import EstadoBateria
from periferic import compatibilidade as c
from periferic.backend import BackendHid
from test_backend import BATERIA, INICIO, MOUSE, resposta
from test_hid import HidFalso

M719 = {"bateria": {
    "protocolo": "compx-receptor",
    "ligado": {"consulta": 3, "posicao": 0},
    "consulta": 4,
    "nivel": {"posicao": 0, "mascara": 127, "fator": 10},
    "carregando": [{"posicao": 0, "mascara": 128}, {"posicao": 1, "mascara": 255}]}}
LIGADO = resposta(3, 1)


def ficha(pid=MOUSE, leituras=M719):
    return c.Ficha("Redragon M719RGB-PRO", 4, None, (), None, "", pid, leituras)


class Leitura(unittest.TestCase):
    def ler(self, *respostas, **extra):
        self.hid = HidFalso(respostas)
        b = BackendHid(self.hid)
        b.definir_fichas({MOUSE: ficha(**extra)})
        estado = b.estado(MOUSE)
        self.assertFalse(self.hid.abertos)
        return estado

    def comandos(self):
        return [dados[1] for _, _, dados in self.hid.envios]

    def test_bateria_pela_ficha(self):
        e = self.ler(LIGADO, resposta(4, 6, 0))
        self.assertEqual((e.bateria_percent, e.bateria_estado), (60, EstadoBateria.DESCARREGANDO))
        self.assertEqual(self.comandos(), [3, 4])
        self.assertIn("HarknessHIDLib", e.fonte_bateria)

    def test_carregando(self):
        for dados in ((7, 1), (7 | 128, 0)):
            e = self.ler(LIGADO, resposta(4, *dados))
            self.assertEqual((e.bateria_percent, e.bateria_estado), (70, EstadoBateria.CARREGANDO))

    def test_mouse_dormindo(self):
        e = self.ler(resposta(3, 0))
        self.assertFalse(e.online)
        self.assertIsNone(e.bateria_percent)
        self.assertEqual(self.comandos(), [3])

    def test_resposta_estranha_volta_ao_driver_interno(self):
        for ruim in (resposta(4, 11, 0), resposta(4)):
            e = self.ler(LIGADO, ruim, *INICIO, BATERIA)
            self.assertEqual(e.bateria_percent, 70)
            self.assertEqual(self.comandos(), [3, 4, 3, 1, 2, 4])

    def test_ficha_de_outro_aparelho_ignorada(self):
        e = self.ler(*INICIO, BATERIA, pid="25a7:fab0")
        self.assertEqual(e.bateria_percent, 70)
        self.assertEqual(self.comandos(), [3, 1, 2, 4])

    def test_aparelho_sem_driver_proprio(self):
        self.hid = HidFalso([LIGADO, resposta(4, 6, 0)])
        b = BackendHid(self.hid)
        info = next(i for i in b.listar() if i.id == MOUSE)
        b._universais[MOUSE] = info, b._rotas[MOUSE][1]
        b.definir_fichas({MOUSE: ficha()})
        e = b.estado(MOUSE)
        self.assertEqual((e.bateria_percent, e.avisos), (60, []))
        self.assertEqual(self.comandos(), [3, 4])


class Validacao(unittest.TestCase):
    def test_aceita_a_leitura_do_m719(self):
        c.leituras(M719)

    def test_recusa_o_que_nao_for_consulta_conhecida(self):
        def com(caminho, valor):
            d = deepcopy(M719)
            alvo = d
            for k in caminho[:-1]:
                alvo = alvo[k]
            alvo[caminho[-1]] = valor
            return d
        b = "bateria"
        ruins = [com([b, "consulta"], v) for v in (1, 2, 7, 8, 255, True, "4", None)]
        ruins += [com([b, "ligado", "consulta"], v) for v in (1, 9)]
        ruins += [com([b, "protocolo"], v) for v in ("livre", None, ["compx-receptor"])]
        ruins += [com([b, "nivel", "posicao"], v) for v in (-1, 10, True)]
        ruins += [com([b, "nivel", "mascara"], v) for v in (0, 256)]
        ruins += [com([b, "nivel", "fator"], v) for v in (0, 101, 1.5)]
        ruins += [com([b, "carregando"], v) for v in (None, {}, [{}], [{"posicao": 0, "mascara": 1}] * 5)]
        ruins += [com([b, "bytes"], "08 07"), com(["dpi"], {}), {}, None, []]
        for d in ruins:
            with self.subTest(d=d), self.assertRaises(ValueError):
                c.leituras(d)
