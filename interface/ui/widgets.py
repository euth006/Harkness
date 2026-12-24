"""Componentes visuais reutilizáveis (inspirados no design do OpenMouse, AGPL-3.0)."""
import math
import time
from bisect import bisect_left
from datetime import datetime

from PySide6.QtCore import QSize, QEasingCurve, QEvent, QPointF, QRectF, Qt, QTimer, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (QButtonGroup, QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy,
                               QVBoxLayout, QWidget)

from . import tema
from .icones import desenho, icone
from .movimento import Transicao
from .vidro import pintar as vidro


def cor(hexa, alfa=1.0):
    c = QColor(hexa)
    c.setAlphaF(alfa)
    return c


class Painel(QFrame):
    def __init__(self, titulo=None, parent=None):
        super().__init__(parent)
        self.setObjectName("painel")
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(22, 20, 22, 20)
        self.lay.setSpacing(12)
        if titulo:
            t = QLabel(titulo)
            t.setObjectName("h2")
            self.lay.addWidget(t)

    def add(self, w):
        self.lay.addWidget(w)
        return w

    def _interno(self):
        p = self.parentWidget()
        while p and not isinstance(p, Painel):
            p = p.parentWidget()
        return p is not None

    def paintEvent(self, _):
        with QPainter(self) as p:
            if not self._interno():
                vidro(p, self)
                return
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(QPen(cor("#ffffff", .075), 1))
            p.setBrush(cor("#000000", .22))
            p.drawRoundedRect(QRectF(self.rect()).adjusted(.5, .5, -.5, -.5), 14, 14)


def rotulo(texto, nome="meta", wrap=False):
    l = QLabel(texto)
    l.setObjectName(nome)
    l.setWordWrap(wrap)
    return l


class Vazio(QWidget):
    """Lista ou leitura sem dados: diz o que falta e como resolver."""
    def __init__(self, simbolo, titulo, texto):
        super().__init__()
        self.setObjectName("transparente")
        from .icones import desenho
        v = QVBoxLayout(self)
        v.setContentsMargins(12, 26, 12, 26)
        v.setSpacing(6)
        i = QLabel(alignment=Qt.AlignCenter)
        i.setPixmap(desenho(simbolo, tema.TEXT3, 30))
        v.addWidget(i)
        v.addSpacing(4)
        self.titulo, self.frase = rotulo(titulo, "h2", True), rotulo(texto, "meta", True)
        for l in (self.titulo, self.frase):
            l.setAlignment(Qt.AlignCenter)
            v.addWidget(l)

    def definir(self, titulo, texto):
        self.titulo.setText(titulo)
        self.frase.setText(texto)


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
        self.v.setText(f'<span style="font-family:{tema.FONTE_TITULO};font-size:28px;color:{tema.TEXT1}">{valor}</span>{u}')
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
            else tema.WARN if self.percent <= 30 else tema.TEXT1)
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
    """Poço com teclas: uma peça mais clara desliza por baixo da opção escolhida."""
    mudou = Signal(object)

    def __init__(self, opcoes, atual=None, altura=40, capsula=False):
        super().__init__()
        self.setObjectName("capsula")
        self.setFixedHeight(altura)
        self.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
        h = QHBoxLayout(self)
        h.setContentsMargins(4, 4, 4, 4)
        h.setSpacing(2)
        self.grupo = QButtonGroup(self)
        self.grupo.setExclusive(True)
        self.botoes = {}
        self.guia = QRectF()
        self.movimento = Transicao(self, lambda _: self.update(), 1, ms=260)
        self.de = QRectF()
        self.alvo = None
        for valor, texto in opcoes:
            b = QPushButton(texto)
            b.setObjectName("chave")
            if valor in ("geral","desempenho","luz","bateria","botoes","avancado","mouse","teclado","livro"):
                b.setIcon(icone(valor, 16, folga=5))
                b.setIconSize(QSize(21, 16))
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setChecked(valor == atual)
            b.clicked.connect(lambda _=False, v=valor: self.mudou.emit(v))
            b.toggled.connect(self._deslizar)
            b.installEventFilter(self)
            self.grupo.addButton(b)
            self.botoes[valor] = b
            h.addWidget(b)

    def definir(self, valor):
        if valor in self.botoes:
            self.botoes[valor].setChecked(True)

    def eventFilter(self, alvo, evento):
        # O layout moveu a tecla marcada: a peça acompanha sem animar.
        if evento.type() in (QEvent.Move, QEvent.Resize) and alvo.isChecked() and self.movimento.state() != QVariantAnimation.Running:
            self.update()
        return False

    def _peca(self):
        b = self.grupo.checkedButton()
        if not b or b.isHidden():
            return QRectF()
        destino, f = QRectF(b.geometry()), self.movimento.valor
        if f >= 1 or self.de.isEmpty():
            return destino
        # Como uma gota: a borda da frente chega antes, a de trás vem depois e a peça volta ao tamanho.
        frente, tras = 1-(1-f)**1.8, f**1.8
        if destino.x() < self.de.x():
            frente, tras = tras, frente
        esquerda = self.de.left()+(destino.left()-self.de.left())*tras
        direita = self.de.right()+(destino.right()-self.de.right())*frente
        return QRectF(esquerda, destino.y(), direita-esquerda, destino.height())

    def _deslizar(self, marcado):
        if not marcado:
            return
        self.de = self.guia
        self.movimento.valor = 0.
        self.movimento.ir(1)

    def paintEvent(self, e):
        super().paintEvent(e)
        self.guia = self._peca()
        if self.guia.isEmpty():
            return
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(QPen(cor("#ffffff", .075), 1))
            p.setBrush(cor("#ffffff", .13 if self.isEnabled() else .06))
            p.drawRoundedRect(self.guia.adjusted(.5, .5, -.5, -.5), 9, 9)


