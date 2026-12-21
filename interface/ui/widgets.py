"""Componentes visuais reutilizáveis (inspirados no design do OpenMouse, AGPL-3.0)."""
import math
import random
import time

from PySide6.QtCore import QPointF, QRectF, Qt, Signal, QTimer
from PySide6.QtGui import (QBrush, QColor, QFont, QFontMetricsF, QIcon, QLinearGradient, QPainter,
                           QPainterPath, QPen, QPixmap, QRadialGradient)
from PySide6.QtWidgets import (QButtonGroup, QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy,
                               QVBoxLayout, QWidget)

from . import tema
from .icones import icone


def cor(hexa, alfa=1.0):
    c = QColor(hexa)
    c.setAlphaF(alfa)
    return c


class Painel(QFrame):
    def __init__(self, titulo=None, parent=None):
        super().__init__(parent)
        self.setObjectName("painel")
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(16, 16, 16, 16)
        self.lay.setSpacing(12)
        if titulo:
            t = QLabel(titulo)
            t.setObjectName("h2")
            self.lay.addWidget(t)

    def add(self, w):
        self.lay.addWidget(w)
        return w


def rotulo(texto, nome="meta", wrap=False):
    l = QLabel(texto)
    l.setObjectName(nome)
    l.setWordWrap(wrap)
    return l


class Figura(QWidget):
    """Número em destaque: rótulo em cima, valor, unidade depois, meta embaixo."""

    def __init__(self, titulo, valor="–", unidade="", meta=""):
        super().__init__()
        self.setObjectName("transparente")
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(2)
        self.t = rotulo(titulo)
        self.v = QLabel()
        self.v.setObjectName("valor")
        self.m = rotulo(meta, "pequeno")
        for w in (self.t, self.v, self.m):
            v.addWidget(w)
        self.definir(valor, unidade, meta)

    def definir(self, valor, unidade="", meta=""):
        u = f' <span style="font-size:13px;color:{tema.TEXT3}">{unidade}</span>' if unidade else ""
        self.v.setText(f'<span style="font-size:30px;font-weight:600;color:{tema.TEXT1}">{valor}</span>{u}')
        self.m.setText(meta)
        self.m.setVisible(bool(meta))


class IconeBateria(QWidget):
    def __init__(self, percent=None, carregando=False):
        super().__init__()
        self.setFixedSize(26, 14)
        self.pulso = QTimer(self)
        self.pulso.timeout.connect(self.update)
        self.definir(percent, carregando)

    def definir(self, percent, carregando=False):
        self.percent, self.carregando = percent, carregando
        if carregando:
            self.pulso.start(70)
        else:
            self.pulso.stop()
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        corpo = QRectF(1, 1.5, 21, 11)
        cor_nivel = tema.ACCENT if self.carregando else (
            tema.TEXT4 if self.percent is None else tema.BAD if self.percent <= 15
            else tema.WARN if self.percent <= 30 else tema.OK)
        p.setPen(QPen(QColor(tema.TEXT3), 1.4))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(corpo, 3, 3)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(tema.TEXT3))
        p.drawRoundedRect(QRectF(23, 5, 2, 4), 1, 1)
        if self.percent is not None:
            largura = max(2.0, 17 * self.percent / 100)
            if self.carregando:
                p.setOpacity(.72 + .28 * math.sin(time.monotonic() * 4))
            p.setBrush(QColor(cor_nivel))
            p.drawRoundedRect(QRectF(3, 3.5, largura, 7), 1.5, 1.5)


