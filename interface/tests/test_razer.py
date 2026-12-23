"""Leitura de aparelhos Razer com um simulado que recusa gravações."""
import unittest
from functools import reduce
from operator import xor
from types import SimpleNamespace
from unittest.mock import patch

from contrato import Conexao, ErroDispositivo, EstadoBateria
from periferic import base, conexoes, ligacao
from periferic.backend import BackendHid
from periferic.dispositivos import suporte
from periferic.drivers import marcas, razer, teclado
from ui.recursos import SO_LEITURA, motivo

# Classe, comando e tamanho das únicas perguntas permitidas.
CONSULTAS = {(0, 0x81, 2), (0, 0x85, 1), (0, 0xc0, 1), (4, 0x85, 7), (7, 0x80, 2), (7, 0x84, 2)}
SEM_CONSULTA = {"1532:0013", "1532:0016", "1532:0029"}
VIPER, DEATHADDER, TECLADO, KRAKEN = "1532:00c1", "1532:0084", "1532:025c", "1532:0510"


class Hid:
    """Aparelho com o relatório de controle em uma das interfaces, como mostra o descritor."""
    def __init__(self, pid, tipo, *, canal=b"m", carga=128, carregando=0, dpi=1600, taxa=1, estado=2,
                 ocupado=0, atrasos=0, bus=1, transacao=None):
        self.pid, self.tipo, self.canal, self.bus = pid, tipo, canal, bus
        self.carga, self.carregando, self.dpi, self.taxa = carga, carregando, dpi, taxa
        self.estado, self.ocupado, self.atrasos, self.transacao = estado, ocupado, atrasos, transacao
        self.envios, self.fila, self.abertos, self.resposta = [], [], 0, bytes(90)

    def enumerate(self):
        usos = [(0xc, 1, b"k")] if self.tipo == "headset" else [(1, 6, b"t"), (1, 2, b"m"), (0xc, 1, b"c")]
        return [dict(vendor_id=0x1532, product_id=int(self.pid[5:], 16), usage_page=p, usage=u, path=c,
                     bus_type=self.bus, product_string="Razer", interface_number=n, serial_number="",
                     container_id="usb") for n, (p, u, c) in enumerate(usos)]

    def descritor(self, path):
        if self.tipo == "headset" and self.pid in razer.KRAKEN:
            return 0xc, 1, 33, 37, 0
        alvo = b"k" if self.tipo == "headset" else self.canal
        return 1, 2, 8, 0, 91 if path == alvo else 0

    def device(self):
        return self

    def open_path(self, path):
        assert path == (b"k" if self.tipo == "headset" else self.canal), "Coleção errada"
        self.abertos += 1

    def close(self):
        self.abertos -= 1

    def send_feature_report(self, d):
        d = bytes(d)
        assert len(d) == 91 and d[0] == 0
        p = d[1:]
        assert p[88] == reduce(xor, p[2:88]) and p[0] == 0
        assert (p[6], p[7], p[5]) in CONSULTAS, f"Comando proibido: {p[6]:02x}/{p[7]:02x}"
        assert p[7] & 0x80, "Comando de gravação"
        self.envios.append(p)
        r = bytearray(p)
        r[0] = self.estado if self.transacao in (None, p[1]) else 5
        dados = {(0, 0x81): [2, 5], (0, 0x85): [self.taxa], (0, 0xc0): [0, self.taxa],
                 (4, 0x85): [0, *self.dpi.to_bytes(2, "big"), *self.dpi.to_bytes(2, "big")],
                 (7, 0x80): [0, self.carga], (7, 0x84): [0, self.carregando]}[p[6], p[7]]
        r[8:8 + len(dados)] = bytes(dados)
        self.pendentes = [self.resposta] * self.atrasos + [bytes([1]) + bytes(r[1:])] * self.ocupado + [bytes(r)]
        self.resposta = bytes(r)
        return 91

    def get_feature_report(self, numero, tamanho):
        assert (numero, tamanho) == (0, 91)
        return list(b"\0" + (self.pendentes.pop(0) if len(self.pendentes) > 1 else self.pendentes[0]))

    # Os Kraken usam relatórios comuns para ler a memória.
    def write(self, d):
        assert bytes(d) == bytes([4, 0x20, 2, 0, 0x30]).ljust(37, b"\0"), "Só a versão pode ser lida"
        self.envios.append(bytes(d))
        self.fila.append(bytes([5, 1, 0x23]).ljust(33, b"\0"))
        return len(d)

    def read(self, tamanho, ms=0):
        return list(self.fila.pop(0)) if self.fila else []


