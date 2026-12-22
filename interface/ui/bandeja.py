"""Painel da bandeja baseado exclusivamente no último inventário da janela."""
from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (QApplication, QHBoxLayout, QLabel, QPushButton, QScrollArea, QSystemTrayIcon,
                               QVBoxLayout, QWidget)
from contrato import EstadoBateria, NOME_CONEXAO
from . import tema
from .halo import MARGEM, CartaoHalo
from .icones import BotaoIcone
from .produto import Produto
from .regua import MiniRegua, cor_carga

MODOS = {"app":"Ícone tradicional", "principal":"Dispositivo principal", "menor":"Menor bateria",
         "alternar":"Alternar dispositivos", "individual":"Um ícone por dispositivo"}


def linhas(infos, estados):
    resultado = []
    for i in infos:
        e = estados.get(i.id)
        p = e.bateria_percent if e and e.online and e.conexao == i.conexao else None
        p = p if type(p) is int and 0 <= p <= 100 else None
        carga = bool(e and e.online and e.conexao==i.conexao and e.bateria_estado==EstadoBateria.CARREGANDO)
        resultado.append((i,p,carga, "Sem resposta" if e and not e.online else NOME_CONEXAO[i.conexao]))
    return resultado


def cor(p):
    return cor_carga(p)


def bateria_icone(p,carga=False,fase=False):
    pm = QPixmap(64,64)
    pm.fill(Qt.transparent)
    d = QPainter(pm)
    d.setRenderHint(QPainter.Antialiasing)
    d.setPen(Qt.NoPen)
    d.setBrush(QColor("#1b1b1b"))
    d.drawRoundedRect(3,5,55,53,9,9)
    d.setBrush(QColor(cor(p)))
    d.drawRoundedRect(58,20,5,22,2,2)
    d.drawRoundedRect(7,10,round(47*(p or 0)/100),8,3,3)
    d.setPen(QColor("#ffffff"))
    f = QFont("Segoe UI")
    f.setPixelSize(26 if p!=100 else 23)
    f.setBold(True)
    d.setFont(f)
    d.drawText(pm.rect().adjusted(0,6,-5,0),Qt.AlignCenter,str(p) if p is not None else "–")
    if carga:
        d.setPen(QColor("#ffffff" if fase else tema.INFO))
        d.drawLine(40,42,33,51)
        d.drawLine(33,51,42,51)
        d.drawLine(42,51,35,59)
    d.end()
    return QIcon(pm)