class Segmentado(QFrame):
    """Poço com teclas: a selecionada fica elevada (tabs, taxa de relatório)."""
    mudou = Signal(object)

    def __init__(self, opcoes, atual=None, altura=40):
        super().__init__()
        self.setObjectName("poco")
        self.setFixedHeight(altura)
        self.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
        h = QHBoxLayout(self)
        h.setContentsMargins(4, 4, 4, 4)
        h.setSpacing(4)
        self.grupo = QButtonGroup(self)
        self.grupo.setExclusive(True)
        self.botoes = {}
        for valor, texto in opcoes:
            b = QPushButton(texto)
            b.setObjectName("chave")
            if valor in ("geral","desempenho","luz","bateria","botoes","avancado","mouse","teclado","livro"):
                b.setIcon(icone(valor, 15))
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setChecked(valor == atual)
            b.clicked.connect(lambda _=False, v=valor: self.mudou.emit(v))
            self.grupo.addButton(b)
            self.botoes[valor] = b
            h.addWidget(b)

    def definir(self, valor):
        if valor in self.botoes:
            self.botoes[valor].setChecked(True)


class Fichas(QWidget):
    """Estágios de DPI: a ficha ativa usa o acento."""
    escolheu = Signal(int)

    def __init__(self):
        super().__init__()
        self.setObjectName("transparente")
        self.h = QHBoxLayout(self)
        self.h.setContentsMargins(0, 0, 0, 0)
        self.h.setSpacing(6)
        self.botoes = []

    def definir(self, valores, ativo):
        valores=[f"{v:,}".replace(",",".") for v in valores]
        if [b.text() for b in self.botoes] != valores:
            while self.h.count():
                self.h.takeAt(0)
            for b in self.botoes:
                b.deleteLater()
            self.botoes = []
            for i, v in enumerate(valores):
                b = QPushButton(str(v))
                b.setToolTip(f"Ativa o estágio {i+1} com sensibilidade de {v} DPI.")
                b.setObjectName("ficha")
                b.setCheckable(True)
                b.setCursor(Qt.PointingHandCursor)
                b.clicked.connect(lambda _=False, n=i + 1: self.escolheu.emit(n))
                self.h.addWidget(b)
                self.botoes.append(b)
            self.h.addStretch(1)
        for i, b in enumerate(self.botoes):
            b.setChecked(i + 1 == ativo)


class Chave(QWidget):
    """Interruptor 36x20 com bolinha de 16."""
    mudou = Signal(bool)

    def __init__(self, ligado=False):
        super().__init__()
        self.setFixedSize(36, 20)
        self.setCursor(Qt.PointingHandCursor)
        self.ligado = ligado
        from PySide6.QtCore import QVariantAnimation
        self.posicao=18 if ligado else 2
        self.movimento=QVariantAnimation(self)
        self.movimento.setDuration(125)
        self.movimento.valueChanged.connect(self.deslizar)

    def deslizar(self,x):
        self.posicao=x
        self.update()

    def mousePressEvent(self, _):
        self.ligado = not self.ligado
        self.movimento.stop()
        destino=18 if self.ligado else 2
        if getattr(self.window(),"animacoes",True):
            self.movimento.setStartValue(self.posicao)
            self.movimento.setEndValue(destino)
            self.movimento.start()
        else:
            self.deslizar(destino)
        self.mudou.emit(self.ligado)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(tema.ACCENT if self.ligado else tema.POCO))
        p.drawRoundedRect(QRectF(0, 0, 36, 20), 10, 10)
        p.setBrush(QColor(tema.ON_ACCENT if self.ligado else tema.TEXT2))
        p.drawEllipse(QRectF(self.posicao, 2, 16, 16))


