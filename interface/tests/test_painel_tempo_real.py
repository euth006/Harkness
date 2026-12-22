import os
import unittest
import zlib
from copy import deepcopy
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest
from PySide6.QtCore import QEvent
from contrato import BackendSimulado
from periferic.controles import sony
from ui.janela import Janela
from ui.comportamento import codificar,decodificar
from ui.dualsense import DualSense


class Painel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def setUp(self):
        self.b=BackendSimulado()
        self.w=Janela(self.b,True)
        self.processar()
        self.id="25a7:fa7e"
        self.w.mostrar_dispositivo(self.id)
        self.m=self.w.monitor
        self.e=self.w.estados[self.id]

    def processar(self):
        self.w.pool.waitForDone()
        self.app.processEvents()

    def tearDown(self):
        self.w.timer.stop()
        self.w.bandeja.hide()
        self.processar()
        self.w.deleteLater()
        self.app.sendPostedEvents(None,QEvent.DeferredDelete)
        self.b.fechar()

    def test_troca_sem_recriar_barras(self):
        from periferic.sessao import caminhos
        self.assertEqual(caminhos([{"usage_page":0xff01,"raw_path":"raw"},{"usage_page":0xff01,"path":b"hid"}]),(b"hid",))
        self.w.instantaneo=False
        editor=self.w.pagina_disp.p_dpi
        linhas=editor.controle_estagios
        for n in (4,5,2,3):
            linhas[n-1][1].click()
            self.assertIs(linhas,editor.controle_estagios)
            self.assertEqual(self.w.pagina_disp.estado.estagio_ativo,n)
            self.assertEqual(sum(b.isChecked() for _,b in linhas),1)

    def test_pendencias(self):
        self.w.instantaneo=False
        self.m.ajustar(self.id,self.b.definir_dpi,(2200,3))
        self.assertEqual(self.w.pagina_disp.estado.dpi,2200)
        self.assertEqual(self.e.dpi,1600)
        self.assertEqual(self.w.pagina_disp.tecnico.dados()["leitura"]["dpi"],1600)
        self.m.descartar()
        self.assertEqual(self.w.pagina_disp.estado.dpi,1600)
        self.m.ajustar(self.id,self.b.definir_dpi,(2400,3))
        self.m.aplicar()
        self.processar()
        self.assertEqual(self.w.estados[self.id].dpi,2400)

    def test_falha_e_agrupar(self):
        self.w.instantaneo=True
        chamadas=[]
        def definir_dpi(id,valor,indice):
            chamadas.append(valor)
            raise OSError("teste")
        for n in [1200,2000,2400]:
            self.m.ajustar(self.id,definir_dpi,(n,3))
        self.assertEqual(self.w.pagina_disp.estado.dpi,2400)
        QTest.qWait(120)
        self.processar()
        self.assertEqual(chamadas,[2400])
        self.assertEqual(self.w.pagina_disp.estado.dpi,1600)

    def test_descarta_leitura_antiga(self):
        respostas=[]
        self.w.executar=lambda fn,ok,erro:respostas.append(ok)
        self.m.ler(self.id,True)
        self.m.invalidar(self.id)
        e=deepcopy(self.e)
        e.dpi=42
        respostas[0](e)
        self.assertEqual(self.w.estados[self.id].dpi,1600)

    def test_compartilhamento(self):
        alvo=deepcopy(self.e)
        alvo.dpi_estagios[0]=2200
        self.assertEqual(decodificar(self.e,codificar(alvo)),[("definir_dpi",(2200,1))])
        alvo.id="outro"
        for s in [codificar(alvo),"OP1.!!","OMK1:","OP1."+"a"*65536]:
            with self.assertRaises(ValueError):
                decodificar(self.e,s)

    def test_audio(self):
        for _ in range(2):
            self.w.mostrar_dispositivo("373b:11cb")
            p=self.w.pagina_disp
            for k,w in zip(("audio","mic","eq"),self.w.paineis_audio):
                p.abrir(k)
                self.assertEqual(self.w.trilha.atual.chave,f"dev:373b:11cb/{k}")
                self.assertIs(p.pilha.currentWidget(),w)
            self.w.mostrar_dispositivo(self.id)
            self.app.sendPostedEvents(None,QEvent.DeferredDelete)
            self.w.abrir_som()
            self.assertIs(self.w.pa_audio.currentWidget(),self.w.som)

    def test_sessao_persistente(self):
        import time
        from periferic import controle
        if not controle.instalado():
            self.skipTest("Runtime e pacote local necessários")
        from test_backend import resposta,HidFalso
        from periferic.sessao import Sessao
        from threading import Event
        class Hid(HidFalso):
         def device(self):
            d=super().device()
            def enviar(p):
                self.envios.append(p[1])
                if p[1]==3:
                    self.respostas.append(resposta(3,1))
                return len(p)
            d.send_feature_report=enviar
            ler=d.read
            def receber(*args):
                time.sleep(.002)
                return ler(*args)
            d.read=receber
            return d
        h=Hid()
        mudou=Event()
        s=Sessao(h,h.enumerate()[:2],mudou.set)
        try:
         self.assertTrue(s.pedir("online"))
         self.assertTrue(s.pedir("online"))
         self.assertEqual(h.envios,[3,3])
         h.respostas.append(bytes.fromhex("09 0a 00 00 00 0a 01 04 e2 00 00 00 00 00 00 00 51"))
         self.assertTrue(mudou.wait(2))
        finally:s.fechar()

    def test_dual(self):
        d=bytearray(64)
        d[0]=1
        d[8]=0x38
        d[33:41]=bytes([1,10,0,2,128,0,0,0])
        contatos=[]
        _,_,b,xy,g=sony(0x0ce6,d,contatos)
        self.assertEqual(len(contatos),1)
        self.assertEqual(b,["□","×"])
        tela=DualSense()
        tela.mostrar(b,xy,g,contatos)
        self.assertFalse(tela.grab().isNull())
        tela.close()
        bt=bytes([49,0])+d[1:]+bytes(9)
        bt+=zlib.crc32(b"\xa1"+bt).to_bytes(4,"little")
        self.assertEqual(sony(0x0ce6,bt,contatos)[0],"Bluetooth")
        self.assertIsNone(sony(0x0ce6,bt[:-4]+bytes(4),contatos))
