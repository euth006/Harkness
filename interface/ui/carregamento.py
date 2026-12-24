"""Tela de espera: aparece só quando o processo passa de meio segundo."""
from math import cos, pi, sin

from PySide6.QtCore import QEvent, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPixmap
from PySide6.QtWidgets import QWidget

from . import tema
from .movimento import Transicao, permitido
from .vidro import foto, somar_luzes

ESPERA_MS = 500
PONTOS = 56


def desfocar(pm, raio=14):
    """Desfoque barato: reduz e amplia com suavização, uma única vez."""
    if pm.isNull():
        return pm
    menor = pm.scaled(max(1, pm.width()//raio), max(1, pm.height()//raio), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    medio = menor.scaled(menor.size()*4, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    return medio.scaled(pm.size(), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)


class Carregamento(QWidget):
    """Cobre `alvo` com uma foto desfocada dele, o infinito de pontos e o andamento real.

    Uso: `iniciar("Lendo os periféricos")`, `etapa("Lendo o mouse", 1, 3)`, `terminar()`.
    """
    def __init__(self, alvo, raio=18):
        super().__init__(alvo)
        self.alvo, self.raio = alvo, raio
        self.texto, self.n, self.total = "", 0, 0
        self.fundo = QPixmap()
        self.fase = 0.
        self.ativo = False
        self.espera = QTimer(self, singleShot=True, interval=ESPERA_MS)
        self.espera.timeout.connect(self._mostrar)
        self.quadro = QTimer(self, interval=33)
        self.quadro.timeout.connect(self._avancar)
        self.presenca = Transicao(self, self._opacidade, ms=200)
        self.hide()
        alvo.installEventFilter(self)

    def iniciar(self, texto, n=0, total=0, imediato=False):
        self.etapa(texto, n, total)
        self.ativo = True
        if self.isHidden():
            self.espera.start(0 if imediato else ESPERA_MS)

    def etapa(self, texto, n=0, total=0):
        self.texto, self.n, self.total = texto, n, total
        self.setAccessibleName(texto)
        self.update()

    def terminar(self):
        self.ativo = False
        self.espera.stop()
        if self.isVisible():
            self.presenca.ir(0)
            if not permitido(self):
                self.hide()
        else:
            self.hide()

    def _mostrar(self):
        if not self.ativo or not self.alvo.isVisible():
            return
        self.fundo = desfocar(foto(self.alvo))
        self.setGeometry(self.alvo.rect())
        self.show()
        self.raise_()
        self.presenca.valor = 0.
        self.presenca.ir(1)
        if permitido(self):
            self.quadro.start()

    def _opacidade(self, v):
        self.update()
        if v <= 0 and not self.ativo:
            self.hide()

    def _avancar(self):
        self.fase = (self.fase+self.quadro.interval()/1700) % 1
        self.update(self._simbolo().toRect())

    def _simbolo(self):
        return QRectF(self.width()/2-100, self.height()/2-78, 200, 92)

    def hideEvent(self, e):
        self.quadro.stop()
        self.fundo = QPixmap()
        super().hideEvent(e)

    def eventFilter(self, alvo, evento):
        if evento.type() == QEvent.Resize and self.isVisible():
            self.setGeometry(alvo.rect())
        return False

    def paintEvent(self, _):
        with QPainter(self) as p:
            p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
            p.setOpacity(self.presenca.valor)
            from PySide6.QtGui import QPainterPath
            corte = QPainterPath()
            corte.addRoundedRect(QRectF(self.rect()), self.raio, self.raio)
            p.setClipPath(corte)
            if not self.fundo.isNull():
                p.drawPixmap(self.rect(), self.fundo)
                somar_luzes(p, self)
            p.fillRect(self.rect(), QColor(8, 9, 13, 120))
            meio = self._simbolo()
            p.setPen(Qt.NoPen)
            for k in range(PONTOS):
                a = k/PONTOS*2*pi
                s = sin(a)
                q = 1+s*s
                forca = (k/PONTOS-self.fase) % 1
                p.setBrush(QColor(255, 255, 255, round(255*(.22+.78*forca))))
                raio = .8+2*forca
                p.drawEllipse(QPointF(meio.center().x()+71*cos(a)/q, meio.center().y()+54*s*cos(a)/q), raio, raio)
            f = QFont(tema.FONTE)
            f.setPixelSize(15)
            p.setFont(f)
            p.setPen(QColor(tema.TEXT1))
            linha = QRectF(16, meio.bottom()+8, self.width()-32, 24)
            p.drawText(linha, Qt.AlignCenter, self.texto)
            if self.total > 1:
                f.setPixelSize(13)
                p.setFont(f)
                p.setPen(QColor(tema.TEXT2))
                p.drawText(linha.translated(0, 24), Qt.AlignCenter, f"Etapa {self.n} de {self.total}")
