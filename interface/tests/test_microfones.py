import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import unittest
from unittest.mock import patch

from PySide6.QtWidgets import QApplication
from contrato import BackendSimulado, Conexao
from periferic import audio, base, microfones
from periferic.dispositivos import classificar
from periferic.inventario import generico
from ui import experimental
from ui.imagens import ilustracao
from ui.produto import Produto

AM8 = ("3142:a008", "3142:a010")


def entrada(usb, nome, id="x", container="c"):
    return audio.Saida(id, nome, False, False, container, "USB", usb)


def hid(nome, fabricante=""):
    return dict(product_string=nome, manufacturer_string=fabricante, usage_page=0x0c, usage=1)


class Microfones(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.antes, base.ATIVA = base.ATIVA, base.validar(base.EMBUTIDA.read_bytes())
        cls.addClassCleanup(lambda: setattr(base, "ATIVA", cls.antes))
        ilustracao.cache_clear()

    def reconhecer(self, pid, *itens):
        info = generico(pid, list(itens))
        classificar(info, list(itens))
        return info

    def test_varias_marcas_no_cadastro(self):
        marcas = {d["marca"] for d in base.obter()["dispositivos"].values() if d["tipo"] == "microfone"}
        self.assertLessEqual({"FIFINE", "HyperX", "Razer", "Blue", "Samson", "Shure", "RODE", "Audio-Technica"}, marcas)

    def test_am8_reconhecido_pelo_codigo(self):
        """O Windows mostra só "fifine Microphone", então o modelo vem do VID/PID."""
        for pid in AM8:
            for nome, fabricante in (("fifine Microphone", ""), ("fifine Microphone", "MV-SILICON"), ("fifine AM8", "")):
                with self.subTest(pid=pid, nome=nome):
                    info = self.reconhecer(pid, hid(nome, fabricante))
                    self.assertEqual((info.marca, info.nome, info.tipo), ("FIFINE", "AmpliGame AM8", "microfone"))
                    self.assertFalse(info.conflitos)

    def test_outro_microfone_da_marca_nao_vira_am8(self):
        info = self.reconhecer("3142:5060", hid("fifine Microphone"))
        self.assertEqual((info.nome, info.tipo), ("fifine Microphone", "microfone"))

    def test_chip_de_varias_marcas_depende_do_nome(self):
        self.assertEqual(self.reconhecer("0d8c:0005", hid("Blue Snowball")).marca, "Blue")
        self.assertNotIn("Snowball", self.reconhecer("0d8c:0005", hid("USB Sound Device")).nome)

    def test_previa_do_am8(self):
        for pid in AM8:
            for mini in (False, True):
                foto = Produto(pid, mini, "microfone", "FIFINE AmpliGame AM8").foto
                self.assertFalse(foto.isNull())
                self.assertGreater(foto.height(), foto.width())
        self.assertTrue(Produto("17a0:0310", tipo="microfone", nome="Samson Meteor").foto.isNull())

    def test_entrada_de_audio_sem_canal_hid(self):
        with patch.object(audio, "listar", return_value=[
                entrada("17a0:0310", "Microfone (2- Samson Meteor Mic)", container="abc"),
                entrada("373b:11cb", "Microfone (ATK N9 PRO dongle)"), entrada("", "Mixagem estéreo"),
                entrada("0d8c:0005", "Microfone (USB PnP Sound Device)"), entrada("1234:5678", "Microfone (Outro)")]) as listar:
            infos = microfones.do_windows([])
        listar.assert_called_once_with(1)
        self.assertEqual([(i.id, i.marca, i.nome, i.tipo, i.container_id, i.conexao, i.suportado) for i in infos],
                         [("17a0:0310", "Samson", "Meteor", "microfone", "abc", Conexao.COM_FIO, False)])

    def test_nao_repete_o_que_ja_veio_pelo_hid(self):
        info = self.reconhecer("3142:a008", hid("fifine Microphone"))
        with patch.object(audio, "listar", return_value=[entrada("3142:a008", "Microfone (fifine Microphone)")]):
            self.assertEqual(microfones.do_windows([info]), [])

    def test_audio_indisponivel(self):
        with patch.object(audio, "listar", side_effect=OSError):
            self.assertEqual(microfones.do_windows([]), [])

    def test_codigo_usb_do_caminho(self):
        self.assertEqual(audio.codigo_usb(r"USB\VID_3142&PID_A008&MI_00\6&2B5D2A91&0&0000"), "3142:a008")
        self.assertEqual(audio.codigo_usb(r"HDAUDIO\FUNC_01&VEN_10EC&DEV_0897"), "")

    def test_pagina_mostra_o_aparelho_da_entrada(self):
        from ui.janela import Janela
        j = Janela(BackendSimulado(), True)
        self.addCleanup(j.close)
        info = self.reconhecer("3142:a008", hid("fifine Microphone"))
        j.infos = [*j.infos, info]
        mic = j.microfone
        with patch.object(j, "entrada_microfone", side_effect=lambda i: b"am8" if i is info else None):
            mic.mostrar_aparelho(b"am8")
            self.assertFalse(mic.aparelho.isHidden())
            self.assertEqual(mic.nome_aparelho.text(), "FIFINE AmpliGame AM8")
            self.assertFalse(mic.arte.foto.isNull())
            mic.mostrar_aparelho(b"outro")
            self.assertTrue(mic.aparelho.isHidden())
            mic.mostrar_aparelho(b"am8")
            j.infos.remove(info)
            mic.mostrar_aparelho(b"am8")
            self.assertTrue(mic.aparelho.isHidden())


class GravacaoDeTeste(unittest.TestCase):
    def test_funciona_sem_o_microfone_virtual(self):
        """As versões publicadas ainda não levam esse arquivo."""
        QApplication.instance() or QApplication([])
        from ui.janela import Janela
        with patch.object(experimental, "microfone_virtual", None):
            j = Janela(BackendSimulado(), True)
            self.addCleanup(j.close)
            self.assertIsNone(j.microfone.virtual)
            j.microfone.listar_entradas()
            j.microfone.encerrar()
            mouse = j.mapeamentos.mouse
            self.assertFalse([i for i in range(mouse.campos["Voltar"].count()) if "mudo" in mouse.campos["Voltar"].itemText(i)])
            # Um perfil salvo com o mudo perde só essa regra, não o perfil inteiro.
            self.assertEqual(mouse.aproveitar({"Voltar": experimental.MUDO, "Avançar": "A"}), {"Avançar": "A"})

    def test_cinco_segundos_contam_a_partir_do_primeiro_som(self):
        QApplication.instance() or QApplication([])
        from ui.janela import Janela
        j = Janela(BackendSimulado(), True)
        self.addCleanup(j.close)
        m = j.microfone
        m.testando = m.gravando = True
        m.atualizar_teste({"pico": 0, "entrada": "a"})
        self.assertFalse(m.fim_gravacao.isActive())
        m.atualizar_teste({"pico": 1, "entrada": "a", "pcm": "AAA="})
        self.assertTrue(m.fim_gravacao.isActive())
        self.assertEqual(len(m.amostra), 2)
        m.parar()


if __name__ == "__main__":
    unittest.main()
