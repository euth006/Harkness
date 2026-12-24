import unittest
from unittest.mock import Mock, patch

from contrato import ErroDispositivo
from periferic.backend import BackendHid
from periferic.drivers import logitech_g203, x68


class Mouse:
    def __init__(self, rgb=0x8071):
        self.indices = {0x2201: 9, 3: 4, rgb: 13}
        self.dpi = 800
        self.envios = []
        self.ignorar = False
        self.ms = 2

    def open_path(self, path):
        self.path = path

    def close(self):
        pass

    def write(self, data):
        self.envios.append(data)
        return len(data)

    def read(self, size, ms):
        d = self.envios[-1]
        i, op = d[2], d[3] >> 4
        if not i:
            r = bytes([self.indices.get(int.from_bytes(d[4:6], "big"), 0)])
        elif (i, op) == (6, 1):
            r = bytes([self.ms])
        elif (i, op) == (9, 2):
            r = bytes([0]) + self.dpi.to_bytes(2, "big")
        elif (i, op) == (9, 1):
            r = bytes.fromhex("00 00 c8 e0 32 1f 40")
        elif (i, op) == (9, 3):
            if not self.ignorar:
                self.dpi = int.from_bytes(d[5:7], "big")
            r = b""
        elif (i, op) == (4, 0):
            r = b"\2"
        elif (i, op) == (4, 1):
            r = bytes.fromhex("00 47 32 30 12 03 00 10")
        elif i == 13 and op in (1, 3, 5):
            r = b""
        else:
            raise AssertionError(d)
        return d[:4] + r.ljust(16, b"\0")


def criar(pid, dev, path=b"rgb"):
    vid, produto = (int(n, 16) for n in pid.split(":"))
    itens = [dict(vendor_id=vid, product_id=produto, path=path, usage_page=0xffff if pid == x68.PID
                  else 0xff00, interface_number=2, product_string="G203" if vid == 0x46d else "USB")]
    hid = Mock()
    hid.enumerate.return_value = itens
    hid.device.return_value = dev
    backend = BackendHid(hid)
    info, = backend.listar()
    return backend, info


