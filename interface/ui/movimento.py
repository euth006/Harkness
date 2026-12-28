"""Movimento da interface: curvas, tempos e respeito a quem pediu menos animação."""
import sys

from PySide6.QtCore import QEasingCurve, QPointF, Qt, QTimer, QVariantAnimation
from PySide6.QtGui import QColor, QPainter, QPixmap
from PySide6.QtWidgets import QWidget

WM_SETTINGCHANGE = 0x1A
_windows = None


def _curva(x1, y1, x2, y2):
    c = QEasingCurve(QEasingCurve.BezierSpline)
    c.addCubicBezierSegment(QPointF(x1, y1), QPointF(x2, y2), QPointF(1, 1))
    return c


ENTRA = _curva(.23, 1, .32, 1)
MOVE = _curva(.77, 0, .175, 1)


def reler_windows():
    """Lê (nunca grava) a opção "Efeitos de animação" do Windows."""
    global _windows
    _windows = True
    if sys.platform == "win32":
        try:
            from ctypes import byref, c_int, windll
            valor = c_int(1)
            if windll.user32.SystemParametersInfoW(0x1042, 0, byref(valor), 0):
                _windows = bool(valor.value)
        except (AttributeError, OSError):
            pass
    return _windows


def permitido(widget=None):
    """Falso quando o Windows ou a preferência "Animações" do aplicativo pedem quietude."""
    if _windows is None:
        reler_windows()
    if not _windows:
        return False
    from PySide6.QtWidgets import QApplication
    janela = widget.window() if widget is not None else None
    if hasattr(janela, "animacoes"):
        return bool(janela.animacoes)
    # Pop-ups e a bandeja são janelas próprias: valem as preferências da principal.
    return all(getattr(w, "animacoes", True) for w in QApplication.topLevelWidgets())


class Transicao(QVariantAnimation):
    """Leva um número até o destino e pode mudar de rumo no meio do caminho."""

    def __init__(self, dono, aplicar, valor=0., ms=180, curva=ENTRA):
        super().__init__(dono)
        self.dono, self.aplicar, self.valor = dono, aplicar, float(valor)
        self.setDuration(ms)
        self.setEasingCurve(curva)
        self.valueChanged.connect(self._passo)

    def _passo(self, v):
        self.valor = v
        self.aplicar(v)

    def ir(self, destino, animar=True):
        destino = float(destino)
        self.stop()
        if animar and self.valor != destino and self.dono.isVisible() and permitido(self.dono):
            self.setStartValue(self.valor)
            self.setEndValue(destino)
            self.start()
        else:
            self._passo(destino)


class Entrada(QWidget):
    """A página nova sobe 8 px e aparece. Usa uma foto dela, para não redesenhar tudo a cada quadro."""

    def __init__(self, pilha):
        super().__init__(pilha)
        self.pilha = pilha
        self.foto = QPixmap()
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WA_OpaquePaintEvent)  # Cobre tudo: o Qt não redesenha a página por baixo a cada quadro.
        self.presenca = Transicao(self, self._passo, ms=260)
        self.hide()

    def iniciar(self):
        self.hide()
        if self.pilha.isVisible() and permitido(self.pilha):
            self.presenca.valor = 0.
            self.setGeometry(self.pilha.rect())
            self.show()
            self.raise_()
            QTimer.singleShot(0, self, self._comecar)

    def _comecar(self):
        pagina = self.pilha.currentWidget()
        if pagina is None or not self.isVisible():
            self.hide()
            return
        self.foto = pagina.grab()
        self.setGeometry(self.pilha.rect())
        self.raise_()
        self.presenca.ir(1)

    def _passo(self, v):
        self.update()
        if v >= 1:
            self.hide()

    def hideEvent(self, e):
        self.presenca.stop()
        self.foto = QPixmap()
        super().hideEvent(e)
        if not self.isHidden():  # Quem sumiu foi a página: sem isto a cobertura voltaria com ela, parada no meio.
            self.hide()

    def paintEvent(self, _):
        from .vidro import cobrir
        with QPainter(self) as p:
            cobrir(p, self)
            if self.foto.isNull():
                return
            p.setOpacity(self.presenca.valor)
            p.drawPixmap(QPointF(0, 8*(1-self.presenca.valor)), self.foto)
