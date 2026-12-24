"""Ficha técnica de um aparelho sem suporte: só dados do modelo, só em arquivo, e só quando a pessoa salva."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication, QWidget

from contrato import Conexao, InfoDispositivo
from periferic import ficha_aparelho
from ui.ficha_aparelho import Ficha


def aparelho(**k):
    return InfoDispositivo("1234:abcd", "Marca", "Mouse da Fulana", "mouse", 0x1234, 0xabcd, False, conexao=Conexao.COM_FIO, **k)


def item(**k):
    return dict(dict(vendor_id=0x1234, product_id=0xabcd, usage_page=0xff00, usage=1, path=b"\\\\?\\hid#SERIE99", bus_type=1,
                     release_number=0x105, manufacturer_string="Fabrica", product_string="Gaming Mouse", interface_number=1,
                     container_id="{conteiner-secreto}", serial_number="SERIE99"), **k)


class Conteudo(unittest.TestCase):
    def montar(self, itens, **k):
        with patch.object(ficha_aparelho, "descritor", lambda p: "05010902"):
            return ficha_aparelho.montar(aparelho(), itens, **k)

    def test_dados_do_modelo(self):
        f = self.montar([item()], firmware="1.2")
        self.assertEqual((f["vid_pid"], f["tipo"], f["conexao"], f["firmware"]), ("1234:abcd", "mouse", Conexao.COM_FIO.value, "1.2"))
        self.assertEqual((f["fabricante"], f["produto"], f["versao_usb"]), ("Fabrica", "Gaming Mouse", "1.05"))
        self.assertEqual(f["interfaces"], [{"interface": 1, "usage_page": "0xFF00", "usage": "0x0001", "descritor": "05010902"}])

    def test_nada_que_identifique_a_pessoa(self):
        texto = ficha_aparelho.texto(self.montar([item(), item(product_string="Mouse SERIE99", interface_number=2)]))
        for segredo in ("SERIE99", "conteiner", "Fulana", "hid#", os.environ.get("USERNAME", "\0"), os.environ.get("COMPUTERNAME", "\0")):
            self.assertNotIn(segredo.lower(), texto.lower())

    def test_nome_bluetooth_pode_ter_sido_dado_pela_pessoa(self):
        f = self.montar([item(bus_type=2, product_string="Fone da Fulana", manufacturer_string="Fulana")])
        self.assertEqual((f["fabricante"], f["produto"]), ("", ""))

    def test_nome_que_repete_o_numero_de_serie_sai(self):
        self.assertEqual(self.montar([item(product_string="Mouse SERIE99")])["produto"], "")

    def test_interface_repetida_entra_uma_vez(self):
        self.assertEqual(len(self.montar([item(), item()])["interfaces"]), 1)

    def test_lista_do_windows_nao_repete_a_interface(self):
        """O inventário junta a lista do HID com a do Raw Input, que não sabe o número da interface nem tem descritor."""
        cru = item(interface_number=-1)
        del cru["path"]
        f = self.montar([cru, item(), dict(cru, usage=9)])
        self.assertEqual([(i["interface"], i["usage"]) for i in f["interfaces"]], [(-1, "0x0009"), (1, "0x0001")])

    def test_descritor_que_nao_abre(self):
        with patch("hid.device", side_effect=OSError):
            self.assertEqual(ficha_aparelho.descritor(b"x"), "")

    def test_descritor_nunca_le_nem_escreve(self):
        class Aparelho:
            def __init__(s): s.feito = []
            def open_path(s, p): s.feito.append("abrir")
            def get_report_descriptor(s): s.feito.append("descritor"); return [5, 1, 9, 255]
            def close(s): s.feito.append("fechar")
        a = Aparelho()
        with patch("hid.device", return_value=a):
            self.assertEqual(ficha_aparelho.descritor(b"x"), "050109ff")
        self.assertEqual(a.feito, ["abrir", "descritor", "fechar"])

    def test_modulo_sem_rede(self):
        import ui.ficha_aparelho as tela
        for m in (ficha_aparelho, tela):
            fonte = Path(m.__file__).read_text("utf8")
            for rede in ("urllib", "socket", "http", "requests", "QNetwork", "QDesktopServices"):
                self.assertNotIn(rede, fonte)


class Tela(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_mostra_antes_e_so_grava_ao_salvar(self):
        pai = QWidget()
        self.addCleanup(pai.deleteLater)
        dados = {"vid_pid": "1234:abcd", "interfaces": []}
        with tempfile.TemporaryDirectory() as t:
            destino = Path(t)/"ficha.json"
            d = Ficha(pai, dados)
            self.assertEqual(json.loads(d.campo.toPlainText()), dados)
            self.assertTrue(d.campo.isReadOnly())
            with patch("ui.ficha_aparelho.QFileDialog.getSaveFileName", return_value=("", "")):
                d.salvar.click()
            self.assertEqual(list(Path(t).iterdir()), [])
            with patch("ui.ficha_aparelho.QFileDialog.getSaveFileName", return_value=(str(destino), "")):
                d.salvar.click()
            self.assertEqual(json.loads(destino.read_text("utf8")), dados)


class Botao(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_so_aparece_sem_suporte(self):
        from ui.informacoes import Informacoes
        for suportado, simulado, visivel in ((False, False, True), (True, False, False), (False, True, False)):
            info = aparelho()
            info.suportado = suportado
            p = Informacoes(SimpleNamespace(info=info, janela=SimpleNamespace(modo_simulado=simulado)))
            self.assertEqual(not p.b_ficha.isHidden(), visivel)


if __name__ == "__main__":
    unittest.main()
