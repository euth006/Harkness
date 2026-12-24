"""Leitura de Logitech por cabo, Bluetooth e receptor, com um aparelho simulado que recusa gravações."""
import unittest
from unittest.mock import patch

from contrato import Conexao, ErroDispositivo, EstadoBateria
from periferic.backend import BackendHid
from periferic.drivers import logitech, teclado
from ui.recursos import SO_LEITURA, motivo

# Funções de consulta permitidas em cada recurso HID++ 2.0.
CONSULTAS = {0: {0, 1}, 3: {0, 1}, 0x1000: {0}, 0x1001: {0}, 0x1004: {0, 1}, 0x2201: {1, 2}, 0x2202: {5},
             0x8060: {1}, 0x8061: {2}, 0x1f20: {0}}


class Aparelho:
    """Responde como um periférico HID++. `recursos` associa recurso e função à resposta."""
    def __init__(self, recursos=None, wpid=0, tipo=2, nome="", online=True, registros=None):
        self.recursos = {0: {}, **(recursos or {})}
        self.ordem = list(self.recursos)
        self.wpid, self.tipo, self.nome, self.online = wpid, tipo, nome, online
        self.registros = registros

    def responder(self, n, d):
        if not self.online:
            return "curto", bytes([0x10, n, 0x8f, d[2], d[3], 9, 0])
        if self.registros is not None:
            if d[0] == 0x10 and d[2] == 0x81 and d[3] in self.registros:
                return "curto", bytes([0x10, n, *d[2:4], *self.registros[d[3]]]).ljust(7, b"\0")
            return "curto", bytes([0x10, n, 0x8f, d[2], d[3], 1, 0])
        assert d[0] == 0x11, "Um HID++ 2.0 só recebe relatórios longos"
        recurso, funcao = self.ordem[d[2]], d[3] >> 4
        assert funcao in CONSULTAS[recurso], f"Gravação proibida: {recurso:04x}/{funcao}"
        if recurso == 0 and funcao == 0:
            alvo = int.from_bytes(d[4:6], "big")
            r = bytes([self.ordem.index(alvo) if alvo in self.recursos else 0])
        elif recurso == 0:
            r = bytes([4, 5, d[6]])
        else:
            r = bytes(self.recursos[recurso][funcao])
        return "longo", (d[:4] + r).ljust(20, b"\0")


class NoCabo:
    """Mouse HID++ 1.0 no cabo: posição 0, pedidos curtos e só leituras de registro."""
    def __init__(self, registros, longos=None):
        self.registros, self.longos = registros, longos or {}

    def responder(self, n, d):
        assert len(d) == 7 and d[0] == 0x10 and d[1] == 0 and d[2] in (0x81, 0x83), f"Só leitura: {d.hex()}"
        r = (self.longos if d[2] == 0x83 else self.registros).get(d[3])
        r = r.get(d[4]) if isinstance(r, dict) else r
        if r is None:
            return "curto", bytes([0x10, 0, 0x8f, d[2], d[3], 2, 0])
        if d[2] == 0x83:
            return "longo", (b"\x11" + d[1:4] + bytes(r)).ljust(20, b"\0")
        return "curto", (d[:4] + bytes(r)).ljust(7, b"\0")