class Controles(unittest.TestCase):
    def test_paineis(self):
        import os
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        from PySide6.QtCore import QCoreApplication, QEvent
        from contrato import BackendSimulado
        from ui.janela import Janela
        app = QApplication.instance() or QApplication([])
        sim = BackendSimulado()
        w = Janela(sim, True)
        try:
            w.pool.waitForDone()
            app.processEvents()
            backend, mouse = criar("046d:c092", Mouse())
            _, teclado = criar(x68.PID, Mock())
            w.backend = backend
            w._aplicar(([mouse, teclado], {mouse.id:backend.estado(mouse.id)}))
            w.abrir_periferico(teclado.id)
            self.assertFalse(w.mapeamentos.rgb.isHidden())
            w.mapeamentos.rgb.click()
            teclado_rgb = w.mapeamentos.editor_luz
            self.assertFalse(teclado_rgb.isHidden())
            self.assertFalse(teclado_rgb.previa)
            self.assertEqual(list(teclado_rgb.br.valores), [25,50,75,100])
            teclado_rgb.seletor.botoes["Neon"].click()
            self.assertTrue(teclado_rgb.paleta.isHidden())
            teclado_rgb.seletor.botoes["Breathing single"].click()
            self.assertFalse(teclado_rgb.paleta.isHidden())
            w.abrir_mapa("mouse", mouse.id)
            self.assertTrue(w.mapeamentos.rgb.isHidden())
            w.abrir_periferico(mouse.id)
            pg = w.pagina_disp
            self.assertFalse(pg.p_dpi.isHidden())
            self.assertEqual(len(pg.p_dpi.controle_estagios), 1)
            self.assertTrue(pg.zonas.isHidden())  # Uma luz só: não há zona para escolher.
            self.assertFalse(pg.editor_luz.isHidden())
            self.assertEqual(list(pg.editor_luz.seletor.botoes), list(teclado_rgb.seletor.botoes))
            pg.editor_luz.seletor.botoes["Off"].click()
            self.assertFalse(pg.editor_luz.br.isEnabled())
            self.assertEqual(pg.l_fw.text(), "Firmware: G20 12.03 B0010 · informado pelo aparelho")
            from contrato import EstadoDispositivo
            pg.atualizar(EstadoDispositivo(mouse.id))
            self.assertTrue(pg.editor_luz.previa)
            with patch.object(pg, "_ajustar") as envio:
                pg.editor_luz.enviar()
                envio.assert_not_called()
            from dataclasses import replace
            generico = replace(teclado, id="0001:0002", vid=1, pid=2)
            w._aplicar(([generico], {}))
            w.abrir_periferico(generico.id)
            self.assertTrue(teclado_rgb.previa)
            with patch.object(w, "executar") as gravar:
                teclado_rgb.enviar()
                gravar.assert_not_called()
        finally:
            w.timer.stop()
            w.bandeja.hide()
            w.deleteLater()
            QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete)
            sim.fechar()

    def test_g203(self):
        for pid in logitech_g203.PIDS:
            dev = Mouse(0x8070 if pid.endswith("84") else 0x8071)
            backend, info = criar(pid, dev)
            self.assertEqual(info.tipo, "mouse")
            estado = backend.estado(pid)
            self.assertEqual(estado.firmware, "G20 12.03 B0010")
            self.assertEqual(estado.dpi_opcoes, list(range(200,8001,50)))
            self.assertEqual(estado.dpi,800)
            with self.assertRaises(ErroDispositivo):
                backend.definir_dpi(pid,1600)
            backend.permitir_escrita = True
            with self.assertRaises(ErroDispositivo):
                backend.definir_dpi(pid,825)
            self.assertEqual(backend.definir_dpi(pid,1600,1).dpi,1600)
            self.assertEqual(backend.definir_cor(pid,"#012aff").cor,"#012aff")
            self.assertEqual(dev.envios[-1][4:9], bytes.fromhex("00 01 01 2a ff"))
            self.assertEqual(dev.envios[-1][3] >> 4, 3 if pid.endswith("84") else 1)
            self.assertTrue(all(len(d)==20 and d[:2]==b"\x11\xff" for d in dev.envios))
            dev.ignorar = True
            with self.assertRaises(ErroDispositivo):
                backend.definir_dpi(pid,2400)

    def test_sem_rgb(self):
        dev = Mouse()
        del dev.indices[0x8071]
        backend, info = criar("046d:c092", dev)
        self.assertEqual(backend.estado(info.id).capacidades, {"dpi"})
        backend.permitir_escrita = True
        with self.assertRaises(ErroDispositivo):
            backend.definir_cor(info.id, "#ffffff")
        with self.assertRaises(ErroDispositivo):
            backend.cor_teclado(info.id, "#ffffff")

    def test_efeitos_mouse(self):
        for pid, recurso, respiracao in [("046d:c084",0x8070,3),("046d:c092",0x8071,4)]:
            dev = Mouse(recurso)
            backend, info = criar(pid, dev)
            backend.permitir_escrita = True
            for modo, indice in [("Static",1),("Breathing single",respiracao),("Neon",2),("Off",0)]:
                ajuste = dict(mode=modo, color="#ff0000" if indice in (1,respiracao) else None,
                              brightness=50 if indice else None)
                backend.definir_luz(info.id, ajuste)
                self.assertEqual(dev.envios[-1][5], indice)
                if indice == 1:
                    self.assertEqual(dev.envios[-1][6:9], bytes([128,0,0]))
                self.assertEqual(backend.estado(info.id).luz["mode"],modo)

    def test_taxa_do_mouse_so_aparece_quando_ele_informa(self):
        for ms, hz in ((1, 1000), (2, 500), (8, 125), (0, None), (9, None)):
            dev = Mouse()
            dev.indices[0x8060], dev.ms = 6, ms
            backend, info = criar("046d:c092", dev)
            estado = backend.estado(info.id)
            self.assertEqual(estado.polling_hz, hz)
            self.assertIn("polling", estado.detectados)
            self.assertNotIn("polling", estado.capacidades)
            self.assertTrue(all(d[3] >> 4 == 1 for d in dev.envios if d[2] == 6))  # Só leitura.
        backend, info = criar("046d:c092", Mouse())
        self.assertNotIn("polling", backend.estado(info.id).detectados)

    @patch("periferic.drivers.x68.sleep")
    def test_efeitos_teclado(self, espera):
        dev = Mock()
        dev.send_feature_report.return_value = 65
        backend, info = criar(x68.PID, dev)
        backend.permitir_escrita = True
        for modo, indice in [("Off",0),("Static",1),("Breathing single",2),("Neon",3)]:
            antigo = bytes.fromhex("87 01 02 04 07 11 22 33").ljust(64, b"\0")
            novo = bytes([135,indice,2,2 if indice else 4,8 if indice==3 else 7,17,34,51]).ljust(64,b"\0")
            dev.get_feature_report.side_effect = [antigo,novo]
            e = backend.definir_luz(info.id,dict(mode=modo, brightness=50,color="#112233"))
            self.assertEqual(e.luz["mode"],modo)
            self.assertEqual(dev.send_feature_report.call_args_list[-2].args[0][1:9],b"\x07"+novo[1:8])

    @patch("periferic.drivers.x68.sleep")
    def test_teclado_so_grava_com_permissao_ou_confirmacao(self, espera):
        dev = Mock()
        dev.send_feature_report.return_value = 65
        backend, info = criar(x68.PID, dev)
        ajuste = dict(mode="Static", brightness=50, color="#112233")
        for gravar in (lambda: backend.definir_luz(info.id, ajuste), lambda: backend.cor_teclado(info.id, "#112233")):
            with self.assertRaisesRegex(ErroDispositivo, "desativada"):
                gravar()
        dev.send_feature_report.assert_not_called()
        dev.get_feature_report.side_effect = [bytes.fromhex("87 01 02 04 07 11 22 33").ljust(64, b"\0"),
                                              bytes.fromhex("87 01 02 02 07 11 22 33").ljust(64, b"\0")]
        self.assertEqual(backend.definir_luz(info.id, ajuste, confirmado=True).luz["mode"], "Static")

    def test_confirmacao_nao_abre_a_luz_do_mouse(self):
        dev = Mouse()
        backend, info = criar("046d:c092", dev)
        with self.assertRaises(ErroDispositivo):
            backend.definir_luz(info.id, dict(mode="Off", brightness=None, color=None), confirmado=True)

    def test_teclado_pergunta_so_na_primeira_gravacao(self):
        import os
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from types import SimpleNamespace
        from PySide6.QtWidgets import QMessageBox
        from ui import mapeamentos
        luz = Mock()
        feitos = []
        janela = SimpleNamespace(modo_simulado=False, backend=SimpleNamespace(definir_luz=luz), infos=[], aviso=Mock(),
                                 executar=lambda f, ok, erro: (feitos.append(f()), ok(None)))
        pg = SimpleNamespace(janela=janela, gravando=set(), luzes={}, luz_permitida=set(), exibir_luz=Mock(),
                             editor_luz=SimpleNamespace(previa=False, setEnabled=Mock(), assinatura=None),
                             caixas={"teclado": SimpleNamespace(currentData=lambda: "t1", currentText=lambda: "X68 HE")})
        with patch.object(mapeamentos.QMessageBox, "question", return_value=QMessageBox.No) as pergunta:
            mapeamentos.Mapeamentos.aplicar_luz(pg, {"mode": "Off"})
            luz.assert_not_called()
            self.assertEqual(pg.gravando, set())
            pergunta.return_value = QMessageBox.Yes
            mapeamentos.Mapeamentos.aplicar_luz(pg, {"mode": "Off"})
            mapeamentos.Mapeamentos.aplicar_luz(pg, {"mode": "Neon"})
            self.assertEqual(pergunta.call_count, 2)
            self.assertEqual(luz.call_count, 2)
            luz.assert_called_with("t1", {"mode": "Neon"}, confirmado=True)
            pg.caixas["teclado"].currentData = lambda: "t2"
            mapeamentos.Mapeamentos.aplicar_luz(pg, {"mode": "Off"})
            self.assertEqual(pergunta.call_count, 3)
            janela.modo_simulado = True
            pg.caixas["teclado"].currentData = lambda: "t3"
            mapeamentos.Mapeamentos.aplicar_luz(pg, {"mode": "Off"})
            self.assertEqual(pergunta.call_count, 3)

    def test_colecao_ambigua(self):
        with self.assertRaises(OSError):
            x68.caminho([dict(path=p, usage_page=65535, interface_number=2) for p in ("a","b")])

    @patch("periferic.drivers.x68.sleep")
    def test_x68(self, espera):
        dev = Mock()
        dev.send_feature_report.return_value = 65
        antigo = bytes.fromhex("00 87 03 02 03 08 11 22 33").ljust(65, b"\0")
        novo = bytes.fromhex("00 87 01 02 03 07 aa 00 ff").ljust(65, b"\0")
        dev.get_feature_report.side_effect = [antigo, novo, antigo, antigo]
        backend, info = criar(x68.PID, dev)
        self.assertEqual(info.tipo, "teclado")
        backend.permitir_escrita = True
        self.assertEqual(backend.cor_teclado(info.id,"#aa00ff"), "#aa00ff")
        pacote = dev.send_feature_report.call_args_list[1].args[0]
        self.assertEqual(pacote[:9], bytes.fromhex("00 07 01 02 03 07 aa 00 ff"))
        self.assertEqual(sum(pacote)%256, 255)
        with self.assertRaises(ErroDispositivo):
            backend.cor_teclado(info.id,"#aa00ff")
