"""Visualização 3D do mouse, só para quem tem modelo próprio; os demais ficam na vista 2D. Sem enviar comandos de hardware."""
from pathlib import Path
import json
import os
import re
from functools import lru_cache
from PySide6.QtCore import Qt, Signal, QUrl, QTimer, QRectF, QEvent
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QLinearGradient, QFont, QPixmap
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QGridLayout, QApplication, QComboBox, QSlider, QCheckBox, QColorDialog
from . import motor_grafico, tema
from .vidro import cobrir, pintar
from shiboken6 import isValid
from .widgets import Painel, rotulo

# A ordem física do M719 é a documentada pelo driver. Para outros modelos o mapa é ilustrativo.
PADRAO = {1:"Esquerdo",2:"Direito",3:"Central",4:"Voltar",5:"Avançar"}
INVADER = {1:"Esquerdo",2:"Direito",3:"Central",4:"Avançar",5:"Voltar",6:"Fire",7:"DPI +",8:"DPI −"}


MAXIMO = 24  # Acima disto o número não é de um mouse: vale como não informado.


def m719(uid):
    return bool(uid and uid.startswith(("25a7:fa7e","25a7:fab0")))


def luz_da_roda(e):
    """(cor, efeito) do LED da roda, ou None se ela não tem luz separada da principal.

    No M719 a roda mostra a cor do estágio de DPI em uso, com efeito próprio. Outro mouse só entra
    se o modelo dele disser "luz_propria" na roda, o que pede confirmação no aparelho real.
    """
    modo=e.indicador.get("mode")
    if not e.cor_estagio or not modo:
        return None
    return (e.cor_estagio,modo) if m719(e.id) or any(
        p.get("zona_rgb")=="wheel" and p.get("luz_propria") is True for p in pecas_do(e.id)) else None


def pecas_do(uid):
    """Peças do modelo 3D pronto deste aparelho, ou [] se ele não tem um."""
    pronto=modelo_pronto(uid)
    return manifesto(pronto[0]) if pronto else []


def numeros(uid):
    """Botões que a HarknessHIDLib informa para este mouse, ou () se ela ainda não informa.

    As peças numeradas do modelo 3D vêm antes do total da ficha: cada caixa aponta para uma peça que existe.
    """
    from .imagens import fotos
    pecas={p["botao"] for p in pecas_do(uid) if type(p.get("botao")) is int and 0<p["botao"]<=MAXIMO}
    if pecas:
        return tuple(sorted(pecas))
    botoes=(getattr(fotos().perfis.get(uid),"especificacoes",None) or {}).get("botoes",{})
    total=botoes.get("total") or botoes.get("configuraveis") or 0
    return tuple(range(1,total+1)) if total<=MAXIMO else ()


def mapa(uid):
    """Número e nome de cada botão. A quantidade é a da biblioteca, e vale para qualquer mouse."""
    nomes=INVADER if m719(uid) else PADRAO
    ns=numeros(uid)
    if not ns:
        return dict(nomes)
    if ns==(1,2,3,4):  # O quarto botão tanto pode ser Voltar quanto DPI.
        nomes={n:nomes[n] for n in (1,2,3)}
    nomes={**nomes,**{p["botao"]:p["nome"] for p in pecas_do(uid) if p.get("nome") and type(p.get("botao")) is int}}
    return {n:nomes.get(n,f"Botão {n}") for n in ns}


MODELOS = Path(__file__).with_name("fotos")/"modelos3d"


def modelo_pronto(uid):
    """(GLB, crédito) feito para este aparelho, ou None. Nunca empresta o modelo de outro.

    Vale o da HarknessHIDLib, achado pelo perfil do aparelho. O M719 tem uma cópia local enquanto a biblioteca não responde.
    """
    from .imagens import fotos
    ficha = fotos().perfis.get(uid)
    if ficha and ficha.modelo3d:
        return Path(ficha.modelo3d[0]),ficha.modelo3d[1]
    arquivo = MODELOS/"redragon-m719rgb-pro-56f9298256.glb"
    # O receptor é de um fabricante de chips: se a ficha disser outro modelo, este não serve.
    if m719(uid) and (not ficha or "M719" in ficha.modelo.upper()) and arquivo.is_file():
        return arquivo,"forma baseada em um modelo de gihuder (CC BY 4.0)"
    return modelo_local(ficha.modelo) if ficha else None