class Hid:
    """Coleções curta e longa separadas, como o Windows mostra."""
    def __init__(self, pid, aparelhos, *, receptor=True, bolt=False, vagas=6, nome="USB Receiver", bus=1, headset=False):
        self.pid, self.aparelhos, self.bolt, self.vagas, self.nome, self.bus = pid, aparelhos, bolt, vagas, nome, bus
        self.receptor, self.envios, self.filas, self.abertos = receptor, [], {}, 0
        self.colecoes = [(1, 6, b"t"), (1, 2, b"m"), (0xff00, 1, b"curto"), (0xff00, 2, b"longo")]
        if bus == 2:
            self.colecoes = [(1, 2, b"m"), (0xff43, 0x202, b"longo")]
        elif headset:
            self.colecoes = [(0x0c, 1, b"midia"), (0xff43, 0x202, b"longo")]
        elif not receptor:
            self.colecoes = self.colecoes[1:]

    def enumerate(self):
        return [dict(vendor_id=0x046d, product_id=self.pid, usage_page=p, usage=u, path=c, bus_type=self.bus,
                     product_string=self.nome, interface_number=n, serial_number="", container_id="usb")
                for n, (p, u, c) in enumerate(self.colecoes)]

    def device(self):
        return Canal(self)

    def tratar(self, d):
        self.envios.append(d)
        n = d[1]
        if not self.receptor:
            tubo, r = self.aparelhos[1].responder(d[1] if isinstance(self.aparelhos[1], NoCabo) else 0xff, d)
            return tubo, (r[:1] + b"\0" + r[2:] if self.bus == 2 else r)
        if n != 0xff:
            if n not in self.aparelhos:
                return "curto", bytes([0x10, n, 0x8f, d[2], d[3], 8, 0])
            return self.aparelhos[n].responder(n, d)
        assert d[0] == 0x10 and d[2] in (0x81, 0x83), "O receptor só pode ser lido"
        sub = d[4]
        r = None
        if d[2:4] == b"\x83\xb5":
            if sub == 3 and not self.bolt:
                r = bytes([3, 1, 2, 3, 4, 0, self.vagas])
            base, nomes = (0x51, 0x61) if self.bolt else (0x20, 0x40)
            a = self.aparelhos.get(sub-base+1) if base <= sub < base+6 else None
            if a:
                w = a.wpid.to_bytes(2, "big")
                r = (bytes([sub, a.tipo, w[1], w[0]]) if self.bolt else bytes([sub, 0, 8, *w, 0, 0, a.tipo]))
            a = self.aparelhos.get(sub-nomes+1) if nomes <= sub < nomes+6 else None
            if a:
                t = a.nome.encode()
                r = bytes([sub, 1, len(t), *t] if self.bolt else [sub, len(t), *t])
        if r is None:
            return "curto", bytes([0x10, 0xff, 0x8f, d[2], d[3], 3, 0])
        return "longo", (d[:4] + r).ljust(20, b"\0")


class Canal:
    def __init__(self, hid):
        self.hid = hid

    def open_path(self, path):
        self.path = path.decode()
        self.hid.abertos += 1
        self.hid.filas[self.path] = []

    def close(self):
        self.hid.abertos -= 1

    def write(self, d):
        assert self.path in ("curto", "longo") and len(d) == {0x10: 7, 0x11: 20}[d[0]]
        assert (self.path == "curto") == (d[0] == 0x10), "Relatório enviado pela coleção errada"
        tubo, r = self.hid.tratar(bytes(d))
        # Um aviso de outro aparelho chega antes da resposta e deve ser ignorado.
        self.hid.filas.setdefault("curto", []).append(bytes([0x10, 5, 0x41, 4, 0, 0, 0]))
        self.hid.filas.setdefault(tubo, []).append(r)
        return len(d)

    def read(self, tamanho, ms=0):
        fila = self.hid.filas.get(self.path, [])
        return fila.pop(0) if fila else b""


G305 = {3: {0: [1], 1: [0, *b"MPM", 0x15, 1, 0, 8]}, 0x1000: {0: [70, 60, 0]},
        0x2201: {1: [0, 0, 200, 0xe0, 50, 0x2e, 0xe0], 2: [0, 3, 0x20, 3, 0x20]}, 0x8060: {1: [1]}, 0x8100: {}}
G502X = {0x1004: {0: [0, 2], 1: [88, 8, 1]}, 0x2202: {5: [0, 6, 0x40, 3, 0x20]}, 0x8061: {2: [4]},
         0x8071: {}, 0x8081: {}}
TECLADO = {0x1001: {0: [0x0f, 0x3c, 0x80]}, 0x1982: {}}


