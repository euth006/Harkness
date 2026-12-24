"""Teste de controles e perfis locais, ativos somente nesta página."""
import ctypes as c
import json
from PySide6.QtCore import QTimer,Qt
from PySide6.QtGui import QColor,QPainter,QPen
from PySide6.QtWidgets import (QWidget,QVBoxLayout,QHBoxLayout,QComboBox,QPushButton,QSlider,
                               QInputDialog,QColorDialog,QCheckBox)
from periferic.controles import Leitor,listar,zona,PS,BOTOES,DIRECOES
from periferic.remapeamento import CODIGOS
from .icones import BotaoIcone
from .inicio import topo
from .regua import MiniRegua,cor_carga
from .retorno import feito
from .widgets import Painel,Vazio,rotulo
from . import tema


class Analogicos(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumHeight(156)
        self.pontos = [(0,0),(0,0)]
        self.zona = 0

    def paintEvent(self,e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        for n,(x,y) in enumerate(self.pontos):
            a,b = self.width()*(1+2*n)//4,69
            p.setPen(QPen(QColor(tema.TEXT3),1))
            p.setBrush(QColor(0,0,0,72))
            p.drawEllipse(a-60,b-60,120,120)
            z = int(60*self.zona)
            p.setBrush(QColor(255,255,255,26))
            p.drawEllipse(a-z,b-z,2*z,2*z)
            p.setBrush(QColor(tema.ACCENT))
            p.drawEllipse(a+round(x*55)-6,b-round(y*55)-6,12,12)
            p.drawText(a-55,151,f"X {x:+.2f}    Y {y:+.2f}")
        p.end()


class Controles(QWidget):
    def __init__(self,janela):
        super().__init__()
        self.j = janela
        self.leitor = None
        self.enviadas = set()
        self.regras = {}
        self.perfis = {}
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.ler)
        self.revisao = QTimer(self)
        self.revisao.timeout.connect(self.revisar)
        self.ultima = []
        self.motor = QTimer(self,singleShot=True)
        self.motor.timeout.connect(lambda:self.vibrar(0))
        v = QVBoxLayout(self)
        v.setContentsMargins(0,0,0,0)
        v.setSpacing(16)
        v.addLayout(topo("Controles","Teste botões, analógicos e vibração, e crie atalhos de teclado.",
                         BotaoIcone("Atualizar","girar","btn","volta",self.buscar))[0])
        h = QHBoxLayout()
        v.addLayout(h)
        self.lista = QComboBox()
        self.lista.setToolTip('Selecione o controle a testar e configurar.')
        self.lista.currentIndexChanged.connect(self.abrir)
        h.addWidget(self.lista,1)
        def botao(h,t,fn):
            b = QPushButton(t,objectName="btn")
            b.clicked.connect(fn)
            h.addWidget(b)
            return b
        self.status = rotulo("",wrap=True)
        v.addWidget(self.status)
        self.vazio = Painel()
        self.vazio.add(Vazio("controle","Nenhum controle encontrado","Conecte um controle Xbox ou PlayStation por cabo ou sem fio. Ele aparece aqui em alguns segundos."))
        v.addWidget(self.vazio)
        self.p = p = Painel("Teste de botões e analógicos")
        v.addWidget(p)
        self.bateria = p.add(QWidget(objectName="transparente"))
        h = QHBoxLayout(self.bateria)
        h.setContentsMargins(0,0,0,0)
        h.setSpacing(16)
        h.addWidget(rotulo("Bateria"))
        self.l_bateria = rotulo("","valor")
        h.addWidget(self.l_bateria)
        self.regua = MiniRegua()
        h.addWidget(self.regua,1)
        h = QHBoxLayout()
        p.lay.addLayout(h)
        self.l_virtual = rotulo("","meta",True)
        h.addWidget(self.l_virtual,1)
        self.completo = botao(h,"Ler dados completos",self.completar)
        self.completo.setToolTip("O controle passa a enviar bateria e touchpad por Bluetooth até ser desligado.")
        self.dados = p.add(rotulo("Aguardando leitura","valor",True))
        from .dualsense import DualSense
        self.dual=p.add(DualSense())
        self.xy = p.add(Analogicos())
        self.z = QSlider(Qt.Horizontal)
        self.z.setToolTip('Ignora pequenos movimentos do analógico apenas no teste.')
        self.z.setRange(0,60)
        self.legenda = rotulo("")
        self.z.valueChanged.connect(self.rotular)
        p.add(self.legenda)
        p.add(self.z)
        h = QHBoxLayout()
        p.lay.addLayout(h)
        self.intensidade = QSlider(Qt.Horizontal)
        self.intensidade.setToolTip('Define a força da vibração de teste.')
        self.intensidade.setRange(0,100)
        self.intensidade.setValue(25)
        h.addWidget(self.intensidade)
        self.vib = botao(h,"Vibrar por 300 ms",lambda:self.vibrar(self.intensidade.value()))
        self.rgb = botao(h,"Cor da barra USB",self.cor)
        self.gatilho = QComboBox()
        self.gatilho.setToolTip('Escolha a resistência dos gatilhos antes de aplicar a L2 e R2.')
        self.gatilho.addItems(["Resistência desativada","Leve","Suave","Média","Firme"])
        self.acionar = botao(h,"Aplicar L2 e R2",self.aplicar_gatilhos)
        h.insertWidget(h.count()-1,self.gatilho)
        p.add(rotulo("Perfis locais","h2"))
        h = QHBoxLayout()
        p.lay.addLayout(h)
        self.perfil = QComboBox()
        self.perfil.setToolTip('Carrega os ajustes salvos para este controle.')
        self.perfil.currentIndexChanged.connect(self.carregar)
        h.addWidget(self.perfil,1)
        botao(h,"Salvar como…",self.salvar)
        botao(h,"Excluir",self.excluir)
        h = QHBoxLayout()
        p.lay.addLayout(h)
        self.a,self.b = QComboBox(),QComboBox()
        self.a.setToolTip("Selecione o botão do controle que acionará o atalho.")
        self.b.setToolTip("Escolha a tecla enviada ao Windows ou remova o atalho.")
        self.b.addItems(["Sem atalho",*CODIGOS])
        self.a.currentTextChanged.connect(self.exibir)
        self.b.activated.connect(self.mapear)
        h.addWidget(self.a,1)
        h.addWidget(self.b,1)
        self.ativar = QCheckBox("Enviar teclas ao Windows")
        self.ativar.toggled.connect(self.soltar)
        h.addWidget(self.ativar)
        p.add(rotulo("Experimental · A zona morta afeta o teste. Os atalhos adicionam teclas sem bloquear os botões originais. Deixe esta página aberta para usar o perfil. Ao sair, as teclas são liberadas.",wrap=True))
        v.addStretch()

    def rotular(self):
        self.legenda.setText(f"Zona morta do teste   {self.z.value()}%")

    def showEvent(self,e):
        self.buscar()
        self.revisao.start(4000)

    def revisar(self):
        if self.j.modo_simulado:
            return
        itens = listar()
        if itens!=self.ultima:
            self.buscar(itens)
        elif self.leitor:
            self.leitor.carga()
        elif itens:
            self.abrir()

    def hideEvent(self,e):
        self.revisao.stop()
        self.parar()

    def buscar(self,itens=None):
        self.ultima = [] if self.j.modo_simulado else itens if isinstance(itens,list) else listar()
        self.parar()
        self.lista.blockSignals(True)
        self.lista.clear()
        for item in self.ultima:
            self.lista.addItem(item[0],item)
        self.lista.blockSignals(False)
        self.abrir()

    def abrir(self):
        self.parar()
        self.p.hide()
        item = self.lista.currentData()
        self.vazio.setHidden(bool(item))
        self.lista.setVisible(bool(item))
        self.status.setVisible(bool(item))
        self.status.setText("" if item else "Nenhum controle acessível por XInput ou HID Sony. Conecte e clique em Atualizar.")
        if not item:
            return
        try:
            self.leitor = Leitor(item)
            self.falhas = 0
        except (OSError,ValueError) as exc:
            self.status.setText(str(exc))
            return
        self.chave = "controles/"+("sony"+str(item[1]) if item[2] else "xinput"+str(item[1]))
        self.a.clear()
        self.a.addItems([k for k in ((*DIRECOES,*PS) if item[2] else BOTOES) if k])
        self.vib.setVisible(not item[2])
        self.intensidade.setVisible(not item[2])
        self.rgb.hide()
        self.gatilho.hide()
        self.acionar.hide()
        self.status.setText("Aguardando relatório de entrada compatível…")
        self.dados.clear()
        self.xy.hide()
        self.completo.hide()
        self.mostrar_carga(None)
        self.l_virtual.setText(self.sobre_virtual(item))
        self.l_virtual.setVisible(bool(self.l_virtual.text()))
        try:
            self.perfis = json.loads(self.j._cfg.value(self.chave,"{}"))
            if not isinstance(self.perfis,dict):
                self.perfis = {}
        except ValueError:
            self.perfis = {}
        self.atualizar_perfis()
        self.p.show()
        self.timer.setTimerType(Qt.PreciseTimer)
        self.timer.start(15)

    def sobre_virtual(self,item):
        """Diz qual controle os jogos recebem quando um programa cria um virtual."""
        if item[3]:
            return f"Controle virtual criado pelo driver {item[3]}. É este que os jogos recebem. A bateria aparece no controle físico."
        driver = next((i[3] for i in self.ultima if i[3]),"")
        return f"O driver {driver} está com um controle virtual ligado. Os jogos podem receber o virtual em vez deste." if driver else ""

    def mostrar_carga(self,carga):
        texto = str(carga or "")
        self.bateria.setVisible(bool(texto))
        if texto:
            self.l_bateria.setText(texto)
            self.regua.setVisible(carga.percent is not None)
            if carga.percent!=self.regua.percent:
                self.regua.definir(carga.percent,cor_carga(carga.percent))

    def completar(self):
        self.completo.hide()
        self.falhas = 0
        try:
            self.leitor.completar()
        except (OSError,ValueError) as exc:
            self.j.aviso(str(exc),erro=True)

    def atualizar_perfis(self,nome=""):
        self.perfil.clear()
        self.perfil.addItem("Novo perfil","")
        for k in self.perfis:
            self.perfil.addItem(k,k)
        self.perfil.setCurrentIndex(max(0,self.perfil.findData(nome)))
        self.carregar()

    def carregar(self):
        self.ativar.setChecked(False)
        d = self.perfis.get(self.perfil.currentData(),{})
        self.regras = d.get("mapa",{}).copy()
        self.z.setValue(d.get("zona",10))
        self.gatilho.setCurrentIndex(d.get("resistencia",0))
        self.intensidade.setValue(d.get("vibracao",25))
        self.rotular()
        self.exibir()

    def salvar(self):
        nome,ok = QInputDialog.getText(self,"Perfil do controle","Nome do perfil")
        if ok and nome.strip():
            k = nome.strip()
            self.perfis[k] = dict(mapa=self.regras.copy(),resistencia=self.gatilho.currentIndex(),zona=self.z.value(),vibracao=self.intensidade.value())
            self.j._cfg.setValue(self.chave,json.dumps(self.perfis))
            self.atualizar_perfis(k)
            feito(self.perfil,"Perfil do controle salvo.")

    def excluir(self):
        k = self.perfil.currentData()
        if k in self.perfis:
            del self.perfis[k]
            self.j._cfg.setValue(self.chave,json.dumps(self.perfis))
            self.atualizar_perfis()

    def exibir(self):
        self.b.setCurrentIndex(max(0,self.b.findText(self.regras.get(self.a.currentText(),""))))

    def mapear(self,i):
        self.ativar.setChecked(False)
        if i:
            self.regras[self.a.currentText()] = self.b.currentText()
        else:
            self.regras.pop(self.a.currentText(),None)

    def enviar(self,novas):
        for scan in novas ^ self.enviadas:
            flags = int(scan>255) | (2 if scan in self.enviadas else 0)
            vk = c.windll.user32.MapVirtualKeyW(scan,3)
            if vk:
                c.windll.user32.keybd_event(vk,scan&255,flags,0)
        self.enviadas = novas

    def soltar(self):
        self.enviar(set())

    def parar(self):
        self.dual.hide()
        self.dual.cor=None
        self.timer.stop()
        self.motor.stop()
        self.ativar.setChecked(False)
        self.soltar()
        if self.leitor:
            try:
                self.leitor.fechar()
            except OSError:
                pass
            self.leitor = None

    def vibrar(self,n):
        if self.leitor:
            try:
                self.leitor.vibrar(n)
                if n:
                    self.motor.start(300)
            except OSError as exc:
                self.status.setText(str(exc))

    def aplicar_gatilhos(self):
        try:
            if self.leitor:
                self.leitor.gatilhos(self.gatilho.currentIndex())
                feito(self.gatilho)
        except OSError as exc:
            self.j.aviso(str(exc),erro=True)

    def cor(self):
        cor = QColorDialog.getColor(parent=self)
        if cor.isValid() and self.leitor:
            try:
                self.leitor.cor(cor.getRgb()[:3])
                self.dual.cor=cor.name()
                feito(self.gatilho)
            except OSError as exc:
                self.j.aviso(str(exc),erro=True)

    def ler(self):
        try:
            leitura = self.leitor.ler()
        except (ValueError,OSError) as exc:
            self.parar()
            self.p.hide()
            self.status.setText(str(exc))
            return
        if not leitura:
            self.falhas += 1
            if self.falhas==16:
                self.soltar()
                self.status.setText("Sem relatório recente. Aguardando entrada compatível.")
                self.dual.hide()
                self.xy.hide()
                self.dados.clear()
                self.mostrar_carga(None)
                if self.leitor.basico:
                    self.status.setText("Este controle está no modo básico do Bluetooth, que não informa bateria nem touchpad.")
                    self.completo.show()
            return
        self.falhas = 0
        self.completo.hide()
        bus,carga,botoes,xy,g = leitura
        ds=self.leitor.id in (0x0ce6,0x0df2)
        self.xy.setVisible(not ds)
        if ds:
            self.dual.mostrar(botoes,xy,g,tuple(self.leitor.contatos))
        usb = bus=="USB" and self.leitor.hid is not None
        self.rgb.setVisible(usb)
        self.vib.setVisible(usb or self.leitor.hid is None)
        self.intensidade.setVisible(usb or self.leitor.hid is None)
        for w in (self.gatilho,self.acionar):
            w.setVisible(self.j.experimentais and usb and self.leitor.id in (0x0ce6,0x0df2))
        self.status.setText("   ·   ".join(x for x in [self.leitor.nome,bus] if x))
        self.mostrar_carga(carga)
        self.dados.setText(f"Gatilhos   {g[0]} / {g[1]}       Botões   "+(" + ".join(botoes) or "—"))
        z = self.xy.zona = self.z.value()/100
        self.xy.pontos = [zona(*xy[:2],z),zona(*xy[2:],z)]
        self.xy.update()
        if self.ativar.isChecked():
            self.enviar({CODIGOS[self.regras[k]] for k in botoes if self.regras.get(k) in CODIGOS})
