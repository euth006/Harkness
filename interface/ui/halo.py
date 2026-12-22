"""Janelas soltas do Harkness: vidro fosco com aro largo translúcido e o que está atrás desfocado."""
from PySide6.QtCore import QEvent, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QAbstractButton, QDialog, QFrame, QProgressBar, QVBoxLayout

from . import tema
from .icones import desenho
from .movimento import Transicao
from .vidro import Tras

MARGEM = 34
ARO = 7


def _sombra(w, h, escala, raio):
    """Sombra da janela. Fica guardada: o conteúdo muda sem refazer o desenho."""
    pm = QPixmap(round(w*escala), round(h*escala))
    pm.setDevicePixelRatio(escala)
    pm.fill(Qt.transparent)
    r = QRectF(0, 0, w, h).adjusted(MARGEM, MARGEM, -MARGEM, -MARGEM)
    with QPainter(pm) as p:
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        for d in range(MARGEM-10, 0, -2):
            p.setBrush(QColor(0, 0, 0, 4 if d > 12 else 8))
            p.drawRoundedRect(r.adjusted(-d, 8-d, d, d+8), raio+d, raio+d)
        p.setCompositionMode(QPainter.CompositionMode_Clear)
        p.drawRoundedRect(r, raio, raio)
    return pm


class _Halo:
    RAIO = 30

    def preparar(self, largura, margens):
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.largura = largura+2*MARGEM
        self._pm = None
        self.tras, self.tinta = None, .56
        self.reserva = None
        self.v = QVBoxLayout(self)
        self.v.setContentsMargins(*(m+MARGEM for m in margens))
        self.v.setSpacing(12)
        self.surgir = Transicao(self, self.setWindowOpacity, 1, ms=180)

    def ajustar(self):
        alto = self.v.totalHeightForWidth(self.largura)
        self.setFixedSize(self.largura, alto if alto > 0 else self.v.totalSizeHint().height())

    def event(self, e):
        if e.type() == QEvent.LayoutRequest and hasattr(self, "v"):
            self.ajustar()
        return super().event(e)

    def showEvent(self, e):
        if not e.spontaneous():
            pai = self.parentWidget() or self.reserva
            self.tras = Tras(self.screen(), pai.window() if pai else None)
            self._veu()
        super().showEvent(e)
        self.surgir.valor = 0.
        self.surgir.ir(1)

    def _veu(self):
        self.tinta = .56+.32*self.tras.claridade(QRectF(self.geometry()))
        self.update()

    def moveEvent(self, e):
        super().moveEvent(e)
        if self.tras and self.isVisible():
            self._veu()

    def hideEvent(self, e):
        self.tras = None
        super().hideEvent(e)

    def paintEvent(self, _):
        k = self.devicePixelRatioF()
        if self._pm is None or self._pm.deviceIndependentSize().toSize() != self.size() or self._pm.devicePixelRatio() != k:
            self._pm = _sombra(self.width(), self.height(), k, self.RAIO)
        r = QRectF(self.rect()).adjusted(MARGEM, MARGEM, -MARGEM, -MARGEM)
        dentro = r.adjusted(ARO, ARO, -ARO, -ARO)
        with QPainter(self) as p:
            p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
            p.drawPixmap(0, 0, self._pm)
            p.setPen(Qt.NoPen)
            luz = self.tras.pincel(self.pos()) if self.tras else None
            p.setBrush(luz or QColor(tema.OPACO))
            p.drawRoundedRect(r, self.RAIO, self.RAIO)
            if luz:
                p.setBrush(QColor(17, 18, 25, round(255*self.tinta)))
                p.drawRoundedRect(r, self.RAIO, self.RAIO)
            aro = QPainterPath()
            aro.addRoundedRect(r, self.RAIO, self.RAIO)
            aro.addRoundedRect(dentro, self.RAIO-ARO, self.RAIO-ARO)
            p.fillPath(aro, QColor(255, 255, 255, 24))
            brilho = QLinearGradient(0, dentro.top(), 0, dentro.top()+dentro.height()*.4)
            brilho.setColorAt(0, QColor(255, 255, 255, 13))
            brilho.setColorAt(1, QColor(255, 255, 255, 4))
            p.setBrush(brilho)
            p.drawRoundedRect(dentro, self.RAIO-ARO, self.RAIO-ARO)
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(255, 255, 255, 26), 1))
            p.drawRoundedRect(r.adjusted(.5, .5, -.5, -.5), self.RAIO, self.RAIO)
            p.setPen(QPen(QColor(255, 255, 255, 16), 1))
            p.drawRoundedRect(dentro, self.RAIO-ARO, self.RAIO-ARO)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and self.windowFlags() & Qt.Dialog == Qt.Dialog and self.windowHandle():
            self.windowHandle().startSystemMove()