_falhas = set()  # Arquivos que não abriram; None quando foi a placa de vídeo que falhou.
no_lugar = ""  # "parada" ou "2d", quando a pessoa escolhe o que aparece no lugar do 3D que falhou.


@lru_cache(maxsize=4)
def _indice(pasta,_mudanca):
    """{"Marca Modelo": (GLB, crédito, imagem parada ou None)} dos modelos desta pasta."""
    achados = {}
    for lista in sorted(pasta.glob("*.parts.json")):
        base = lista.name.removesuffix(".parts.json")
        glb,foto = lista.with_name(base+".glb"),lista.with_name(base+".webp")
        try:
            d = json.loads(lista.read_text("utf8"))
            if glb.is_file():
                achados.setdefault(f'{d["marca"]} {d["modelo"]}',
                                   (glb,str(d.get("credito") or "modelo guardado neste PC"),foto if foto.is_file() else None))
        except (OSError,ValueError,KeyError,TypeError):
            continue
    return achados


def locais():
    """O índice da pasta de modelos, relido só quando ela muda."""
    try:
        return _indice(MODELOS,MODELOS.stat().st_mtime_ns)
    except OSError:
        return {}


def imagem_parada(uid):
    """Arquivo com a imagem do próprio modelo 3D deste aparelho, ou None."""
    from .imagens import fotos
    ficha = fotos().perfis.get(uid)
    nome = "Redragon M719RGB-PRO" if m719(uid) and (not ficha or "M719" in ficha.modelo.upper()) else ficha and ficha.modelo
    return locais().get(nome,(None,)*3)[2]


def falhou(uid):
    """O aparelho tem modelo 3D, mas ele não abriu neste PC."""
    pronto = modelo_pronto(uid) if _falhas else None
    return bool(pronto) and (None in _falhas or pronto[0] in _falhas)


def tem_3d(uid):
    """O mesmo de modelo_pronto, mas só quando este PC consegue mostrar. Quem tem 3D não mostra o 2D."""
    if os.environ.get("QT_QPA_PLATFORM")=="offscreen" or None in _falhas:
        return None
    pronto=modelo_pronto(uid)
    return pronto if pronto and pronto[0] not in _falhas else None


def modelos_que_nao_abrem():
    """Nomes dos modelos do app que o Qt não consegue abrir. O teste do instalador usa: sem o leitor de GLB, falham todos."""
    from PySide6.QtQml import QQmlComponent,QQmlEngine
    motor=QQmlEngine()
    peca=QQmlComponent(motor)
    peca.setData(b"import QtQuick3D.AssetUtils\nRuntimeLoader { property bool abriu: status===RuntimeLoader.Success }",QUrl())
    ruins=[]
    for glb in sorted(MODELOS.glob("*.glb")):
        o=peca.create()
        if o:
            o.setProperty("source",QUrl.fromLocalFile(str(glb)))
        if not o or not o.property("abriu"):
            ruins.append(glb.name)
        if o:
            o.deleteLater()
    return ruins


def modelo_local(modelo):
    """Modelo guardado neste PC cujo manifesto tem a mesma marca e o mesmo modelo da ficha, letra por letra."""
    achado=locais().get(modelo)
    return achado and achado[:2]


# A biblioteca e o 3D dão nomes diferentes às mesmas zonas.
ZONAS = {"roda":"wheel","faixa":"strip"}
ACABAMENTOS = ("fosco","fosco-grosso","acetinado","brilhante","borracha")


