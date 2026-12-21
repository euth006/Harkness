import json
import os
import unittest
import wave
from io import BytesIO
from tempfile import TemporaryDirectory
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch,Mock
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from PySide6.QtWidgets import QApplication,QWidget
from periferic import atualizacao as versoes
from periferic.audio import integrada,Saida
from ui.espelhamento import dispositivos,argumentos,endereco,TITULO
from ui.avisos_sonoros import sintetizar,Sons
from ui.atualizacao import Atualizacao


class Central(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def test_canais(self):
        releases=[]
        for tag,beta in [("v2.0.4-beta",True),("v1.3.1",False),("v3.0.0",True)]:
            url=f"https://github.com/a/b/releases/download/{tag}/OpenPeriferic-Setup.exe"
            releases.append(dict(tag_name=tag,prerelease=beta,body="Novidades",assets=[
                dict(state="uploaded",browser_download_url=url)]))
        for canal,esperada in [("estavel","1.3.1"),("beta","2.0.4")]:
            notas=[]
            with patch.object(versoes,"urlopen",return_value=BytesIO(json.dumps(releases).encode())):
                p=versoes.consultar("a/b","1.0.0",canal,notas)
                self.assertEqual((p.versao,p.canal),(esperada,canal))
                self.assertEqual(len(notas),1)

    def test_estavel(self):
        j=QWidget()
        j.executar=Mock()
        with patch("ui.atualizacao.edicao",return_value="Estável 1.0.0"):
            a=Atualizacao(j)
        self.assertTrue(a.inicio.isActive())
        self.assertFalse(a.beta.isChecked())
        self.assertLess(a.inicio.interval(),300000)
        a.parar()

    def test_adb(self):
        itens=dispositivos("a device model:Android\nb unauthorized\nc offline\n192.168.0.8:5555 device model:Wifi")
        self.assertEqual(len(itens),2)
        self.assertIn("USB",itens["a"])
        self.assertIn("Wi-Fi",itens["192.168.0.8:5555"])
        for invalido in ("-s","0.0.0.0:5555","192.168.0.8:70000","127.0.0.1:50"):
            with self.assertRaises(ValueError):
                endereco(invalido)

    def test_captura(self):
        args=argumentos("x","Gamer","Automática","120",12,"h265","auto",["no-audio"])
        self.assertIn("--window-title="+TITULO,args)
        self.assertIn("--max-size=1920",args)
        self.assertIn("--max-fps=120",args)
        self.assertIn("--no-control",args)
        self.assertFalse(any("audio-buffer" in s for s in args))

    def test_audio_fisico(self):
        grupo="c310bea1-8aa2-4f10-8114-ef5ce6722f08"
        s=Saida("out","Headset",True,False,grupo)
        m=Saida("in","Entrada",False,False,grupo)
        self.assertEqual(integrada(s,[m]),"in")
        self.assertIsNone(integrada(s,[m,m]))
        self.assertIsNone(integrada(s,[]))

    def test_gpu_por_motor(self):
        from periferic.desempenho import motores
        self.assertIsNone(motores([]))
        self.assertEqual(motores([("pid_1_luid_x_3D",22),("pid_2_luid_x_3D",32),
                                 ("pid_3_luid_x_video",40)]),54)
        self.assertEqual(motores([("pid_1_luid_x_3D",0)]),0)

    def test_cancelar_medida(self):
        from threading import Event
        from ui.resetexplode import medir
        cancelar=Event()
        cancelar.set()
        self.assertEqual(medir(cancelar),{})

    def test_prazo_ignora_consulta_antiga(self):
        janela=QWidget()
        janela.executar=Mock()
        a=Atualizacao(janela)
        a.consultar()
        concluir=janela.executar.call_args.args[1]
        a.expirar()
        concluir((None,"resposta antiga"))
        self.assertNotIn("resposta antiga",a.texto.text())
        self.assertFalse(a.ocupado)
        a.caixa.hide()
        a.parar()

    def test_tons(self):
        with TemporaryDirectory() as tmp:
            arquivos=[Path(tmp)/f"{i}.wav" for i in (0,1)]
            for i,p in enumerate(arquivos):
                sintetizar(p,i==0)
                with wave.open(str(p)) as som:
                    self.assertEqual(som.getnframes(),19200)
            self.assertNotEqual(arquivos[0].read_bytes(),arquivos[1].read_bytes())

    def test_eventos(self):
        painel=QWidget()
        sons=Sons(painel)
        item=SimpleNamespace(id="1",conexao="usb")
        sons.atualizar([item])
        self.assertFalse(sons.timer.isActive())
        item.bateria_percent=40
        sons.atualizar([item])
        self.assertFalse(sons.timer.isActive())
        item.conexao="wireless"
        sons.atualizar([item])
        self.assertTrue(sons.timer.isActive())
        sons.timer.stop()