class JanelaHalo(_Halo, QDialog):
    """Diálogo que não trava o aplicativo. Esc fecha, o fundo arrasta."""
    def __init__(self, pai, titulo, largura=440, margens=(30, 28, 30, 24)):
        super().__init__(pai, Qt.Dialog | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        self.setWindowTitle(titulo)
        self.setFocusPolicy(Qt.StrongFocus)
        self.preparar(largura, margens)

    def showEvent(self, e):
        self.ajustar()
        pai = self.parentWidget()
        if pai and pai.isVisible():
            self.move(pai.frameGeometry().center()-self.rect().center())
        super().showEvent(e)
        self.setFocus()  # O contorno de foco só aparece quando a pessoa usa Tab.


class CartaoHalo(_Halo, QFrame):
    """Cartão sem barra de título, para a bandeja e os avisos."""
    def __init__(self, tipo, largura, margens=(18, 18, 18, 14)):
        super().__init__(None, tipo | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        self.preparar(largura, margens)


class Miolo(QFrame):
    """Caixa interna, um tom mais funda que o vidro."""
    def __init__(self):
        super().__init__()
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(18, 16, 18, 16)
        self.lay.setSpacing(10)

    def paintEvent(self, _):
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(QPen(QColor(255, 255, 255, 22), 1))
            p.setBrush(QColor(0, 0, 0, 62))
            p.drawRoundedRect(QRectF(self.rect()).adjusted(.5, .5, -.5, -.5), 16, 16)


class Faixa(QFrame):
    """Divisória grossa e escura entre grupos de um menu, de aro a aro."""
    def __init__(self):
        super().__init__()
        self.setFixedHeight(9)

    def paintEvent(self, _):
        with QPainter(self) as p:
            p.fillRect(self.rect(), QColor(0, 0, 0, 77))


class Opcao(QAbstractButton):
    """Linha de menu: ícone, nome, valor atual à direita e seta quando leva a outra tela."""
    def __init__(self, texto, simbolo, valor="", seta=False, acao=None):
        super().__init__()
        self.setText(texto)
        self.setAccessibleName(f"{texto}, {valor}" if valor else texto)
        self.simbolo, self.valor_texto, self.seta = simbolo, valor, seta
        self.setFixedHeight(42)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        if acao:
            self.clicked.connect(acao)

    def enterEvent(self, e):
        super().enterEvent(e)
        self.setFocus(Qt.MouseFocusReason)

    def focusInEvent(self, e):
        super().focusInEvent(e)
        self.update()

    def focusOutEvent(self, e):
        super().focusOutEvent(e)
        self.update()

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Return, Qt.Key_Enter):
            self.click()
        elif e.key() in (Qt.Key_Down, Qt.Key_Up):
            self.focusNextPrevChild(e.key() == Qt.Key_Down)
        else:
            super().keyPressEvent(e)

    def paintEvent(self, _):
        aceso = self.hasFocus()
        w, h = self.width(), self.height()
        with QPainter(self) as p:
            p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
            if aceso:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(255, 255, 255, 30 if self.isDown() else 23))
                p.drawRoundedRect(QRectF(8, 0, w-16, h), 11, 11)
            p.drawPixmap(QPointF(20, h/2-9), desenho(self.simbolo, tema.TEXT1 if aceso else tema.TEXT2, 18))
            f = QFont(tema.FONTE)
            f.setPixelSize(15)
            p.setFont(f)
            p.setPen(QColor(tema.TEXT1))
            p.drawText(QRectF(52, 0, w-72, h), Qt.AlignVCenter | Qt.AlignLeft, self.text())
            fim = w-20
            if self.seta:
                p.drawPixmap(QPointF(fim-14, h/2-7), desenho("expandir", tema.TEXT3, 14))
                fim -= 26
            f.setPixelSize(14)
            p.setFont(f)
            p.setPen(QColor(tema.TEXT2))
            p.drawText(QRectF(52, 0, fim-52, h), Qt.AlignVCenter | Qt.AlignRight, self.valor_texto)


class Marca(QFrame):
    """Logotipo sobre a peça arredondada que abre os avisos."""
    def __init__(self, icone, lado=58):
        super().__init__()
        self.icone = icone
        self.setFixedSize(lado, lado)

    def paintEvent(self, _):
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(QPen(QColor(255, 255, 255, 30), 1))
            p.setBrush(QColor(0, 0, 0, 77))
            p.drawRoundedRect(QRectF(self.rect()).adjusted(.5, .5, -.5, -.5), 16, 16)
            m = round(self.width()*.17)
            self.icone.paint(p, self.rect().adjusted(m, m, -m, -m))


class BarraHalo(QProgressBar):
    """Progresso real em branco com brilho. Sem porcentagem conhecida, só o trilho aparece."""
    def __init__(self):
        super().__init__()
        self.setTextVisible(False)
        self.setFixedHeight(18)

    def paintEvent(self, _):
        total = self.maximum()-self.minimum()
        f = (self.value()-self.minimum())/total if total > 0 else 0
        r = QRectF(6, 6, self.width()-12, 6)
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255, 36))
            p.drawRoundedRect(r, 3, 3)
            if f > 0:
                r.setWidth(max(6, r.width()*f))
                for d, a in ((6, 14), (4, 24), (2, 46)):
                    p.setBrush(QColor(255, 255, 255, a))
                    p.drawRoundedRect(r.adjusted(-d, -d, d, d), 3+d, 3+d)
                p.setBrush(QColor(tema.TEXT1))
                p.drawRoundedRect(r, 3, 3)
