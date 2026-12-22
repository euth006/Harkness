"""Leitura de aparelhos Corsair, ASUS e SteelSeries com simulados que recusam gravações."""
import unittest
from unittest.mock import patch

from contrato import Conexao, ErroDispositivo, EstadoBateria
from periferic import base, ligacao
from periferic.backend import BackendHid
from periferic.drivers import leitura, marcas, teclado
from periferic.drivers.marcas_modelos import ASUS, CORSAIR, STEELSERIES

SEM_CONSULTA = {"1b1c:1b02", "1b1c:1b06", "1b1c:1b07", "1b1c:1b08", "1b1c:1b09",  # Fora do HID.
                "0b05:1ad7", "1038:1726", "1038:172b"}
M65, K70, DARK_CORE, K63 = "1b1c:1b5a", "1b1c:1b13", "1b1c:1b64", "1b1c:1b45"
KATAR, K100, HARPOON, RECEPTOR = "1b1c:1b93", "1b1c:1b7c", "1b1c:1b5e", "1b1c:1b81"
GLADIUS, CHAKRAM_X, IMPACT3, AIMPOINT = "0b05:1845", "0b05:1a1a", "0b05:1a88", "0b05:1a68"
RIVAL, RIVAL310, RIVAL600 = "1038:1384", "1038:1720", "1038:1724"


def grande(n):
    return n.to_bytes(2, "little")


