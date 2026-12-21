import os
import unittest
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from contrato import Conexao, EstadoBateria as B, EstadoDispositivo
from periferic.backend import BackendHid
from periferic.conexoes import RADIO, CABO, transporte
from periferic.carga import Cargas
from test_hid import HidFalso
from test_backend import resposta, INICIO, BATERIA


class Conexoes(unittest.TestCase):
    def setUp(self):
        self.hid = HidFalso()
        self.itens = self.hid.enumerate()[:2]
        self.cabo = [dict(d, product_id=0xfab0) for d in self.itens]
        self.hid.enumerate = lambda: self.itens
        self.b = BackendHid(self.hid)

    def test_troca_com_receptor_presente(self):
        self.assertEqual(self.b.listar()[0].id, RADIO)
        self.itens.extend(self.cabo)
        self.hid.respostas = [resposta(3,0), INICIO[1], resposta(4,6,1)]
        info, = self.b.listar()
        self.assertEqual((info.id, info.vid_pid), (RADIO, CABO))
        e = self.b.estado(info.id)
        self.assertEqual((e.conexao, e.bateria_estado), (Conexao.COM_FIO, B.CARREGANDO))
        self.assertEqual([b[1] for _,_,b in self.hid.envios], [3,1,2,4])
        del self.itens[2:]
        self.assertEqual(self.b.listar()[0].id, RADIO)
        self.hid.respostas = INICIO + [BATERIA]
        e = self.b.estado(RADIO)
        self.assertEqual((e.conexao, e.bateria_estado), (Conexao.SEM_FIO, B.CARREGANDO))

    def test_cabo_sem_indicacao_de_carga(self):
        self.itens = self.cabo
        self.hid.respostas = [INICIO[1], resposta(4,6,0)]
        info, = self.b.listar()
        e = self.b.estado(info.id)
        self.assertEqual((e.bateria_percent,e.bateria_estado),(60,B.DESCONHECIDO))

    def test_dois_ativos(self):
        self.itens.extend(self.cabo)
        self.hid.respostas = [resposta(3,1)]
        a,b = self.b.listar()
        self.assertNotEqual(a.id,b.id)
        self.itens = self.cabo
        self.assertEqual(self.b.listar()[0].id, b.id)

    def test_receptor_fica_ocioso_apos_conectar_cabo(self):
        self.itens.extend(self.cabo)
        self.hid.respostas = [resposta(3, 1)]
        self.assertEqual(len(self.b.listar()), 2)
        # O ID secundário pode ter sido persistido durante a troca.
        novo = BackendHid(self.hid)
        novo.identidades = dict(self.b.identidades)
        self.hid.respostas = [resposta(3, 0)]
        unico, = novo.listar()
        self.assertEqual((unico.id, unico.vid_pid), (RADIO, CABO))
        self.itens = self.cabo
        self.assertEqual(novo.listar()[0].id, RADIO)
        self.itens = HidFalso().enumerate()[:2]
        sem_fio, = novo.listar()
        self.assertEqual((sem_fio.id, sem_fio.vid_pid), (RADIO, RADIO))

    def test_cabo_em_outra_porta_com_receptor_sem_leitura(self):
        self.itens.extend(dict(d,container_id="porta1") for d in self.cabo)
        self.assertEqual(self.b.listar()[0].id, RADIO)
        self.itens[2:] = [dict(d,container_id="porta2") for d in self.cabo]
        unico, = self.b.listar()
        self.assertEqual((unico.id, unico.vid_pid), (RADIO, CABO))

    def test_mesma_interface_hid_e_raw_input(self):
        self.itens = [dict(d, serial_number="OP-123", path=str(d["path"]).encode()) for d in self.itens]
        self.itens.extend([dict(vendor_id=0x25a7,product_id=0xfa7e,raw_path=str(0xff01),
                                usage_page=0xff01,container_id="mesmo-aparelho")])
        unico, = self.b.listar()
        self.assertEqual(len(self.b._rota(unico.id)[1]),2)

    def test_dois_receptores(self):
        self.itens = [dict(d,container_id=k) for k in ("abc","xyz") for d in self.itens]
        a,b = self.b.listar()
        self.assertNotEqual(a.id,b.id)
        self.itens = self.itens[2:]
        self.assertEqual(self.b.listar()[0].id,b.id)

    def test_mudanca_de_porta(self):
        self.itens = [dict(d,container_id="porta1",serial_number="op-123") for d in self.itens]
        a, = self.b.listar()
        self.itens = [dict(d,container_id="porta2") for d in self.itens]
        self.assertEqual(self.b.listar()[0].id,a.id)

    def test_bluetooth(self):
        self.assertEqual(transporte("1234:4321",[{"bus_type":2}]),Conexao.BLUETOOTH)


class Ciclo(unittest.TestCase):
    def test_historico(self):
        c = Cargas()
        e = EstadoDispositivo("um", bateria_estado=B.CARREGANDO)
        for t,p in enumerate((60,70,80,90,100,100)):
            e.bateria_percent = p
            evento = c.observar(e, t*120)
            if t < 3:
                self.assertFalse(e.tempo_carga)
            if t == 3:
                self.assertEqual(e.tempo_carga,"Estimativa: 2 min")
            self.assertEqual(evento, {0:"Carregamento iniciado",4:"Carregamento concluído"}.get(t))
        self.assertIn("8 min",e.tempo_carga)
        c = Cargas(c.dados)
        e.bateria_percent = 30
        self.assertTrue(c.observar(e,720))
        self.assertIn("14 min",e.tempo_carga)
        e.id = "outro"
        c.observar(e,730)
        self.assertFalse(e.tempo_carga)

    def test_sem_falso_fim(self):
        c = Cargas()
        e = EstadoDispositivo("um", bateria_estado=B.CHEIA,bateria_percent=100)
        self.assertIsNone(c.observar(e,0))
        e.bateria_estado, e.bateria_percent = B.CARREGANDO, 35
        self.assertTrue(c.observar(e,10))
        e.online = False
        self.assertIsNone(c.observar(e,20))
        e.online = True
        self.assertIsNone(c.observar(e,30))
        e.bateria_percent = 100
        self.assertIsNone(c.observar(e,500))

    def test_popup(self):
        from PySide6.QtWidgets import QApplication, QWidget, QLabel
        from PySide6.QtCore import QCoreApplication, QEvent
        from ui.notificacoes import exibir_carga
        from ui.widgets import IconeBateria
        app = QApplication.instance() or QApplication([])
        w = QWidget()
        w.popups_carga = []
        e = EstadoDispositivo("um", bateria_percent=35,tempo_carga="Estimativa: 20 min")
        exibir_carga(w,"Carregamento iniciado","Redragon",e)
        app.processEvents()
        p, = w.popups_carga
        self.assertTrue(p.findChild(IconeBateria).pulso.isActive())
        self.assertIn(e.tempo_carga,[x.text() for x in p.findChildren(QLabel)])
        p.close()
        QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete)
        self.assertFalse(w.popups_carga)
