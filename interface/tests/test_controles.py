"""Controles: bateria, controle virtual do DSX/ViGEm e desenho do DualSense."""
import os
import unittest
import zlib
from types import SimpleNamespace
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QRectF
from PySide6.QtWidgets import QApplication

from contrato import Conexao, EstadoBateria
from periferic import controles, virtuais
from periferic.backend import BackendHid
from ui import dualsense
from ui.controles import Controles

PATH = b"\\\\?\\HID#{00001124}_VID&0002054c_PID&0ce6#8&1&0&0000#{4d1e55b2}"
VIRTUAL = "\\\\?\\HID#VID_045E&PID_028E&IG_00#4&1&0&0000#{4d1e55b2}"


def bluetooth(bateria=0x01, botoes=0x08, ds4=False):
    r = bytearray(78)
    r[0] = 17 if ds4 else 49
    i = 3 if ds4 else 2
    r[i:i+4] = bytes([128]*4)
    r[i+(4 if ds4 else 7)] = botoes
    r[i+(29 if ds4 else 52)] = bateria
    r[-4:] = zlib.crc32(b"\xa1"+r[:-4]).to_bytes(4, "little")
    return bytes(r)


class Bateria(unittest.TestCase):
    def test_dualsense(self):
        for byte, percent, estado in ((0x01, 10, EstadoBateria.DESCARREGANDO), (0x0a, 100, EstadoBateria.DESCARREGANDO),
                                      (0x15, 50, EstadoBateria.CARREGANDO), (0x20, 100, EstadoBateria.CHEIA),
                                      (0xf0, None, EstadoBateria.DESCONHECIDO), (0x0c, None, EstadoBateria.DESCONHECIDO)):
            with self.subTest(byte=byte):
                carga = controles.sony(0x0ce6, bluetooth(byte))[1]
                self.assertEqual((carga.percent, carga.estado), (percent, estado))

    def test_dualshock_4(self):
        for byte, percent, estado in ((0x03, 30, EstadoBateria.DESCARREGANDO), (0x14, 40, EstadoBateria.CARREGANDO),
                                      (0x1b, 100, EstadoBateria.CHEIA), (0x1f, None, EstadoBateria.DESCONHECIDO)):
            with self.subTest(byte=byte):
                carga = controles.sony(0x09cc, bluetooth(byte, ds4=True))[1]
                self.assertEqual((carga.percent, carga.estado), (percent, estado))

    def test_texto(self):
        self.assertEqual(str(controles.Carga(10, EstadoBateria.DESCARREGANDO)), "10%, em uso")
        self.assertEqual(str(controles.Carga(50, EstadoBateria.CARREGANDO)), "50%, carregando")
        self.assertEqual(str(controles.Carga(nivel="Média")), "Média")
        self.assertEqual(str(controles.Carga()), "")