class Razer(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(teclado, "consultar_padrao"))
        self.enterContext(patch("periferic.backend.raw_input", return_value=[]))
        self.enterContext(patch.object(BackendHid, "_fones_bluetooth", return_value=[]))
        self.enterContext(patch.object(razer, "sleep"))
        self.relogio = [100.]
        self.enterContext(patch.object(marcas, "monotonic", lambda: self.relogio[0]))
        self.db = base.obter()["dispositivos"]

    def abrir(self, pid, **k):
        hid = Hid(pid, self.db[pid]["tipo"], **k)
        self.enterContext(patch("periferic.drivers.familias.descritor", hid.descritor))
        b = BackendHid(hid)
        b.inventario_windows = True
        i, = b.listar(rapido=True)
        self.addCleanup(lambda: self.assertEqual(hid.abertos, 0))
        return hid, b, i

    def test_informacoes_pergunta_de_novo(self):
        hid, b, i = self.abrir(VIPER, estado=5)
        self.assertIsNone(b.estado(i.id).firmware)
        hid.estado = 2
        self.assertIsNone(b.estado(i.id).firmware)  # A leitura comum mantém o que já sabe.
        self.assertEqual(b.informacoes(i.id, de_novo=True)[0].firmware, "2.5")

    def test_mouse_sem_fio(self):
        _, b, i = self.abrir(VIPER, taxa=2)
        self.assertEqual((i.driver, i.familia, i.tipo, i.conexao), ("razer", "razer", "mouse", Conexao.SEM_FIO))
        e = b.estado(i.id)
        self.assertEqual((e.bateria_percent, e.bateria_estado), (50, EstadoBateria.DESCARREGANDO))
        self.assertEqual((e.dpi, e.polling_hz, e.firmware), (1600, 4000, "2.5"))
        self.assertEqual(e.detectados, {"dpi", "polling"})
        self.assertIn("Razer", e.fonte_bateria)
        self.assertEqual(suporte(i, e), "🟠 Experimental")

    def test_mouse_com_fio_nao_pergunta_bateria(self):
        hid, b, i = self.abrir(DEATHADDER, taxa=2)
        e = b.estado(i.id)
        self.assertEqual((i.conexao, e.bateria_percent, e.dpi, e.polling_hz), (Conexao.COM_FIO, None, 1600, 500))
        self.assertNotIn(7, {p[6] for p in hid.envios})
        self.assertEqual({p[1] for p in hid.envios}, {0x3f})

    def test_teclado_sem_fio_usa_a_transacao_do_modelo(self):
        hid, b, i = self.abrir(TECLADO, carga=255, carregando=1)
        e = b.estado(i.id)
        self.assertEqual((i.tipo, e.bateria_percent, e.firmware, e.dpi), ("teclado", 100, "2.5", None))
        self.assertEqual({(p[6], p[1]) for p in hid.envios}, {(7, 0x9f), (0, 0xff)})

    def test_dpi_de_um_byte_nao_vira_numero_errado(self):
        _, b, i = self.abrir("1532:0041")
        e = b.estado(i.id)
        self.assertIsNone(e.dpi)
        self.assertIn("dpi", e.detectados)

    def test_kraken_le_so_a_versao(self):
        hid, b, i = self.abrir(KRAKEN)
        self.assertEqual((i.driver, i.tipo), ("razer", "headset"))
        self.assertEqual(b.estado(i.id).firmware, "1.23")
        self.assertEqual(len(hid.envios), 1)

    def test_resposta_antiga_ou_ocupada_e_descartada(self):
        for k in dict(atrasos=2), dict(ocupado=2):
            _, b, i = self.abrir(VIPER, **k)
            e = b.estado(i.id)
            self.assertEqual((e.bateria_percent, e.dpi, e.firmware), (50, 1600, "2.5"))

    def test_sempre_ocupado_nao_publica_valor(self):
        _, b, i = self.abrir(VIPER, ocupado=99)
        e = b.estado(i.id)
        self.assertEqual((e.bateria_percent, e.dpi, e.firmware), (None, None, None))
        self.assertTrue(e.avisos)

    def test_mouse_dormindo(self):
        hid, b, i = self.abrir(VIPER, estado=4)
        e = b.estado(i.id)
        self.assertFalse(e.online)
        self.assertEqual(len(hid.envios), 1)
        hid.estado = 2
        self.assertEqual(b.estado(i.id).bateria_percent, 50)

    def test_recusa_nao_impede_as_outras_leituras(self):
        _, b, i = self.abrir(TECLADO, transacao=0xff)
        e = b.estado(i.id)
        self.assertEqual((e.online, e.bateria_percent, e.firmware), (True, None, "2.5"))

    def test_nivel_zero_e_desconhecido(self):
        _, b, i = self.abrir(VIPER, carga=0)
        self.assertIsNone(b.estado(i.id).bateria_percent)

    def test_leitura_recente_e_reaproveitada(self):
        hid, b, i = self.abrir(VIPER)
        b.estado(i.id)
        total = len(hid.envios)
        self.assertEqual(b.estado(i.id).bateria_percent, 50)
        self.assertEqual(len(hid.envios), total)
        hid.carga = 255
        self.relogio[0] += 11
        self.assertEqual(b.estado(i.id).bateria_percent, 100)
        # A versão não muda e só é perguntada uma vez.
        self.assertEqual(sum((p[6], p[7]) == (0, 0x81) for p in hid.envios), 1)

    def test_nada_e_enviado_sem_o_canal_ou_por_bluetooth(self):
        for k in dict(canal=b"x"), dict(bus=2):
            hid, b, i = self.abrir(VIPER, **k)
            b.estado(i.id)
            self.assertEqual(hid.envios, [])
        hid = Hid(VIPER, "mouse")
        self.enterContext(patch("periferic.drivers.familias.descritor", return_value=(1, 2, 8, 0, 91)))
        b = BackendHid(hid)
        b.inventario_windows = True
        i, = b.listar(rapido=True)
        b.estado(i.id)
        self.assertEqual(hid.envios, [], "Duas coleções possíveis: não escolher ao acaso")

    def test_modelo_fora_da_tabela_nao_recebe_nada(self):
        self.db["1532:fff0"] = dict(self.db[VIPER], tipo="mouse")
        self.addCleanup(self.db.pop, "1532:fff0")
        hid, b, i = self.abrir("1532:fff0")
        b.definir_fichas({i.id: SimpleNamespace(pid=i.vid_pid, familia="razer", leituras={})})
        b.estado(i.id)
        self.assertEqual((i.driver, hid.envios), ("HarknessU", []))

    def test_somente_leitura(self):
        _, b, i = self.abrir(VIPER)
        b.permitir_escrita = True
        e = b.estado(i.id)
        self.assertEqual(e.capacidades, {"bateria"})
        self.assertEqual(motivo(i, e, "dpi", None), SO_LEITURA)
        for ajuste in (lambda: b.definir_dpi(i.id, 800), lambda: b.definir_polling(i.id, 500),
                       lambda: b.definir_cor(i.id, "#ffffff")):
            with self.assertRaises(ErroDispositivo):
                ajuste()

    def test_todos_os_razer_da_base(self):
        lidos = 0
        for pid, d in self.db.items():
            if not pid.startswith("1532:") or d["tipo"] == "microfone":
                continue  # O OpenRazer não atende os microfones, que ficam com o HarknessU.
            with self.subTest(pid=pid, modelo=d["modelo"]):
                hid, b, i = self.abrir(pid)
                esperado = "HarknessU" if pid in SEM_CONSULTA else "razer"
                self.assertEqual((i.driver, i.tipo, i.conflitos), (esperado, d["tipo"], ()))
                self.assertEqual(ligacao.driver_do_cadastro(pid, d), None if pid in SEM_CONSULTA else "razer")
                e = b.estado(i.id)
                self.assertEqual(bool(e.firmware), pid not in SEM_CONSULTA)
                self.assertEqual(bool(hid.envios), pid not in SEM_CONSULTA)
                if "(Wireless)" in d["modelo"] or "(Receiver)" in d["modelo"]:
                    self.assertEqual(i.conexao, Conexao.SEM_FIO)
                if "(Wired)" in d["modelo"]:
                    self.assertEqual(i.conexao, Conexao.COM_FIO)
                lidos += bool(e.firmware)
        self.assertEqual(lidos, 233)


if __name__ == "__main__":
    unittest.main()
