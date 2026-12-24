"""Resposta a uma ação: o aviso que sobe do rodapé e a luz que corre pela borda do painel."""
from PySide6.QtCore import QEasingCurve, QPointF, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import QBrush, QColor, QLinearGradient, QPainter, QPen, QPolygonF, QRegion
from PySide6.QtWidgets import QApplication, QLabel, QWidget

from . import tema
from .icones import desenho
from .movimento import MOVE, Transicao, permitido


def feito(w, texto=None):
    """Confirma na janela de `w` que uma função foi aplicada. Fora do aplicativo não faz nada."""
    confirmar = getattr(w.window(), "feito", None)
    if confirmar:
        confirmar(texto, w)


def painel_de(w):
    """Painel de fora que contém `w`: é a borda dele que aparece na tela."""
    from .widgets import Painel
    achado = None
    while w is not None:
        if isinstance(w, Painel):
            achado = w
        w = w.parentWidget()
    return achado


def painel_em_uso(dentro=None):
    """Painel do controle que a pessoa acabou de usar, ou o de `dentro`."""
    foco = QApplication.focusWidget()
    if foco is not None and (dentro is None or dentro is foco or dentro.isAncestorOf(foco)):
        return painel_de(foco) or painel_de(dentro)
    return painel_de(dentro)


class Aviso(QLabel):
    """Aviso flutuante. O símbolo diz o tipo: feito, informação ou erro."""
    SUBIDA, TEMPO = 14, 4500
    CERTO = (QPointF(5, 12.5), QPointF(9.5, 17), QPointF(19, 7.5))

    def __init__(self, dono):
        super().__init__(dono, objectName="aviso")
        self.tipo = "info"
        self.saindo = False
        self.base = QPointF()
        self.presenca = Transicao(self, self._passo, ms=320)
        self.traco = Transicao(self, lambda _: self.update(), 1, ms=280, curva=MOVE)
        self.fim = QTimer(self, singleShot=True, interval=self.TEMPO)
        self.fim.timeout.connect(self.sair)
        self.hide()

    def mostrar(self, texto, tipo="info"):
        self.setText(texto)
        self.tipo, self.saindo = tipo, False
        if self.isHidden():
            self.presenca.stop()
            self.presenca.valor = 0.
        self.show()
        self.raise_()
        self.posicionar()
        self.presenca.ir(1)
        self.traco.valor = 0.
        self.traco.ir(1)
        self.fim.start()  # Um relógio só: o aviso novo sempre fica o tempo inteiro.

    def sair(self):
        self.fim.stop()
        self.saindo = True
        self.presenca.ir(0)

    def posicionar(self):
        dono = self.parentWidget()
        self.adjustSize()
        self.base = QPointF((dono.width()-self.width())//2, dono.height()-self.height()-24)
        self._passo(self.presenca.valor)

    def _passo(self, v):
        self.move(round(self.base.x()), round(self.base.y()+self.SUBIDA*(1-v)))
        self.update()
        if v <= 0 and self.saindo:
            self.hide()

    def paintEvent(self, _):
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            p.setOpacity(self.presenca.valor)
            erro = self.tipo == "erro"
            p.setPen(QPen(QColor(tema.BAD) if erro else QColor(255, 255, 255, 36), 1))
            p.setBrush(QColor(tema.OPACO))
            p.drawRoundedRect(QRectF(self.rect()).adjusted(.5, .5, -.5, -.5), 14, 14)
            canto = QPointF(16, (self.height()-18)/2)
            if self.tipo == "certo":
                self._certo(p, canto)
            else:
                p.drawPixmap(canto, desenho("alerta" if erro else "info", tema.BAD if erro else tema.TEXT2, 18))
            p.setPen(QColor(tema.TEXT1))
            p.setFont(self.font())
            p.drawText(self.rect().adjusted(43, 0, -12, 0), Qt.AlignVCenter | Qt.AlignLeft, self.text())

    def _certo(self, p, canto):
        a, b, c = self.CERTO
        f, meio = self.traco.valor, .32  # O braço curto é perto de um terço do desenho.
        pontos = [a, a+(b-a)*min(1, f/meio)]
        if f > meio:
            pontos.append(b+(c-b)*((f-meio)/(1-meio)))
        p.save()
        p.translate(canto)
        p.scale(.75, .75)
        p.setPen(QPen(QColor(tema.OK), 2.4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(Qt.NoBrush)
        p.drawPolyline(QPolygonF(pontos))
        p.restore()


class Brilho(QWidget):
    """Uma luz corre uma vez pela borda do painel que acabou de ser aplicado.

    Só a borda é redesenhada: repintar o vidro inteiro a cada quadro pesaria.
    """
    RAIO, ALCANCE = 18, .3

    def __init__(self, painel):
        super().__init__(painel)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WA_NoSystemBackground)
        self.setGeometry(painel.rect())
        self.antes = QRect()
        self.curso = Transicao(self, self._passo, ms=620, curva=QEasingCurve(QEasingCurve.OutQuad))
        self.curso.finished.connect(self.sumir)

    @classmethod
    def passar(cls, painel):
        if painel is None or not painel.isVisible() or not permitido(painel):
            return None
        if painel.findChild(cls, options=Qt.FindDirectChildrenOnly):
            return None  # Já está correndo: recomeçar faria a luz pular.
        luz = cls(painel)
        luz.show()
        luz.raise_()
        luz.curso.ir(1)
        return luz

    def sumir(self):
        self.hide()
        self.setParent(None)
        self.deleteLater()

    def hideEvent(self, e):
        super().hideEvent(e)
        if self.parentWidget() and self.curso.state() == self.curso.State.Running:
            self.curso.stop()
            QTimer.singleShot(0, self, self.sumir)

    def _centro(self):
        a = self.ALCANCE
        return self.width()*(-a+(1+2*a)*self.curso.valor)

    def borda(self):
        """Quatro tiras finas e os quatro cantos, por onde a curva do painel passa."""
        r, c = self.rect(), self.RAIO+1
        anel = QRegion(r)-QRegion(r.adjusted(3, 3, -3, -3))
        for x in (0, r.width()-c):
            for y in (0, r.height()-c):
                anel += QRect(x, y, c, c)
        return anel

    def _passo(self, _):
        meia = self.width()*self.ALCANCE
        faixa = QRect(int(self._centro()-meia)-1, 0, int(2*meia)+3, self.height())
        self.update(self.borda() & QRegion(faixa.united(self.antes) if self.antes.isValid() else faixa))
        self.antes = faixa

    def paintEvent(self, _):
        x, meia = self._centro(), self.width()*self.ALCANCE
        luz = QLinearGradient(x-meia, 0, x+meia, 0)
        luz.setColorAt(0, QColor(214, 204, 255, 0))
        luz.setColorAt(.6, QColor(226, 219, 255, 190))
        luz.setColorAt(1, QColor(214, 204, 255, 0))
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(QPen(QBrush(luz), 1.5))
            p.drawRoundedRect(QRectF(self.rect()).adjusted(.8, .8, -.8, -.8), self.RAIO, self.RAIO)
