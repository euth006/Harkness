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

    def test_modelo_do_m719(self):
        from ui.mouse3d import manifesto,mapa,modelo_pronto
        self.assertIsNone(modelo_pronto("0000:0001"))
        arquivo,credito=modelo_pronto("25a7:fa7e")
        self.assertIn("gihuder",credito)
        self.assertTrue(arquivo.is_file())
        pecas=manifesto(arquivo)
        botoes={p["botao"]:p for p in pecas if "botao" in p}
        self.assertEqual(set(botoes),set(mapa("25a7:fa7e")))
        self.assertTrue(all(any(p["pressao_mm"]) for p in botoes.values()))
        self.assertEqual({p["zona_rgb"] for p in pecas if "zona_rgb" in p},{"strip","wheel","logo"})
        self.assertFalse([p["node"] for p in pecas if "side_right" in p["node"]])
        texto=arquivo.read_bytes()
        for p in pecas:
            self.assertIn(b'"'+p["node"].encode()+b'"',texto)

    def test_cada_aparelho_so_recebe_o_proprio_modelo(self):
        from types import SimpleNamespace as Ficha
        from ui.imagens import fotos
        from ui.mouse3d import modelo_pronto
        antes=fotos().perfis
        try:
            fotos().perfis={"046d:c08b":Ficha(modelo="Logitech G502 HERO",modelo3d=("g502.glb","Autor · CC0-1.0")),
                            "1532:0001":Ficha(modelo="Razer X",modelo3d=None),
                            "25a7:fa7e":Ficha(modelo="Outra Marca K1",modelo3d=None)}
            self.assertEqual(modelo_pronto("046d:c08b"),(Path("g502.glb"),"Autor · CC0-1.0"))
            self.assertIsNone(modelo_pronto("1532:0001"))
            # Mesmo receptor, mas a ficha diz que é outro mouse.
            self.assertIsNone(modelo_pronto("25a7:fa7e"))
            fotos().perfis["25a7:fa7e"].modelo="Redragon M719RGB-PRO"
            self.assertIsNotNone(modelo_pronto("25a7:fa7e"))
        finally:
            fotos().perfis=antes

    def test_modelo_da_biblioteca_entra_sem_reabrir(self):
        from types import SimpleNamespace as Ficha
        from ui.imagens import fotos
        m=Mouse3D("046d:c08b")
        antes=fotos().perfis
        try:
            self.assertIsNone(m.modelo_atual)
            fotos().perfis={"046d:c08b":Ficha(modelo="Logitech G502 HERO",modelo3d=("g502.glb","Autor · CC0-1.0"),foto=None)}
            fotos().mudou.emit("")
            self.assertEqual(m.modelo_atual,Path("g502.glb"))
            self.assertIn("Autor",m.nota.text())
        finally:
            fotos().perfis=antes
            m.close()

    def test_manifesto_ausente_ou_invalido(self):
        from tempfile import TemporaryDirectory
        from ui.mouse3d import manifesto
        with TemporaryDirectory() as pasta:
            glb=Path(pasta)/"x.glb"
            self.assertEqual(manifesto(glb),[])
            for ruim in ("{","[]",'{"pecas":3}','{"pecas":["a"]}'):
                glb.with_suffix(".parts.json").write_text(ruim,"utf8")
                self.assertEqual(manifesto(glb),[])

    def test_roda_na_caixa_nao_rola_a_pagina_e_conta_uma_vez(self):
        import time
        from PySide6.QtCore import QPoint, QPointF
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QScrollArea,QVBoxLayout,QWidget
        from ui import rolagem
        rolagem.instalar()
        def esperar(s):
            fim=time.monotonic()+s
            while time.monotonic()<fim:
                QApplication.processEvents()
                time.sleep(.002)
        for uid in ("25a7:fa7e","046d:c08b"):
            rolo=QScrollArea()
            corpo=QWidget()
            v=QVBoxLayout(corpo)
            v.addWidget(m:=Mouse3D(uid))
            fim=QWidget()
            fim.setFixedHeight(3000)
            v.addWidget(fim)
            rolo.setWidget(corpo)
            rolo.setWidgetResizable(True)
            rolo.resize(700,600)
            rolo.show()
            esperar(.06)
            def girar(w,passos):
                for _ in range(passos):
                    QTest.wheelEvent(rolo.windowHandle(),QPointF(w.mapTo(rolo,w.rect().center())),QPoint(0,-120))
                    esperar(.03)
            try:
                girar(m.esquema,5)
                esperar(.2)
                self.assertEqual(rolo.verticalScrollBar().value(),0)
                self.assertEqual(m.giro,5*18)
                self.assertIn("Para baixo",m.indicacao.text())
                girar(m.titulo,2)
                esperar(.2)
                self.assertGreater(rolo.verticalScrollBar().value(),0)
                self.assertEqual(m.giro,7*18)
            finally:
                rolo.close()

    @unittest.skipIf(os.environ.get("QT_QPA_PLATFORM")=="offscreen","o carregador 3D precisa de uma tela")
    def test_so_as_caixas_movem_o_mouse(self):
        from PySide6.QtCore import QPoint
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QWidget,QVBoxLayout
        for uid in ("25a7:fa7e","046d:c08b"):
            j=QWidget()
            j.desenvolvimento=True
            QVBoxLayout(j).addWidget(m:=Mouse3D(uid))
            j.resize(1000,640)
            j.show()
            try:
                for _ in range(60):
                    QTest.qWait(100)
                    if m.quick and (m.modelo_atual is None or m.quick.rootObject().property("bound")):
                        break
                r=m.quick.rootObject()
                vista=lambda: [r.property(k) for k in ("angle","pitch","distance","panX","panY")]
                inicio=vista()
                c=m.quick.rect().center()
                QTest.mousePress(m.quick,Qt.LeftButton,Qt.NoModifier,c)
                QTest.mouseMove(m.quick,c+QPoint(90,40))
                QTest.mouseRelease(m.quick,Qt.LeftButton,Qt.NoModifier,c+QPoint(90,40))
                QTest.mouseDClick(m.quick,Qt.LeftButton,Qt.NoModifier,c)
                m.selecionar(4)
                r.setProperty("wheelTurn",180.)
                self.assertEqual(vista(),inicio)
                QTest.qWait(160)
                caixa=QPoint(c.x()-250-60,c.y()+(35 if uid=="25a7:fa7e" else 0))  # Etiqueta do botão 4, com 8 e com 5 botões.
                m.soltar()
                QTest.mouseMove(m.quick,caixa)
                QTest.mouseClick(m.quick,Qt.LeftButton,Qt.NoModifier,caixa)
                self.assertEqual((r.property("physical"),m.fisico,m.indicacao.text()),(0,0,""))
                self.assertEqual(r.property("focused"),4)
                self.assertNotEqual(vista(),inicio)
                QTest.mouseClick(m.quick,Qt.LeftButton,Qt.NoModifier,caixa)
                self.assertEqual(vista(),inicio)
                QTest.mouseMove(m.quick,c)
                QTest.mouseClick(m.quick,Qt.LeftButton,Qt.NoModifier,c)
                self.assertEqual((r.property("physical"),m.fisico),(1,1))
            finally:
                j.close()

    @unittest.skipIf(os.environ.get("QT_QPA_PLATFORM")=="offscreen","o carregador 3D precisa de uma tela")
    def test_malha_calculada_so_quando_falta_modelo(self):
        from tempfile import TemporaryDirectory
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QWidget,QVBoxLayout
        j=QWidget()
        j.desenvolvimento=True
        QVBoxLayout(j).addWidget(m:=Mouse3D("25a7:fa7e"))
        j.resize(1000,640)
        j.show()
        try:
            for _ in range(80):
                QTest.qWait(100)
                if m.quick and m.quick.rootObject().property("bound"):
                    break
            self.assertTrue(m.quick.rootObject().property("settled"))
            self.assertEqual(m.malhas,[])  # Calcular a malha custa quase 1 s e aqui ninguém a veria.
            with TemporaryDirectory() as tmp:
                ruim=Path(tmp)/"ruim.glb"
                ruim.write_bytes(b"isto nao e um modelo")
                m.carregar_modelo(str(ruim))
                for _ in range(40):
                    QTest.qWait(50)
                    if m.malhas:
                        break
            self.assertTrue(m.malhas)  # O arquivo não abriu: a forma de reserva aparece.
        finally:
            j.close()

    def test_caixas_seguem_os_botoes_da_biblioteca(self):
        from types import SimpleNamespace as Ficha
        from ui.imagens import fotos
        from ui.mouse3d import INVADER,PADRAO,mapa
        def ficha(**b):
            return {"046d:c08b":Ficha(modelo="X",modelo3d=None,foto=None,especificacoes={"botoes":b} if b else {})}
        antes=fotos().perfis
        m=Mouse3D("046d:c08b")
        try:
            self.assertEqual(list(m.alvos),[1,2,3,4,5])
            self.assertIn("ainda não informa",m.nota.text())
            m.selecionar(5)
            for b,total in ((dict(total=3),3),(dict(total=4),4),(dict(configuraveis=6),6),(dict(total=11),11),(dict(total=20),20)):
                fotos().perfis=ficha(**b)
                fotos().mudou.emit("")
                self.assertEqual(list(m.botoes),list(range(1,total+1)))
                self.assertEqual(list(m.alvos),list(m.botoes))
                self.assertIn(f"{total} botões",m.nota.text())
                m.esquema.grab()
                self.assertEqual(list(m.esquema.pontos),list(m.botoes))
                self.assertIn(m.n,(0,5))
                m.iluminar("#ff0000","Static",100)
            self.assertEqual(m.botoes[20],"Botão 20")
            fotos().perfis=ficha(total=4)
            self.assertEqual(mapa("046d:c08b")[4],"Botão 4")
            fotos().perfis=ficha(total=5000)
            self.assertEqual(mapa("046d:c08b"),PADRAO)
            self.assertEqual(mapa("25a7:fa7e"),INVADER)
        finally:
            fotos().perfis=antes
            m.close()

    def test_botao_que_o_mouse_nao_tem(self):
        from types import SimpleNamespace as Ficha
        from PySide6.QtTest import QTest
        from ui.imagens import fotos
        antes=fotos().perfis
        fotos().perfis={"046d:c08b":Ficha(modelo="X",modelo3d=None,foto=None,especificacoes={"botoes":{"total":3}})}
        m=Mouse3D("046d:c08b")
        m.show()
        try:
            QTest.mouseClick(m.titulo,Qt.BackButton)
            self.assertEqual((m.fisico,m.indicacao.text()),(0,"Pressionado   Voltar"))
        finally:
            fotos().perfis=antes
            m.close()

    @unittest.skipIf(os.environ.get("QT_QPA_PLATFORM")=="offscreen","precisa de tela para o 3D")
    def test_luz_fraca_nao_fica_preta_e_troca_de_modelo_acerta_os_pontos(self):
        import shutil
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QWidget,QVBoxLayout
        w=QWidget()
        w.desenvolvimento=True
        QVBoxLayout(w).addWidget(m:=Mouse3D("25a7:fa7e"))
        w.resize(1240,520)
        w.show()
        def lista(nome):
            v=r.property(nome)
            return v.toVariant() if hasattr(v,"toVariant") else v
        def espera(ok):
            for _ in range(400):
                if ok():
                    return
                QTest.qWait(20)
            self.fail("o 3D não ficou pronto")
        try:
            espera(lambda:m.quick and m.quick.rootObject().property("bound"))
            r=m.quick.rootObject()
            for cor,canal in (("#ffffff",None),("#ff0000",0),("#0000ff",2)):
                m.iluminar(cor,"Static",10)
                zonas=lista("zones")
                self.assertEqual({z["name"] for z in zonas},{"strip","logo","wheel"})
                for z in zonas:
                    base=z["mat"].property("baseColor").getRgbF()[:3]
                    if canal is None:
                        self.assertGreater(min(base),.7,z["name"])
                    else:
                        self.assertGreater(base[canal],.55,z["name"])
                        self.assertEqual(max(base),base[canal],z["name"])
            fraca=r.property("led").valueF()
            m.iluminar("#0000ff","Static",100)
            self.assertGreater(r.property("led").valueF(),fraca+.3)
            # Quando a HarknessHIDLib entrega o arquivo, o modelo é trocado com a tela aberta.
            with TemporaryDirectory(ignore_cleanup_errors=True) as pasta:
                f=Path(m.modelo_atual)
                for x in f.parent.glob(f.stem+".*"):
                    shutil.copy(x,Path(pasta)/x.name)
                m.mostrar_modelo(Path(pasta)/f.name)
                QTest.qWait(60)
                espera(lambda:r.property("bound"))
                a,b=(lista("anchors3d")[n]["mid"].x()*1000 for n in (0,1))
                self.assertLess(a,-8)
                self.assertGreater(b,8)
        finally:
            w.close()
            w.deleteLater()

    def test_iluminacao_mostra_o_3d_com_beta_ja_ligado(self):
        from types import SimpleNamespace as N
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QWidget,QVBoxLayout
        from ui.ajustes_mouse import Luz
        for ligado in (True,False):
            j=QWidget()
            j.desenvolvimento=ligado
            j.info=N(id="25a7:fa7e",tipo="mouse",nome="M719",marca="Redragon",modelo=None)
            j.previas={}
            l=Luz(j)
            QVBoxLayout(j).addWidget(l)
            j.show()
            QTest.qWait(50)
            try:
                self.assertEqual(l.modelo3d.isVisible(),ligado)
            finally:
                j.close()

    def test_escolher_no_2d_nao_parece_aperto(self):
        from PySide6.QtTest import QTest
        m=Mouse3D("25a7:fa7e")
        m.resize(700,600)
        m.show()
        QTest.qWait(50)
        try:
            QTest.mouseClick(m.alvos[4],Qt.LeftButton)
            self.assertEqual((m.n,m.fisico,m.indicacao.text()),(4,0,""))
            QTest.mouseClick(m.esquema,Qt.LeftButton,Qt.NoModifier,m.esquema.pontos[6].center().toPoint())
            self.assertEqual((m.n,m.fisico),(6,0))
            QTest.mouseClick(m.titulo,Qt.LeftButton)
            self.assertEqual(m.fisico,1)
        finally:
            m.close()

    @unittest.skipIf(os.environ.get("QT_QPA_PLATFORM")=="offscreen","o carregador 3D precisa de uma tela")
    def test_luz_e_clique_no_modelo(self):
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QWidget,QVBoxLayout
        from PySide6.QtQml import QQmlExpression,qmlContext
        j=QWidget()
        j.desenvolvimento=True
        QVBoxLayout(j).addWidget(m:=Mouse3D("25a7:fa7e",iluminacao=True))
        j.show()
        def ler(codigo):
            raiz=m.quick.rootObject()
            e=QQmlExpression(qmlContext(raiz),raiz,codigo)
            v=e.evaluate()
            self.assertFalse(e.hasError(),e.error().toString())
            return v[0] if isinstance(v,tuple) else v
        try:
            for _ in range(60):
                QTest.qWait(100)
                if m.quick and m.quick.rootObject().property("bound"):
                    break
            self.assertEqual((ler("keys.length"),ler("zones.length")),(8,3))
            luz="zones.map(z=>z.mat.emissiveFactor).map(v=>[v.x,v.y,v.z].map(c=>c>0?1:0).join('')).join()"
            m.iluminar("#ff0000","Static",100)
            self.assertEqual(ler(luz),"100,100,100")
            m.iluminar("#0000ff","Static",100)
            self.assertEqual(ler(luz),"001,001,001")
            m.iluminar("#0000ff","Off",100)
            self.assertEqual(ler(luz),"000,000,000")
            for n in range(1,9):
                lugar=f"(n=>{{let k=keys.find(k=>k.number===n).node;return [k.x,k.y,k.z,k.eulerRotation.x].join()}})({n})"
                antes=ler(lugar)
                m.prop("physical",n)
                QTest.qWait(120)
                self.assertNotEqual(ler(lugar),antes)
                m.prop("physical",0)
                QTest.qWait(220)
                for a,b in zip(ler(lugar).split(","),antes.split(",")):
                    self.assertAlmostEqual(float(a),float(b),4)
        finally:
            j.close()

    @unittest.skipIf(os.environ.get("QT_QPA_PLATFORM")=="offscreen","o carregador 3D precisa de uma tela")
    def test_roda_e_traseira_do_m719_tem_cores_separadas(self):
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QWidget,QVBoxLayout
        j=QWidget()
        j.desenvolvimento=True
        QVBoxLayout(j).addWidget(m:=Mouse3D("25a7:fa7e"))
        j.resize(1000,640)
        j.show()
        try:
            for _ in range(100):
                QTest.qWait(50)
                if m.quick and m.quick.rootObject().property("bound"):
                    break
            r=m.quick.rootObject()
            self.assertTrue(r.property("whiteShell"))
            r.setProperty("labels",False)
            def tons(cor,roda):
                """Quantos pontos bem vermelhos, verdes e azuis a tela mostra."""
                m.iluminar(cor,"Static",100)
                m.iluminar_roda(roda)
                QTest.qWait(200)
                img=m.quick.grabFramebuffer()
                conta=[0,0,0]
                for y in range(0,img.height(),2):
                    for x in range(0,img.width(),2):
                        c=img.pixelColor(x,y).getRgb()[:3]
                        i=c.index(max(c))
                        conta[i]+=c[i]>sorted(c)[1]+70
                return conta
            vermelho,_,azul=tons("#ff0000",("#0000ff","Static"))
            self.assertGreater(vermelho,20)
            self.assertGreater(azul,5)
            vermelho2,_,azul2=tons("#ff0000",("#0000ff","Off"))
            self.assertGreater(vermelho2,20)
            self.assertLess(azul2,azul/4)  # Só a roda apagou.
            _,verde,azul3=tons("#00ff00",("#0000ff","Static"))
            self.assertGreater(verde,20)
            self.assertGreater(azul3,5)  # A roda não acompanhou a troca de trás.
            self.assertGreater(tons("#ff0000",None)[0],vermelho)  # Sem LED próprio, ela segue a luz principal.
        finally:
            j.close()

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