class Chave(QWidget):
    """Interruptor 44x26. Verde quando ligado; a posição da peça repete a informação."""
    mudou = Signal(bool)
    INICIO, FIM = 3, 21

    def __init__(self, ligado=False):
        super().__init__()
        self.setFixedSize(44, 26)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.ligado = ligado
        self.movimento = Transicao(self, lambda _: self.update(), self.FIM if ligado else self.INICIO)

    @property
    def posicao(self):
        return self.movimento.valor

    def definir(self, ligado):
        self.ligado = ligado
        self.movimento.ir(self.FIM if ligado else self.INICIO)

    def alternar(self, animar=True):
        self.ligado = not self.ligado
        self.movimento.ir(self.FIM if self.ligado else self.INICIO, animar)
        self.mudou.emit(self.ligado)

    def mousePressEvent(self, e):
        self.setFocus(Qt.MouseFocusReason)
        self.alternar()

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Space, Qt.Key_Return, Qt.Key_Enter):
            self.alternar(animar=False)
        else:
            super().keyPressEvent(e)

    def focusInEvent(self, e):
        self._foco = e.reason() != Qt.MouseFocusReason
        super().focusInEvent(e)
        self.update()

    def focusOutEvent(self, e):
        super().focusOutEvent(e)
        self.update()

    def paintEvent(self, _):
        f = (self.posicao-self.INICIO)/(self.FIM-self.INICIO)
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            if not self.isEnabled():
                p.setOpacity(.42)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(tema.misturar(tema.TRACO, tema.OK, f)))
            p.drawRoundedRect(QRectF(self.rect()), 13, 13)
            p.setBrush(QColor("#f4f4f4"))
            estica = 5*4*f*(1-f)  # A peça se alonga no caminho e volta a ser redonda.
            p.drawRoundedRect(QRectF(self.posicao-estica/2, 3, 20+estica, 20), 10, 10)
            if self.hasFocus() and getattr(self, "_foco", False):
                p.setPen(QPen(QColor(tema.TEXT1), 1.6))
                p.setBrush(Qt.NoBrush)
                p.drawRoundedRect(QRectF(self.rect()).adjusted(.8, .8, -.8, -.8), 12, 12)


