"""Leitura de teclados VIA com um aparelho simulado que recusa gravações."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from PySide6.QtWidgets import QApplication, QLabel
from contrato import Conexao, ErroDispositivo
from periferic import base, ligacao
from periferic.backend import BackendHid
from periferic.dispositivos import suporte
from periferic.drivers import teclado
from ui.biblioteca import Biblioteca
from ui.recursos import SO_LEITURA, motivo

# Tudo o que o aplicativo pode pedir. 0x0e fica de fora: o texto das macros pode ter senhas.
CONSULTAS = {0x01, 0x02, 0x08, 0x0c, 0x11}
KEYCHRON, KBDFANS = 0x34340280, 0x4b427001


class Hid:
    """Teclado QMK. `luz` é o canal de iluminação que o firmware tem."""
    def __init__(self, vidpid=KEYCHRON, *, protocolo=12, firmware=3, camadas=4, macros=16, luz=3,
                 canal=True, bus=1, nome="Keyboard", mudo=False):
        self.vid, self.pid = vidpid >> 16, vidpid & 0xffff
        self.protocolo, self.firmware, self.camadas, self.macros, self.luz = protocolo, firmware, camadas, macros, luz
        self.canal, self.bus, self.nome, self.mudo = canal, bus, nome, mudo
        self.envios, self.fila, self.abertos = [], [], 0

    def enumerate(self):
        colecoes = [(1, 6, b"t"), (1, 2, b"m")] + ([(0xff60, 0x61, b"via")] if self.canal else [])
        return [dict(vendor_id=self.vid, product_id=self.pid, usage_page=p, usage=u, path=c, bus_type=self.bus,
                     product_string=self.nome, interface_number=n, serial_number="", container_id="usb")
                for n, (p, u, c) in enumerate(colecoes)]

    def device(self):
        return self

    def open_path(self, path):
        assert path == b"via", "Só o canal VIA pode ser aberto"
        self.abertos += 1

    def close(self):
        self.abertos -= 1

    def responder(self, d):
        r = bytearray(d)
        if d[0] == 1:
            r[1:3] = self.protocolo.to_bytes(2, "big")
        elif d[0] == 2 and d[1] == 4 and self.protocolo >= 11:
            r[2:6] = self.firmware.to_bytes(4, "big")
        elif d[0] == 0x0c:
            r[1] = self.macros
        elif d[0] == 0x11:
            r[1] = self.camadas
        elif d[0] == 8 and d[1] == self.luz and self.protocolo >= 11:
            r[3] = 120
        else:
            r[0] = 0xff
        return bytes(r)

    def write(self, d):
        assert len(d) == 33 and d[0] == 0
        assert d[1] in CONSULTAS, f"Comando proibido: {d[1]:#04x}"
        self.envios.append(bytes(d[1:]))
        if not self.mudo:
            # A resposta a outro programa pode chegar antes e deve ser ignorada.
            self.fila += [bytes([0x12, 0, 0, 28]).ljust(32, b"\1"), self.responder(d[1:])]
        return 33

    def read(self, tamanho, ms=0):
        return self.fila.pop(0) if self.fila else b""


class Via(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(teclado, "consultar_padrao"))
        self.caps = self.enterContext(patch("periferic.drivers.familias.descritor",
                                            return_value=(0xff60, 0x61, 33, 33, 0)))
        self.enterContext(patch("periferic.backend.raw_input", return_value=[]))
        self.enterContext(patch.object(BackendHid, "_fones_bluetooth", return_value=[]))

    def abrir(self, *a, **k):
        hid = Hid(*a, **k)
        b = BackendHid(hid)
        b.inventario_windows = True
        i, = b.listar(rapido=True)
        self.addCleanup(lambda: self.assertEqual(hid.abertos, 0))
        return hid, b, i

    def test_le_o_que_o_teclado_informa(self):
        for vidpid in KEYCHRON, KBDFANS:
            with self.subTest(vidpid=hex(vidpid)):
                _, b, i = self.abrir(vidpid)
                self.assertEqual((i.driver, i.familia, i.tipo, i.conflitos), ("via", "via", "teclado", ()))
                e = b.estado(i.id)
                self.assertEqual(e.firmware, "3")
                self.assertEqual(e.tecnicos, {"Protocolo do teclado": "VIA 12", "Camadas de teclas": "4",
                                              "Macros na memória": "16"})
                self.assertEqual(e.detectados, {"iluminacao", "memoria"})
                self.assertEqual(suporte(i, e), "🟠 Experimental")

    def test_firmware_sem_numero_e_teclado_sem_luz(self):
        _, b, i = self.abrir(firmware=0, luz=None)
        e = b.estado(i.id)
        self.assertIsNone(e.firmware)
        self.assertEqual(e.detectados, {"memoria"})

    def test_protocolo_antigo_so_recebe_o_que_conhece(self):
        hid, b, i = self.abrir(protocolo=9)
        e = b.estado(i.id)
        self.assertEqual(e.tecnicos["Protocolo do teclado"], "VIA 9")
        self.assertEqual({d[0] for d in hid.envios}, {1, 0x0c, 0x11})
        hid, b, i = self.abrir(protocolo=7)
        self.assertEqual(b.estado(i.id).tecnicos, {"Protocolo do teclado": "VIA 7"})
        self.assertEqual({d[0] for d in hid.envios}, {1})

    def test_perguntas_nao_se_repetem(self):
        hid, b, i = self.abrir()
        primeiro = b.estado(i.id)
        hid.envios.clear()
        segundo = b.estado(i.id)
        self.assertEqual(hid.envios, [])
        self.assertEqual((segundo.tecnicos, segundo.detectados), (primeiro.tecnicos, primeiro.detectados))

    def test_teclado_mudo_avisa_e_e_consultado_de_novo(self):
        hid, b, i = self.abrir(mudo=True)
        e = b.estado(i.id)
        self.assertEqual((e.tecnicos, e.online), ({}, True))
        self.assertIn("VIA", " ".join(e.avisos))
        hid.mudo = False
        self.assertTrue(b.estado(i.id).tecnicos)

    def test_nada_e_enviado_fora_do_canal_confirmado(self):
        for k in dict(canal=False), dict(bus=2):
            hid, b, i = self.abrir(**k)
            self.assertEqual(i.driver, "HarknessU")
            b.estado(i.id)
            self.assertEqual(hid.envios, [])
        self.caps.return_value = (0xff60, 0x61, 65, 65, 0)
        hid, b, i = self.abrir()
        b.estado(i.id)
        self.assertEqual(hid.envios, [])

    def test_canal_qmk_em_modelo_fora_da_base_nao_recebe_nada(self):
        hid, b, i = self.abrir(0xfeed6060)
        b.estado(i.id)
        self.assertEqual((i.driver, hid.envios), ("HarknessU", []))
        # A ficha da biblioteca pode informar a família de um modelo que a base ainda não tem.
        b.definir_fichas({i.id: SimpleNamespace(pid=i.vid_pid, familia="via", leituras={})})
        self.assertEqual(i.driver, "via")
        self.assertTrue(b.estado(i.id).tecnicos)

    def test_somente_leitura(self):
        _, b, i = self.abrir()
        b.permitir_escrita = True
        e = b.estado(i.id)
        self.assertEqual(e.capacidades, set())
        self.assertEqual(motivo(i, e, "iluminacao", None), SO_LEITURA)
        self.assertIn("remapeamento", i.funcoes)
        for ajuste in (lambda: b.definir_cor(i.id, "#ffffff"), lambda: b.cor_teclado(i.id, "#ffffff")):
            with self.assertRaises(ErroDispositivo):
                ajuste()

    def test_ficha_da_biblioteca_mostra_os_dados_lidos(self):
        app = QApplication.instance() or QApplication([])
        _, b, i = self.abrir()
        janela = SimpleNamespace(infos=[i], estados={})
        w = Biblioteca(janela)
        self.addCleanup(w.close)
        w.show()
        linha = next(l for l in w.indice.linhas if l.pid == i.vid_pid)
        w.busca.setText(i.vid_pid)
        app.processEvents()
        w.abrir(w.vitrine.modelo.index(0))
        self.assertIn(linha, w.atual)
        w.variantes.setCurrentIndex(w.atual.index(linha))
        textos = lambda: {x.text() for x in w.ficha.findChildren(QLabel)}
        self.assertNotIn("VIA 12", textos())
        # A leitura chega depois que a ficha já está aberta.
        janela.estados[i.id] = b.estado(i.id)
        w.detalhes()
        self.assertLessEqual({"VIA 12", "Camadas de teclas", "16", "3"}, textos())

    def test_todos_os_teclados_via_da_base(self):
        achados = 0
        for pid, d in base.obter()["dispositivos"].items():
            if d["protocolo"] == "VIA":
                with self.subTest(pid=pid):
                    self.assertEqual(ligacao.driver_do_cadastro(pid, d), "via")
                    _, b, i = self.abrir(int(pid.replace(":", ""), 16))
                    self.assertEqual((i.driver, i.tipo, i.conexao, i.conflitos),
                                     ("via", "teclado", Conexao.COM_FIO, ()))
                    self.assertTrue(b.estado(i.id).tecnicos)
                    achados += 1
        self.assertEqual(achados, 167)


if __name__ == "__main__":
    unittest.main()
