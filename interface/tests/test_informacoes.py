"""Informações de qualquer aparelho, juntadas de várias fontes e com a origem de cada uma."""
import ctypes as c
import os
import unittest
from dataclasses import replace
from time import monotonic
from types import SimpleNamespace
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel

from contrato import BackendSimulado, Conexao, ErroDispositivo, EstadoDispositivo, InfoDispositivo
from periferic import informacoes
from periferic.backend import BackendHid
from periferic.drivers import teclado
from periferic.informacoes import Dado, coletar
from ui.informacoes import dica
from ui.janela import Janela
from ui.paginas import texto_firmware

UID = "25a7:fa7e"


def aparelho(tipo="mouse", conexao=Conexao.COM_FIO, **k):
    return InfoDispositivo("0001:0002", "Marca", "Modelo", tipo, 1, 2, True, conexao=conexao, **k)


def item(**k):
    return dict(dict(vendor_id=1, product_id=2, usage_page=1, usage=2, path=b"p", bus_type=1, release_number=0x105,
                     manufacturer_string="Fábrica", product_string="Mouse X", interface_number=0,
                     container_id="usb"), **k)


class Coleta(unittest.TestCase):
    def valores(self, *args, **k):
        dados = coletar(*args, **k)
        self.assertEqual(len({d.nome for d in dados}), len(dados), "Dado repetido")
        self.assertTrue(all(d.valor and d.origem for d in dados))
        return {d.nome: (d.valor, d.origem) for d in dados}

    def test_marca_desconhecida_tem_os_dados_do_usb(self):
        v = self.valores(aparelho(versao_usb="1.05"), [item()])
        self.assertEqual(v["Versão USB do aparelho"], ("1.05", "USB"))
        self.assertEqual(v["Fabricante"], ("Fábrica", "USB"))
        self.assertEqual(v["Nome de fábrica"], ("Mouse X", "USB"))
        self.assertNotIn("Firmware", v)

    def test_receptor_nao_se_passa_pelo_aparelho(self):
        v = self.valores(aparelho(conexao=Conexao.SEM_FIO, versao_usb="3.31"), [item(product_string="Receiver")])
        self.assertEqual(v["Versão USB do receptor"], ("3.31", "USB"))
        self.assertEqual(v["Nome do receptor"], ("Receiver", "USB"))
        self.assertEqual(v["Fabricante do receptor"], ("Fábrica", "USB"))
        self.assertNotIn("Fabricante", v)

    def test_driver_vem_primeiro(self):
        e = EstadoDispositivo("a", firmware="2.5", dpi_opcoes=[100, 200, 26000], polling_suportados=[125, 1000],
                              tecnicos={"Protocolo": "4.2"})
        v = self.valores(aparelho(), [], e, bluetooth={"Firmware": "9", "Hardware": "B"})
        self.assertEqual(v["Firmware"], ("2.5", "Aparelho"))
        self.assertEqual(v["Hardware"], ("B", "Bluetooth"))
        self.assertEqual(v["Faixa de DPI"], ("100 a 26.000", "Aparelho"))
        self.assertEqual(v["Taxas de consulta"], ("125, 1000 Hz", "Aparelho"))
        self.assertEqual(v["Protocolo"], ("4.2", "Aparelho"))
        e.online = False
        self.assertNotIn("Protocolo", self.valores(aparelho(), [], e))

    def test_bluetooth(self):
        v = self.valores(aparelho("teclado", Conexao.BLUETOOTH), [item(bus_type=2, release_number=0x11b)],
                         bluetooth={"Fabricante": "ACME", "Firmware": "1.2.3"})
        self.assertEqual(v["Firmware"], ("1.2.3", "Bluetooth"))
        self.assertEqual(v["Fabricante"], ("ACME", "Bluetooth"))
        self.assertEqual(v["Versão do produto"], ("1.1b", "Bluetooth"))

    def test_windows_hid_e_biblioteca(self):
        ficha = SimpleNamespace(modelo="Modelo Y", revisao=7, especificacoes={})
        v = self.valores(aparelho(), [], windows={"Driver do Windows": "ACME 1.2"}, hid={"Botões": "5"},
                         registro={"protocolo": "Compx", "conexoes": ["usb", "2.4ghz"], "layout": "", "hardware": [], "tipo": "mouse"},
                         ficha=ficha)
        self.assertEqual(v["Driver do Windows"], ("ACME 1.2", "Windows"))
        self.assertEqual(v["Botões"], ("5", "HID"))
        self.assertEqual(v["Protocolo do modelo"], ("Compx", "Biblioteca"))
        self.assertEqual(v["Conexões do modelo"], ("USB, sem fio 2,4 GHz", "Biblioteca"))
        self.assertEqual(v["Ficha do modelo"], ("Modelo Y, revisão 7", "Biblioteca"))

    def test_especificacoes_da_biblioteca_dizem_a_fonte(self):
        def ler(estado=None, **campos):
            campos = {k: dict(v, fonte="wikipedia") for k, v in campos.items()}
            return self.valores(aparelho(), [], estado, ficha=SimpleNamespace(modelo="Y", revisao=7, especificacoes=campos))
        v = ler(dpi={"minimo": 100, "maximo": 25600, "passo": 50}, botoes={"total": 11}, taxa_hz={"valores": [125, 1000]})
        self.assertEqual(v["Faixa de DPI"], ("100 a 25.600 (fonte: Wikipedia)", "Biblioteca"))
        self.assertEqual(v["Botões do modelo"], ("11 (fonte: Wikipedia)", "Biblioteca"))
        self.assertEqual(v["Taxas de consulta"], ("125 e 1.000 Hz (fonte: Wikipedia)", "Biblioteca"))
        v = ler(dpi={"maximo": 35000}, botoes={"configuraveis": 6})
        self.assertEqual(v["Faixa de DPI"][0], "até 35.000 (fonte: Wikipedia)")
        self.assertEqual(v["Botões configuráveis do modelo"][0], "6 (fonte: Wikipedia)")
        self.assertNotIn("Taxas de consulta", v)
        # O que o próprio aparelho informa continua valendo mais.
        v = ler(EstadoDispositivo("a", dpi_opcoes=[200, 10000]), dpi={"maximo": 35000}, botoes={"total": 8})
        self.assertEqual(v["Faixa de DPI"], ("200 a 10.000", "Aparelho"))
        self.assertEqual(v["Botões do modelo"][1], "Biblioteca")

    def test_cadastro_de_outra_categoria_e_ignorado(self):
        r = {"protocolo": "Compx", "conexoes": [], "layout": "", "hardware": [], "tipo": "teclado"}
        self.assertNotIn("Protocolo do modelo", self.valores(aparelho(), [], registro=r))

    def test_texto_do_aparelho_e_limpo(self):
        v = self.valores(aparelho(), [item(manufacturer_string="A\x00\x07 B\n", product_string="x" * 500)])
        self.assertEqual(v["Fabricante"][0], "A B")
        self.assertEqual(len(v["Nome de fábrica"][0]), 120)

    def test_numero_de_serie_nunca_aparece(self):
        dados = coletar(aparelho(), [item(serial_number="SEGREDO123")])
        self.assertNotIn("SEGREDO123", repr(dados))