class RealceBotao(QWidget):
    """Camada leve de realce, sem alterar a geometria nem interceptar cliques."""
    def __init__(self, botao):
        super().__init__(botao)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.intensidade = 0.
        self.movimento = QVariantAnimation(self)
        self.movimento.setEasingCurve(QEasingCurve.OutCubic)
        self.movimento.valueChanged.connect(self._atualizar)
        self.movimento.finished.connect(self._fim)
        botao.pressed.connect(self._pressionar)
        botao.released.connect(self._soltar)

    def _pressionar(self):
        self.animar(1., 80)

    def _soltar(self):
        self.intensidade = 1.
        self.animar(.5 if self.parentWidget().underMouse() else 0., 180)

    def animar(self, destino, duracao=160):
        b = self.parentWidget()
        self.movimento.stop()
        if not b.isEnabled() or not getattr(b.window(), "animacoes", False):
            self.ocultar()
            return
        self.setGeometry(b.rect())
        self.show()
        self.movimento.setDuration(duracao)
        self.movimento.setStartValue(self.intensidade)
        self.movimento.setEndValue(destino)
        self.movimento.start()

    def ocultar(self):
        self.movimento.stop()
        self.intensidade = 0.
        self.hide()

    def _atualizar(self, valor):
        self.intensidade = valor
        self.update()

    def _fim(self):
        if not self.intensidade:
            self.hide()

    def paintEvent(self, evento):
        nome = self.parentWidget().objectName()
        raio = {"btn":12, "primario":12, "trocaAmbiente":12, "chave":9}.get(nome, 10)
        tom = "#000000" if nome == "primario" else "#ffffff"
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(Qt.NoPen)
            p.setBrush(cor(tom, .10*max(0., self.intensidade-.3)))
            margem = 1 + max(0., self.intensidade-.5)*4
            p.drawRoundedRect(QRectF(self.rect()).adjusted(margem,margem,-margem,-margem), raio, raio)


