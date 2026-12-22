"""Um periférico físico é um item só; trocar de conexão muda apenas o estado."""
import os
import unittest
from unittest.mock import patch
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from contrato import Conexao
from periferic import conexoes
from periferic.audio import Saida
from periferic.backend import BackendHid
from test_hid import HidFalso


def hid(vid, pid, nome="", serie="", caixa="", barra=1, pagina=1, uso=2):
    return dict(vendor_id=vid, product_id=pid, product_string=nome, serial_number=serie, container_id=caixa or f"c{pid:04x}",
                bus_type=barra, usage_page=pagina, usage=uso, path=f"{vid:04x}{pid:04x}{caixa}{barra}".encode())


FONE_RADIO = hid(0x373b, 0x11cb, "ATK N9 PRO dongle", "aaa111", "radio", pagina=0x0c, uso=1)
FONE_CABO = hid(0x373b, 0x11ca, "ATK N9 PRO", "bbb222", "cabo", pagina=0x0c, uso=1)


class Base(unittest.TestCase):
    def setUp(self):
        self.itens = []
        falso = HidFalso()
        falso.enumerate = lambda: [dict(d) for d in self.itens]
        self.b = BackendHid(falso)
        self.ativo = False
        self.b._enlace = lambda pid, itens: self.ativo
        self.fones = []
        self.b._fones_bluetooth = lambda: self.fones

    def lista(self, *itens):
        self.itens = list(itens)
        return self.b.listar()


class Fone(Base):
    def test_cabo_com_receptor_ligado(self):
        info, = self.lista(FONE_RADIO, FONE_CABO)
        self.assertEqual((info.id, info.vid_pid, info.conexao), ("373b:11cb", "373b:11ca", Conexao.COM_FIO))
        self.assertEqual(info.outros, ("radio",))

    def test_troca_de_conexao_mantem_o_item(self):
        bt = Saida("s", "Fones de ouvido (2- ATK N9 PRO)", True, False, "bt", "BTHENUM")
        vistos = []
        for _ in range(3):
            for itens, fones in (((FONE_CABO,), []), ((FONE_RADIO, FONE_CABO), []), ((FONE_RADIO,), []),
                                 ((FONE_RADIO,), [bt]), ((), [bt])):
                self.fones = fones
                info, = self.lista(*itens)
                self.assertEqual((info.id, info.perfil_id), ("373b:11cb", "373b:11cb"))
                vistos.append(info.conexao)
        c, r, b = Conexao.COM_FIO, Conexao.SEM_FIO, Conexao.BLUETOOTH
        self.assertEqual(vistos, [c, c, r, b, b]*3)
        self.assertEqual(self.b.estado("373b:11cb").conexao, b)

    def test_cabo_vence_o_bluetooth(self):
        self.fones = [Saida("s", "Fones de ouvido (ATK N9 PRO)", True, True, "bt", "BTHENUM")]
        info, = self.lista(FONE_RADIO, FONE_CABO)
        self.assertEqual((info.conexao, set(info.outros)), (Conexao.COM_FIO, {"radio", "bt"}))

    def test_lembra_as_conexoes_anteriores(self):
        self.lista(FONE_RADIO, FONE_CABO)
        info, = self.lista(FONE_RADIO)
        self.assertEqual((info.container_id, info.outros), ("radio", ("cabo",)))

    def test_id_antigo_do_cabo_volta_ao_principal(self):
        self.lista(FONE_CABO)
        for k in self.b.identidades:
            self.b.identidades[k] = "373b:11ca"
        self.assertEqual(self.lista(FONE_CABO)[0].id, "373b:11cb")

    def test_dois_iguais_ficam_separados(self):
        outro = dict(FONE_CABO, container_id="cabo2", serial_number="ccc333", path=b"outro")
        self.assertEqual(len({i.id for i in self.lista(FONE_CABO, outro)}), 2)
        self.b.identidades, self.ativo = {}, True
        self.assertEqual(len({i.id for i in self.lista(FONE_RADIO, FONE_CABO)}), 2)

    def test_radio_ainda_ativo_logo_apos_o_cabo(self):
        self.lista(FONE_RADIO, FONE_CABO)
        self.lista(FONE_RADIO)
        self.ativo = True
        with patch("periferic.backend.monotonic", return_value=100.):
            self.assertEqual(len(self.lista(FONE_RADIO, FONE_CABO)), 1)
        with patch("periferic.backend.monotonic", return_value=110.):
            self.assertEqual(len(self.lista(FONE_RADIO, FONE_CABO)), 2)


