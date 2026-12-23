"""Versão que o aparelho ou o receptor declara pelo USB, mostrada quando o firmware não é informado."""
import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel

from contrato import BackendSimulado, Conexao, InfoDispositivo
from periferic import conexoes
from periferic.backend import BackendHid
from ui.janela import Janela


class Hid:
    def __init__(self, *versoes, bus=1):
        self.itens = [dict(vendor_id=0x25a7, product_id=0xfa7e, usage_page=1, usage=2, path=b"p%d" % n, bus_type=bus,
                           product_string="2.4G Wireless Receiver", interface_number=n, serial_number="",
                           container_id="usb", release_number=v) for n, v in enumerate(versoes)]

    def enumerate(self):
        return self.itens
    # Sem device: a versão USB já vem na lista e não pode exigir nenhum envio.


class VersaoUsb(unittest.TestCase):
    def test_leitura(self):
        for versoes, esperado in (((0x331, 0x331), "3.31"), ((0x100, None), "1.00"), ((0,), ""), ((None,), ""),
                                  ((0x100, 0x200), ""), ((0x1205,), "12.05")):
            self.assertEqual(conexoes.versao_usb(Hid(*versoes).itens), esperado)
        self.assertEqual(conexoes.versao_usb(Hid(0x331, bus=2).itens), "")
        self.assertEqual(conexoes.versao_usb([{"acpi": True}]), "")

    def test_backend_preenche_sem_enviar_nada(self):
        with patch.object(BackendHid, "_radio_ativo", return_value=True):
            i, = BackendHid(Hid(0x331, 0x331)).listar()
        self.assertEqual(i.dado_usb, ("Versão USB do receptor", "3.31"))

    def test_nome_do_dado(self):
        i = InfoDispositivo("a", "", "", "mouse", 1, 1, True)
        self.assertIsNone(i.dado_usb)
        i.versao_usb = "1.00"
        for conexao, nome in ((Conexao.COM_FIO, "Versão USB do aparelho"), (Conexao.DESCONHECIDA, "Versão USB")):
            i.conexao = conexao
            self.assertEqual(i.dado_usb, (nome, "1.00"))

    def test_telas(self):
        app = QApplication.instance() or QApplication([])
        w = Janela(BackendSimulado(), True)
        try:
            w.pool.waitForDone()
            app.processEvents()
            uid = "25a7:fa7e"
            info = next(i for i in w.infos if i.id == uid)
            info.versao_usb, info.conexao = "3.31", Conexao.SEM_FIO
            w.mostrar_dispositivo(uid)
            pg = w.pagina_disp
            w.estados[uid].conexao, w.estados[uid].firmware = Conexao.SEM_FIO, None
            pg.atualizar(w.estados[uid])
            self.assertEqual(pg.l_fw.text(), "Versão: 3.31 · receptor, via USB")
            w.estados[uid].firmware = "2.10"
            pg.atualizar(w.estados[uid])
            self.assertEqual(pg.l_fw.text(), "Firmware: 2.10 · informado pelo aparelho")
            from ui.biblioteca import Biblioteca
            b = Biblioteca(SimpleNamespace(infos=[info], estados=w.estados))
            self.addCleanup(b.close)
            b.resize(820, 700)
            b.show()
            b.busca.setText(uid)
            QTest.qWait(200)
            b.abrir(b.vitrine.modelo.index(0))
            QTest.qWait(200)
            textos = [x.text() for x in b.findChildren(QLabel)]
            self.assertIn("Versão USB do receptor", textos)
            self.assertIn("3.31", textos)
        finally:
            w.sair()


if __name__ == "__main__":
    unittest.main()
