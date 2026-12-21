import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch,Mock
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from PySide6.QtWidgets import QApplication
from ui.espelhamento import Espelhamento


class TesteApple(unittest.TestCase):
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
        self.assertEqual(args[4:],["0","1920","OpenPeriferic","1","2"])
        tela.parar()
        tela.fontes[1].click()
        self.assertEqual(tela.limite_ios.findText("120"),-1)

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
