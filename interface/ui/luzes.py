"""Luzes que percorrem o arco violeta do fundo.

O arco continua sendo a imagem pronta de vidro.py. Só os trechos por onde as luzes passam são
redesenhados, e o relógio para com a janela fora de foco, minimizada ou com as animações desligadas.
"""
from contextlib import contextmanager
from math import cos, degrees, pi, sin
from time import perf_counter

from PySide6.QtCore import QObject, QPointF, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import QBrush, QColor, QPainter, QRadialGradient, QRegion, QTransform

from . import movimento

# Cada quadro espera ao menos seis vezes o que custou: num PC lento há menos quadros, não mais peso.
QUADRO_MS, QUADRO_MAX_MS, FOLGA = 66, 180, 6
SURGE_S = .7
ABERTURA_S = 2.4
# O azul do arco já está no máximo: vermelho e verde precisam subir juntos, ou a luz fica marrom.
VIOLETA, CLARA = (74, 68, 255), (178, 184, 255)
# (segundos para cruzar o arco, posição inicial, sentido, força)
VIAGENS = ((26., .30, 1, 1.), (34., .72, -1, .8))


def arco(largura, altura):
    """Centro e raio da linha mais clara do arco, nas medidas da janela."""
    return QPointF(largura*.60, altura*1.14), max(900., largura*1.26)/2*.78


def _suave(u):
    return u*u*(3-2*u)


def _pincel(centro, angulo, comprido, largo, cor, forca):
    """Mancha oval deitada sobre o arco: pincel e o retângulo que ela ocupa."""
    g = QRadialGradient(0, 0, 1)
    for onde, alfa in ((0, 1.), (.25, .72), (.55, .24), (.8, .05), (1, 0)):
        g.setColorAt(onde, QColor(*cor, round(255*min(1., alfa*forca))))
    b = QBrush(g)
    t = QTransform().translate(centro.x(), centro.y()).rotate(degrees(angulo)).scale(comprido, largo)
    b.setTransform(t)
    return b, t.mapRect(QRectF(-1, -1, 2, 2)).toAlignedRect()


class Luzes(QObject):
    def __init__(self, base):
        super().__init__(base)
        self.base = base
        self.tempo, self.presenca, self.abertura = 0., 0., None
        self.calada = False
        self.nitidas, self.foscas = [], []
        self.area = QRegion()
        self.antes = 0.
        self.relogio = QTimer(self, interval=QUADRO_MS)
        self.relogio.timeout.connect(self._avancar)

    # ---------- quando anda ----------
    def _visivel(self):
        return not self.calada and movimento.permitido(self.base)

    def _acordada(self):
        j = self.base.window()
        return self.base.isVisible() and not j.isMinimized() and j.isActiveWindow()

    def conferir(self):
        """Liga ou desliga o relógio conforme a janela, o Windows e a preferência "Animações"."""
        acordada = self._acordada()
        if not movimento.permitido(self.base) or (self.calada and not acordada):
            self._apagar()
        elif acordada and (not self.calada or self.presenca):
            if not self.relogio.isActive():
                self.antes = perf_counter()
                self.relogio.start()
        else:
            self.relogio.stop()

    def calar(self, sim):
        """O painel do Exploder pinta o próprio arco: as luzes saem para não haver emenda."""
        self.calada = bool(sim)
        self.conferir()

    def abrir(self):
        """Na abertura do app, uma luz mais forte atravessa o arco junto com o som."""
        if self._visivel():
            self.abertura = 0.
            self.conferir()

    def _apagar(self):
        self.relogio.stop()
        self.presenca, self.abertura = 0., None
        self._refazer()

    def _avancar(self):
        if not self._acordada() or not movimento.permitido(self.base):
            return self.conferir()
        agora = perf_counter()
        # Se o programa travar um instante, a luz continua de onde estava em vez de saltar.
        passo, self.antes = min(.1, agora-self.antes), agora
        self.tempo += passo
        self.presenca = max(0., min(1., self.presenca+(passo if self._visivel() else -passo)/SURGE_S))
        if self.abertura is not None:
            self.abertura += passo/ABERTURA_S
            if self.abertura >= 1:
                self.abertura = None
        self._refazer(True)
        custo = 1000*(perf_counter()-agora)
        self.relogio.setInterval(round(max(QUADRO_MS, min(QUADRO_MAX_MS, custo*FOLGA))))
        if not self.presenca and not self._visivel():
            self.relogio.stop()

    # ---------- desenho ----------
    def _refazer(self, ja=False):
        w, h = self.base.width(), self.base.height()
        self.nitidas, self.foscas = [], []
        if self.presenca > 0:
            centro, raio = arco(w, h)
            for dura, inicio, sentido, forca in VIAGENS:
                u = (inicio+self.tempo/dura) % 1
                pulso = .85+.15*sin(self.tempo*1.7+inicio*9)
                self._luz(centro, raio, pi*(1.02-.96*(u if sentido > 0 else 1-u)), forca*pulso*sin(pi*u)**.7*self.presenca, 1.)
            if self.abertura is not None:
                u = self.abertura
                self._luz(centro, raio, pi*(1.02-.96*_suave(u)), 1.35*sin(pi*u)**.5*self.presenca, 1.5)
        nova = QRegion()
        for _b, r in (*self.nitidas, *self.foscas):
            nova += r
        velha, self.area = self.area, nova
        (self.base.repaint if ja else self.base.update)(velha.united(nova))

    def _luz(self, centro, raio, a, forca, tamanho):
        onde = QPointF(centro.x()+raio*cos(a), centro.y()-raio*sin(a))
        giro = pi/2-a
        self.nitidas.append(_pincel(onde, giro, 210*tamanho, 62*tamanho, VIOLETA, .46*forca))
        self.nitidas.append(_pincel(onde, giro, 125*tamanho, 8*tamanho, CLARA, .80*forca))
        self.foscas.append(_pincel(onde, giro, 240*tamanho, 90*tamanho, VIOLETA, .72*forca))

    @contextmanager
    def fora(self):
        presenca, self.presenca = self.presenca, 0.
        try:
            yield
        finally:
            self.presenca = presenca

    def pintar(self, p, onde, area, fosco=False, forma=None):
        """Soma as luzes ao que já foi pintado. `onde` é o canto da peça dentro da janela."""
        if not self.presenca:
            return
        area = area.translated(onde)
        p.save()
        p.setPen(Qt.NoPen)
        p.setCompositionMode(QPainter.CompositionMode_Plus)
        for b, r in self.foscas if fosco else self.nitidas:
            if not r.intersects(area):
                continue
            if forma is None:
                p.save()
                p.translate(-onde)
                p.fillRect(r.intersected(area), b)
                p.restore()
            else:
                local = QBrush(b)
                local.setTransform(b.transform()*QTransform.fromTranslate(-onde.x(), -onde.y()))
                p.setBrush(local)
                forma()
        p.restore()
