"""Roda do mouse: rola a página sem pulos e nunca muda um ajuste por acidente."""
from time import monotonic

from PySide6.QtCore import QEvent, QObject, QPoint, Qt
from PySide6.QtWidgets import (QAbstractScrollArea, QAbstractSlider, QAbstractSpinBox, QApplication, QComboBox,
                               QScrollBar, QTabBar)

from .movimento import Transicao

GESTO = .35  # Giros mais próximos que isso são o mesmo movimento da mão.


class Deslize(Transicao):
    """Leva uma barra até o destino; giros seguidos somam no destino, não na posição atual."""

    def __init__(self, barra):
        super().__init__(barra, self._mover, barra.value(), ms=130)
        self.barra, self.destino = barra, barra.value()

    def _mover(self, v):
        self.barra.setValue(round(v))

    def somar(self, passo):
        b = self.barra
        if self.state() != self.State.Running or round(self.valor) != b.value():
            self.stop()
            self.valor = float(b.value())
            self.destino = b.value()
        self.destino = max(b.minimum(), min(b.maximum(), self.destino+passo))
        self.ir(self.destino)


class Roda(QObject):
    """Filtro do aplicativo. Devolver True com o evento ignorado passa a roda para o elemento de cima."""

    def __init__(self, app):
        super().__init__(app)
        self.area, self.quando, self.resto = None, 0, 0

    def eventFilter(self, alvo, e):
        if e.type() != QEvent.Wheel:
            return False
        if (isinstance(alvo, (QAbstractSpinBox, QComboBox, QTabBar))
                or isinstance(alvo, QAbstractSlider) and not isinstance(alvo, QScrollBar)):
            e.ignore()
            return True
        area = alvo.parent() if alvo.objectName() == "qt_scrollarea_viewport" else None
        dy = e.angleDelta().y()
        if not isinstance(area, QAbstractScrollArea) or abs(dy) <= abs(e.angleDelta().x()) or e.modifiers() & Qt.ControlModifier:
            return False
        barra = area.verticalScrollBar()
        if self._continua(area, dy) or not self._anda(barra, dy):
            e.ignore()
            return True
        if area is not self.area:
            self.resto = 0
        self.area, self.quando = area, monotonic()
        if e.phase() != Qt.NoScrollPhase or e.pixelDelta() != QPoint():
            return False  # Touchpad já manda o movimento contínuo.
        exato = self.resto-dy/120*QApplication.wheelScrollLines()*barra.singleStep()
        passo = int(exato)
        self.resto = exato-passo
        deslize = getattr(barra, "_deslize", None)
        if deslize is None:
            deslize = barra._deslize = Deslize(barra)
        deslize.somar(passo)
        e.accept()
        return True

    def _anda(self, barra, dy):
        deslize = getattr(barra, "_deslize", None)
        v = deslize.destino if deslize is not None and deslize.state() == deslize.State.Running else barra.value()
        return v > barra.minimum() if dy > 0 else v < barra.maximum()

    def _continua(self, area, dy):
        """A página já estava rolando: uma lista que passa sob o cursor não toma a roda no meio."""
        try:
            return (self.area is not None and self.area is not area and monotonic()-self.quando < GESTO
                    and self.area.isAncestorOf(area) and self._anda(self.area.verticalScrollBar(), dy))
        except RuntimeError:  # A página do último giro já foi destruída.
            self.area = None
            return False


def instalar():
    app = QApplication.instance()
    if not hasattr(app, "_roda"):
        app._roda = Roda(app)
        app.installEventFilter(app._roda)