class Modelos(Base):
    def test_pares_conhecidos(self):
        for radio, cabo in ((0x3554f58a, 0x3554f58c), (0x3554f505, 0x3554f506), (0x3554fb44, 0x3554fb43),
                            (0x373b1155, 0x373b1154), (0x373b124f, 0x373b1154), (0x373b1216, 0x373b124c), (0x25a7fa7e, 0x25a7fab0)):
            with self.subTest(f"{radio:08x}"):
                self.b.identidades = {}
                r, c = (hid(x >> 16, x & 0xffff, "Mouse") for x in (radio, cabo))
                ids = [self.lista(*itens) for itens in ((r,), (r, c), (c,), (r,))]
                self.assertEqual([len(i) for i in ids], [1]*4)
                self.assertEqual(len({i[0].id for i in ids}), 1)
                self.assertEqual([i[0].conexao for i in ids], [Conexao.SEM_FIO, Conexao.COM_FIO, Conexao.COM_FIO, Conexao.SEM_FIO])

    def test_bluetooth_e_cabo_do_catalogo(self):
        bt, cabo = hid(0x046d, 0xb35f, "G915 TKL", barra=2, uso=6), hid(0x046d, 0xc343, "G915 TKL", uso=6)
        a, = self.lista(bt)
        b, = self.lista(cabo)
        self.assertEqual((a.id, a.conexao, b.conexao), (b.id, Conexao.BLUETOOTH, Conexao.COM_FIO))

    def test_modelo_desconhecido(self):
        radio, cabo = hid(0x1234, 1, "Acme Falcon X2 2.4G Dongle"), hid(0x1234, 2, "Acme Falcon X2")
        self.assertEqual(len(self.lista(radio, cabo)), 1)
        self.assertEqual(self.lista(radio)[0].id, self.lista(cabo)[0].id)

    def test_nome_sozinho_nao_junta(self):
        for a, b in ((hid(0x1234, 1, "Falcon X2 Dongle"), hid(0x4321, 2, "Falcon X2")),
                     (hid(0x1234, 1, "USB Receiver"), hid(0x1234, 2, "USB Mouse")),
                     (hid(0x1234, 1, "Falcon X2"), hid(0x1234, 2, "Falcon X2")),
                     (hid(0x1234, 1, "Falcon X2 Dongle"), hid(0x1234, 2, "Falcon X3"))):
            self.b.identidades = {}
            self.assertEqual(len(self.lista(a, b)), 2, (a["product_string"], b["product_string"]))

    def test_controle_por_endereco(self):
        bt = hid(0x054c, 0x0ce6, "Wireless Controller", "a0b1c2d3e4f5", "bt", 2, uso=5)
        usb = hid(0x054c, 0x0ce6, "Wireless Controller", "", "usb", 1, uso=5)
        for mac, total in (("a0b1c2d3e4f5", 1), ("a0b1c2d3e4ff", 2), ("", 2)):
            self.b.identidades, self.b._enderecos = {}, {}
            with patch.object(conexoes, "endereco_sony", return_value=mac):
                infos = self.lista(bt, usb)
            self.assertEqual(len(infos), total, mac)
            if total == 1:
                self.assertEqual(infos[0].conexao, Conexao.COM_FIO)


if __name__ == "__main__":
    unittest.main()