class Hid:
    """Aparelho com um canal próprio da marca. `dados` muda o que ele responde."""
    def __init__(self, pid, tipo, *, bus=1, canais=1, mudo=False, antigo=False, interferencia=(), **dados):
        self.pid, self.tipo, self.bus, self.canais, self.mudo, self.antigo = pid, tipo, bus, canais, mudo, antigo
        self.interferencia, self.dados = list(interferencia), dados
        self.envios, self.fila, self.abertos, self.feature = [], [], 0, None
        self.bragi = CORSAIR.get(pid, ("",))[0] == "bragi"
        self.tamanho = 1024 if pid == K100 else 32 if STEELSERIES.get(pid) == 1 else 64

    def enumerate(self):
        pagina = {"1b1c": 0xff42 if self.bragi else 0xffc2, "0b05": 0xff01, "1038": 0xffc0}[self.pid[:4]]
        interface = 0 if self.pid[:4] == "1038" else 1
        usos = [(1, 6 if self.tipo == "teclado" else 2, b"t", 1 - interface)]
        usos += [(pagina, 1, b"m%d" % n, interface) for n in range(self.canais)]
        return [dict(vendor_id=int(self.pid[:4], 16), product_id=int(self.pid[5:], 16), usage_page=p, usage=u, path=c,
                     bus_type=self.bus, product_string="Aparelho Wireless" if self.pid[:4] == "1b1c" else "Aparelho", interface_number=n, serial_number="",
                     container_id="usb") for p, u, c, n in usos]

    def descritor(self, path):
        if path == b"t":
            return 1, 2, 8, 0, 0
        return 0xff00, 1, self.tamanho + 1, self.tamanho + 1, 65 if self.antigo else 0

    def device(self):
        return self

    def open_path(self, path):
        assert path == b"m0", "Coleção errada"
        self.abertos += 1

    def close(self):
        self.abertos -= 1

    def write(self, d):
        d = bytes(d)
        assert len(d) == self.tamanho + 1 and d[0] == 0, "Tamanho errado"
        self.envios.append(d[1:])
        r = {"1b1c": self.corsair, "0b05": self.asus, "1038": self.steelseries}[self.pid[:4]](d[1:])
        if not self.mudo and not self.antigo:
            self.fila += [*self.interferencia, r]
        return len(d)

    def read(self, tamanho, ms=0):
        assert tamanho == self.tamanho
        return list(self.fila.pop(0)) if self.fila else []

    def send_feature_report(self, d):
        assert self.antigo and len(d) == 65
        self.feature = self.corsair(bytes(d)[1:])
        return 65

    def get_feature_report(self, numero, tamanho):
        assert (numero, tamanho) == (0, 65)
        return list(b"\0" + self.feature)

    def corsair(self, p):
        if self.bragi:
            filho, prop = p[0] & 7, p[2]
            assert p[0] & 0xf8 == 8 and p[1] == 2 and not any(p[3:]), f"Comando proibido: {p[:4].hex()}"
            pid = self.dados.get("produto", int(self.pid[5:], 16) if not filho else 0x1b80)
            valores = {0x12: grande(pid), 0x13: bytes([5, 6, 18]), 0x01: b"\x04", 0x02: grande(500),
                       0x0f: grande(self.dados.get("nivel", 730)), 0x10: bytes([self.dados.get("carga", 2)]),
                       0x21: grande(1600), 0x36: bytes([self.dados.get("filhos", 2)])}
            v = None if prop in self.dados.get("recusa", ()) else valores.get(prop)
            return (bytes([filho, 2, 0 if v else 5]) + (v or b"")).ljust(self.tamanho, b"\0")
        assert p[0] == 0x0e, f"Comando proibido: {p[:4].hex()}"
        if p[1] == 1:
            r = p[:2] + bytes(6) + grande(0x0324) + grande(0x0118) + grande(0x1b1c) + grande(
                int(self.pid[5:], 16)) + bytes([self.dados.get("taxa", 2)])
        elif p[1] == 0x50:
            r = p[:2] + bytes([0, 0, self.dados.get("nivel", 3), self.dados.get("carga", 1)])
        elif p[1:4] == b"\x13\x02\x01":
            r = p[:4] + b"\x03"
        else:
            assert p[1:4] == b"\x13\xd3\x01", f"Pergunta desconhecida: {p[:4].hex()}"
            r = p[:4] + b"\0" + grande(1600) + grande(1600)
        return r.ljust(64, b"\0")

    def asus(self, p):
        assert p[0] == 0x12 and p[1] in (0, 4), f"Comando proibido: {p[:4].hex()}"
        if self.dados.get("dormindo"):
            return b"\xff\xaa".ljust(64, b"\0")
        dpis, _, dobro, eixos, novo = ASUS[self.pid]
        r = bytearray(64)
        r[:3] = p[:3]
        if p[1] == 0:
            r[4:8] = b"0302" if self.dados.get("texto") else bytes([7, 2, 1, 0])
            r[11] = self.dados.get("estagio", 2)
            r[13:17] = bytes([9, 8, 4, 5])
        elif p[2] == 2:
            assert eixos
            r[4:20] = b"".join(grande(n) * 2 for n in (7, 15, 31, 63))
        else:
            r[4:4 + 2 * dpis] = b"".join(map(grande, (7, 15, 31, 63)[:dpis]))
            r[4 + 2 * dpis] = self.dados.get("taxa", 3)
        return bytes(r)

    def steelseries(self, p):
        permitidos = {1: (0x10,), 2: (0x90, 0x92), 3: (0x10,)}[STEELSERIES[self.pid]]
        assert p[0] in permitidos and not any(p[1:]), f"Comando proibido: {p[:4].hex()}"
        if p[0] == 0x92:
            return bytes([0, self.dados.get("estagio", 2), 7, 0, 15, 0]).ljust(64, b"\0")
        return bytes([4, 1]).ljust(self.tamanho, b"\0")


