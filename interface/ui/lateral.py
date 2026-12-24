"""Barra lateral: duas áreas, uma guia que desliza e traços que acompanham o ponteiro.

Só há um relógio por área, ligado enquanto algo se move. Parada, a barra não gasta nada.
"""
from math import exp

from PySide6.QtCore import QEvent, QPointF, QRect, QRectF, QSize, Qt, QTimer, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import (QAbstractButton, QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea,
                               QSizePolicy, QVBoxLayout, QWidget)

from . import tema
from .icones import BotaoIcone, desenho, icone
from .movimento import Transicao, permitido
from .vidro import pintar as vidro
from .produto import Produto
from .rolagem import Deslize

ABERTA, FECHADA = 256, 72
ESQ, DIR = 20, 14

# Páginas do Exploder, pelo nome que o painel nativo entende: (página, texto, símbolo) ou (grupo, símbolo, páginas).
# (rótulo da seção, páginas): a chave é o nome da página no painel nativo. "armazenamento" é uma tela do próprio Harkness.
NAV_EXPLODER = [
    ("Exploder", [("PageDash", "Visão geral", "geral")]),
    ("Sistema", [("PageSystem", "Sistema", "monitorPC"), ("PageSensors", "Sensores", "pulso"), ("PageGpu", "Placa de vídeo", "chip"),
                 ("PageDisks", "Discos", "disco"), ("armazenamento", "Armazenamento", "armazem"),
                 ("PageEnergy", "Energia", "bateria"), ("PageNet", "Rede", "wifi")]),
    ("Jogos", [("PageLauncher", "Biblioteca", "jogos"), ("PageGames", "FPS estimado", "grafico"),
               ("PageBottleneck", "Gargalo", "alerta"), ("PageOverlay", "Overlay", "abrir")]),
    ("Desempenho", [("PageBench", "Benchmark", "desempenho"), ("PageStress", "Stress test", "relogio"), ("PageOc", "Overclock", "raio")]),
    ("Ajustes", [("PageOptimize", "Otimização", "ajustes"), ("PageStartup", "Inicialização", "girar"), ("PageApps", "Instalar apps", "apps"),
                 ("PageDriver", "Drivers", "atualizacoes"), ("PageInteg", "Integração", "luz")]),
    ("Maker", [("PageMakerPorts", "Portas COM", "cabo"), ("PageMakerDrv", "Drivers seriais", "chave")]),
]




def _fonte(px):
    f = QFont(tema.FONTE)
    f.setPixelSize(px)
    return f


