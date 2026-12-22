"""Visualização local genérica. Sem enviar comandos de hardware."""
from pathlib import Path
import os
from PySide6.QtCore import Qt, Signal, QUrl, QTimer, QRectF, QEvent
from PySide6.QtGui import QColor, QPainter, QPen, QLinearGradient, QFont, QPixmap
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QGridLayout, QApplication, QComboBox, QSlider, QCheckBox, QColorDialog, QFileDialog
from . import tema
from .widgets import Painel, rotulo

# A ordem física do M719 é a documentada pelo driver. Para outros modelos o mapa é ilustrativo.
PADRAO = {1:"Esquerdo",2:"Direito",3:"Central",4:"Voltar",5:"Avançar"}
INVADER = {1:"Esquerdo",2:"Direito",3:"Central",4:"Avançar",5:"Voltar",6:"Fire",7:"DPI +",8:"DPI −"}


def mapa(uid):
    return INVADER if uid and uid.startswith(("25a7:fa7e","25a7:fab0")) else PADRAO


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
        branco=mapa(self.painel.uid)==INVADER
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
        for n in mapa(self.painel.uid):
            x,y=coords[n]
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


class Mouse3D(Painel):
    ROTULO_3D = "Visualização 3D (Beta)"
    escolhido = Signal(int)
    def __init__(self,uid=None,iluminacao=False,so_beta=False):
        super().__init__("Visualização do mouse")
        self.so_beta=so_beta  # Na página do mouse a foto já cumpre o papel do 2D.
        self.uid=uid
        self.n=0
        self.fisico=0
        self.pulso=QTimer(self,singleShot=True,interval=270)
        self.pulso.timeout.connect(self.soltar)
        self.quick=None
        self.arquivo=None
        self.previa=(tema.ACCENT,"Off",100)
        self.nota=self.add(rotulo("Geometria genérica • prévia virtual, sem alteração do hardware",wrap=True))
        self.indicacao=self.add(rotulo("","ok"))
        self.indicacao.setFixedHeight(19)
        self.area=QWidget()
        self.lay.addWidget(self.area)
        self.grade=QGridLayout(self.area)
        self.alvos={}
        self.esquema=Esquema(self)
        self.grade.addWidget(self.esquema,0,0,1,3)
        self.gerar_2d()
        self.opcoes_beta=QWidget()
        opcoes=QVBoxLayout(self.opcoes_beta)
        opcoes.setContentsMargins(0,0,0,0)
        self.lay.addWidget(self.opcoes_beta)
        h=QHBoxLayout()
        self.alternar=QPushButton(self.ROTULO_3D,objectName="btn")
        self.alternar.setCheckable(True)
        self.alternar.toggled.connect(self.trocar)
        h.addWidget(self.alternar)
        carregar=QPushButton("GLB/glTF",objectName="btn")
        carregar.setToolTip("Abrir prévia local; geometria sem mapeamento de botões validado")
        carregar.clicked.connect(self.abrir_modelo)
        h.addWidget(carregar)
        h.addStretch()
        opcoes.addLayout(h)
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
            for nome,prop in (("Logo","logoOn"),("Roda","wheelOn")):
                b=QCheckBox(nome)
                b.setChecked(True)
                b.toggled.connect(lambda v,k=prop:self.prop(k,v))
                zonas.addWidget(b)
            cor=QPushButton("Cor virtual",objectName="btn")
            cor.clicked.connect(self.escolher_cor)
            zonas.addWidget(cor)
            opcoes.addLayout(zonas)
            opcoes.addWidget(rotulo("Efeitos e zonas virtualizados. A gravação usa somente os controles do driver abaixo.",wrap=True))
        self.vida=QTimer(self)
        self.vida.setInterval(350)
        self.vida.timeout.connect(self.suspender)
        self.definir(uid)
        self.configurar_beta(False)

    def configurar_beta(self,ativo):
        self.beta=bool(ativo)
        self.opcoes_beta.setVisible(self.beta)
        if self.so_beta:
            self.setVisible(self.beta)
        self.alternar.setEnabled(self.beta and os.environ.get("QT_QPA_PLATFORM")!="offscreen")
        if not self.beta:
            self.alternar.setChecked(False)
            self.tentou=False
            if self.quick:
                self.quick.deleteLater()
                self.quick=None
                self.malhas=[]
            if self.arquivo:
                self.arquivo=None
                self.definir(self.uid)
        elif self.quick is None and self.alternar.isEnabled() and not getattr(self,"tentou",False):
            QTimer.singleShot(0,self,self.mostrar_previa)

    def showEvent(self,event):
        super().showEvent(event)
        QApplication.instance().installEventFilter(self)
        self.configurar_beta(getattr(self.window(),"desenvolvimento",False))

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
            delta=event.angleDelta().y()
            if delta:
                self.indicacao.setText("Roda  ·  "+("Para cima" if delta>0 else "Para baixo"))
                self.pulso.start()
            return False
        nomes={Qt.LeftButton:"Esquerdo",Qt.RightButton:"Direito",Qt.MiddleButton:"Central",
               Qt.BackButton:"Voltar",Qt.ForwardButton:"Avançar"}
        nome=nomes.get(event.button())
        if nome:
            self.fisico=next(n for n,s in mapa(self.uid).items() if s==nome)
            self.indicacao.setText(f"Pressionado   {self.fisico:02}   ·   {nome}")
            self.prop("physical",self.fisico)
            self.esquema.update()
            self.pulso.start()
        return False

    def soltar(self):
        self.fisico=0
        self.prop("physical",0)
        self.indicacao.clear()
        self.esquema.update()

    def mostrar_previa(self):
        if self.beta and self.isVisible() and self.quick is None:
            self.tentou=True
            self.alternar.setChecked(True)

    def dica_botao(self,n):
        return self.alvos[n].toolTip() if n in self.alvos else ""

    def dica_3d(self):
        if self.quick:
            self.quick.setToolTip(self.dica_botao(self.quick.rootObject().property("hovered")))

    def gerar_2d(self):
        for b in self.alvos.values():
            self.grade.removeWidget(b)
            b.hide()
            b.deleteLater()
        self.alvos={}
        pos={1:(0,0),2:(0,2),3:(0,1),4:(2,0),5:(3,0),6:(1,0),7:(1,1),8:(2,1)}
        for n,nome in mapa(self.uid).items():
            b=QPushButton(f"{n:02} · {nome}",objectName="ficha")
            b.setToolTip(f"Seleciona o botão {n:02} ({nome}) na prévia para consultar sua função.")
            b.setCheckable(True)
            b.clicked.connect(lambda _,v=n:self.clicar(v))
            r,c=pos[n]
            self.grade.addWidget(b,r+1,c)
            self.alvos[n]=b

    def definir(self,uid):
        if mapa(uid)!=mapa(self.uid):
            self.uid=uid
            self.gerar_2d()
            self.prop("buttons",len(mapa(uid)))
            if self.quick:
                from .malha_mouse import criar
                novas=criar(mapa(uid)==INVADER)
                self.prop("parts",novas)
                self.malhas=novas
                self.prop("angle",0)
                self.prop("pitch",0)
            self.prop("whiteShell",mapa(uid)==INVADER)
        self.uid=uid
        if not self.arquivo:
            self.nota.setText("M719 · prévia aproximada baseada na foto do modelo branco" if mapa(uid)==INVADER else "Modelo genérico · posições ilustrativas")
        self.esquema.update()

    def prop(self,k,v):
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
        if self.alvos:
            self.alvos[3].setStyleSheet("border-bottom:3px solid "+(cor if modo!="Off" else "#454b53"))

    def escolher_cor(self):
        cor=QColorDialog.getColor(QColor(self.previa[0]),self)
        if cor.isValid():
            self.iluminar(cor.name(),self.previa[1],self.previa[2])

    def abrir_modelo(self):
        if not self.beta:
            return
        arquivo,_=QFileDialog.getOpenFileName(self,"Modelo 3D local","","Modelos (*.glb *.gltf)")
        if arquivo:
            self.carregar_modelo(arquivo)
            self.alternar.setChecked(True)
            self.nota.setText("Modelo local · âncoras e zonas RGB não verificadas")

    def carregar_modelo(self,arquivo):
        if not self.beta:
            return
        # Apenas caminhos locais. Um modelo externo não tem âncoras físicas certificadas.
        p=Path(arquivo)
        if not p.is_file() or p.suffix.lower() not in (".glb",".gltf"):
            raise ValueError("Modelo GLB/glTF local inválido.")
        self.arquivo=p.resolve()
        self.prop("modelFile",QUrl.fromLocalFile(str(self.arquivo)))
        self.prop("genericModel",False)

    def trocar(self,ligado):
        if ligado and not self.beta:
            self.alternar.setChecked(False)
            return
        self.alternar.setText("Voltar ao 2D" if ligado else self.ROTULO_3D)
        self.lay.itemAt(0).widget().setText(self.ROTULO_3D if ligado else "Visualização do mouse")
        if ligado and not self.quick:
            try:
                from PySide6.QtQuickWidgets import QQuickWidget
                q=QQuickWidget(self)
                q.setClearColor(QColor(Qt.transparent))
                q.setResizeMode(QQuickWidget.SizeRootObjectToView)
                q.setFixedHeight(354)
                q.setSource(QUrl.fromLocalFile(str(Path(__file__).with_name("MouseView.qml"))))
                if not q.rootObject():
                    q.deleteLater()
                    raise RuntimeError("Qt Quick 3D indisponível")
                q.sceneGraphError.connect(lambda *_: self.alternar.setChecked(False))
                q.rootObject().chosen.connect(self.clicar)
                q.rootObject().hoveredChanged.connect(self.dica_3d)
                from .malha_mouse import criar
                self.malhas=criar(mapa(self.uid)==INVADER)
                self.quick=q
                self.prop("parts",self.malhas)
                self.prop("whiteShell",mapa(self.uid)==INVADER)
                self.lay.insertWidget(3,q)
                self.prop("buttons",len(mapa(self.uid)))
                self.selecionar(self.n)
                self.iluminar(*self.previa)
                if self.arquivo:
                    self.carregar_modelo(self.arquivo)
            except (ImportError,RuntimeError) as exc:
                self.nota.setText("3D indisponível · "+str(exc))
                self.alternar.setChecked(False)
                return
        if ligado:
            self.vida.start()
        else:
            self.vida.stop()
        if self.quick:
            self.quick.setVisible(ligado)
            self.prop("running",ligado and self.isVisible())
        self.area.setVisible(not ligado)
        self.lay.invalidate()
        self.setMinimumHeight(self.lay.minimumSize().height())
        if self.parentWidget() and self.parentWidget().layout():
            externo=self.parentWidget().layout()
            externo.invalidate()
            externo.activate()
            self.parentWidget().updateGeometry()
        self.updateGeometry()

    def suspender(self):
        if self.quick:
            ativo=self.isVisible() and self.alternar.isChecked() and not self.window().isMinimized()
            self.prop("running",ativo)
            if not ativo and self.quick.isVisible():
                self.quick.hide()
            elif ativo and not self.quick.isVisible():
                self.quick.show()
