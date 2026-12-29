import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import tempfile
import unittest
from base64 import b64encode
from unittest.mock import patch

from PySide6.QtCore import QObject, QSettings, Signal
from PySide6.QtWidgets import QApplication
from contrato import BackendSimulado
from periferic.audio import Saida
from periferic.remapeamento import Motor
from ui import experimental, microfone_virtual as mv


def mic(uid, padrao=False, usb=""):
    return Saida(uid, "Microfone ("+uid+")", False, padrao, "", "USB", usb)


class MotorFalso(QObject):
    virtual, caiu = Signal(dict), Signal()

    def __init__(self):
        super().__init__()
        self.pedidos = []

    def definir(self, **campos):
        self.pedidos.append(campos["virtual"])


class JanelaFalsa:
    modo_simulado = False

    def __init__(self, pasta):
        self._cfg = QSettings(pasta+"/cfg.ini", QSettings.IniFormat)
        self.avisos = []

    def aviso(self, texto, erro=False):
        self.avisos.append(texto)

    def executar(self, fn, ok=None, ao_falhar=None):
        try:
            r = fn()
        except Exception as erro:
            self.aviso(str(erro), True)
            return ao_falhar and ao_falhar()
        ok and ok(r)

    def winId(self):
        return 0


class Painel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        for nome, valor in (("programa", lambda: "usbip.exe"), ):
            p = patch.object(mv.usbip, nome, valor)
            p.start()
            self.addCleanup(p.stop)
        self.teclas = []
        p = patch.object(mv, "registrar_tecla", lambda *a: self.teclas.append(a) or True)
        p.start()
        self.addCleanup(p.stop)
        self.tem = {"deepfilter", "rnnoise"}
        p = patch.object(mv.ia_voz, "presente", lambda modelo: modelo in self.tem)
        p.start()
        self.addCleanup(p.stop)
        self.j, self.motor = JanelaFalsa(pasta.name), MotorFalso()
        self.painel = self.novo()

    def novo(self):
        p = mv.MicrofoneVirtual(self.j, self.motor)
        p.mostrar_entradas([mic("a", True), mic("b")])
        return p

    def ligar(self):
        self.painel.chave.alternar(animar=False)
        self.motor.virtual.emit({"situacao": "ligado"})

    def test_comeca_desligado_e_liga_com_o_que_esta_na_tela(self):
        self.assertFalse(self.painel.chave.ligado)
        self.assertEqual(self.motor.pedidos, [])
        self.painel.entrada.setCurrentIndex(self.painel.entrada.findData("b"))
        self.painel.chave.alternar(animar=False)
        self.assertEqual(self.motor.pedidos[-1], {"entrada": "b", "reserva": "auto", "mudo": False,
                                                    "limpeza": None, "ia": "auto", "gravar": False})
        self.painel.chave.alternar(animar=False)
        self.assertIsNone(self.motor.pedidos[-1])
        self.assertIn("Desligado", self.painel.status.text())

    def test_lembra_a_escolha_mas_nao_liga_sozinho(self):
        self.painel.entrada.setCurrentIndex(self.painel.entrada.findData("b"))
        self.painel.reserva.setCurrentIndex(self.painel.reserva.findData(""))
        self.ligar()
        outro = self.novo()
        self.assertEqual((outro.entrada.currentData(), outro.reserva.currentData()), ("b", ""))
        self.assertFalse(outro.chave.ligado)

    def test_microfone_ausente_continua_escolhido(self):
        self.painel.entrada.setCurrentIndex(self.painel.entrada.findData("b"))
        self.painel.mostrar_entradas([mic("a", True)])
        self.assertEqual(self.painel.entrada.currentData(), "b")
        self.assertIn("desconectado", self.painel.entrada.currentText())

    def test_reserva_em_uso_e_avisada_uma_vez(self):
        self.painel.entrada.setCurrentIndex(self.painel.entrada.findData("b"))
        self.ligar()
        for _ in range(3):
            self.motor.virtual.emit({"pico": 10, "entrada": "a", "reserva": True})
        self.assertEqual(len(self.j.avisos), 1)
        self.assertIn("Microfone (a)", self.j.avisos[0])
        self.assertIn("Microfone (a)", self.painel.status.text())

    def test_mudo_so_funciona_ligado(self):
        self.painel.alternar_mudo()
        self.assertEqual(self.motor.pedidos, [])
        self.ligar()
        self.painel.alternar_mudo()
        self.assertTrue(self.motor.pedidos[-1]["mudo"])
        self.assertIn("mudo", self.painel.status.text().lower())
        self.painel.alternar_mudo()
        self.assertFalse(self.motor.pedidos[-1]["mudo"])

    def test_tecla_do_mudo_so_fica_presa_enquanto_ligado(self):
        self.painel.tecla.setCurrentIndex(1)
        self.assertEqual(self.teclas, [])
        self.ligar()
        self.assertEqual(self.teclas[-1][1], self.painel.tecla.currentData())
        self.painel.chave.alternar(animar=False)
        self.assertEqual(self.teclas[-1][1], "")

    def test_erro_e_queda_desligam_e_explicam(self):
        self.ligar()
        self.motor.virtual.emit({"situacao": "erro", "erro": "O driver recusou."})
        self.assertFalse(self.painel.chave.ligado)
        self.assertIsNone(self.motor.pedidos[-1])
        self.assertEqual(self.painel.status.text(), "O driver recusou.")
        self.ligar()
        self.motor.caiu.emit()
        self.assertFalse(self.painel.chave.ligado)

    def test_avisa_quando_o_windows_troca_a_entrada_padrao(self):
        self.assertTrue(self.painel.padrao.isHidden())
        self.painel.mostrar_entradas([mic("v", True, "1209:0001"), mic("a")])
        self.assertFalse(self.painel.padrao.isHidden())
        self.assertEqual(self.painel.entrada.findData("v"), -1)
        self.assertIn("“Microfone (v)”", self.painel.descricao.text())

    def test_sem_driver_explica_e_nao_deixa_ligar(self):
        with patch.object(mv.usbip, "programa", lambda: None):
            p = self.novo()
        self.assertFalse(p.chave.isEnabled())
        self.assertFalse(p.driver.isHidden())

    def test_avisa_que_o_driver_nao_e_do_harkness(self):
        self.painel._conferir_driver()
        self.assertIn("não são do Harkness", self.painel.externo.text())
        self.assertIn("usbip-win2 0.9.8.1</a> (instalado)", self.painel.externo.text())