class Item(QAbstractButton):
    """Uma linha da navegação. A guia por baixo é da Trilha, não do item."""

    def __init__(self, chave, texto, simbolo=None, acao=None, produto=None, extra="", dica="", sub=False):
        super().__init__()
        self.chave, self.simbolo, self.extra, self.sub = chave, simbolo, extra, sub
        self.setText(texto)
        self.setToolTip(dica or texto)
        self.setAccessibleName(texto)
        self.setObjectName("item")
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.TabFocus)
        self.setFixedHeight(32 if sub else 36)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.compacto = False
        self.expansivel = False
        self.giro = Transicao(self, lambda _: self.update(), ms=220)
        self.produto = produto
        if produto:
            produto.setParent(self)
            produto.setFixedSize(22, 26)
        if acao:
            self.clicked.connect(lambda: acao())

    def nextCheckState(self):
        pass  # Quem marca é a página aberta, não o clique.

    def sizeHint(self):
        return QSize(120, self.height())

    def compactar(self, sim):
        self.compacto = sim
        self._foto()
        self.update()

    def _foto(self):
        if self.produto:
            self.produto.move((self.width()-22)//2 if self.compacto else 8, 5)

    def resizeEvent(self, e):
        self._foto()

    def enterEvent(self, e):
        super().enterEvent(e)
        self.update()

    def leaveEvent(self, e):
        super().leaveEvent(e)
        self.update()

    def focusInEvent(self, e):
        super().focusInEvent(e)
        self._foco = e.reason() in (Qt.TabFocusReason, Qt.BacktabFocusReason)
        self.update()

    def paintEvent(self, _):
        w, h = self.width(), self.height()
        aceso = self.isEnabled() and (self.isChecked() or self.underMouse() or self.hasFocus())
        tom = tema.TEXT4 if not self.isEnabled() else tema.TEXT1 if aceso else tema.TEXT3 if self.sub else tema.TEXT2
        with QPainter(self) as p:
            p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
            if self.hasFocus() and getattr(self, "_foco", False):
                p.setPen(QPen(QColor(tema.TEXT2), 1.4))
                p.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 9, 9)
            if self.simbolo and not self.produto:
                x = (w-18)/2 if self.compacto else 10
                if self.isDown():
                    p.save()
                    p.translate(x+9, h/2)
                    p.scale(.88, .88)
                    p.drawPixmap(QPointF(-9, -9), desenho(self.simbolo, tom, 18))
                    p.restore()
                else:
                    p.drawPixmap(QPointF(x, h/2-9), desenho(self.simbolo, tom, 18))
            if self.compacto:
                return
            fim = w-10
            if self.expansivel:
                p.save()
                p.translate(fim-7, h/2)
                p.rotate(90*self.giro.valor)
                p.drawPixmap(QPointF(-7, -7), desenho("expandir", tema.TEXT3, 14))
                p.restore()
                fim -= 23
            if self.extra:
                f = _fonte(12)
                p.setFont(f)
                larg = QFontMetrics(f).horizontalAdvance(self.extra)
                p.setPen(QColor(tema.TEXT3))
                p.drawText(QRectF(fim-larg-2, 0, larg+2, h), Qt.AlignVCenter | Qt.AlignRight, self.extra)
                fim -= larg+10
            f = _fonte(14 if not self.sub else 13)
            p.setFont(f)
            p.setPen(QColor(tom))
            r = QRectF(39, 0, fim-39, h)
            p.drawText(r, Qt.AlignVCenter | Qt.AlignLeft, QFontMetrics(f).elidedText(self.text(), Qt.ElideRight, int(r.width())))


class Rotulo(QAbstractButton):
    """Título de grupo. Pode recolher os itens ligados a ele; na barra recolhida vira uma linha fina."""
    mudou = Signal(bool)

    def __init__(self, texto, aberto=None):
        super().__init__()
        self.setText(texto)
        self.setAccessibleName(texto)
        self.itens = []
        self.recolhivel = aberto is not None
        self.setObjectName("categoria" if self.recolhivel else "rotulo")
        self.setCheckable(self.recolhivel)
        self.setChecked(aberto is not False)
        self.setFocusPolicy(Qt.TabFocus if self.recolhivel else Qt.NoFocus)
        if self.recolhivel:
            self.setCursor(Qt.PointingHandCursor)
            self.toggled.connect(self._alternar)
        self.compactar(False)

    def ligar(self, w):
        self.itens.append(w)
        w.setVisible(self.isChecked())

    def _alternar(self, aberto):
        for w in self.itens:
            w.setVisible(aberto)
        self.update()
        self.mudou.emit(aberto)

    def compactar(self, sim):
        self.compacto = sim
        self.setEnabled(self.recolhivel and not sim)
        self.setFixedHeight(17 if sim else 38)
        self.update()

    def sizeHint(self):
        return QSize(100, self.height())

    def paintEvent(self, _):
        with QPainter(self) as p:
            p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
            if self.compacto:
                p.fillRect(QRectF(6, 8, self.width()-12, 1), QColor(255, 255, 255, 19))
                return
            p.setFont(_fonte(12))
            tom = tema.TEXT1 if self.recolhivel and (self.underMouse() or self.hasFocus()) else tema.TEXT3
            p.setPen(QColor(tom))
            p.drawText(QRectF(10, 0, self.width()-34, self.height()-6), Qt.AlignBottom | Qt.AlignLeft, self.text())
            if self.recolhivel and (not self.isChecked() or tom == tema.TEXT1):
                p.translate(self.width()-17, self.height()-14)
                p.rotate(90 if self.isChecked() else 0)
                p.drawPixmap(QPointF(-6, -6), desenho("expandir", tom, 12))


