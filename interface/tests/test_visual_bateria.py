import os
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")

from contrato import InfoDispositivo, EstadoDispositivo, Conexao, EstadoBateria
from periferic.drivers import familias
from ui.bandeja import linhas, cor, bateria_icone
from ui.mouse3d import Mouse3D
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QUrl, Qt


class Protocolos(unittest.TestCase):
    def test_bit(self):
        p=familias.pedido_bit(7)
        self.assertEqual(p[:8],bytes([8,sum(p[2:])&255,0x72,2,0,1,7,1]))
        self.assertEqual(familias.pedido_bit(8,True,True)[:8],bytes([8,0x7d,0x72,2,0,0,8,1]))
        self.assertEqual(familias.resposta_bit(bytes([8,0x72,0,0,0,7,1,0]),7,True),0)
        self.assertIsNone(familias.resposta_bit(bytes([8,0x72,0,0,0,8,1,77]),7,True))
        with self.assertRaises(OSError):
            familias.resposta_bit(bytes([8,0x72,255,0,0,7,1,77]),7,True)

    def test_porta(self):
        i=dict(path=b"p",usage_page=0xff05,usage=1,bus_type=1)
        caps=lambda _: (0xff05,1,64,64,0)
        self.assertEqual(familias.porta("373b:1216",[i],caps),b"p")
        self.assertIsNone(familias.porta("373b:11cb",[i],caps))
        self.assertIsNone(familias.porta("373b:1216",[i,dict(i,path=b"z")],caps))
        self.assertIsNone(familias.porta("373b:1216",[i],lambda _:(0xff05,1,17,17,0)))

    def test_compx(self):
        r=bytearray(17)
        r[0:2]=bytes([8,4])
        r[6]=72
        r[16]=(0x55-sum(r[:16]))&255
        self.assertTrue(familias.resposta_compx(r,4))
        r[6]=0
        self.assertFalse(familias.resposta_compx(r,4))

    def test_sc580(self):
        r=bytearray(32)
        r[0]=0x30;r[4:8]=b"M137";r[12:15]=bytes([1,100,1])
        r[31]=sum(r[4:31])&255
        e=EstadoDispositivo("088d:062e")
        self.assertTrue(familias.sc580_resposta(r,e))
        self.assertIsNone(e.bateria_percent)
        self.assertEqual(e.bateria_estado,EstadoBateria.CARREGANDO)
        r[12:15]=bytes([0,0,1]);r[31]=sum(r[4:31])&255
        e=EstadoDispositivo("089d:062f")
        self.assertTrue(familias.sc580_resposta(r,e))
        self.assertEqual(e.bateria_percent,0)
        r[31]^=1
        self.assertFalse(familias.sc580_resposta(r,e))


class Visual(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def test_bandeja(self):
        i=InfoDispositivo("m","Marca","Mouse","mouse",1,2,True,Conexao.SEM_FIO)
        e=EstadoDispositivo("m",conexao=i.conexao,bateria_percent=0)
        self.assertEqual(linhas([i],{"m":e})[0][1],0)
        e.online=False
        self.assertIsNone(linhas([i],{"m":e})[0][1])
        self.assertNotEqual(cor(0),cor(None))
        self.assertFalse(bateria_icone(0).isNull())

    def test_popup_sem_consulta(self):
        from types import SimpleNamespace
        from PySide6.QtWidgets import QMainWindow,QMenu,QSystemTrayIcon,QLabel
        from PySide6.QtGui import QIcon
        from ui.bandeja import Bandeja
        j=QMainWindow()
        j._cfg=Mock()
        j._cfg.value.side_effect=lambda k,d:d
        j.modo_simulado=True
        j.icone_app=QIcon()
        j.bandeja=QSystemTrayIcon(j)
        j.coletar=Mock()
        j.restaurar=Mock()
        j.mostrar_config=Mock()
        i=InfoDispositivo("m","Marca","Mouse","mouse",1,2,True,Conexao.SEM_FIO)
        j.infos=[i]
        j.estados={"m":EstadoDispositivo("m",conexao=i.conexao,bateria_percent=42)}
        m=Bandeja(j,QMenu(j))
        try:
            m.atualizar()
            m.render()
            self.assertTrue(any(l.text()=="42%" for l in m.popup.findChildren(QLabel)))
            for modo in ("menor","principal","alternar","individual","app"):
                m.escolher(modo)
                m.animar()
            j.coletar.assert_not_called()
            self.assertEqual(len(m.dados),1)
        finally:
            m.parar()
            j.close()

    def test_beta_3d(self):
        from tempfile import TemporaryDirectory
        from PySide6.QtCore import QSettings
        from PySide6.QtWidgets import QWidget
        from ui.comportamento import Comportamento
        with TemporaryDirectory() as pasta:
            j=QWidget()
            j.modo_simulado=False
            j._cfg=QSettings(str(Path(pasta)/"prefs.ini"),QSettings.IniFormat)
            cfg=Comportamento(j)
            m=Mouse3D("25a7:fa7e",iluminacao=True)
            m.setParent(j)
            j.show()
            try:
                self.assertFalse(j.desenvolvimento)
                self.assertFalse(m.opcoes_beta.isVisible())
                m.alternar.setChecked(True)
                self.assertIsNone(m.quick)
                cfg.salvar("desenvolvimento",True)
                self.assertTrue(m.opcoes_beta.isVisible())
                j._cfg.sync()
                j.desenvolvimento=False
                cfg=Comportamento(j)
                self.assertTrue(j.desenvolvimento)
                cfg.salvar("desenvolvimento",False)
                m.mostrar_previa()
                self.assertIsNone(m.quick)
                self.assertTrue(m.esquema.isVisible())
                self.assertFalse(m.opcoes_beta.isVisible())
            finally:
                j.close()

    def test_mapa(self):
        m=Mouse3D("25a7:fa7e")
        sinais=[]
        m.escolhido.connect(sinais.append)
        m.alvos[4].click()
        self.assertEqual(sinais,[4])
        self.assertTrue(m.alvos[4].isChecked())
        m.definir("0000:0001")
        self.assertEqual(len(m.alvos),5)
        m.iluminar("#ff0000","Static",75)
        self.assertEqual(m.previa,("#ff0000","Static",75))
        m.close()

    def test_clique_fisico_nao_remapeia(self):
        from PySide6.QtTest import QTest
        m=Mouse3D("25a7:fa7e")
        m.show()
        try:
            m.selecionar(7)
            QTest.mouseClick(m.esquema,Qt.ForwardButton)
            self.assertEqual((m.fisico,m.n),(4,7))
            QTest.qWait(330)
            self.assertEqual((m.fisico,m.n),(0,7))
            m.definir("0001:0002")
            QTest.mouseClick(m.esquema,Qt.BackButton)
            self.assertEqual(m.fisico,4)
        finally:
            m.close()

    def test_qml(self):
        from PySide6.QtQuickWidgets import QQuickWidget
        q=QQuickWidget()
        caminho=Path(__file__).resolve().parents[1]/"ui"/"MouseView.qml"
        q.setSource(QUrl.fromLocalFile(str(caminho)))
        self.assertIsNotNone(q.rootObject(),str(q.errors()))
        q.rootObject().setProperty("selected",4)
        self.assertEqual(q.rootObject().property("selected"),4)
        root=q.rootObject()
        self.assertEqual((root.property("angle"),root.property("pitch")),(0,0))
        root.setProperty("physical",5)
        self.assertEqual(root.property("angle"),0)
        root.clickButton(4)
        self.assertGreater(root.property("angle"),0)
        q.close()
