import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import unittest
from array import array

from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtWidgets import QApplication
from periferic.audio import Saida
from periferic.voz import PRESETS
from periferic.voz_motor import Caminho, PADRAO
from periferic.voz_processo import escolher, qual_ia
from ui.motor_voz import MotorVoz


def mic(uid, usb="", padrao=False):
    return Saida(uid, uid, False, padrao, "", "USB", usb)


class Tratamento(unittest.TestCase):
    def test_sem_ajustes_a_voz_passa_igual(self):
        som = array("h", [100, -200, 32767, -32768])
        c = Caminho()
        self.assertEqual(c.processar(som[:], dict(PADRAO)), som.tobytes())
        self.assertEqual(c.pico, 32768)

    def test_nivel_e_ajustes(self):
        som = array("h", [1000]*480)
        self.assertEqual(set(array("h", Caminho().processar(som[:], {**PADRAO, "ganho": .5}))), {500})
        tratado = Caminho().processar(som[:], {**PADRAO, "ajustes": [*PRESETS["Discord"]]})
        self.assertEqual(len(tratado), 960)
        self.assertNotEqual(tratado, som.tobytes())


class Escolha(unittest.TestCase):
    A, B, V = mic("a", padrao=True), mic("b"), mic("v", "1209:0001")

    def test_preferido_depois_reserva(self):
        self.assertEqual(escolher("b", "auto", [self.A, self.B]), "b")
        self.assertEqual(escolher("c", "b", [self.A, self.B]), "b")
        self.assertEqual(escolher("c", "auto", [self.A, self.B]), "a")
        self.assertEqual(escolher("", "", [self.A, self.B]), "a")

    def test_sem_reserva_nao_abre_outro_microfone(self):
        self.assertIsNone(escolher("c", "", [self.A, self.B]))

    def test_nunca_capta_o_proprio_microfone_virtual(self):
        self.assertIsNone(escolher("v", "auto", [self.V]))
        self.assertEqual(escolher("v", "auto", [self.V, self.B]), "b")


class QualIa(unittest.TestCase):
    """Quem limpa a voz e se o som abaixa nas pausas sem IA."""
    def decidir(self, *args):
        self.pedidos.append(args)
        return self.resposta

    def test_escolha_da_pessoa_ou_da_automatica(self):
        self.pedidos, self.resposta = [], "rnnoise"
        for pedido, esperado in ((None, (None, False)), ({"limpeza": None, "ia": "auto"}, (None, False)),
                                 ({"limpeza": "forte", "ia": "deepfilter"}, ("deepfilter", False)),
                                 ({"limpeza": "forte", "ia": "gator"}, (None, True))):
            self.assertEqual(qual_ia(pedido, self, -50, 10, False, set()), esperado)
        self.assertEqual(self.pedidos, [])
        automatica = {"limpeza": "suave", "ia": "auto"}
        self.assertEqual(qual_ia(automatica, self, -50, 10, True, {"deepfilter"}), ("rnnoise", True))
        self.assertEqual(self.pedidos, [(-50, 10, True, {"deepfilter"})])
        self.resposta = "gator"
        self.assertEqual(qual_ia(automatica, self, -50, 10, True, set()), (None, True))


class Mudo(unittest.TestCase):
    def test_mudo_entrega_silencio_do_mesmo_tamanho(self):
        c = Caminho()
        self.assertEqual(c.processar(array("h", [5000]*10), {**PADRAO, "mudo": True}), bytes(20))
        self.assertEqual(c.pico, 0)


class LimpezaFalsa:
    def __init__(self):
        self.limpezas, self.modos, self.original = 0, [], array("h")

    def limpar(self):
        self.limpezas += 1

    def processar(self, som, modo, portao=False):
        self.modos.append((modo, portao) if portao else modo)
        self.original = som
        return array("h", (x//2 for x in som))


class ComLimpeza(unittest.TestCase):
    def setUp(self):
        self.l = LimpezaFalsa()
        self.c = Caminho(self.l)
        self.som = array("h", [1000]*480)

    def passar(self, **campos):
        return self.c.processar(self.som[:], {**PADRAO, **campos})

    def test_desligada_nao_acrescenta_nada(self):
        self.assertEqual(self.passar(), self.som.tobytes())
        self.assertEqual(self.l.modos, [])
        self.assertEqual(self.c.antes, b"")

    def test_modo_escolhido_e_original_para_comparar(self):
        self.assertEqual(set(array("h", self.passar(limpeza="suave"))), {500})
        self.assertEqual(self.l.modos, ["suave"])
        self.assertEqual(self.c.antes, self.som.tobytes())

    def test_portao_chega_a_limpeza(self):
        self.passar(limpeza="forte", portao=True)
        self.assertEqual(self.l.modos, [("forte", True)])

    def test_som_guardado_e_esquecido_no_mudo_e_ao_religar(self):
        self.passar(limpeza="forte")
        self.passar(limpeza="forte")
        self.assertEqual(self.l.limpezas, 1)
        self.passar(limpeza="forte", mudo=True)
        self.passar(limpeza="forte")
        self.assertEqual(self.l.limpezas, 2)
        self.passar()
        self.passar(limpeza="forte")
        self.assertEqual(self.l.limpezas, 3)

    def test_sem_a_peca_da_limpeza_a_voz_passa(self):
        self.assertEqual(Caminho().processar(self.som[:], {**PADRAO, "limpeza": "forte"}), self.som.tobytes())


class Processo(unittest.TestCase):
    """Abre o processo de verdade, sem ligar nenhum microfone."""
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.motor = MotorVoz()  # Um só, como no app. Com vários na mesma execução, o Qt às vezes encerra o programa.

    def esperar(self, condicao, ms=15000):
        laco, limite, passo = QEventLoop(), QTimer(singleShot=True), QTimer()
        limite.timeout.connect(laco.quit)
        passo.timeout.connect(lambda: condicao() and laco.quit())
        limite.start(ms)
        passo.start(10)
        laco.exec()
        self.assertTrue(condicao())

    def abrir(self):
        m = self.motor
        self.addCleanup(m.fechar)
        self.recebidos, self.quedas = [], []
        for sinal, destino in ((m.teste, self.recebidos.append), (m.caiu, lambda: self.quedas.append(1))):
            ligacao = sinal.connect(destino)
            self.addCleanup(sinal.disconnect, ligacao)
        m.definir(teste={"entrada": "microfone que não existe", "reserva": ""})
        self.esperar(lambda: self.recebidos)
        return m

    def test_abre_avisa_e_fecha(self):
        m = self.abrir()
        self.assertIn("não está conectado", self.recebidos[-1]["erro"])
        m.definir(teste=None)
        self.assertIsNone(m.processo)
        self.assertIsNotNone(m.saindo)
        self.esperar(lambda: m.saindo is None)
        self.assertEqual(self.quedas, [])

    def test_fim_inesperado_e_avisado(self):
        m = self.abrir()
        m.processo.kill()
        self.esperar(lambda: self.quedas)
        self.assertIsNone(m.processo)
        self.assertEqual(m.pedido, {"teste": None, "virtual": None})


if __name__ == "__main__":
    unittest.main()