class Grupo(QWidget):
    """Item que abre os seus subitens. O pai decide se o clique também navega."""
    mexeu = Signal()

    def __init__(self, item, filhos, aberto=False):
        super().__init__()
        self.setObjectName("transparente")
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        self.item, self.filhos = item, filhos
        item.expansivel = True
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        v.addWidget(item)
        self.caixa = QWidget(objectName="transparente")
        c = QVBoxLayout(self.caixa)
        c.setContentsMargins(0, 0, 0, 0)
        c.setSpacing(0)
        for f in filhos:
            c.addWidget(f)
        c.addStretch()
        v.addWidget(self.caixa)
        self.total = sum(f.height() for f in filhos)
        self.altura = Transicao(self, self._medir, ms=240)
        self.aberto = self.compacto = False
        self.abrir(aberto, animar=False)

    def _medir(self, v):
        self.caixa.setFixedHeight(round(v))
        self.caixa.setVisible(v > 0)
        self.mexeu.emit()

    @property
    def mostra(self):
        """Na barra recolhida as seções virariam pontos sem nome e empurrariam os botões para fora."""
        return self.aberto and not self.compacto

    def compactar(self, sim):
        self.compacto = sim
        self.abrir(self.aberto, animar=False)

    def abrir(self, sim, animar=True):
        self.aberto = sim
        self.item.setAccessibleDescription("Aberto" if sim else "Fechado")
        self.item.giro.ir(sim, animar)
        self.altura.ir(self.total if self.mostra else 0, animar)


