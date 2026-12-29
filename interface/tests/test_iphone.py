import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch,Mock
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from PySide6.QtWidgets import QApplication
from periferic import iphone
from ui.espelhamento import Espelhamento, PARADA_MS, PARADA_USB_MS


class TesteApple(unittest.TestCase):
    def setUp(self):
        # Aqui se testam os receptores antigos, usados quando o próprio não está instalado.
        for alvo,valor in (("proprio",None),("driver_trocado",False)):
            p=patch("periferic.iphone."+alvo,return_value=valor)
            p.start()
            self.addCleanup(p.stop)

    @patch("periferic.iphone.psutil.net_connections")
    @patch("periferic.iphone.subprocess.run")
    @patch("periferic.iphone.disponivel",return_value=True)
    def test_diagnostico_sem_iniciar_receptor(self,_,run,conexoes):
        run.return_value.returncode=0
        conexoes.return_value=[SimpleNamespace(laddr=SimpleNamespace(port=p),status=s)
                               for p,s in [(5001,"LISTEN"),(7001,"LISTEN"),(7000,"ESTABLISHED")]]
        resultado=iphone.diagnosticar_airplay()
        self.assertIn("Padrão: componentes OK; TCP em uso: 5001, 7001",resultado)
        self.assertIn("UxPlay integrado: componentes OK; TCP em uso: 7001",resultado)
        self.assertNotIn("7000",resultado)
        self.assertEqual([c.args[0] for c in run.call_args_list],
                         [[str(h),"--check-runtime"] for h in (iphone.HOST,iphone.UX_HOST)])

    @patch("periferic.iphone.psutil.net_connections",side_effect=OSError)
    @patch("periferic.iphone.subprocess.run",side_effect=OSError)
    @patch("periferic.iphone.disponivel",side_effect=[True,False])
    def test_diagnostico_incompleto(self,_,run,conexoes):
        resultado=iphone.diagnosticar_airplay()
        self.assertIn("não respondeu",resultado)
        self.assertIn("portas não verificadas",resultado)
        self.assertIn("UxPlay integrado: componente ausente",resultado)
        run.assert_called_once()

    @patch("ui.espelhamento.iphone.disponivel",return_value=True)
    def test_verificacao_distinta_do_usb(self,_):
        janela=SimpleNamespace(modo_simulado=False,executar=Mock())
        tela=Espelhamento(janela)
        for origem,funcao in [(1,iphone.diagnosticar_airplay),(2,iphone.diagnosticar)]:
            tela.selecionar(origem)
            tela.verificar.click()
            self.assertFalse(tela.acao.isEnabled())
            self.assertFalse(tela.verificar.isEnabled())
            fn,pronto,_=janela.executar.call_args.args
            self.assertIs(fn,funcao)
            pronto("Resultado")
            self.assertEqual(tela.status.text(),"Resultado")
            self.assertTrue(tela.acao.isEnabled())
            self.assertTrue(tela.verificar.isEnabled())

    @patch("ui.espelhamento.iphone.disponivel",return_value=True)
    def test_bordas_ao_iniciar_e_durante_a_captura(self,_):
        from PySide6.QtCore import QProcess
        for origem in (1,2):
            with self.subTest(origem=origem):
                cfg=Mock()
                cfg.value.side_effect=lambda key,default,**kw:default
                janela=SimpleNamespace(modo_simulado=False,executar=Mock(),_cfg=cfg)
                tela=Espelhamento(janela)
                self.assertTrue(tela.sem_bordas_ios.isHidden())
                tela.selecionar(origem)
                self.assertTrue(tela.sem_bordas_ios.isChecked())
                self.assertEqual(tela.painel_video.lay.contentsMargins().left(),0)
                tela.sem_bordas_ios.click()
                self.assertGreater(tela.painel_video.lay.contentsMargins().left(),0)
                cfg.setValue.assert_called_with("espelhamento/iosSemBordas",False)
                tela.executar=Mock()
                tela.alternar()
                janela.executar.call_args.args[1]((Mock(),"captura.exe"))
                self.assertEqual(tela.comando[1][9],"0")
                tela.proc=Mock()
                tela.proc.state.return_value=QProcess.Running
                tela.sem_bordas_ios.click()
                tela.proc.write.assert_called_once_with(b"borderless 1\n")
                tela.finalizar()

    @patch("ui.espelhamento.iphone.disponivel",return_value=True)
    def test_airplay_resolucao_e_tela_cheia(self,_):
        janela=SimpleNamespace(modo_simulado=False,executar=Mock())
        tela=Espelhamento(janela)
        tela.origem.setCurrentIndex(1)
        self.assertEqual(tela.res_airplay.findData(3840),-1)
        self.assertEqual(tela.res_airplay.findData(2560),-1)
        tela.res_airplay.setCurrentIndex(tela.res_airplay.findData(1280))
        tela.cheia_ios.setChecked(True)
        tela.executar=Mock()
        tela.alternar()
        janela.executar.call_args.args[1]((Mock(),"captura.exe"))
        args=tela.comando[1]
        self.assertEqual((args[5],args[7],args[2]),("1280","720","30"))
        tela.enviar=Mock()
        for _ in range(2):
            tela.mensagem("STATS|1920|1080|60|3|0|0")
        tela.enviar.assert_called_once_with("full")
        self.assertIn("1920 × 1080",tela.metricas.text())
        tela.finalizar()

    @patch("ui.espelhamento.iphone.disponivel",return_value=True)
    def test_automatico_tenta_uxplay_uma_vez(self,_):
        janela=SimpleNamespace(modo_simulado=False,executar=Mock())
        tela=Espelhamento(janela)
        tela.selecionar(1)
        tela.executar=Mock()
        tela.ler=Mock()
        tela.alternar()
        janela.executar.call_args.args[1]((Mock(),"captura.exe"))
        args=tela.comando[1]
        self.assertEqual(args[0],"airplay")
        tela.fim(3)
        self.assertEqual(tela.comando[1],["airplay-uxplay",*args[1:]])
        self.assertEqual(tela.executar.call_count,2)
        tela.fim(3)
        self.assertEqual(tela.executar.call_count,2)
        self.assertIsNone(tela.alvo)

    @patch("ui.espelhamento.iphone.disponivel",return_value=True)
    def test_troca_entre_processos_e_limpeza(self,_):
        import sys
        from PySide6.QtCore import QEventLoop,QTimer
        janela=SimpleNamespace(modo_simulado=False,executar=Mock())
        tela=Espelhamento(janela)
        tela.selecionar(1)
        loop=QEventLoop()
        modos=[]
        def iniciar():
            modo=tela.comando[1][0]
            modos.append(modo)
            script="raise SystemExit(3)" if modo=="airplay" else "print('STATS|720|1280|30|2|0|0')"
            tela.proc.start(sys.executable,["-c",script])
        tela.executar=iniciar
        tela.proc.finished.connect(lambda *_:loop.quit() if tela.alvo is None else None)
        tela.alternar()
        temp=Mock()
        janela.executar.call_args.args[1]((temp,"captura.exe"))
        limite=QTimer(singleShot=True,interval=5000)
        limite.timeout.connect(loop.quit)
        limite.start()
        loop.exec()
        self.assertEqual(modos,["airplay","airplay-uxplay"])
        self.assertIsNone(tela.alvo)
        self.assertEqual(janela.executar.call_args.args[0],temp.cleanup)
        self.assertTrue(tela.motor_airplay.isEnabled())

    @patch("ui.espelhamento.iphone.disponivel",return_value=True)
    def test_sem_troca_manual_cancelado_ou_apos_conexao(self,_):
        for metodo,parar,codigo in [("padrao",False,3),("uxplay",False,3),
                                     ("auto",True,3),("auto",False,1)]:
            with self.subTest(metodo=metodo,parar=parar,codigo=codigo):
                janela=SimpleNamespace(modo_simulado=False,executar=Mock())
                tela=Espelhamento(janela)
                tela.selecionar(1)
                tela.motor_airplay.setCurrentIndex(tela.motor_airplay.findData(metodo))
                tela.executar=Mock()
                tela.ler=Mock()
                tela.alternar()
                janela.executar.call_args.args[1]((Mock(),"captura.exe"))
                self.assertEqual(tela.comando[1][0],"airplay-uxplay" if metodo=="uxplay" else "airplay")
                if parar:
                    tela.aguardar()
                tela.fim(codigo)
                tela.executar.assert_called_once()
                self.assertIsNone(tela.alvo)

    @patch("ui.espelhamento.iphone.disponivel",side_effect=lambda usb,uxplay=False:uxplay)
    def test_apenas_uxplay_integrado(self,_):
        janela=SimpleNamespace(modo_simulado=False,executar=Mock())
        tela=Espelhamento(janela)
        tela.selecionar(1)
        self.assertTrue(tela.acao.isEnabled())
        self.assertTrue(tela.sem_bordas_ios.isEnabled())
        tela.executar=Mock()
        tela.alternar()
        janela.executar.call_args.args[1]((Mock(),"captura.exe"))
        self.assertEqual(tela.comando[1][0],"airplay-uxplay")
        tela.finalizar()
        tela.selecionar(2)
        self.assertFalse(tela.acao.isEnabled())

    @patch("ui.espelhamento.iphone.disponivel",return_value=False)
    def test_uxplay_resolucao_e_tela_cheia(self,_):
        tela=Espelhamento(SimpleNamespace(modo_simulado=False))
        tela.ux="uxplay.exe"
        tela.origem.setCurrentIndex(1)
        tela.res_airplay.setCurrentIndex(0)
        tela.limite_ios.setCurrentText("24")
        self.assertFalse(tela.sem_bordas_ios.isEnabled())
        tela.decoder.setCurrentIndex(2)
        tela.cheia_ios.setChecked(True)
        tela.executar=Mock()
        tela.alternar()
        self.assertEqual(tela.comando[1][-3:],["-s","1280x720","-fs"])
        self.assertIn("-fps",tela.comando[1])
        self.assertEqual(tela.comando[1][tela.comando[1].index("-vd")+1],"avdec_h264")
        self.assertEqual(tela.comando[1][tela.comando[1].index("-fps")+1],"24")
        tela.finalizar()

    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    @patch("ui.espelhamento.iphone.disponivel",return_value=True)
    def test_origens(self,_):
        janela=SimpleNamespace(modo_simulado=False,executar=Mock())
        tela=Espelhamento(janela)
        tela.executar=Mock()
        for i,modo in [(1,"airplay"),(2,"usb")]:
            tela.origem.setCurrentIndex(i)
            tela.alternar()
            temp=Mock()
            janela.executar.call_args.args[1]( (temp,"captura.exe") )
            self.assertEqual(tela.comando[1][:3],[modo,"100","60"])
            self.assertFalse(hasattr(tela,"original"))
            tela.parar()
            self.assertEqual(janela.executar.call_args.args[0],temp.cleanup)
            self.assertIsNone(tela.alvo)

    @patch("ui.espelhamento.iphone.disponivel",return_value=True)
    def test_cancelar_preparacao(self,_):
        janela=SimpleNamespace(modo_simulado=False,executar=Mock())
        tela=Espelhamento(janela)
        tela.executar=Mock()
        tela.origem.setCurrentIndex(2)
        tela.alternar()
        tela.parar()
        temp=Mock()
        janela.executar.call_args.args[1]((temp,"captura.exe"))
        temp.cleanup.assert_called_once()
        tela.executar.assert_not_called()

    @patch("ui.espelhamento.iphone.disponivel",return_value=False)
    def test_usb_nao_chama_uxplay(self,_):
        tela=Espelhamento(SimpleNamespace(modo_simulado=False))
        tela.ux="uxplay.exe"
        tela.origem.setCurrentIndex(1)
        self.assertTrue(tela.acao.isEnabled())
        tela.origem.setCurrentIndex(2)
        self.assertFalse(tela.acao.isEnabled())

    @patch("ui.espelhamento.iphone.disponivel",return_value=True)
    def test_perfil_usb(self,_):
        janela=SimpleNamespace(modo_simulado=False,executar=Mock())
        tela=Espelhamento(janela)
        tela.executar=Mock()
        tela.fontes[2].click()
        tela.limite_ios.setCurrentText("120")
        tela.protocolo.setCurrentIndex(1)
        tela.decoder.setCurrentIndex(2)
        tela.separada.setChecked(False)
        tela.res_ios.setCurrentIndex(2)
        tela.alternar()
        janela.executar.call_args.args[1]((Mock(),"captura.exe"))
        args=tela.comando[1]
        self.assertEqual(args[:3],["usb","100","120"])
        self.assertEqual(args[4:],["0","1920","Harkness","1","2","1"])
        tela.parar()
        tela.fontes[1].click()
        self.assertEqual(tela.limite_ios.findText("120"),-1)

    def test_limite_de_encerramento_e_forcar_agora(self):
        from PySide6.QtCore import QProcess
        for alvo in ("ios-airplay","ios-usb","airplay","android"):
            with self.subTest(alvo=alvo):
                tela=Espelhamento(SimpleNamespace(modo_simulado=False,executar=Mock()))
                tela.alvo=alvo
                tela.acao.setEnabled(True)
                tela.proc=Mock()
                tela.proc.state.return_value=QProcess.Running
                tela.acao.click()
                tela.encerrar()
                if alvo.startswith("ios-"):
                    tela.proc.write.assert_called_once_with(b"stop\n")
                else:
                    tela.proc.terminate.assert_called_once()
                tela.proc.kill.assert_not_called()
                self.assertTrue(tela.espera.isActive())
                self.assertEqual(tela.espera.interval(),PARADA_USB_MS if alvo=="ios-usb" else PARADA_MS)
                if alvo=="ios-usb":
                    tela.acao.click()
                else:
                    tela.espera.timeout.emit()
                tela.proc.kill.assert_called_once()
                tela.proc.readAllStandardOutput.return_value=b""
                tela.fim(2)
                self.assertIsNone(tela.alvo)
                self.assertIn("à força",tela.status.text())
                self.assertFalse(tela.espera.isActive())

    def test_parada_lenta_sem_bloqueio(self):
        import sys
        from PySide6.QtCore import QEventLoop,QTimer,QProcess
        tela=Espelhamento(SimpleNamespace(modo_simulado=False,executar=Mock()))
        tela.origem.setCurrentIndex(2)
        tela.alvo="ios-usb"
        tela.comando=(sys.executable,["-u","-c",
            "import sys,time; print('STATS|1170|2532|41.9|3.9|48000|2'); "
            "assert list(sys.stdin)==['stop\\n']; time.sleep(.45)"])
        loop=QEventLoop()
        eventos=[]
        def parar():
            eventos.append((tela.encerrar(),tela.encerrar()))
            QTimer.singleShot(30,lambda:eventos.append(tela.parando))
        tela.proc.readyReadStandardOutput.connect(parar)
        tela.proc.finished.connect(loop.quit)
        tela.executar()
        timeout=QTimer(singleShot=True,interval=5000)
        timeout.timeout.connect(loop.quit)
        timeout.start()
        loop.exec()
        self.assertEqual(eventos,[(False,False),True])
        self.assertEqual(tela.proc.state(),QProcess.NotRunning)
        self.assertEqual(tela.proc.exitCode(),0)
        self.assertIsNone(tela.alvo)
        self.assertFalse(tela.parando)

    def test_metricas_fragmentadas(self):
        tela=Espelhamento(SimpleNamespace(modo_simulado=True))
        tela.origem.setCurrentIndex(2)
        tela.alvo="ios-usb"
        tela.proc=Mock()
        tela.proc.readAllStandardOutput.side_effect=[b"PANEL\nSTATS|1170|2532|41.",b"9|3.9|48000|2\n"]
        tela.ler()
        self.assertEqual(tela.palco.currentIndex(),1)
        tela.ler()
        self.assertIn("41.9 FPS",tela.metricas.text())
        self.assertIn("48 kHz",tela.metricas.text())
        tela.mensagem("STOPPING")
        tela.mensagem("STATS|1170|2532|40|3|0|0")
        self.assertFalse(tela.ferramentas.isEnabled())
        tela.finalizar()

    @patch("ui.espelhamento.iphone.disponivel",return_value=True)
    def test_stream_preserva_saida(self,_):
        janela=SimpleNamespace(modo_simulado=False,executar=Mock())
        tela=Espelhamento(janela)
        tela.origem.setCurrentIndex(2)
        tela.stream.setChecked(True)
        tela.executar=Mock()
        tela.alternar()
        janela.executar.call_args.args[1]((Mock(),"captura.exe"))
        self.assertEqual(tela.comando[1][4],"2")
        tela.enviar=Mock()
        tela.ocultar.setChecked(True)
        tela.enviar.assert_called_with("panel 0")
        self.assertEqual(tela.alvo,"ios-usb")
        self.assertFalse(tela.parando)
        tela.cores[1].setValue(120)
        tela.enviar.assert_called_with("color 0 120 100 100")
        tela.restaurar_cores()
        tela.enviar.assert_called_with("color 0 100 100 100")
        tela.finalizar()