class Virtual(unittest.TestCase):
    def setUp(self):
        virtuais.barramento.cache_clear()
        self.addCleanup(virtuais.barramento.cache_clear)

    def test_driver_na_arvore_do_windows(self):
        for servicos, nome in ((["HidUsb", "xusb22", "USBHUB3", "nssvpd"], "Nefarius VirtualPad"),
                               (["xusb22", "ViGEmBus"], "ViGEmBus"), (["xusb22", "USBHUB3", "pci"], ""), ([], "")):
            virtuais.barramento.cache_clear()
            with self.subTest(servicos), patch.object(virtuais, "servicos", return_value=servicos):
                self.assertEqual(virtuais.barramento(VIRTUAL), nome)

    def slots(self, *barramentos):
        paths = {f"HID#VID_045E&PID_028E&IG_0{i}#{i}": b for i, b in enumerate(barramentos)}
        api = Mock()
        api.XInputGetState.side_effect = lambda i, _: 0 if i < len(barramentos) else 1167
        with patch.object(controles, "xinput", return_value=api), \
                patch.object(controles, "raw_input", return_value=[{"raw_path": p} for p in paths] + [{"raw_path": "HID#VID_1#0"}, {"acpi_teclado": True}]), \
                patch.object(virtuais, "barramento", side_effect=lambda p: paths[p]):
            return controles.slots()

    def test_xinput_virtual_e_fisico(self):
        self.assertEqual(self.slots("Nefarius VirtualPad"),
                         [("Controle virtual 1 · Nefarius VirtualPad", 0, None, "Nefarius VirtualPad")])
        self.assertEqual(self.slots(""), [("XInput · Controle 1", 0, None, "")])
        # O XInput não diz qual slot é de qual aparelho: com os dois tipos ligados, nada é afirmado.
        self.assertEqual([s[3] for s in self.slots("ViGEmBus", "")], ["", ""])

    def test_o_controle_fisico_vem_primeiro(self):
        sony = [dict(product_id=0x0ce6, usage_page=1, usage=5, path=PATH), dict(product_id=0x09cc, usage_page=1, usage=5, path=b"virtual")]
        with patch("hid.enumerate", return_value=sony), \
                patch.object(controles, "slots", return_value=[("Controle virtual 1 · ViGEmBus", 0, None, "ViGEmBus")]), \
                patch.object(virtuais, "barramento", side_effect=lambda p: "ViGEmBus" if p == "virtual" else ""):
            itens = controles.listar()
        self.assertEqual([i[0] for i in itens], ["Sony DualSense", "Controle virtual 1 · ViGEmBus", "Controle virtual DualShock 4 · ViGEmBus"])


class Backend(unittest.TestCase):
    def ligar(self, *relatorios, **k):
        hid = Mock()
        hid.enumerate.return_value = [dict(dict(vendor_id=0x054c, product_id=0x0ce6, usage_page=1, usage=5, bus_type=2,
                                                path=PATH, product_string="Wireless Controller"), **k)]
        hid.device.return_value.read.side_effect = [*map(list, relatorios), *[[]]*200]
        b = BackendHid(hid)
        return b, b.listar()[0], hid

    def test_bateria_sem_gravar_nada(self):
        b, info, hid = self.ligar(bluetooth(0x01))
        self.assertTrue(info.suportado)
        e = b.estado(info.id)
        self.assertEqual((e.bateria_percent, e.bateria_estado, e.conexao), (10, EstadoBateria.DESCARREGANDO, Conexao.BLUETOOTH))
        self.assertIn("bateria", e.capacidades)
        hid.device.return_value.write.assert_not_called()
        hid.device.return_value.get_feature_report.assert_not_called()
        hid.device.return_value.close.assert_called_once()

    def test_modo_basico_explica_a_falta(self):
        b, info, _ = self.ligar(bytes([1])+bytes(77))
        e = b.estado(info.id)
        self.assertIsNone(e.bateria_percent)
        self.assertIn("modo básico", " ".join(e.avisos))

    def test_controle_virtual_e_identificado(self):
        with patch.object(virtuais, "barramento", return_value="Nefarius VirtualPad"):
            b, info, _ = self.ligar(vendor_id=0x045e, product_id=0x028e, bus_type=1, path=VIRTUAL.encode(),
                                    product_string="Controller (XBOX 360 For Windows)")
        self.assertEqual((info.tipo, info.nome, info.virtual, info.suportado),
                         ("controle", "Controle virtual Xbox 360", "Nefarius VirtualPad", False))