class Trilha(QWidget):
    """Coluna de itens com a guia deslizante e os traços à esquerda."""

    def __init__(self):
        super().__init__()
        self.setObjectName("transparente")
        self.setMouseTracking(True)
        self.v = QVBoxLayout(self)
        self.v.setContentsMargins(ESQ, 4, DIR, 10)
        self.v.setSpacing(0)
        self.v.setAlignment(Qt.AlignTop)
        self.itens, self.rotulos, self.grupos = {}, [], []
        self.atual = self.chave = None
        self.sobre = None
        self.y = self.alto = self.onda = None
        self.dono, self.procurar = None, False
        self.relogio = QTimer(self, interval=16)
        self.relogio.timeout.connect(self._passo)

    def limpar(self):
        # A lista refeita encolhe por um instante, e a rolagem iria para o topo: a altura fica presa até ela se montar.
        self.setMinimumHeight(self.height())
        QTimer.singleShot(0, self, lambda: self.setMinimumHeight(0))
        while self.v.count():
            w = self.v.takeAt(0).widget()
            if w:
                w.hide()
                w.deleteLater()
        self.itens, self.rotulos, self.grupos, self.sobre = {}, [], [], None

    def rotulo(self, texto, aberto=None):
        r = Rotulo(texto, aberto)
        r.mudou.connect(self.acordar)
        self.rotulos.append(r)
        self.v.addWidget(r)
        return r

    def item(self, item):
        self._adotar(item)
        self.v.addWidget(item)
        return item

    def grupo(self, item, filhos, aberto=False):
        for i in (item, *filhos):
            self._adotar(i)
        g = Grupo(item, filhos, aberto)
        g.mexeu.connect(self.acordar)
        self.grupos.append(g)
        self.v.addWidget(g)
        return g

    def widget(self, w):
        self.v.addWidget(w)
        return w

    def _adotar(self, item):
        self.itens[item.chave] = item
        item.installEventFilter(self)

    def minimumSizeHint(self):
        """Sem largura mínima: maior que a barra recolhida, a lista rolaria para o lado."""
        return QSize(0, super().minimumSizeHint().height())

    def compactar(self, sim):
        self.v.setContentsMargins(ESQ, 4, 12 if sim else DIR, 10)
        for w in (*self.itens.values(), *self.rotulos, *self.grupos):
            w.compactar(sim)
        self.acordar()

    def marcar(self, chave):
        for k, i in self.itens.items():
            i.setChecked(k == chave)
        novo = self.itens.get(chave)
        # A leitura periódica e a lista refeita remarcam a mesma página: só outra página pode mover a rolagem.
        self.procurar = self.procurar or chave != self.chave
        self.atual, self.chave = novo, chave
        dono = next((g for g in self.grupos if self.atual in g.filhos), None)
        if dono and dono is not self.dono:
            for g in self.grupos:
                if g.aberto != (g is dono):
                    g.abrir(g is dono)
        self.dono = dono
        self.acordar()

    def _mostrar_atual(self):
        """Rola só o necessário para o item marcado aparecer."""
        self.procurar = False
        area = self.parentWidget() and self.parentWidget().parentWidget()
        if isinstance(area, QScrollArea) and self.alvo():
            area.ensureWidgetVisible(self.alvo(), 0, 14)

    def alvo(self):
        """Item marcado; se o grupo está fechado, a guia repousa no pai."""
        for g in self.grupos:
            if self.atual in g.filhos and not g.mostra:
                return g.item
        return self.atual

    # ---------- movimento ----------
    def eventFilter(self, item, evento):
        if evento.type() == QEvent.Enter:
            self.sobre = item
            self.acordar()
        return False

    def leaveEvent(self, e):
        self.sobre = None
        self.acordar()
        super().leaveEvent(e)

    def acordar(self):
        if self.isVisible():
            self.relogio.start()

    def showEvent(self, e):
        super().showEvent(e)
        self.y = None
        self.acordar()

    def hideEvent(self, e):
        self.relogio.stop()
        super().hideEvent(e)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.acordar()

    def _passo(self):
        alvo = self.alvo()
        if alvo is None or not alvo.isVisibleTo(self):
            self.y = None
            self.relogio.stop()
            self.update()
            return
        y, alto = alvo.mapTo(self, alvo.rect().topLeft()).y(), alvo.height()
        try:
            sobre = self.sobre if self.sobre is not None and self.sobre.isVisibleTo(self) else alvo
            onda = sobre.mapTo(self, sobre.rect().center()).y()
        except RuntimeError:
            self.sobre, onda = None, y+alto/2
        f = .26 if self.y is not None and permitido(self) else 1
        if self.y is None:
            self.y, self.alto, self.onda = y, alto, onda
        falta = abs(y-self.y)+abs(onda-self.onda)+abs(alto-self.alto)
        self.y += (y-self.y)*f
        self.alto += (alto-self.alto)*f
        self.onda += (onda-self.onda)*f
        if falta < .5:
            self.y, self.alto, self.onda = y, alto, onda
            if not any(g.altura.state() == QVariantAnimation.Running for g in self.grupos):
                self.relogio.stop()
                if self.procurar:
                    self._mostrar_atual()
        self.update()

    def paintEvent(self, evento):
        direita = self.v.contentsMargins().right()
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            if self.y is not None:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(255, 255, 255, 30))
                p.drawRoundedRect(QRectF(ESQ, self.y, self.width()-ESQ-direita, self.alto), 10, 10)
            if not evento.region().intersects(QRect(0, 0, 17, self.height())):
                return  # As luzes do fundo passam longe da escala.
            meio = self.y+self.alto/2 if self.y is not None else None
            for y in range(6, self.height()-4, 7):
                g = exp(-((y-self.onda)**2)/420) if self.onda is not None else 0
                v = exp(-((y-meio)**2)/160) if meio is not None else 0
                c = QColor(tema.OK if v > .2 else "#ffffff")
                c.setAlphaF(.35+.65*v if v > .2 else .1+.45*g)
                p.setPen(QPen(c, 2, Qt.SolidLine, Qt.RoundCap))
                p.drawLine(QPointF(3, y), QPointF(5+9*g, y))