class Gatt:
    """Um serviço de identificação e um de bateria; a leitura falha em campos não legíveis."""
    CAMPOS = {0x2a29: b"ACME\0", 0x2a26: b"1.2.3", 0x2a25: b"SERIE", 0x2a27: b"", 0x2a28: b"\xff\xfe"}

    def __init__(self):
        self.lidos = []

    @staticmethod
    def preencher(destino, total, codigos, tipo):
        if destino is None:
            c.cast(total, c.POINTER(c.c_ushort))[0] = len(codigos)
            return 1
        for x, codigo in zip(destino, codigos):
            x.uuid.curto = 1
            x.uuid.valor[0] = codigo
            if tipo is teclado.Caracteristica:
                x.flags[1] = 1
        return 0

    def BluetoothGATTGetServices(self, h, n, destino, total, f):
        return self.preencher(destino, total, [0x180f, 0x180a], teclado.Servico)

    def BluetoothGATTGetCharacteristics(self, h, servico, n, destino, total, f):
        s = c.cast(servico, c.POINTER(teclado.Servico))[0]
        return self.preencher(destino, total, list(self.CAMPOS) if s.uuid.valor[0] == 0x180a else [], teclado.Caracteristica)

    def BluetoothGATTGetCharacteristicValue(self, h, campo, n, valor, tamanho, f):
        codigo = c.cast(campo, c.POINTER(teclado.Caracteristica))[0].uuid.valor[0]
        self.lidos.append(codigo)
        dados = self.CAMPOS[codigo]
        bruto = len(dados).to_bytes(4, "little") + dados
        c.memmove(valor, bruto, len(bruto))
        c.cast(tamanho, c.POINTER(c.c_ushort))[0] = len(bruto)
        return 0