class Desenho(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_nenhuma_peca_cobre_outra(self):
        pecas = dualsense.PECAS
        self.assertEqual(set(pecas), {*controles.DIRECOES, *controles.PS})
        area = QRectF(0, 0, dualsense.LARGURA, dualsense.ALTURA)
        nomes = list(pecas)
        for i, a in enumerate(nomes):
            self.assertTrue(area.contains(pecas[a]), a)
            for b in nomes[i+1:]:
                self.assertFalse(pecas[a].intersects(pecas[b]), (a, b))

    def test_cada_botao_acende_no_seu_lugar(self):
        tela = dualsense.DualSense()
        self.addCleanup(tela.deleteLater)
        tela.resize(dualsense.LARGURA, dualsense.ALTURA)
        def imagem(*botoes):
            tela.mostrar(list(botoes), [0]*4, (0, 0), ())
            return tela.grab().toImage()
        solto = imagem()
        for nome, r in dualsense.PECAS.items():
            apertado = imagem(nome)
            mudou = [(x, y) for x in range(0, dualsense.LARGURA, 3) for y in range(0, dualsense.ALTURA, 3)
                     if solto.pixel(x, y) != apertado.pixel(x, y)]
            with self.subTest(nome):
                self.assertTrue(mudou)
                self.assertTrue(all(r.adjusted(-4, -4, 4, 4).contains(x, y) for x, y in mudou))


    def test_diagonal_acende_as_duas_direcoes(self):
        tela = dualsense.DualSense()
        self.addCleanup(tela.deleteLater)
        tela.resize(dualsense.LARGURA, dualsense.ALTURA)
        fotos = []
        for botoes in (["↑→"], ["↑", "→"]):
            tela.mostrar(botoes, [0]*4, (0, 0), ())
            fotos.append(tela.grab().toImage())
        self.assertEqual(*fotos)


class Tela(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def abrir(self, itens, leitor):
        j = SimpleNamespace(modo_simulado=False, experimentais=False, _cfg=Mock(value=lambda k, p: p), aviso=Mock())
        for alvo in (patch("ui.controles.listar", return_value=itens), patch("ui.controles.Leitor", return_value=leitor)):
            self.enterContext(alvo)
        tela = Controles(j)
        self.addCleanup(tela.deleteLater)
        self.addCleanup(tela.parar)
        tela.buscar()
        return tela

    def leitor(self, lido, basico=False):
        return Mock(id=0x0ce6, nome="Sony DualSense", hid=object(), contatos=[], basico=basico, ler=Mock(return_value=lido))

    FISICO = ("Sony DualSense", 0x0ce6, PATH, "")
    DSX = ("Controle virtual 1 · Nefarius VirtualPad", 0, None, "Nefarius VirtualPad")

    def test_bateria_e_aviso_do_controle_virtual(self):
        t = self.abrir([self.FISICO, self.DSX], self.leitor(controles.sony(0x0ce6, bluetooth(0x01))))
        t.ler()
        self.assertFalse(t.bateria.isHidden())
        self.assertEqual(t.l_bateria.text(), "10%, em uso")
        self.assertEqual(t.regua.percent, 10)
        self.assertIn("Nefarius VirtualPad", t.l_virtual.text())
        t.lista.setCurrentIndex(1)
        self.assertIn("os jogos recebem", t.l_virtual.text())

    def test_sem_dado_de_bateria_a_linha_some(self):
        t = self.abrir([self.FISICO], self.leitor(controles.sony(0x0ce6, bluetooth(0xf0))))
        t.ler()
        self.assertTrue(t.bateria.isHidden())
        self.assertTrue(t.l_virtual.isHidden())

    def test_modo_basico_so_muda_com_o_clique(self):
        leitor = self.leitor(None, basico=True)
        t = self.abrir([self.FISICO], leitor)
        for _ in range(20):
            t.ler()
        self.assertFalse(t.completo.isHidden())
        leitor.completar.assert_not_called()
        t.completo.click()
        leitor.completar.assert_called_once_with()

    def test_clique_no_aparelho_abre_o_controle_certo(self):
        from contrato import InfoDispositivo
        from ui.janela import Janela
        t = self.abrir([self.FISICO, self.DSX], self.leitor(None))
        fisico = InfoDispositivo("054c:0ce6", "Sony", "DualSense", "controle", 0x054c, 0x0ce6, True)
        virtual = InfoDispositivo("045e:028e", "", "Controle virtual Xbox 360", "controle", 0x045e, 0x028e, False,
                                  virtual="Nefarius VirtualPad")
        j = SimpleNamespace(infos=[fisico, virtual], controles=t, abrir_controles=Mock())
        for info, linha in ((virtual, 1), (fisico, 0)):
            Janela.abrir_periferico(j, info.id)
            self.assertEqual(t.lista.currentIndex(), linha)


if __name__ == "__main__":
    unittest.main()