class Seta(QAbstractButton):
    """Aviso de que a lista continua para cima ou para baixo. O clique leva até lá."""

    def __init__(self, pai, baixo, acao):
        super().__init__(pai)
        self.baixo = baixo
        nome = "Ver mais botões abaixo" if baixo else "Ver mais botões acima"
        self.setToolTip(nome)
        self.setAccessibleName(nome)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.NoFocus)
        self.clicked.connect(lambda: acao())
        self.hide()

    def enterEvent(self, e):
        super().enterEvent(e)
        self.update()

    def leaveEvent(self, e):
        super().leaveEvent(e)
        self.update()

    def paintEvent(self, _):
        w, h = self.width(), self.height()
        with QPainter(self) as p:
            g = QLinearGradient(0, 0 if self.baixo else h, 0, h if self.baixo else 0)
            g.setColorAt(0, QColor(14, 14, 20, 0))
            g.setColorAt(.45, QColor(14, 14, 20, 235))
            g.setColorAt(1, QColor(14, 14, 20, 255))
            p.fillRect(0, 0, w-1, h, g)
            p.translate((w+ESQ-DIR)/2, h/2+(4 if self.baixo else -4))
            p.rotate(90 if self.baixo else -90)
            p.drawPixmap(QPointF(-7, -7), desenho("expandir", tema.TEXT1 if self.underMouse() else tema.TEXT2, 14))


class TrocaArea(QFrame):
    """Perifferics | Exploder, com a peça que desliza entre as duas."""
    escolheu = Signal(str)
    AREAS = (("per", "Perifferics", "mouse"), ("exp", "Exploder", "monitorPC"))

    def __init__(self):
        super().__init__()
        self.compacto = False
        self.botoes = {}
        for chave, texto, simbolo in self.AREAS:
            b = QPushButton(" "+texto, self, objectName="areaBotao", checkable=True)
            b.setIcon(icone(simbolo, 16))
            b.setToolTip(texto)
            b.setAccessibleName(texto)
            b.setCursor(Qt.PointingHandCursor)
            b.setStyleSheet(f"QPushButton{{background:transparent;border:1px solid transparent;border-radius:9px;font-size:13px;color:{tema.TEXT3};padding:0;}}"
                            f"QPushButton:checked,QPushButton:hover{{color:{tema.TEXT1};}}QPushButton:focus{{border-color:{tema.TEXT3};}}")
            b.clicked.connect(lambda _=False, k=chave: self.escolheu.emit(k))
            self.botoes[chave] = b
        self.movimento = Transicao(self, lambda _: self.update(), ms=260)
        self.definir("per")

    def definir(self, chave):
        for k, b in self.botoes.items():
            b.setChecked(k == chave)
        self.movimento.ir(chave == "exp")

    def compactar(self, sim):
        self.compacto = sim
        for (chave, texto, _), b in zip(self.AREAS, self.botoes.values()):
            b.setText("" if sim else " "+texto)
        self.setFixedHeight(72 if sim else 38)
        self.resizeEvent(None)

    def _casas(self):
        w, h = self.width()-6, self.height()-6
        return ((QRectF(3, 3, w, h/2), QRectF(3, 3+h/2, w, h/2)) if self.compacto else
                (QRectF(3, 3, w/2, h), QRectF(3+w/2, 3, w/2, h)))

    def resizeEvent(self, _):
        for b, r in zip(self.botoes.values(), self._casas()):
            b.setGeometry(r.toRect())
        self.update()

    def paintEvent(self, _):
        a, b = self._casas()
        f = self.movimento.valor
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(QPen(QColor(255, 255, 255, 19), 1))
            p.setBrush(QColor(0, 0, 0, 76))
            p.drawRoundedRect(QRectF(self.rect()).adjusted(.5, .5, -.5, -.5), 12, 12)
            p.setBrush(QColor(255, 255, 255, 30))
            p.drawRoundedRect(QRectF(a.x()+(b.x()-a.x())*f, a.y()+(b.y()-a.y())*f, a.width(), a.height()), 9, 9)