class Marcas(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(teclado, "consultar_padrao"))
        self.enterContext(patch("periferic.backend.raw_input", return_value=[]))
        self.enterContext(patch.object(BackendHid, "_fones_bluetooth", return_value=[]))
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

    def ler(self, pid, **k):
        hid, b, i = self.abrir(pid, **k)
        return hid, i, b.estado(i.id)

    # Corsair

    def test_corsair_mouse_com_fio(self):
        hid, i, e = self.ler(M65)
        self.assertEqual((i.driver, i.familia, i.tipo, i.conexao), ("corsair", "corsair", "mouse", Conexao.COM_FIO))
        self.assertEqual((e.firmware, e.dpi, e.polling_hz, e.bateria_percent), ("3.24", 1600, 500, None))
        self.assertEqual(e.detectados, {"dpi", "polling"})
        self.assertNotIn(0x50, {p[1] for p in hid.envios})

    def test_corsair_teclado_nao_pergunta_dpi(self):
        hid, _, e = self.ler(K70)
        self.assertEqual((e.firmware, e.dpi), ("3.24", None))
        self.assertEqual({p[1] for p in hid.envios}, {1})

    def test_corsair_antigo_responde_por_outro_relatorio(self):
        self.enterContext(patch.object(leitura, "PRAZO", .001))
        _, _, e = self.ler(K70, antigo=True)
        self.assertEqual(e.firmware, "3.24")

    def test_corsair_bateria_em_faixas_e_estimativa(self):
        _, i, e = self.ler(DARK_CORE)
        self.assertEqual((i.conexao, e.bateria_percent, e.bateria_estado),
                         (Conexao.SEM_FIO, 50, EstadoBateria.DESCARREGANDO))
        self.assertIn("estimada", e.fonte_bateria)
        _, i, e = self.ler(K63, carga=2, nivel=2)
        self.assertEqual((i.conexao, e.bateria_percent, e.bateria_estado),
                         (Conexao.COM_FIO, 30, EstadoBateria.CARREGANDO))

    def test_corsair_faixa_zero_e_aparelho_desligado(self):
        _, _, e = self.ler(DARK_CORE, nivel=0)
        self.assertEqual((e.online, e.bateria_percent), (False, None))

    def test_bragi(self):
        for pid in KATAR, K100:
            _, i, e = self.ler(pid)
            self.assertEqual((e.firmware, e.polling_hz, e.dpi), ("5.6.18", 1000, 1600 if i.tipo == "mouse" else None))
            self.assertIn("iluminacao", e.detectados)
            self.assertIsNone(e.bateria_percent)

    def test_bragi_bateria(self):
        _, _, e = self.ler(HARPOON, carga=1)
        self.assertEqual((e.bateria_percent, e.bateria_estado), (73, EstadoBateria.CARREGANDO))
        self.assertNotIn("estimada", e.fonte_bateria)

    def test_bragi_receptor_pergunta_ao_aparelho_pareado(self):
        hid, i, e = self.ler(RECEPTOR)
        self.assertEqual((i.conexao, e.bateria_percent, e.dpi), (Conexao.SEM_FIO, 73, 1600))
        self.assertEqual([p[0] for p in hid.envios][:2], [8, 9])
        hid, _, e = self.ler(RECEPTOR, filhos=0)
        self.assertEqual((e.online, len(hid.envios)), (False, 1))

    def test_bragi_no_modo_do_aparelho_pode_recusar(self):
        _, _, e = self.ler(KATAR, recusa=(0x21, 0x01))
        self.assertEqual((e.online, e.dpi, e.polling_hz, e.firmware), (True, None, None, "5.6.18"))

    def test_bragi_descarta_resposta_de_outro_programa(self):
        _, _, e = self.ler(KATAR, produto=0x1111)
        self.assertEqual((e.firmware, e.dpi), (None, None))
        self.assertTrue(e.avisos)
        hid, b, i = self.abrir(KATAR)
        original = hid.corsair

        def intruso(p):
            hid.dados["produto"] = 0x1111  # Muda depois da primeira conferência.
            return original(p) if hid.dados.pop("inicio", None) is None else r_inicial
        r_inicial = original(bytes([8, 2, 0x12]).ljust(64, b"\0"))
        hid.dados["inicio"] = True
        hid.corsair = intruso
        e = b.estado(i.id)
        self.assertGreater(len(hid.envios), 3)
        self.assertEqual((e.firmware, e.dpi), (None, None))

    def test_aviso_do_aparelho_nao_vira_resposta(self):
        _, _, e = self.ler(KATAR, interferencia=[bytes([0, 1, 0x36, 9]).ljust(64, b"\0")])
        self.assertEqual((e.firmware, e.dpi), ("5.6.18", 1600))

    # ASUS

    def test_asus_com_fio(self):
        _, i, e = self.ler(GLADIUS, texto=True)
        self.assertEqual((i.driver, i.tipo, i.conexao), ("asus", "mouse", Conexao.COM_FIO))
        self.assertEqual((e.firmware, e.dpi, e.polling_hz), ("0302", 800, 1000))
        self.assertEqual((e.dpi_estagios, e.estagio_ativo), ([400, 800], 2))

    def test_asus_passo_dobrado_e_eixos_separados(self):
        hid, i, e = self.ler(CHAKRAM_X)
        self.assertEqual((i.conexao, e.dpi, e.firmware), (Conexao.SEM_FIO, 1600, "5.04.08"))
        self.assertEqual({p[:3] for p in hid.envios}, {b"\x12\0\0", b"\x12\4\0", b"\x12\4\2"})

    def test_asus_firmware_do_receptor_fica_em_outra_posicao(self):
        self.assertEqual(self.ler("0b05:18e5")[2].firmware, "4.08.09")
        self.assertEqual(self.ler("0b05:1977")[2].firmware, "1.02.07")

    def test_asus_formato_novo(self):
        _, _, e = self.ler(IMPACT3)
        self.assertEqual((e.dpi, e.polling_hz), (800, 1000))

    def test_asus_valores_impossiveis_ficam_vazios(self):
        _, _, e = self.ler(IMPACT3, taxa=7, estagio=9)
        self.assertEqual((e.dpi, e.polling_hz, e.estagio_ativo), (None, None, None))

    def test_asus_dormindo(self):
        hid, b, i = self.abrir(AIMPOINT, dormindo=True)
        self.assertFalse(b.estado(i.id).online)
        hid.dados = {}
        self.assertEqual(b.estado(i.id).dpi, 800)

    # SteelSeries

    def test_steelseries(self):
        for pid, dpi in (RIVAL, None), (RIVAL310, 1600), (RIVAL600, None):
            _, i, e = self.ler(pid)
            self.assertEqual((i.driver, i.tipo, e.firmware, e.dpi), ("steelseries", "mouse", "1.4", dpi))

    def test_steelseries_estagio_invalido(self):
        self.assertIsNone(self.ler(RIVAL310, estagio=7)[2].dpi)

    def test_steelseries_sem_eco_exige_resposta_unica(self):
        # O aparelho não repete a pergunta, então um relatório solto não pode virar a versão.
        _, _, e = self.ler(RIVAL, interferencia=[bytes([9, 9]).ljust(32, b"\0")])
        self.assertIsNone(e.firmware)

    # Todas

    def test_leitura_recente_e_reaproveitada(self):
        hid, b, i = self.abrir(HARPOON)
        b.estado(i.id)
        total = len(hid.envios)
        self.assertEqual(b.estado(i.id).bateria_percent, 73)
        self.assertEqual(len(hid.envios), total)
        hid.dados["nivel"] = 500
        self.relogio[0] += 11
        self.assertEqual(b.estado(i.id).bateria_percent, 50)

    def test_nada_e_enviado_por_bluetooth_ou_com_canal_duvidoso(self):
        for pid in M65, KATAR, GLADIUS, RIVAL:
            for k in dict(bus=2), dict(canais=0), dict(canais=2):
                with self.subTest(pid=pid, **k):
                    hid, _, e = self.ler(pid, **k)
                    self.assertEqual(hid.envios, [])

    def test_aparelho_mudo_nao_inventa_valores(self):
        self.enterContext(patch.object(leitura, "PRAZO", .001))
        for pid in M65, KATAR, GLADIUS, RIVAL:
            _, _, e = self.ler(pid, mudo=True)
            self.assertEqual((e.firmware, e.dpi, e.polling_hz, e.bateria_percent), (None,) * 4)
            self.assertTrue(e.avisos)

    def test_somente_leitura(self):
        for pid in M65, KATAR, GLADIUS, RIVAL310:
            _, b, i = self.abrir(pid)
            b.permitir_escrita = True
            self.assertLessEqual(b.estado(i.id).capacidades, {"bateria"})
            for ajuste in (lambda: b.definir_dpi(i.id, 800), lambda: b.definir_polling(i.id, 500),
                           lambda: b.definir_cor(i.id, "#ffffff")):
                with self.assertRaises(ErroDispositivo):
                    ajuste()

    def test_todos_os_aparelhos_da_base(self):
        lidos = 0
        for pid, d in self.db.items():
            familia = ligacao.familia_do_cadastro(pid, d)
            if familia not in ("corsair", "asus", "steelseries"):
                continue
            with self.subTest(pid=pid, modelo=d["modelo"]):
                esperado = None if pid in SEM_CONSULTA else familia
                self.assertEqual(ligacao.driver_do_cadastro(pid, d), esperado)
                hid, b, i = self.abrir(pid)
                self.assertEqual((i.driver, i.tipo, i.conflitos), (esperado or "HarknessU", d["tipo"], ()))
                e = b.estado(i.id)
                self.assertEqual(bool(hid.envios), bool(esperado))
                self.assertEqual(bool(e.firmware or e.dpi), bool(esperado))
                lidos += bool(esperado)
        self.assertEqual(lidos, 127)


if __name__ == "__main__":
    unittest.main()