class Logitech(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(teclado, "consultar_padrao"))

    def abrir(self, *a, **k):
        hid = Hid(*a, **k)
        backend = BackendHid(hid)
        backend.inventario_windows = True
        self.enterContext(patch("periferic.backend.raw_input", return_value=[]))
        self.enterContext(patch.object(BackendHid, "_fones_bluetooth", return_value=[]))
        infos = backend.listar(rapido=True)
        self.addCleanup(lambda: self.assertEqual(hid.abertos, 0))
        return hid, backend, infos

    def test_receptor_vira_o_mouse_ligado_nele(self):
        hid, b, (i,) = self.abrir(0xc53f, {1: Aparelho(G305, 0x4074, 2, "G305")}, vagas=1)
        self.assertEqual((i.vid_pid, i.tipo, i.conexao, i.numero), ("046d:4074", "mouse", Conexao.SEM_FIO, 1))
        self.assertIn("G305", i.nome)
        self.assertEqual((i.familia, i.driver), ("hidpp20", "logitech"))
        self.assertEqual(i.id, "046d:c53f")
        e = b.estado(i.id)
        self.assertEqual((e.bateria_percent, e.bateria_estado), (70, EstadoBateria.DESCARREGANDO))
        self.assertEqual((e.dpi, e.dpi_opcoes[-1], e.polling_hz), (800, 12000, 1000))
        self.assertEqual(e.firmware, "MPM 15.01 B0008")
        self.assertEqual(e.detectados, {"dpi", "polling", "memoria"})

    def test_dois_aparelhos_no_mesmo_receptor(self):
        hid, b, infos = self.abrir(0xc52b, {1: Aparelho(G305, 0x4074, 2, "G305"),
                                            3: Aparelho(TECLADO, 0x4099 ^ 0x1ff, 1, "K800")})
        por_tipo = {i.tipo: i for i in infos}
        self.assertEqual(set(por_tipo), {"mouse", "teclado"})
        self.assertEqual(len({i.id for i in infos}), 2)
        # O item que já existia para o receptor conserva o identificador e os ajustes salvos.
        self.assertEqual(por_tipo["teclado"].id, "046d:c52b")
        self.assertEqual(b.estado(por_tipo["mouse"].id).bateria_percent, 70)
        e = b.estado(por_tipo["teclado"].id)
        self.assertEqual((e.bateria_mv, e.bateria_estado), (3900, EstadoBateria.CARREGANDO))
        self.assertTrue(60 < e.bateria_percent < 70)
        self.assertIn("estimada", e.fonte_bateria)
        self.assertEqual({i.id for i in b.listar(rapido=True)}, {i.id for i in infos})

    def test_bolt(self):
        _, b, (i,) = self.abrir(0xc548, {2: Aparelho(G502X, 0x4082, 2, "MX Master 3")}, bolt=True)
        self.assertEqual((i.vid_pid, i.numero), ("046d:4082", 2))
        e = b.estado(i.id)
        self.assertEqual((e.bateria_percent, e.bateria_estado, e.dpi, e.polling_hz),
                         (88, EstadoBateria.CARREGANDO, 1600, 2000))
        self.assertIn("iluminacao", e.detectados)

    def test_aparelho_dormindo(self):
        a = Aparelho(G305, 0x4074, 2, "G305", online=False)
        _, b, (i,) = self.abrir(0xc53f, {1: a}, vagas=1)
        e = b.estado(i.id)
        self.assertFalse(e.online)
        self.assertIsNone(e.bateria_percent)
        a.online = True
        self.assertTrue(b.estado(i.id).online)
        self.assertEqual(b.estado(i.id).bateria_percent, 70)

    def test_modelo_antigo_por_registro(self):
        a = Aparelho(wpid=0x101b, tipo=2, nome="M705", registros={0x0d: [45, 0, 0x30]})
        _, b, (i,) = self.abrir(0xc52b, {1: a})
        self.assertEqual(i.familia, "hidpp10")
        e = b.estado(i.id)
        self.assertEqual((e.bateria_percent, e.bateria_estado), (45, EstadoBateria.DESCARREGANDO))

    def test_receptor_vazio_ou_mudo_continua_na_lista(self):
        for aparelhos, colecoes in (({}, None), ({1: Aparelho(G305, 0x4074)}, 3)):
            hid = Hid(0xc52b, aparelhos)
            hid.colecoes = hid.colecoes[:colecoes]
            b = BackendHid(hid)
            i, = b.listar()
            self.assertEqual((i.vid_pid, i.numero), ("046d:c52b", 0))

    def test_por_cabo_e_bluetooth(self):
        for k, conexao in (dict(bus=1), Conexao.COM_FIO), (dict(bus=2), Conexao.BLUETOOTH):
            _, b, (i,) = self.abrir(0xc099 if conexao == Conexao.COM_FIO else 0xb034, {1: Aparelho(G502X)},
                                    receptor=False, nome="Logitech novo", **k)
            self.assertEqual((i.driver, i.conexao), ("logitech", conexao))
            e = b.estado(i.id)
            self.assertEqual((e.bateria_percent, e.dpi), (88, 1600))

    def test_mouse_sem_fio_ligado_no_cabo(self):
        """O nome diz "Wireless", mas no rádio só aparece o código do receptor."""
        from periferic import base
        achados = 0
        for pid, d in base.obter()["dispositivos"].items():
            if pid.startswith(("046d:c0", "046d:c3")) and d["protocolo"] == "hidpp20" and "wireless" in d["modelo"].casefold():
                with self.subTest(pid=pid):
                    _, b, (i,) = self.abrir(int(pid[5:], 16), {1: Aparelho(G502X)}, receptor=False, nome=d["modelo"])
                    self.assertEqual((i.driver, i.conexao), ("logitech", Conexao.COM_FIO))
                    e = b.estado(i.id)
                    self.assertEqual((e.bateria_percent, e.dpi), (88, 1600))
                    achados += 1
        self.assertGreaterEqual(achados, 5)

    def test_nome_wireless_sozinho_nao_prova_o_cabo(self):
        from periferic import conexoes
        for pid in ("046d:0ab5", "046d:c539", "046d:c0ff", "03f0:098d"):
            itens = [dict(product_string="Wireless Device", bus_type=1, path=b"x")]
            self.assertEqual(conexoes.transporte(pid, itens), Conexao.DESCONHECIDA, pid)

    def antigo(self, pid, *registros, nome="Gaming Mouse"):
        hid, b, (i,) = self.abrir(pid, {1: NoCabo(*registros)}, receptor=False, nome=nome)
        self.assertEqual((i.tipo, i.conflitos, i.conexao), ("mouse", (), Conexao.COM_FIO))
        return hid, b, i, b.estado(i.id)

    def test_mouses_antigos_no_cabo(self):
        versao = {0xf1: {1: [0, 0x17, 0x05], 2: [0, 0, 0x25]}}
        for pid, curtos, longos, dpi in (
                (0xc068, {}, {0x63: [34, 0, 40, 0]}, 800), (0xc06b, {}, {0x63: [242, 0, 242, 0]}, 5700),
                (0xc24e, {}, {0x63: [164, 0, 164, 0]}, 8200), (0xc07c, {}, {0x63: [16, 0, 16, 0]}, 800),
                (0xc049, {}, {0x63: [0x82, 0, 0x82, 0]}, 1600), (0xc048, {0x63: [0x81, 0]}, {}, 400)):
            for ms, hz in (1, 1000), (2, 500), (8, 125):
                with self.subTest(pid=hex(pid), ms=ms):
                    _, _, _, e = self.antigo(pid, {**versao, 0x64: [ms], **curtos}, longos)
                    self.assertEqual((e.dpi, e.polling_hz, e.firmware, e.online), (dpi, hz, "17.05 B0025", True))
                    self.assertFalse({"dpi", "polling"} & e.capacidades)
                    self.assertLessEqual({"dpi", "polling"}, e.detectados)

    def test_mouse_antigo_nao_inventa_valor(self):
        for pid, longos in ((0xc068, {0x63: [0, 0]}), (0xc068, {0x63: [0, 1]}), (0xc049, {0x63: [9, 0]}), (0xc068, {})):
            with self.subTest(pid=hex(pid), longos=longos):
                _, _, _, e = self.antigo(pid, {0x64: [0]}, longos)
                self.assertEqual((e.dpi, e.polling_hz, e.firmware, e.bateria_percent), (None, None, None, None))
        # Sem tabela confirmada na fonte, o DPI nem é perguntado.
        for pid in 0xc041, 0xc066, 0xc249:
            hid, _, _, e = self.antigo(pid, {0x64: [1]}, {0x63: [34, 0]})
            self.assertEqual((e.dpi, e.polling_hz), (None, 1000))
            self.assertFalse([d for d in hid.envios if d[3] == 0x63])

    def test_g700_no_cabo_mostra_a_bateria(self):
        _, _, _, e = self.antigo(0xc07c, {0x0d: [64, 0, 0x50]}, {})
        self.assertEqual((e.bateria_percent, e.bateria_estado), (64, EstadoBateria.CARREGANDO))
        hid, _, _, _ = self.antigo(0xc068, {0x0d: [64, 0, 0x50]}, {})
        self.assertFalse([d for d in hid.envios if d[3] == 0x0d])

    def test_mouse_antigo_mudo_para_na_primeira_pergunta(self):
        with patch.object(NoCabo, "responder", lambda self, n, d: ("curto", b"")):
            hid, _, _, e = self.antigo(0xc068, {}, {})
        self.assertEqual((len(hid.envios), e.online, e.dpi), (1, True, None))

    def fone(self, recursos, pid=0x0ab5, nome="G733 Gaming Headset"):
        a = Aparelho(recursos)
        h, b, (i,) = self.abrir(pid, {1: a}, receptor=False, nome=nome, headset=True)
        self.assertEqual(i.tipo, "headset")
        return a, h, b, i

    def test_headset_mostra_firmware_e_bateria(self):
        versao = {3: {0: [1], 1: [0, *b"U1 ", 0x36, 0x12, 0, 0x25]}}
        for mv, sinais, nivel, situacao in ((3811, 1, 50, EstadoBateria.DESCARREGANDO), (4186, 3, 100, EstadoBateria.CARREGANDO)):
            _, _, b, i = self.fone({**versao, 0x1f20: {0: [*mv.to_bytes(2, "big"), sinais]}})
            e = b.estado(i.id)
            self.assertEqual((e.firmware, e.bateria_percent, e.bateria_estado, e.bateria_mv), ("U1 36.12 B0025", nivel, situacao, mv))
            self.assertIn("estimada", e.fonte_bateria)
            self.assertTrue(e.online)

    def test_headset_com_fio_so_mostra_firmware(self):
        _, _, b, i = self.fone({3: {0: [1], 1: [0, *b"U1 ", 1, 2, 0, 3]}}, 0x0a89, "G635 Gaming Headset")
        e = b.estado(i.id)
        self.assertEqual((e.firmware, e.bateria_percent, e.online), ("U1 01.02 B0003", None, True))

    def test_headset_desligado_volta_quando_liga(self):
        a, _, b, i = self.fone({0x1f20: {0: [0x0e, 0xe3, 1]}})
        ligado, recusa = a.responder, lambda n, d: ("longo", bytes([0x11, n, 0xff, d[2], d[3], 5]).ljust(20, b"\0"))
        a.responder = lambda n, d: ligado(n, d) if d[2] == 0 else recusa(n, d)
        e = b.estado(i.id)
        self.assertEqual((e.online, e.bateria_percent), (False, None))
        self.assertTrue(any("desligado" in x for x in e.avisos))
        a.responder = ligado
        self.assertEqual(b.estado(i.id).bateria_percent, 50)

    def test_headset_sem_leitura_valida_nao_inventa_nivel(self):
        for r in ([0x0e, 0xe3, 0], [0, 0, 1], [0xff, 0xff, 1]):
            _, _, b, i = self.fone({0x1f20: {0: r}})
            self.assertIsNone(b.estado(i.id).bateria_percent)

    def test_headset_desconhecido_nao_recebe_consulta(self):
        _, h, b, i = self.fone({0x1f20: {0: [0x0e, 0xe3, 1]}}, 0x0ac4, "G535 Wireless Gaming Headset")
        b.estado(i.id)
        self.assertEqual(h.envios, [])

    def test_perguntas_fixas_nao_se_repetem(self):
        hid, b, (i,) = self.abrir(0xc53f, {1: Aparelho(G305, 0x4074, 2, "G305")}, vagas=1)
        b.estado(i.id)
        hid.envios.clear()
        b.estado(i.id)
        self.assertLessEqual(len(hid.envios), 4)

    def test_so_leitura_nos_modelos_novos(self):
        _, b, (i,) = self.abrir(0xc53f, {1: Aparelho(G305, 0x4074, 2, "G305")}, vagas=1)
        b.permitir_escrita = True
        e = b.estado(i.id)
        self.assertEqual(e.capacidades, {"bateria"})
        self.assertEqual(motivo(i, e, "dpi", None), SO_LEITURA)
        for ajuste in (lambda: b.definir_dpi(i.id, 800), lambda: b.definir_polling(i.id, 500),
                       lambda: b.definir_cor(i.id, "#ffffff")):
            with self.assertRaises(ErroDispositivo):
                ajuste()

    def test_toda_a_base_sem_fio_e_encontrada_pelo_receptor(self):
        from periferic import base
        achados = 0
        for pid, d in base.obter()["dispositivos"].items():
            wpid = int(pid[5:], 16)
            if pid.startswith("046d:") and 0x1000 <= wpid < 0x5000:
                b = BackendHid(Hid(0xc52b, {1: Aparelho({}, wpid, 2, "Outro")}))
                i, = b.listar()
                self.assertEqual((i.vid_pid, i.tipo, i.conflitos), (pid, d["tipo"], ()))
                self.assertEqual(i.familia, d["protocolo"])
                achados += 1
        self.assertEqual(achados, 37)

    def test_lista_de_receptores(self):
        self.assertIn(0xc548, logitech.RECEPTORES)
        self.assertNotIn(0xc08b, logitech.RECEPTORES)