def limpar(p):
    """Um campo de aparência inválido some, e a peça fica com o visual do próprio arquivo."""
    p=dict(p)
    if not re.fullmatch("#[0-9a-fA-F]{6}",str(p.get("cor"))):
        p.pop("cor",None)
    if p.get("acabamento") not in ACABAMENTOS:
        p.pop("acabamento",None)
    nome=p.get("nome")
    if not (isinstance(nome,str) and 0<len(nome)<=24 and nome.isprintable() and not set("<>&")&set(nome)):
        p.pop("nome",None)
    if isinstance(p.get("zona_rgb"),str):
        p["zona_rgb"]=ZONAS.get(p["zona_rgb"],p["zona_rgb"])
    return p


def manifesto(arquivo):
    """Peças do <id>.parts.json ao lado do GLB. Sem ele, o modelo aparece, mas não responde."""
    lista = Path(arquivo).with_suffix(".parts.json")
    try:
        marca = lista.stat()
        return [dict(p) for p in _pecas(lista,marca.st_mtime_ns,marca.st_size)]
    except (OSError,ValueError,KeyError,TypeError,AttributeError):
        return []


@lru_cache(maxsize=16)
def _pecas(lista,*_marca):
    return [limpar(p) for p in json.loads(lista.read_text("utf8"))["pecas"] if isinstance(p.get("node"),str)]


def zonas_de_luz(uid,arquivo=None):
    """Zonas que o mouse acende, com os nomes do 3D. None quando ninguém informa; vazio quando ele não tem luz."""
    from .imagens import fotos
    pecas=manifesto(arquivo) if arquivo else []
    if pecas:
        return {p["zona_rgb"] for p in pecas if isinstance(p.get("zona_rgb"),str)}
    luz=(getattr(fotos().perfis.get(uid),"especificacoes",None) or {}).get("iluminacao",{})
    return {ZONAS.get(z["zona"],z["zona"]) for z in luz.get("zonas",())} or None