class Bluetooth(unittest.TestCase):
    def test_servico_padrao(self):
        g = Gatt()
        self.assertEqual(teclado.identidade_gatt(g, 1), {"Fabricante": "ACME", "Firmware": "1.2.3"})
        self.assertNotIn(0x2a25, g.lidos)  # O número de série identifica a unidade: não é lido.


class Hid:
    def __init__(self, *itens):
        self.itens = itens

    def enumerate(self):
        return [dict(i) for i in self.itens]


class Backend(unittest.TestCase):
    def test_qualquer_aparelho(self):
        with patch.object(informacoes, "do_windows", return_value={"Driver do Windows": "X 1"}) as win, \
                patch.object(informacoes, "do_hid", return_value={"Botões": "5"}), \
                patch("periferic.backend.raw_input", return_value=[]), \
                patch.object(BackendHid, "_fones_bluetooth", return_value=[]), \
                patch.object(teclado, "consultar_padrao"):
            hid = Hid(item(vendor_id=0x9999, product_id=0x1234))
            b = BackendHid(hid)
            b.inventario_windows = True
            i, = b.listar(rapido=True)
            for _ in range(2):
                estado, dados = b.informacoes(i.id)
            self.assertEqual(win.call_count, 1)  # Não muda enquanto a conexão for a mesma.
            b.informacoes(i.id, de_novo=True)
            self.assertEqual(win.call_count, 2)
        nomes = {d.nome for d in dados}
        self.assertLessEqual({"Fabricante", "Nome de fábrica", "Driver do Windows", "Botões"}, nomes)
        self.assertTrue(any(n.startswith("Versão USB") for n in nomes))

    def test_sem_driver_ainda_informa(self):
        b = BackendHid(Hid(item(vendor_id=0x9999, product_id=0x1234)))
        i, = b.listar()
        with patch.object(informacoes, "do_windows", return_value={}), patch.object(informacoes, "do_hid", return_value={}):
            estado, dados = b.informacoes(i.id)
        self.assertIsNone(estado)
        self.assertIn("Fabricante", {d.nome for d in dados})

    def test_desconectado(self):
        with self.assertRaises(ErroDispositivo):
            BackendHid(Hid()).informacoes("0001:0002")


class Textos(unittest.TestCase):
    def test_versao_com_origem(self):
        e = EstadoDispositivo("a")
        for conexao, esperado in ((Conexao.SEM_FIO, "Versão: 3.31 · receptor, via USB"),
                                  (Conexao.COM_FIO, "Versão: 3.31 · aparelho, via USB"),
                                  (Conexao.DESCONHECIDA, "Versão: 3.31 · via USB")):
            self.assertEqual(texto_firmware(aparelho(conexao=conexao, versao_usb="3.31"), e), esperado)
        self.assertEqual(texto_firmware(aparelho(), e), "Versão do firmware indisponível")

    def test_dica(self):
        e, firmware = EstadoDispositivo("a"), [Dado("Firmware", "1", "Aparelho")]
        sem_fio = aparelho(conexao=Conexao.SEM_FIO, versao_usb="3.31")
        self.assertIn("é do receptor", dica(sem_fio, e, []))
        self.assertIn("cabo USB", dica(sem_fio, e, []))
        self.assertNotIn("cabo", dica(aparelho(), e, []))
        self.assertNotIn("receptor", dica(aparelho(conexao=Conexao.BLUETOOTH), e, []))
        self.assertEqual(dica(sem_fio, e, firmware), "")
        self.assertIn("não respondeu", dica(sem_fio, replace(e, online=False), []))