class CampoAscii(QWidget):
    """Brilho em ASCII no canto superior direito (aproximação do campo do OpenMouse)."""
    RAMPA = " .:-=+*#%@"

    def __init__(self, pai):
        super().__init__(pai)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.semente = random.randint(1, 10 ** 6)
        self._cache = None
        self._largura = -1

    def _ruido(self, c, r):
        return (math.sin(c * 12.9898 + r * 78.233 + self.semente) * 43758.5453) % 1.0

    def _gerar(self):
        fonte = QFont("Cascadia Mono")
        fonte.setStyleHint(QFont.Monospace)
        fonte.setPixelSize(11)
        fonte.setWeight(QFont.Medium)
        cw = QFontMetricsF(fonte).horizontalAdvance("M") or 7.0
        cols = int(max(24, min(104, self.width() * 0.42 / cw)))
        linhas, alt = 40, 15.4
        pm = QPixmap(int(cols * cw) + 2, int(linhas * alt) + 2)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setFont(fonte)
        for r in range(linhas):
            fade = 1.0 if r < linhas / 2 else max(0.0, 1 - (r - linhas / 2) / (linhas / 2))
            for c in range(cols):
                d = math.hypot((cols - 1 - c) / cols, r / linhas * 1.6)
                v = max(0.0, 1.0 - d * 1.25) * (0.55 + 0.45 * self._ruido(c, r))
                ch = self.RAMPA[min(9, int(v * 10))]
                if ch != " ":
                    p.setPen(cor(tema.ACCENT, 0.24 * fade))
                    p.drawText(QPointF(c * cw, (r + 1) * alt), ch)
        p.end()
        self._cache, self._largura = pm, self.width()

    def paintEvent(self, _):
        if self._cache is None or self._largura != self.width():
            self._gerar()
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(tema.INK1))
        p.drawPixmap(self.width() - self._cache.width(), 0, self._cache)


class GraficoBateria(QWidget):
    """Bateria ao longo do tempo, últimos sete dias de leituras locais."""

    def __init__(self):
        super().__init__()
        self.setMinimumHeight(150)
        self.amostras = []
        self.situacoes = {}
        self.setMouseTracking(True)

    def mouseMoveEvent(self,event):
        from datetime import datetime
        from PySide6.QtWidgets import QToolTip
        if not self.amostras:
            return
        inicio,fim=self.amostras[0][0],self.amostras[-1][0]
        alvo=inicio+(fim-inicio)*(event.position().x()-6)/max(1,self.width()-12)
        t,v=min(self.amostras,key=lambda p:abs(p[0]-alvo))
        texto=datetime.fromtimestamp(t).strftime("%d/%m %H:%M")+"   ·   "+str(v)+"%"
        QToolTip.showText(event.globalPosition().toPoint(),texto+"   ·   "+self.situacoes.get(str(t),"Estado não registrado"),self)

    def definir(self, amostras):
        self.amostras = amostras
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = self.rect().adjusted(6, 10, -6, -22)
        p.setPen(QPen(cor(tema.TEXT1, 0.07), 1))
        for pct in (0, 50, 100):
            y = r.bottom() - r.height() * pct / 100
            p.drawLine(r.left(), int(y), r.right(), int(y))
        p.setPen(cor(tema.TEXT3))
        f = p.font()
        f.setPixelSize(11)
        p.setFont(f)
        if len(self.amostras) < 2:
            p.drawText(self.rect(), Qt.AlignCenter,
                       "Aguardando mais leituras…")
            return
        t0, t1 = self.amostras[0][0], self.amostras[-1][0]
        span = max(1.0, t1 - t0)
        pts = [QPointF(r.left() + r.width() * (t - t0) / span, r.bottom() - r.height() * v / 100)
               for t, v in self.amostras]
        area = QPainterPath(QPointF(pts[0].x(), r.bottom()))
        for q in pts:
            area.lineTo(q)
        area.lineTo(pts[-1].x(), r.bottom())
        g = QLinearGradient(0, r.top(), 0, r.bottom())
        g.setColorAt(0, cor(tema.ACCENT, 0.2))
        g.setColorAt(1, cor(tema.ACCENT, 0.0))
        p.fillPath(area, QBrush(g))
        linha = QPainterPath(pts[0])
        for q in pts[1:]:
            linha.lineTo(q)
        p.setPen(QPen(QColor(tema.ACCENT), 1.8))
        p.setBrush(Qt.NoBrush)
        p.drawPath(linha)
        from datetime import datetime
        p.setPen(cor(tema.TEXT3))
        p.drawText(self.rect().adjusted(6, 0, -6, -2), Qt.AlignBottom | Qt.AlignLeft,
                   datetime.fromtimestamp(t0).strftime("%d/%m %H:%M"))
        p.drawText(self.rect().adjusted(6, 0, -6, -2), Qt.AlignBottom | Qt.AlignRight, datetime.fromtimestamp(t1).strftime("%d/%m %H:%M"))