class Lateral(QFrame):
    area_mudou = Signal(str)
    recolheu = Signal(bool)

    def __init__(self, icone_app, legenda):
        super().__init__()
        self.setObjectName("superficie")
        self.compacta = False
        self.area = "per"
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 16, 0, 12)
        v.setSpacing(0)

        self.marca = QWidget(objectName="transparente")
        self.marca.setFixedHeight(36)
        m = self._m = QHBoxLayout(self.marca)
        m.setSpacing(10)
        self.simbolo = QLabel()
        self.simbolo.setPixmap(icone_app.pixmap(28, 28))
        self.simbolo.setFixedSize(28, 28)
        self.simbolo.setToolTip("Harkness, "+legenda)
        m.addWidget(self.simbolo)
        self.nome = QLabel("Harkness", objectName="marcaApp")
        self.nome.setToolTip(legenda)
        m.addWidget(self.nome, 1)
        self.toggle = self._redondo("recolher", "Recolher a barra lateral", self.alternar)
        m.addWidget(self.toggle)
        v.addWidget(self.marca)

        self.troca = TrocaArea()
        self.troca.escolheu.connect(self.area_mudou)
        self._t = QVBoxLayout()
        self._t.addWidget(self.troca)
        v.addLayout(self._t)

        self.palco = QWidget(objectName="transparente")
        self.palco.installEventFilter(self)
        v.addWidget(self.palco, 1)
        self.trilhas, self.rolagens = {}, {}
        for k in ("per", "exp"):
            r = QScrollArea(self.palco)
            r.setFrameShape(QFrame.NoFrame)
            r.setWidgetResizable(True)
            r.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            r.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            r.setFocusPolicy(Qt.NoFocus)
            t = Trilha()
            r.setWidget(t)
            self.trilhas[k], self.rolagens[k] = t, r
        self.rolagens["exp"].hide()
        self.acima = Seta(self.palco, False, lambda: self._rolar(-1))
        self.abaixo = Seta(self.palco, True, lambda: self._rolar(1))
        for r in self.rolagens.values():
            r.verticalScrollBar().valueChanged.connect(self._setas)
            r.verticalScrollBar().rangeChanged.connect(self._setas)
        self.passagem = Transicao(self, self._passar, ms=280)

        self.pe = QWidget(objectName="transparente")
        self._p = QVBoxLayout(self.pe)
        self._p.setSpacing(8)
        self._p.addWidget(QFrame(objectName="linha"))
        self.linha_pe = QHBoxLayout()
        self.linha_pe.setSpacing(4)
        self._p.addLayout(self.linha_pe)
        self.fixos = []
        v.addWidget(self.pe)
        self.abre = self._redondo("abrir", "Expandir a barra lateral", self.alternar)
        self.largura = Transicao(self, lambda x: self.setFixedWidth(round(x)), ABERTA, ms=240)
        self._modo()

    def paintEvent(self, _):
        with QPainter(self) as p:
            vidro(p, self, raio=0, tinta=.62, contorno=False)
            p.fillRect(self.width()-1, 0, 1, self.height(), QColor(255, 255, 255, 15))

    def _redondo(self, simbolo, dica, acao, texto="", efeito=None):
        b = BotaoIcone(texto, simbolo, "redondo", efeito, acao)
        b.setToolTip(dica)
        b.setAccessibleName(dica)
        b.setFixedHeight(34)
        if not texto:
            b.setFixedWidth(34)
        return b

    def rodape(self, simbolo, texto, acao, mostrar_texto=False, efeito=None):
        b = self._redondo(simbolo, texto, acao, " "+texto if mostrar_texto else "", efeito)
        b.legenda = " "+texto if mostrar_texto else ""
        self.fixos.append(b)
        self._modo()
        return b

    # ---------- área ----------
    def definir_area(self, area):
        self.troca.definir(area)
        if area == self.area:
            return
        self.area = area
        for r in self.rolagens.values():
            r.show()
        self.passagem.ir(area == "exp")

    def _passar(self, f):
        """As duas listas andam juntas; a que sai fica escondida no fim."""
        w, h = self.palco.width(), self.palco.height()
        for k, sinal in (("per", -f), ("exp", 1-f)):
            self.rolagens[k].setGeometry(round(sinal*w), 0, w, h)
        # A posição passa por 0 e 1 também na saída: só o destino diz qual lista deve sumir.
        if f == (self.area == "exp"):
            self.rolagens["per" if self.area == "exp" else "exp"].hide()
        self.acima.setGeometry(0, 0, w, 30)
        self.abaixo.setGeometry(0, h-30, w, 30)
        self._setas()

    def _setas(self, *_):
        """A barra de rolagem é oculta: sem as setas, um botão fora da área parece ter sumido."""
        b = self.rolagens[self.area].verticalScrollBar()
        for seta, sim in ((self.acima, b.value() > b.minimum()), (self.abaixo, b.value() < b.maximum())):
            seta.setVisible(sim)
            seta.raise_()

    def _rolar(self, sentido):
        b = self.rolagens[self.area].verticalScrollBar()
        deslize = getattr(b, "_deslize", None) or Deslize(b)
        b._deslize = deslize
        deslize.somar(sentido*max(36, self.palco.height()-90))

    def eventFilter(self, alvo, evento):
        if evento.type() == QEvent.Resize:
            self._passar(self.passagem.valor)
        return False

    # ---------- largura ----------
    def alternar(self):
        self.recolher(not self.compacta)

    def recolher(self, sim, animar=True):
        if sim == self.compacta:
            return
        self.compacta = sim
        self._modo()
        self.largura.ir(FECHADA if sim else ABERTA, animar)
        self.recolheu.emit(sim)

    def _modo(self):
        c = self.compacta
        self._m.setContentsMargins(ESQ, 0, 12 if c else DIR, 0)
        self._t.setContentsMargins(ESQ, 16, 12 if c else DIR, 10)
        self._p.setContentsMargins(ESQ, 0, 12 if c else DIR, 0)
        self.nome.setVisible(not c)
        self.toggle.setVisible(not c)
        self.troca.compactar(c)
        for t in self.trilhas.values():
            t.compactar(c)
        while self.linha_pe.count():
            self.linha_pe.takeAt(0)
        self.linha_pe.setDirection(QHBoxLayout.TopToBottom if c else QHBoxLayout.LeftToRight)
        for i, b in enumerate(self.fixos):
            b.setText("" if c else b.legenda)
            if b.legenda:
                b.setStyleSheet("" if c else "padding: 0 10px; font-size: 13px; text-align: left;")
                b.definir_folga(0 if c else 5)
            if b.legenda and not c:
                b.setMinimumWidth(0)
                b.setMaximumWidth(16777215)
            else:
                b.setFixedWidth(34)
            self.linha_pe.addWidget(b, 0, Qt.AlignHCenter if c else Qt.AlignLeft)
            if not i and not c:
                self.linha_pe.addStretch(1)
        self.abre.setVisible(c)
        if c:
            self.linha_pe.addWidget(self.abre, 0, Qt.AlignHCenter)
        else:
            self.abre.setParent(self)
            self.abre.hide()
