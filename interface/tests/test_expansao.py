import json
import os
import tempfile
import unittest
import zlib
from types import SimpleNamespace
from unittest.mock import Mock,patch

os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from PySide6.QtCore import QSettings,Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest
from contrato import BackendSimulado,ErroDispositivo
from periferic import controle
from periferic.controles import sony,zona,resistencia,Leitor
from periferic.layouts import FORMATOS,filas,detectar
from periferic.dispositivos import REFERENCIA,identificar
from periferic.inventario import generico
from periferic.perfis import perfil,plano
from ui import tema
from ui.teclado import Teclado
from ui.preferencias import historico,SEMANA
from ui.notificacoes import Notificacoes


class Expansao(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.cfg = QSettings(tmp.name+"/config.ini",QSettings.IniFormat)
        self.backend = BackendSimulado()
        self.e = self.backend.estado(controle.M719)

    def test_perfil(self):
        d = json.loads(json.dumps(perfil(self.e)))
        self.assertEqual(plano(self.e,d),[])
        d["ajustes"]["dpi"][0]=2000
        self.assertEqual(plano(self.e,d),[("definir_dpi",(2000,1))])
        d["ajustes"]["botoes"]["Left (1)"]="Right click"
        with self.assertRaises(ValueError):
            plano(self.e,d)
        with self.assertRaises(ValueError):
            plano(self.e,dict(d,modelo="outro"))

    def test_estagios(self):
        inicio = self.e.dpi_estagios[:]
        self.backend.definir_quantidade(self.e.id,1)
        self.assertEqual(self.e.estagio_ativo,1)
        self.backend.definir_quantidade(self.e.id,5)
        self.assertEqual(self.e.dpi_estagios,inicio)
        with self.assertRaises(ErroDispositivo):
            self.backend.definir_quantidade(self.e.id,6)
        self.assertFalse(controle.confirmar({"stages":[400]},"count",2,None))

    def test_formatos(self):
        self.assertEqual(detectar(self.backend.listar()[2]),"65%")
        for f in FORMATOS:
            for idioma in (0x416,0x409,0x411,0x40c):
                teclas = list(filter(bool,sum(filas(f,idioma),[])))
                self.assertEqual(len(teclas),len(set(teclas)))
        self.assertIn("Num9",sum(filas("100%"),[]))
        self.assertNotIn("Num9",sum(filas("80% · TKL"),[]))

    def test_campo_privado(self):
        t = Teclado(self.cfg,QAction(),True)
        t.show()
        self.app.processEvents()
        t.teste.campo.setFocus()
        QTest.keyClicks(t.teste.campo,"abc")
        self.assertEqual(t.teste.campo.text(),"abc")
        t.teste.evento("A",True)
        t.teste.evento("B",True)
        self.assertEqual(len(t.teste.pressionadas),2)
        t.hide()
        self.assertFalse(t.teste.campo.text())
        self.assertFalse(t.teste.pressionadas)
        self.assertFalse(t.teste.timer.isActive())
        t.deleteLater()

    def test_notificacoes(self):
        j = SimpleNamespace(_cfg=self.cfg,modo_simulado=False,_avisados=set(),limite=20)
        n = Notificacoes(j)
        n.atualizar(self.backend.listar())
        n.percentual.setValue(12)
        n.ocultar.setChecked(True)
        self.assertEqual(n.limite(self.e.id),12)
        self.assertFalse(n.permitido(self.e.id))
        self.assertTrue(n.permitido("outro"))
        n.opcoes["geral"].setChecked(False)
        self.assertFalse(n.permitido("outro"))

    def test_historico(self):
        historico(self.cfg,"mouse",1,100)
        historico(self.cfg,"mouse",2,90)
        pontos = historico(self.cfg,"mouse",SEMANA+2,30)
        self.assertEqual(pontos,[(2,90),(SEMANA+2,30)])

    def test_controles(self):
        self.assertEqual(zona(.03,.02,.1),(0.,0.))
        self.assertEqual(zona(1.,0.,.1),(1.,0.))
        d = bytearray(64)
        d[0]=1
        d[1:5]=bytes([128]*4)
        d[8]=40
        d[53]=5
        bus,_,nomes,xy,_ = sony(0x0ce6,d)
        self.assertEqual((bus,nomes,xy),("USB",["×"],[0]*4))
        self.assertIsNone(sony(0x0ce6,d[:10]))
        bt = bytearray(78)
        bt[0]=17
        self.assertIsNone(sony(0x05c4,bt))
        bt[-4:]=zlib.crc32(bytes([161])+bt[:-4]).to_bytes(4,"little")
        self.assertEqual(sony(0x05c4,bt)[0],"Bluetooth")

    def test_saida_usb(self):
        self.assertEqual(resistencia(0)[11],5)
        self.assertEqual(resistencia(3)[11:22],resistencia(3)[22:33])
        with self.assertRaises(ValueError):
            resistencia(9)
        with patch("hid.device") as dev:
            l=Leitor(("DualSense",0x0ce6,b"teste"))
            with self.assertRaises(OSError):
                l.gatilhos(2)
            dev.return_value.write.assert_not_called()
            l.bus="USB"
            dev.return_value.write.return_value=48
            l.gatilhos(2)
            l.fechar()
            dev.return_value.write.assert_called_with(bytes(resistencia(0)))

    def test_comandos_cabem_no_canal_do_controle(self):
        """O Windows confirma o tamanho do canal: 32 no DualShock 4, 48 no DualSense e 64 no Edge."""
        for pid,canal in ((0x05c4,32),(0x09cc,32),(0x0ce6,48),(0x0df2,64)):
            with self.subTest(pid=hex(pid)), patch("hid.device") as dev:
                escrever = dev.return_value.write
                escrever.return_value = canal
                l = Leitor(("Sony",pid,b"teste"))
                l.bus = "USB"
                l.vibrar(50)
                self.assertTrue(l.vibrando)
                l.cor((1,2,3))
                if canal>32:
                    l.gatilhos(2)
                l.fechar()
                self.assertFalse(l.vibrando)
                self.assertTrue(all(len(c.args[0])<=canal for c in escrever.call_args_list))
                escrever.return_value = -1
                with self.assertRaises(OSError):
                    l.vibrar(50)

    def test_modelos(self):
        self.assertGreater(len(REFERENCIA),700)
        info = identificar(generico("054c:0ce6",[{}]),[{}])
        self.assertEqual((info.tipo,info.nome),("controle","DualSense"))
        self.assertFalse(info.suportado)

    def test_audio(self):
        from array import array
        from periferic.voz import Voz,PRESETS
        voz = Voz(48000)
        ruído = array("h",[10]*960).tobytes()
        for _ in range(30):
            dados,pico = voz.processar(ruído,PRESETS["Jogos"])
        self.assertEqual(pico,0)
        entrada = array("h",[30000,-30000]*480).tobytes()
        dados,pico = voz.processar(entrada,PRESETS["Comunicação"])
        self.assertEqual(len(entrada),len(dados))
        self.assertTrue(0<pico<=32768)

    def test_tema(self):
        from pathlib import Path
        import re
        self.assertIn(tema.ACCENT,tema.ESTILO)
        self.assertNotIn("$",tema.ESTILO)
        imagens = re.findall(r'url\("([^"]+)"\)',tema.ESTILO)
        self.assertEqual(len(set(imagens)),3)
        self.assertTrue(all(Path(i).is_file() for i in imagens))