class GraficoBateria(QWidget):
    """Bateria ao longo do tempo, com as leituras reais dos últimos sete dias.

    A linha se interrompe onde o aplicativo não leu o dispositivo: o vazio também é informação.
    """
    COR = "#3fdc8b"
    PERIODOS = (("6", "6 horas"), ("24", "24 horas"), ("168", "7 dias"))
    LACUNA = 1800

    def __init__(self, periodo="24"):
        super().__init__()
        self.setMinimumHeight(260)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAccessibleName("Histórico de bateria")
        self.amostras, self.situacoes, self.visiveis = [], {}, []
        self.alvo = None
        self.fim = time.time()
        self.periodos = Segmentado(self.PERIODOS, periodo, 38)
        self.periodos.setParent(self)
        self.periodos.mudou.connect(self._periodo)
        self.periodo = periodo

    def _periodo(self, p):
        self.periodo, self.alvo = p, None
        self._filtrar()

    def definir(self, amostras):
        self.amostras = sorted(amostras)
        self._filtrar()

    def _filtrar(self):
        self.fim = time.time()
        inicio = self.fim-int(self.periodo)*3600
        tempos = [t for t, _ in self.amostras]
        self.visiveis = self.amostras[bisect_left(tempos, inicio):]
        if self.alvo is not None and self.alvo >= len(self.visiveis):
            self.alvo = None
        self.vazio = len(self.visiveis) < 2 or self.visiveis[-1][0]-self.visiveis[0][0] < 60
        self.setCursor(Qt.ArrowCursor if self.vazio else Qt.CrossCursor)
        self.periodos.setVisible(not self.recente())
        self.setAccessibleDescription("Sem leituras no período" if self.vazio else
            f"{len(self.visiveis)} leituras, de {self.texto(0)} até {self.texto(len(self.visiveis)-1)}")
        self.update()

    def texto(self, i):
        t, v = self.visiveis[i]
        situacao = self.situacoes.get(str(t), "")
        return f"{v}%, {datetime.fromtimestamp(t):%d/%m %H:%M}" + (f", {situacao.lower()}" if situacao else "")

    def recente(self):
        return len(self.amostras) < 2 or self.amostras[-1][0]-self.amostras[0][0] < 60

    # ---------- geometria ----------
    def _area(self):
        return QRectF(0, 34, self.width(), max(40, self.height()-34-64))

    def ponto(self, i):
        t, v = self.visiveis[i]
        a = self._area()
        total = int(self.periodo)*3600
        return QPointF(10+(a.width()-20)*(t-self.fim+total)/total, a.bottom()-a.height()*v/100)

    def trechos(self):
        """Grupos de leituras contínuas."""
        saida, atual = [], [0]
        for i in range(1, len(self.visiveis)):
            if self.visiveis[i][0]-self.visiveis[i-1][0] > self.LACUNA:
                saida.append(atual)
                atual = []
            atual.append(i)
        return saida+[atual]

    # ---------- interação ----------
    def mouseMoveEvent(self, e):
        if not self.vazio:
            x = e.position().x()
            self._mirar(min(range(len(self.visiveis)), key=lambda i: abs(self.ponto(i).x()-x)))

    def leaveEvent(self, e):
        self._mirar(None)
        super().leaveEvent(e)

    def focusOutEvent(self, e):
        self._mirar(None)
        super().focusOutEvent(e)

    def keyPressEvent(self, e):
        passo = {Qt.Key_Left: -1, Qt.Key_Right: 1}.get(e.key())
        if passo is None or self.vazio:
            return super().keyPressEvent(e)
        base = len(self.visiveis) if self.alvo is None else self.alvo
        self._mirar(max(0, min(len(self.visiveis)-1, base+passo)))

    def _mirar(self, i):
        if i != self.alvo:
            self.alvo = i
            self.update()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.periodos.adjustSize()
        self.periodos.move((self.width()-self.periodos.width())//2, self.height()-self.periodos.height()-14)

    # ---------- desenho ----------
    def paintEvent(self, _):
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            f = QFont(tema.FONTE)
            f.setPixelSize(12)
            p.setFont(f)
            if self.vazio:
                self._sem_dados(p)
                return
            a = self._area()
            for v in (0, 50, 100):
                y = a.bottom()-a.height()*v/100
                p.setPen(QPen(cor("#ffffff", .06), 1))
                p.drawLine(QPointF(0, y), QPointF(self.width(), y))
            p.save()
            corte = QPainterPath()  # Cantos do cartão que contém o gráfico.
            corte.addRoundedRect(QRectF(0, -40, self.width(), self.height()+40), 17, 17)
            p.setClipPath(corte)
            for grupo in self.trechos():
                self._trecho(p, [self.ponto(i) for i in grupo])
            p.restore()
            # Escala por cima da área, com fundo para manter a leitura.
            for v in (50, 100):
                self._etiqueta(p, f"{v}%", 12, a.bottom()-a.height()*v/100-9)
            y = self.height()-30
            formato = "%d/%m %H:%M" if self.periodo == "168" else "%H:%M"
            self._etiqueta(p, datetime.fromtimestamp(self.fim-int(self.periodo)*3600).strftime(formato), 12, y)
            self._etiqueta(p, "Agora", self.width()-12, y, direita=True)
            if self.alvo is not None:
                self._balao(p)

    def _trecho(self, p, pts):
        linha = QPainterPath(pts[0])
        for a, b in zip(pts, pts[1:]):
            m = (a.x()+b.x())/2
            linha.cubicTo(QPointF(m, a.y()), QPointF(m, b.y()), b)
        base = self.height()
        area = QPainterPath(linha)
        area.lineTo(pts[-1].x(), base)
        area.lineTo(pts[0].x(), base)
        area.closeSubpath()
        g = QLinearGradient(0, self._area().top(), 0, base)
        g.setColorAt(0, cor(self.COR, .62))
        g.setColorAt(1, cor(self.COR, .16))
        p.fillPath(area, g)
        p.setBrush(Qt.NoBrush)
        for largura, alfa in ((9, .10), (5.5, .18), (2.5, 1)):
            p.setPen(QPen(cor(self.COR, alfa), largura, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawPath(linha)
        if len(pts) == 1:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(self.COR))
            p.drawEllipse(pts[0], 3, 3)

    def _etiqueta(self, p, texto, x, y, direita=False):
        largura = QFontMetricsF(p.font()).horizontalAdvance(texto)+12
        r = QRectF(x-largura if direita else x, y, largura, 18)
        p.setPen(Qt.NoPen)
        p.setBrush(cor("#0a0b10", .6))
        p.drawRoundedRect(r, 6, 6)
        p.setPen(QColor(tema.TEXT2))
        p.drawText(r, Qt.AlignCenter, texto)

    def _balao(self, p):
        t, v = self.visiveis[self.alvo]
        q = self.ponto(self.alvo)
        p.setPen(QPen(cor("#ffffff", .25), 1))
        p.drawLine(QPointF(q.x(), 0), QPointF(q.x(), self.height()))
        p.setPen(QPen(QColor("#0f1f16"), 2.5))
        p.setBrush(QColor(self.COR))
        p.drawEllipse(q, 5.5, 5.5)
        situacao = self.situacoes.get(str(t), "")
        quando = datetime.fromtimestamp(t).strftime("%d/%m, %H:%M")
        linhas = f"{v}%", quando + (f", {situacao.lower()}" if situacao else "")
        forte, leve = QFont(tema.FONTE_FORTE), QFont(tema.FONTE)
        forte.setPixelSize(15)
        leve.setPixelSize(12)
        largura = max(QFontMetricsF(forte).horizontalAdvance(linhas[0]), QFontMetricsF(leve).horizontalAdvance(linhas[1]))+28
        x = max(6, min(self.width()-largura-6, q.x()-largura/2))
        y = q.y()-66 if q.y() > 70 else q.y()+16
        r = QRectF(x, y, largura, 50)
        p.setPen(QPen(cor("#ffffff", .14), 1))
        p.setBrush(cor("#181921", .95))
        p.drawRoundedRect(r, 12, 12)
        p.setPen(QColor(tema.TEXT1))
        p.setFont(forte)
        p.drawText(r.adjusted(0, 7, 0, -23), Qt.AlignCenter, linhas[0])
        p.setPen(QColor(tema.TEXT2))
        p.setFont(leve)
        p.drawText(r.adjusted(0, 26, 0, -7), Qt.AlignCenter, linhas[1])

    def _sem_dados(self, p):
        meio = (self.height()-(52 if not self.periodos.isHidden() else 0))/2
        p.drawPixmap(QPointF(self.width()/2-15, meio-52), desenho("grafico", tema.TEXT3, 30))
        f = QFont(tema.FONTE_FORTE)
        f.setPixelSize(15)
        p.setFont(f)
        p.setPen(QColor(tema.TEXT1))
        p.drawText(QRectF(0, meio-12, self.width(), 24), Qt.AlignCenter,
                   "Ainda sem histórico" if self.recente() else "Sem leituras neste período")
        f = QFont(tema.FONTE)
        f.setPixelSize(13)
        p.setFont(f)
        p.setPen(QColor(tema.TEXT3))
        p.drawText(QRectF(20, meio+12, self.width()-40, 40), Qt.AlignHCenter | Qt.AlignTop | Qt.TextWordWrap,
                   "O gráfico aparece alguns minutos depois de conectar." if self.recente() else
                   "Escolha um período maior.")