def aguardar(condicao, segundos=5):
    """Espera só o que o teste precisa: a janela tem outras tarefas em segundo plano."""
    fim = monotonic() + segundos
    while not condicao() and monotonic() < fim:
        QTest.qWait(10)
    return condicao()


class Tela(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.b = BackendSimulado()
        cls.w = Janela(cls.b, True)  # Uma só: cada janela completa a mais no processo custa segundos.
        cls.addClassCleanup(cls.w.sair)
        assert aguardar(lambda: UID in cls.w.estados)

    def setUp(self):
        self.info = next(i for i in self.w.infos if i.id == UID)
        self.w.mostrar_dispositivo("373b:11cb")
        if UID in self.w.paginas_disp:
            self.w._descartar_pagina(self.w.paginas_disp.pop(UID))
        self.w.mostrar_dispositivo(UID)  # Página nova a cada teste.
        self.pg = self.w.pagina_disp
        self.w.estados[UID].firmware = None
        self.painel = self.pg.informacoes

    def esperar(self, painel=None):
        painel = painel or self.painel
        self.assertTrue(aguardar(painel.botao.isEnabled))

    def textos(self):
        return [x.text() for x in self.painel.findChildren(QLabel) if not x.isHidden()]

    def test_carrega_ao_abrir_e_mostra_a_origem(self):
        dados = [Dado("Firmware", "2.10", "Aparelho"), Dado("Fabricante", "<b>ACME</b>", "USB")]
        dpi = self.w.estados[UID].dpi
        with patch.object(self.b, "informacoes", return_value=(EstadoDispositivo(UID, firmware="2.10", dpi=1), dados)) as f:
            self.assertFalse(f.called)
            self.pg.abrir("avancado")
            self.esperar()
            f.assert_called_once_with(UID, de_novo=False)
            self.pg.abrir("geral")
            self.pg.abrir("avancado")
            f.assert_called_once()  # A conexão é a mesma: não pergunta de novo sozinho.
            self.painel.botao.click()
            self.assertFalse(self.painel.botao.isEnabled())
            self.esperar()
            self.assertEqual(f.call_args.kwargs, {"de_novo": True})
        self.assertIn("Firmware · Aparelho", self.textos())
        self.assertIn("<b>ACME</b>", self.textos())
        self.assertEqual(self.pg.l_fw.text(), "Firmware: 2.10 · informado pelo aparelho")
        self.assertEqual(self.w.estados[UID].dpi, dpi)  # Pode haver ajuste em andamento: só a versão é aproveitada.
        self.assertEqual(self.pg.tecnico.dados()["informacoes"][0], dict(nome="Firmware", valor="2.10", origem="Aparelho"))

    def test_troca_de_conexao_le_de_novo(self):
        with patch.object(self.b, "informacoes", return_value=(EstadoDispositivo(UID), [])) as f:
            self.pg.abrir("avancado")
            self.esperar()
            self.pg.info = replace(self.info, pid=0xfab0, conexao=Conexao.COM_FIO, versao_usb="1.05")
            self.pg.atualizar(self.w.estados[UID])
            self.esperar()
            self.assertEqual(f.call_count, 2)
        self.assertEqual(self.pg.l_fw.text(), "Versão: 1.05 · aparelho, via USB")

    def test_falha_libera_o_botao(self):
        with patch.object(self.b, "informacoes", side_effect=ErroDispositivo("Desconectado")):
            self.pg.abrir("avancado")
            self.esperar()
        self.assertIn("não respondeu", self.painel.l_dica.text())

    def test_pagina_trocada_durante_a_leitura(self):
        with patch.object(self.b, "informacoes", return_value=(EstadoDispositivo(UID), [Dado("Firmware", "2.10", "Bluetooth")])):
            self.pg.abrir("avancado")
            self.w.mostrar_dispositivo("373b:11cb")
            aguardar(lambda: self.w.estados[UID].firmware == "2.10")
            self.assertEqual(self.w.estados[UID].firmware, "2.10")
        self.assertNotIn("2.10", self.w.pagina_disp.l_fw.text())

    def test_simulado(self):
        self.pg.abrir("avancado")
        self.esperar()
        self.assertTrue(any("DPI" in t for t in self.textos()))


if __name__ == "__main__":
    unittest.main()