class Bandeja:
    def __init__(self,janela,menu):
        self.j = janela
        self.menu = menu
        self.modo = janela._cfg.value("bandeja/modo","menor")
        if self.modo not in MODOS:
            self.modo="menor"
        self.principal = janela._cfg.value("bandeja/principal","")
        self.dados = []
        self.extras = {}
        self.passo = 0
        self.popup = CartaoHalo(Qt.Popup, 344)
        self.popup.setObjectName("raiz")
        self.popup.setStyleSheet(tema.ESTILO)
        lay = self.popup.v
        cab = QHBoxLayout()
        cab.setSpacing(6)
        logo = QLabel()
        logo.setPixmap(janela.icone_app.pixmap(24,24))
        cab.addWidget(logo)
        cab.addSpacing(4)
        cab.addWidget(QLabel(getattr(janela,"nome_app","Harkness"),objectName="h2"),1)
        for simbolo,efeito,nome,fn in (("girar","volta","Atualizar leituras",janela.coletar),("ajustes",None,"Configurações",self.config)):
            b = BotaoIcone("",simbolo,"redondo",efeito,fn)
            b.setFixedSize(34,34)
            b.setAccessibleName(nome)
            b.setToolTip(nome)
            cab.addWidget(b)
        lay.addLayout(cab)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.corpo = QWidget(objectName="transparente")
        self.lista = QVBoxLayout(self.corpo)
        self.lista.setContentsMargins(0,0,0,0)
        self.lista.setSpacing(4)
        self.scroll.setWidget(self.corpo)
        lay.addWidget(self.scroll)
        b = QPushButton("Abrir o Harkness",objectName="btn")
        b.clicked.connect(self.abrir)
        lay.addWidget(b)
        self.opcoes = menu.addMenu("Indicador de bateria")
        self.opcoes.setToolTipsVisible(True)
        self.opcoes.menuAction().setToolTip("Escolha como mostrar a carga dos periféricos na bandeja.")
        for modo,nome in MODOS.items():
            a = self.opcoes.addAction(nome)
            a.setToolTip({
                "app":"Mantém o ícone do Harkness na bandeja.",
                "principal":"Mostra a carga do dispositivo escolhido como principal.",
                "menor":"Mostra a menor carga entre os dispositivos com leitura disponível.",
                "alternar":"Alterna a carga exibida entre os periféricos.",
                "individual":"Cria um indicador separado para cada periférico.",
            }[modo])
            a.setCheckable(True)
            a.setChecked(modo==self.modo)
            a.triggered.connect(lambda _,m=modo:self.escolher(m))
        self.seletor = self.opcoes.addMenu("Dispositivo principal")
        self.seletor.setToolTipsVisible(True)
        self.seletor.menuAction().setToolTip("Escolha qual periférico acompanhar na bandeja.")
        self.timer = QTimer(janela)
        self.timer.setInterval(1500)
        self.timer.timeout.connect(self.animar)
        self.timer.start()
        janela.destroyed.connect(self.popup.deleteLater)
        janela.bandeja.activated.connect(self.ativado)

    def escolher(self,m):
        self.modo = m
        if not self.j.modo_simulado:
            self.j._cfg.setValue("bandeja/modo",m)
        for a in self.opcoes.actions():
            if a.isCheckable():
                a.setChecked(a.text()==MODOS[m])
        self.icones()

    def selecionar(self,id):
        self.principal=id
        if not self.j.modo_simulado:
            self.j._cfg.setValue("bandeja/principal",id)
        self.escolher("principal")

    def atualizar(self):
        dados = linhas(self.j.infos,self.j.estados)
        assinatura = [(i.id,i.nome,i.tipo,p,c,s) for i,p,c,s in dados]
        if assinatura==getattr(self,"assinatura",None):
            return
        self.assinatura=assinatura
        self.dados=dados
        self.seletor.clear()
        for i,p,c,s in dados:
            a=self.seletor.addAction(i.nome)
            a.setToolTip(f"Mostra a bateria de {i.nome} como indicador principal.")
            a.triggered.connect(lambda _,id=i.id:self.selecionar(id))
        self.icones()
        if self.popup.isVisible():
            self.render()

    def animar(self):
        self.passo+=1
        if self.modo in ("alternar","principal","menor","individual"):
            self.icones()

    def icones(self):
        validos = [l for l in self.dados if l[1] is not None]
        alvo=None
        if self.modo=="principal":
            alvo=next((l for l in self.dados if l[0].id==self.principal),next(iter(validos),None))
        elif self.modo=="menor" and validos:
            alvo=min(validos,key=lambda l:l[1])
        elif self.modo=="alternar" and validos:
            alvo=validos[(self.passo//3)%len(validos)]
        icon=self.j.icone_app if self.modo in ("app","individual") else bateria_icone(alvo[1] if alvo else None,alvo[2] if alvo else False,self.passo%2)
        self.j.bandeja.setIcon(icon)
        self.j.bandeja.setToolTip(("\n".join([getattr(self.j,"nome_app","Harkness")]+[f"{i.nome} · {str(p)+'%' if p is not None else '—'}"+(" · Carregando" if c else "") for i,p,c,s in self.dados]))[:127])
        ids={i.id for i,p,c,s in self.dados} if self.modo=="individual" and self.j.bandeja.isVisible() else set()
        for id in set(self.extras)-ids:
            t=self.extras.pop(id)
            t.hide()
            t.deleteLater()
        for i,p,c,s in self.dados:
            if i.id not in ids:
                continue
            if i.id not in self.extras:
                t=QSystemTrayIcon(self.j)
                t.setContextMenu(self.menu)
                t.activated.connect(self.ativado)
                self.extras[i.id]=t
                t.show()
            t=self.extras[i.id]
            t.setIcon(bateria_icone(p,c,self.passo%2))
            t.setToolTip(f"{i.nome} · {str(p)+'%' if p is not None else '—'} · {s}")

    def ativado(self,motivo):
        if motivo==QSystemTrayIcon.DoubleClick:
            self.abrir()
        elif motivo==QSystemTrayIcon.Trigger:
            if self.popup.isVisible():
                self.popup.hide()
                return
            self.render()
            self.popup.ajustar()
            r=self.j.bandeja.geometry()
            tela=QApplication.screenAt(r.center()) or QApplication.primaryScreen()
            a=tela.availableGeometry()
            x=max(a.left()-MARGEM+10,min(r.center().x()-self.popup.width()//2,a.right()-self.popup.width()+MARGEM-9))
            y=max(a.top(),a.bottom()-self.popup.height()+MARGEM-10)
            self.popup.move(QPoint(x,y))
            self.popup.show()

    def render(self):
        while self.lista.count():
            item=self.lista.takeAt(0)
            if item.widget():
                item.widget().hide()
                item.widget().deleteLater()
        for i,p,c,s in self.dados:
            w=QWidget(objectName="transparente")
            v=QVBoxLayout(w)
            v.setContentsMargins(0,6,0,6)
            v.setSpacing(8)
            h=QHBoxLayout()
            h.setSpacing(12)
            foto=Produto(i.id,mini=True,tipo=i.tipo,nome=f"{i.marca} {i.nome}")
            foto.setFixedSize(38,38)
            h.addWidget(foto)
            textos=QVBoxLayout()
            textos.setSpacing(1)
            nome=QLabel(i.nome,objectName="valor")
            nome.setWordWrap(True)
            textos.addWidget(nome)
            textos.addWidget(QLabel("Carregando" if c else s if p is not None or s=="Sem resposta" else "Sem leitura de bateria",objectName="pequeno"))
            h.addLayout(textos,1)
            if p is not None:
                h.addWidget(QLabel(f"{p}%",objectName="h2"))
            v.addLayout(h)
            if p is not None:
                v.addWidget(MiniRegua(p,cor(p),14,onda=False))
            self.lista.addWidget(w)
        if not self.dados:
            vazio=QLabel("Nenhum periférico conectado. Conecte o receptor USB e mova o mouse.",objectName="meta")
            vazio.setWordWrap(True)
            self.lista.addWidget(vazio)
        self.lista.addStretch()
        self.scroll.setFixedHeight(min(380,max(44,self.lista.totalHeightForWidth(308) if self.lista.hasHeightForWidth() else self.lista.sizeHint().height())))

    def abrir(self):
        self.popup.hide()
        self.j.restaurar()

    def config(self):
        self.abrir()
        self.j.mostrar_config()

    def parar(self):
        self.timer.stop()
        self.popup.close()
        for t in self.extras.values():
            t.hide()
            t.deleteLater()
        self.extras.clear()