class LimpezaDeVoz(Painel):
    """Desligada, Suave ou Forte, download com o clique da pessoa e comparação de antes e depois."""
    def escolher(self, modo):
        self.painel.limpeza.setCurrentIndex(self.painel.limpeza.findData(modo))

    def usar(self, ia):
        self.painel.qual.setCurrentIndex(self.painel.qual.findData(ia))

    def medir(self, ia, voz="processando", **resto):
        self.motor.virtual.emit({"pico": 1, "entrada": "a", "reserva": False,
                                 "limpeza": {"voz": voz, "ativa": .314, "uso": .27, "ia": ia, **resto}})

    def som(self, blocos=5, valor=b"\1\0"):
        self.motor.virtual.emit({"pico": 10, "entrada": "a", "reserva": False, "pcm": b64encode(valor*4800*blocos).decode(),
                                 "antes": b64encode(b"\2\0"*4800*blocos).decode()})

    def test_comeca_desligada_e_lembra_a_escolha(self):
        self.assertEqual(self.painel.limpeza.currentData(), "")
        self.assertTrue(self.painel.comparar.isHidden())
        self.escolher("suave")
        self.assertEqual(self.novo().limpeza.currentData(), "suave")

    def test_modo_vai_para_o_audio_na_hora(self):
        self.ligar()
        for modo in ("forte", "suave"):
            self.escolher(modo)
            self.assertEqual(self.motor.pedidos[-1]["limpeza"], modo)
        self.escolher("")
        self.assertIsNone(self.motor.pedidos[-1]["limpeza"])

    def test_escolhe_qual_ia_trabalha(self):
        self.assertTrue(self.painel.qual.isHidden())  # Só aparece com a limpeza ligada.
        self.escolher("forte")
        self.assertFalse(self.painel.qual.isHidden())
        self.assertEqual([self.painel.qual.itemData(i) for i in range(self.painel.qual.count())],
                         ["auto", "deepfilter", "rnnoise", "gator"])
        self.ligar()
        for ia in ("rnnoise", "gator", "deepfilter", "auto"):
            self.usar(ia)
            self.assertEqual((self.motor.pedidos[-1]["ia"], self.motor.pedidos[-1]["limpeza"]), (ia, "forte"))
        self.usar("rnnoise")
        self.assertEqual(self.novo().qual.currentData(), "rnnoise")

    def test_sem_download_so_o_que_nao_precisa_dele_funciona(self):
        self.tem = set()
        self.escolher("forte")
        self.ligar()
        for ia, modo, botao in (("rnnoise", None, "Baixar a RNNoise (13,3 MB)"), ("gator", "forte", None),
                                ("deepfilter", None, "Baixar o DeepFilterNet 3 (50,7 MB)"), ("auto", "forte", "RNNoise")):
            self.usar(ia)
            self.assertEqual(self.motor.pedidos[-1]["limpeza"], modo)
            self.assertEqual(self.painel.baixar.isHidden(), botao is None)
            self.assertIn(botao or "", self.painel.baixar.text())

    def test_mostra_quem_esta_trabalhando(self):
        self.escolher("forte")
        self.ligar()
        self.motor.virtual.emit({"ia": "pronta"})
        for ia, nome in (("deepfilter", "DeepFilterNet 3"), ("rnnoise", "RNNoise")):
            self.medir(ia)
            self.assertIn(nome, self.painel.ia.text())
        self.motor.virtual.emit({"ia": "desligada"})
        self.medir("gator")
        self.assertIn("Noise Gator", self.painel.ia.text())
        self.assertNotIn("%", self.painel.ia.text())
        self.assertTrue(self.painel.comparar.isEnabled())

    def test_trocar_a_forca_nao_perde_o_estado_da_ia(self):
        self.escolher("suave")
        self.ligar()
        self.motor.virtual.emit({"ia": "pronta"})
        self.escolher("forte")  # A IA continua a mesma e não avisa de novo.
        self.medir("deepfilter", estado="pronta")
        self.assertIn("limpando", self.painel.ia.text())
        self.assertTrue(self.painel.comparar.isEnabled())

    def test_ia_atrasada_sugere_a_leve(self):
        self.escolher("forte")
        self.usar("deepfilter")
        self.ligar()
        self.motor.virtual.emit({"ia": "pronta"})
        self.motor.virtual.emit({"lenta": "deepfilter"})
        self.medir("deepfilter")
        self.assertIn("RNNoise é mais leve", self.painel.ia.text())
        self.usar("rnnoise")
        self.assertNotIn("mais leve", self.painel.ia.text())

    def test_nada_e_baixado_sem_o_clique(self):
        self.tem, baixados = set(), []
        self.painel.qual.setCurrentIndex(self.painel.qual.findData("deepfilter"))

        def baixar(modelo, progresso):
            baixados.append(modelo)
            progresso(50)
            self.tem.add(modelo)

        with patch.object(mv.ia_voz, "baixar", baixar):
            self.ligar()
            self.assertTrue(self.painel.baixar.isHidden())
            self.escolher("forte")
            self.assertEqual(baixados, [])
            self.assertFalse(self.painel.baixar.isHidden())
            self.assertIn("50,7 MB", self.painel.baixar.text())
            self.assertIsNone(self.motor.pedidos[-1]["limpeza"])
            self.painel.baixar.click()
        self.assertEqual(baixados, ["deepfilter"])
        self.assertTrue(self.painel.baixar.isHidden())
        self.assertEqual(self.motor.pedidos[-1]["limpeza"], "forte")

    def test_download_que_falha_pode_ser_repetido(self):
        self.tem = set()

        def baixar(*_):
            raise OSError("sem rede")

        with patch.object(mv.ia_voz, "baixar", baixar):
            self.escolher("forte")
            self.painel.baixar.click()
        self.assertTrue(self.painel.baixar.isEnabled())
        self.assertIn("internet", self.j.avisos[-1])

    def test_situacao_da_ia_so_com_numeros_medidos(self):
        self.escolher("forte")
        self.ligar()
        self.motor.virtual.emit({"ia": "carregando"})
        self.assertIn("voz original", self.painel.ia.text())
        self.assertNotIn("%", self.painel.ia.text())
        self.motor.virtual.emit({"ia": "pronta"})
        self.medir("deepfilter")
        for parte in ("limpando", "27%", "31%"):
            self.assertIn(parte, self.painel.ia.text())
        self.motor.virtual.emit({"ia": "erro"})
        self.assertIn("sem tratamento", self.painel.ia.text())
        self.assertTrue(self.painel.chave.ligado)

    def test_compara_cinco_segundos(self):
        self.escolher("forte")
        self.assertFalse(self.painel.comparar.isEnabled())
        self.ligar()
        self.motor.virtual.emit({"ia": "pronta"})
        self.assertTrue(self.painel.comparar.isEnabled())
        self.painel.comparar.click()
        self.assertTrue(self.motor.pedidos[-1]["gravar"])
        for _ in range(11):
            self.som()
        self.assertFalse(self.motor.pedidos[-1]["gravar"])
        self.assertEqual((bytes(self.painel.antes), bytes(self.painel.depois)), (b"\2\0"*240000, b"\1\0"*240000))
        tocados = []
        with patch.object(mv, "tocar", lambda dono, pcm, volume: tocados.append(bytes(pcm[:2])) or True):
            self.painel.ouvir_antes.click()
            self.painel.ouvir_depois.click()
        self.assertEqual(tocados, [b"\2\0", b"\1\0"])

    def test_gravacao_some_ao_desligar_e_para_no_mudo(self):
        self.escolher("forte")
        self.ligar()
        self.motor.virtual.emit({"ia": "pronta"})
        self.painel.comparar.click()
        self.som()
        self.painel.alternar_mudo()
        self.assertFalse(self.motor.pedidos[-1]["gravar"])
        self.painel.desligar()
        self.assertEqual((len(self.painel.antes), len(self.painel.depois)), (0, 0))
        self.assertFalse(self.painel.ouvir_antes.isEnabled())


class Acao(unittest.TestCase):
    def test_botao_do_mouse_alterna_uma_vez_por_aperto(self):
        app = QApplication.instance() or QApplication([])
        from ui.janela import Janela
        j = Janela(BackendSimulado(), True)
        self.addCleanup(j.close)
        mapa = j.mapeamentos.mouse
        self.assertGreater(mapa.campos["Voltar"].findData(experimental.MUDO), 0)
        vezes = []
        with patch.object(j.microfone.virtual, "alternar_mudo", lambda: vezes.append(1)):
            acao = mapa.prontas({"Voltar": experimental.MUDO})[experimental.MUDO]
            m = Motor()
            m.mapa, m.enviar = {4: acao}, None
            self.assertTrue(m.evento(4, False))
            self.assertTrue(m.evento(4, True))
            app.processEvents()
        self.assertEqual(vezes, [1])


if __name__ == "__main__":
    unittest.main()