class Esquema(QWidget):
    """Vista superior genérica, também disponível sem GPU."""
    def __init__(self,painel):
        super().__init__()
        self.painel=painel
        self.setMinimumHeight(152)
        self.setMouseTracking(True)
        self.pontos={}
        self.hover=0
        self.foto=None

    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.translate(self.width()/2-44,8)
        branco=m719(self.painel.uid)
        if branco and self.foto is None:
            self.foto=QPixmap(str(Path(__file__).with_name("fotos")/"m719.webp"))
        if branco and not self.foto.isNull():
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            from .produto import contorno_m719
            p.save()
            p.translate(-36,-10)
            p.scale(156/800,156/800)
            p.setClipPath(contorno_m719())
            p.drawPixmap(0,0,self.foto)
            p.restore()
            coords={1:(-21,10),2:(109,10),3:(109,45),4:(-21,80),5:(-21,115),6:(-21,45),7:(109,80),8:(109,115)}
            destinos={1:(25,23),2:(63,23),3:(44,26),4:(8,62),5:(8,80),6:(8,39),7:(44,52),8:(44,68)}
            for n,(x,y) in coords.items():
                p.setPen(QPen(QColor(tema.CLARO if n==self.painel.n else "#666666"),1))
                p.drawLine(x,y,*destinos[n])
        else:
            grad=QLinearGradient(0,0,88,135)
            grad.setColorAt(0,QColor("#585858"))
            grad.setColorAt(1,QColor("#272727"))
            p.setBrush(grad)
            p.setPen(QPen(QColor("#7c7c7c"),1))
            p.drawRoundedRect(QRectF(0,0,88,136),38,38)
            p.drawLine(44,4,44,60)
            p.drawLine(8,59,80,59)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#111111"))
            p.drawRoundedRect(QRectF(38,15,12,24),5,5)
            cor,modo,brilho=self.painel.previa
            p.setBrush(QColor(cor if modo!="Off" else "#575d62"))
            p.drawEllipse(QRectF(39,104,10,10))
            coords={1:(21,27),2:(67,27),3:(44,26),4:(-9,66),5:(-9,92),6:(-9,39),7:(44,51),8:(44,77)}
        self.pontos={}
        f=QFont(self.font())
        f.setPixelSize(10)
        p.setFont(f)
        for n in self.painel.botoes:
            x,y=coords.get(n) or (-37-24*((n-9)//5),14+26*((n-9)%5))
            r=QRectF(x-10,y-10,20,20)
            self.pontos[n]=r.translated(self.width()/2-44,8)
            ativo=n in (self.painel.n,self.hover,self.painel.fisico)
            p.setPen(QPen(QColor(tema.CLARO if ativo else "#8c8c8c"),1))
            p.setBrush(QColor(tema.CLARO if ativo else "#0f0f0f"))
            p.drawEllipse(r)
            p.setPen(QColor(tema.SOBRE_CLARO if ativo else "white"))
            p.drawText(r,Qt.AlignCenter,f"{n:02}")
        p.end()

    def alvo(self,e):
        return next((n for n,r in self.pontos.items() if r.contains(e.position())),0)

    def mouseMoveEvent(self,e):
        alvo=self.alvo(e)
        if alvo==self.hover:
            return
        self.hover=alvo
        self.setToolTip(self.painel.dica_botao(alvo))
        self.update()

    def leaveEvent(self,e):
        self.hover=0
        self.setToolTip("")
        self.update()

    def mousePressEvent(self,e):
        if e.button()!=Qt.LeftButton:
            return
        n=self.alvo(e)
        if n:
            self.painel.clicar(n)


class Cantos(QWidget):
    """O 3D é sempre um retângulo opaco. Isto repinta o vidro do painel por cima dos quatro cantos."""
    def __init__(self,palco,painel):
        super().__init__(palco)
        self.painel=painel
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        palco.installEventFilter(self)
        self.resize(palco.size())

    def eventFilter(self,obj,e):
        if e.type()==QEvent.Resize:
            self.resize(e.size())
        return False

    def paintEvent(self,_):
        fora,dentro=QPainterPath(),QPainterPath()
        fora.addRect(QRectF(self.rect()))
        dentro.addRoundedRect(QRectF(self.rect()),16,16)
        onde=self.mapTo(self.painel,self.rect().topLeft())
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            p.setClipPath(fora.subtracted(dentro))
            p.translate(-onde)
            cobrir(p,self.painel)
            pintar(p,self.painel)


# O que uma tela pode ter mudado na vista e outra não: volta ao normal antes de trocar de painel.
PADROES = {"selected":0,"physical":0,"wheelTurn":0,"wheelOwn":False,"speed":1,"direction":1,"logoOn":True,"wheelOn":True}


def vista_da(janela):
    """O único 3D da janela, que passa de painel em painel. Montar um por tela custava tempo e memória."""
    vista = getattr(janela,"_vista3d",None)
    return vista if vista is not None and isValid(vista) else None


def guardar_vista(tela):
    """Tira o 3D de uma tela que vai ser descartada, para ele não ser apagado junto."""
    vista = vista_da(tela.window())
    if vista and tela.isAncestorOf(vista):
        vista.dono.perder()
        vista.hide()
        vista.setParent(tela.window())


class Mouse3D(Painel):
    escolhido = Signal(int)
    apontou = Signal(int)  # Botão sob o ponteiro ou apertado no mouse; 0 quando acaba.
    def __init__(self,uid=None,iluminacao=False):
        super().__init__()
        cabecalho=QHBoxLayout()
        cabecalho.setSpacing(12)
        self.lay.addLayout(cabecalho)
        self.titulo=rotulo("Visualização do mouse","h2")
        cabecalho.addWidget(self.titulo)
        self.uid=uid
        self.botoes=mapa(uid)
        self.n=0
        self.fisico=0
        self.pulso=QTimer(self,singleShot=True,interval=270)
        self.pulso.timeout.connect(self.soltar)
        self.quick=None  # A vista 3D, enquanto ela está neste painel.
        self.ajustes={}
        self.foco=0
        self.modelo_atual=None
        self.previa=(tema.ACCENT,"Off",100)
        self.roda=None  # (cor, efeito) quando a roda tem luz própria.
        self.nota=self.add(rotulo("",wrap=True))
        self.indicacao=rotulo("","ok")
        cabecalho.addWidget(self.indicacao)
        cabecalho.addStretch()
        self.nomes={}
        self.ultimo_giro=None
        self.area=QWidget()
        self.lay.addWidget(self.area)
        self.grade=QGridLayout(self.area)
        self.alvos={}
        self.esquema=Esquema(self)
        self.grade.addWidget(self.esquema,0,0,1,3)
        self.gerar_2d()
        self.espera=rotulo("Preparando o 3D…")
        self.espera.setAlignment(Qt.AlignCenter)
        self.espera.setFixedHeight(400)
        self.espera.hide()
        self.lay.addWidget(self.espera)
        self.luzes=QWidget()
        opcoes=QVBoxLayout(self.luzes)
        opcoes.setContentsMargins(0,0,0,0)
        if iluminacao:
            self.lay.addWidget(self.luzes)
        if iluminacao:
            controles=QHBoxLayout()
            self.efeito=QComboBox()
            for nome,codigo in (("Desligado","Off"),("Estático","Static"),("Respiração","Breathing single"),("Neon","Neon"),("Arco-íris","Rainbow"),("Ciclo","Cycle"),("Pulsação","Pulse"),("Onda","Wave"),("Reativo","Reactive")):
                self.efeito.addItem(nome,codigo)
            self.efeito.setToolTip("Simula o efeito de luz no modelo 3D sem gravar no dispositivo.")
            self.efeito.currentIndexChanged.connect(lambda _:self.iluminar(self.previa[0],self.efeito.currentData(),self.previa[2]))
            controles.addWidget(self.efeito)
            self.vel=QSlider(Qt.Horizontal)
            self.vel.setToolTip('Ajusta a velocidade do efeito de luz na prévia virtual.')
            self.vel.setRange(1,30)
            self.vel.setValue(10)
            self.vel.valueChanged.connect(lambda v:self.prop("speed",v/10))
            controles.addWidget(rotulo("Velocidade"))
            controles.addWidget(self.vel)
            inverter=QCheckBox("Inverter")
            inverter.toggled.connect(lambda v:self.prop("direction",-1 if v else 1))
            controles.addWidget(inverter)
            opcoes.addLayout(controles)
            zonas=QHBoxLayout()
            self.caixas_luz={}
            for nome,prop in (("Logo","logoOn"),("Roda","wheelOn")):
                b=QCheckBox(nome)
                b.setChecked(True)
                b.toggled.connect(lambda v,k=prop:self.prop(k,v))
                zonas.addWidget(b)
                self.caixas_luz["wheel" if prop=="wheelOn" else "logo"]=b
            cor=QPushButton("Cor virtual",objectName="btn")
            cor.clicked.connect(self.escolher_cor)
            zonas.addWidget(cor)
            self.cor_roda=QPushButton("Cor virtual da roda",objectName="btn")
            self.cor_roda.setToolTip("Muda só a luz da roda na prévia, sem gravar no mouse.")
            self.cor_roda.clicked.connect(self.escolher_cor_roda)
            self.cor_roda.hide()
            zonas.addWidget(self.cor_roda)
            opcoes.addLayout(zonas)
            opcoes.addWidget(rotulo("Efeitos e zonas virtualizados. A gravação usa somente os controles do driver abaixo.",wrap=True))
        self.vida=QTimer(self)
        self.vida.setInterval(350)
        self.vida.timeout.connect(self.suspender)
        self.definir(uid)
        from .imagens import fotos
        fotos().mudou.connect(self.biblioteca_mudou)

    def mostrar_luzes(self):
        """Só ficam os controles das zonas que o mouse tem. Sem informação, ficam todos."""
        zonas=zonas_de_luz(self.uid,self.modelo_atual)
        self.luzes.setVisible(zonas!=set() and self.luzes.parentWidget() is not None)  # Sem dono, viraria uma janela solta.
        for zona,caixa in getattr(self,"caixas_luz",{}).items():
            caixa.setVisible(zonas is None or zona in zonas)

    def showEvent(self,event):
        super().showEvent(event)
        QApplication.instance().installEventFilter(self)
        self.conferir()

    def hideEvent(self,event):
        QApplication.instance().removeEventFilter(self)
        self.soltar()
        super().hideEvent(event)

    def eventFilter(self,obj,event):
        tipo=event.type()
        if tipo not in (QEvent.MouseButtonPress,QEvent.MouseButtonDblClick,QEvent.Wheel):
            return False
        if not isinstance(obj,QWidget) or obj.window()!=self.window() or not self.isVisible():
            return False
        if tipo==QEvent.Wheel:
            palco=next((w for w in (self.quick,self.espera) if w and w.isVisible()),self.area)
            dentro=palco.isVisible() and palco.rect().contains(palco.mapFromGlobal(event.globalPosition().toPoint()))
            delta=event.angleDelta().y()
            # O Qt oferece o mesmo giro a cada elemento de baixo para cima: conta uma vez só.
            if delta and event.timestamp()!=self.ultimo_giro:
                self.ultimo_giro=event.timestamp()
                self.indicacao.setText("Roda  ·  "+("Para cima" if delta>0 else "Para baixo"))
                self.giro=getattr(self,"giro",0)-delta/120*18
                self.prop("wheelTurn",self.giro)
                self.pulso.start()
            if dentro:  # Ali a roda está sendo testada: a página fica parada.
                event.accept()
            return dentro
        nomes={Qt.LeftButton:"Esquerdo",Qt.RightButton:"Direito",Qt.MiddleButton:"Central",
               Qt.BackButton:"Voltar",Qt.ForwardButton:"Avançar"}
        nome=nomes.get(event.button())
        if event.button()==Qt.LeftButton and self.na_caixa(obj,event):
            return False  # O clique escolhe um botão; mostrá-lo como aperto do esquerdo confundiria.
        if nome:
            self.fisico=next((n for n,s in self.botoes.items() if s==nome),0)
            self.indicacao.setText(f"Pressionado   {self.fisico:02}   ·   {nome}" if self.fisico else f"Pressionado   {nome}")
            self.prop("physical",self.fisico)
            self.apontou.emit(self.fisico)
            self.esquema.update()
            self.pulso.start()
        return False

    def na_caixa(self,obj,event):
        if obj is self.quick:
            return bool(self.quick.rootObject().property("hovered"))
        return obj in self.alvos.values() or obj is self.esquema and bool(self.esquema.alvo(event))

    def soltar(self):
        self.fisico=0
        self.prop("physical",0)
        self.apontou.emit(0)
        self.indicacao.clear()
        self.esquema.update()

    def dica_botao(self,n):
        return self.alvos[n].toolTip() if n in self.alvos else ""

    def dica_3d(self):
        if self.quick:
            n=self.quick.rootObject().property("hovered")
            self.quick.setToolTip(self.dica_botao(n))
            self.apontou.emit(n)

    def gerar_2d(self):
        for b in self.alvos.values():
            self.grade.removeWidget(b)
            b.hide()
            b.deleteLater()
        self.alvos={}
        pos={1:(0,0),2:(0,2),3:(0,1),4:(2,0),5:(3,0),6:(1,0),7:(1,1),8:(2,1)}
        for n,nome in self.botoes.items():
            b=QPushButton(f"{n:02} · {nome}",objectName="ficha")
            b.setToolTip(f"Seleciona o botão {n:02} ({nome}) na prévia para consultar sua função.")
            b.setCheckable(True)
            b.clicked.connect(lambda _,v=n:self.clicar(v))
            r,c=pos.get(n) or (4+(n-9)//3,(n-9)%3)
            self.grade.addWidget(b,r+1,c)
            self.alvos[n]=b

    def definir(self,uid):
        novos=mapa(uid)
        if novos!=self.botoes or m719(uid)!=m719(self.uid):
            self.uid,self.botoes=uid,novos
            self.gerar_2d()
            self.selecionar(self.n if self.n in novos else 0)
            self.prop("numbers",list(novos))
            self.prop("whiteShell",m719(uid))
            self.foco=0
            if self.quick:
                self.quick.rootObject().restart()
        self.uid=uid
        pronto=tem_3d(uid)
        self.mostrar_modelo(pronto and pronto[0])
        self.nota.setText(("As luzes seguem a cor e o efeito escolhidos. " if zonas_de_luz(uid,pronto[0])!=set() else "")
                          +f"3D: {pronto[1]}." if pronto else
                          "O 3D falhou nesta placa de vídeo. Reinicie o Harkness para tentar o modo compatível." if None in _falhas else
                          "" if m719(uid) else
                          f"Vista ilustrativa com {len(novos)} botões, como informa a HarknessHIDLib." if numeros(uid) else
                          "Vista ilustrativa. A HarknessHIDLib ainda não informa quantos botões este mouse tem.")
        self.conferir()
        self.definir_funcoes(self.nomes)
        self.esquema.update()

    def biblioteca_mudou(self,_=""):
        """A ficha do aparelho chega depois da conexão: o modelo dela entra sem reabrir a página."""
        pronto=tem_3d(self.uid)
        if (pronto and pronto[0])!=self.modelo_atual or mapa(self.uid)!=self.botoes:
            self.definir(self.uid)

    def definir_funcoes(self,funcoes):
        """Função atual de cada botão, por número, para as etiquetas do 3D."""
        self.nomes=dict(funcoes)
        casas=range(1,max(self.botoes)+1)
        self.prop("names",[self.botoes.get(n,"") for n in casas])
        self.prop("actions",[self.nomes.get(n,"") for n in casas])

    def prop(self,k,v):
        self.ajustes[k]=v
        if self.quick and self.quick.rootObject():
            self.quick.rootObject().setProperty(k,v)

    def selecionar(self,n):
        self.n=n
        self.esquema.update()
        for k,b in self.alvos.items():
            b.setChecked(k==n)
        self.prop("selected",n)

    def clicar(self,n):
        self.selecionar(n)
        self.escolhido.emit(n)

    def iluminar(self,cor,modo,brilho):
        self.previa=(cor,modo,brilho)
        self.esquema.update()
        self.prop("previewColor",QColor(cor))
        self.prop("effect",modo)
        self.prop("brightness",brilho/100)
        self.iluminar_roda(self.roda)

    def iluminar_roda(self,luz):
        """(cor, efeito) da roda quando ela tem LED próprio. None: a roda acompanha a luz principal."""
        self.roda=luz
        cor,modo=luz or self.previa[:2]
        self.prop("wheelColor",QColor(cor))
        self.prop("wheelEffect",modo)
        self.prop("wheelOwn",bool(luz))
        if hasattr(self,"cor_roda"):
            self.cor_roda.setVisible(bool(luz))
        zonas=zonas_de_luz(self.uid,self.modelo_atual)
        if 3 in self.alvos and (zonas is None or "wheel" in zonas):
            self.alvos[3].setStyleSheet("border-bottom:3px solid "+(cor if modo!="Off" else "#454b53"))

    def escolher_cor_roda(self):
        cor=QColorDialog.getColor(QColor(self.roda[0]),self)
        if cor.isValid():
            self.iluminar_roda((cor.name(),self.roda[1]))

    def escolher_cor(self):
        cor=QColorDialog.getColor(QColor(self.previa[0]),self)
        if cor.isValid():
            self.iluminar(cor.name(),self.previa[1],self.previa[2])

    def mostrar_modelo(self,arquivo):
        self.modelo_atual=arquivo
        self.mostrar_luzes()
        if self.quick and self.quick.modelo!=arquivo:
            self.quick.modelo=arquivo
            raiz=self.quick.rootObject()
            raiz.setProperty("manifest",manifesto(arquivo) if arquivo else [])
            raiz.setProperty("modelFile",QUrl.fromLocalFile(str(arquivo)) if arquivo else QUrl())

    def conferir(self):
        """Mostra o 3D de quem tem modelo próprio e a vista 2D dos demais."""
        tres=bool(self.modelo_atual)
        self.area.setVisible(not tres)
        self.espera.setVisible(tres and not self.quick)
        if self.quick:
            self.quick.setVisible(tres)
            self.prop("running",tres and self.isVisible())
        elif tres and self.isVisible():
            vista=vista_da(self.window())
            if vista and vista.modelo==self.modelo_atual:
                self.abrir_3d()
                return
            QTimer.singleShot(320,self,self.abrir_3d)  # Depois da entrada da página, que dura 260 ms.
        self.vida.start() if tres and self.quick else self.vida.stop()
        self.lay.invalidate()
        self.setMinimumHeight(self.lay.minimumSize().height())
        if self.parentWidget() and self.parentWidget().layout():
            externo=self.parentWidget().layout()
            externo.invalidate()
            externo.activate()
            self.parentWidget().updateGeometry()
        self.updateGeometry()

    def abrir_3d(self):
        if self.quick or not self.modelo_atual or not self.isVisible():
            return
        vista=vista_da(self.window()) or self.criar_vista()
        if vista:
            self.receber(vista)

    def criar_vista(self):
        try:
            from PySide6.QtQuickWidgets import QQuickWidget
        except ImportError:
            self.falha(None)
            return
        motor_grafico.tentar("3d")
        QTimer.singleShot(2500,lambda:motor_grafico.confirmar("3d"))
        q=QQuickWidget(self)
        q.setClearColor(QColor(Qt.transparent))
        q.setResizeMode(QQuickWidget.SizeRootObjectToView)
        q.setFixedHeight(400)
        q.cantos=Cantos(q,self)
        q.dono=q.modelo=None
        q.setSource(QUrl.fromLocalFile(str(Path(__file__).with_name("MouseView.qml"))))
        if not q.rootObject():
            q.deleteLater()
            self.falha(None)
            return
        def faltou():
            arquivo=q.modelo
            QTimer.singleShot(0,q,lambda:q.dono and q.dono.falha(arquivo))
        q.sceneGraphError.connect(lambda *_:q.dono and q.dono.falha_grafica())
        q.rootObject().chosen.connect(lambda n:q.dono and q.dono.clicar(n))
        q.rootObject().hoveredChanged.connect(lambda:q.dono and q.dono.dica_3d())
        q.rootObject().missing.connect(faltou)
        self.window()._vista3d=q
        return q

    def receber(self,q):
        """Traz a vista para este painel com a cor, os botões e a posição que ele mostrava."""
        if q.dono:
            q.dono.perder()
        q.dono=q.cantos.painel=self
        self.quick=q
        raiz=q.rootObject()
        self.ajustes.update(whiteShell=m719(self.uid),numbers=list(self.botoes))
        for k,v in {**PADROES,**self.ajustes}.items():
            raiz.setProperty(k,v)
        raiz.setProperty("still",True)
        raiz.restart()
        if self.foco and q.modelo==self.modelo_atual:
            raiz.setProperty("focused",self.foco)
            raiz.focusButton(self.foco)
        raiz.setProperty("still",False)
        self.lay.insertWidget(self.lay.indexOf(self.area),q)
        self.selecionar(self.n)
        self.iluminar(*self.previa)
        self.mostrar_modelo(self.modelo_atual)
        self.definir_funcoes(self.nomes)
        self.conferir()

    def perder(self):
        """Outra tela levou a vista: guarda a posição para quando ela voltar."""
        raiz=self.quick.rootObject()
        raiz.setProperty("hovered",0)
        self.foco=raiz.property("focused")
        self.quick.dono=self.quick=None
        self.vida.stop()
        self.espera.setVisible(bool(self.modelo_atual))

    def falha(self,arquivo):
        """O 3D não abriu: este arquivo, ou qualquer um quando None, sai de todas as páginas, e a pessoa escolhe o que fica no lugar."""
        _falhas.add(arquivo)
        from . import sem_3d
        from .imagens import fotos
        fotos().mudou.emit("")
        sem_3d.avisar(self.window(),self.uid)

    def falha_grafica(self,*_):
        motor_grafico.recusar()
        self.falha(None)

    def suspender(self):
        if self.quick:
            ativo=self.isVisible() and bool(self.modelo_atual) and not self.window().isMinimized()
            self.prop("running",ativo)
            if not ativo and self.quick.isVisible():
                self.quick.hide()
            elif ativo and not self.quick.isVisible():
                self.quick.show()
