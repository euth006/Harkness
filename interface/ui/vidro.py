"""Vidro fosco do Harkness: um arco de luz violeta e as peças que o deixam passar.

Nada é desfocado em tempo real. O arco é desenhado uma vez por tamanho de janela, com uma
cópia desfocada; cada peça recorta dessa cópia o pedaço que está atrás dela. As luzes que
correm por ele ficam em luzes.py.
"""
import sys
from random import Random

from PySide6.QtCore import QEvent, QPoint, QPointF, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import (QBrush, QColor, QGuiApplication, QImage, QLinearGradient, QPainter, QPen, QPixmap,
                           QRadialGradient, QTransform)
from PySide6.QtWidgets import QGraphicsBlurEffect, QGraphicsScene, QWidget

from . import tema
from .luzes import Luzes

TINTA = .5
REDUCAO = 4
LUZ, LUZ_ALTA, FORCA = (92, 74, 255), (176, 164, 255), .92
_ANEL = ((.60, 0), (.65, .10), (.71, .42), (.77, .95), (.80, .80), (.87, .30), (.94, .08), (1, 0))
_FIO = ((.71, 0), (.75, .35), (.78, .95), (.81, .35), (.86, 0))


def desfocar(img, raio):
    """Desfoque gaussiano feito numa cópia reduzida, que é devolvida pronta para ampliar."""
    fator = max(1., raio/8)
    menor = img.scaled(max(2, round(img.width()/fator)), max(2, round(img.height()/fator)), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    efeito = QGraphicsBlurEffect()
    efeito.setBlurRadius(2*raio/fator)
    cena = QGraphicsScene()
    cena.addPixmap(QPixmap.fromImage(menor)).setGraphicsEffect(efeito)
    r = menor.rect()
    # O efeito apaga as bordas; a própria imagem por baixo evita uma moldura escura.
    saida = QImage(menor.convertToFormat(QImage.Format_ARGB32_Premultiplied))
    with QPainter(saida) as p:
        cena.render(p, QRectF(r), QRectF(r))
    return saida


def _anel(p, centro, raio, cor, paradas):
    g = QRadialGradient(centro, raio)
    for onde, alfa in paradas:
        g.setColorAt(onde, QColor(*cor, round(255*alfa)))
    p.fillRect(QRectF(centro.x()-raio, centro.y()-raio, 2*raio, 2*raio), g)


def desenhar_luz(largura, altura):
    """O arco inteiro, em tamanho reduzido: é suave, então ampliar não perde nada."""
    w, h = max(2, largura//REDUCAO), max(2, altura//REDUCAO)
    centro = QPointF(w*.60, h*1.14)
    raio = max(900/REDUCAO, w*1.26)/2
    fio = QImage(w, h, QImage.Format_ARGB32_Premultiplied)
    fio.fill(Qt.transparent)
    with QPainter(fio) as p:
        _anel(p, centro, raio, LUZ_ALTA, _FIO)
        topo = centro.y()-raio
        some = QLinearGradient(0, topo+2*raio*.20, 0, topo+2*raio*.47)
        some.setColorAt(0, QColor(0, 0, 0, 0))
        some.setColorAt(1, QColor(0, 0, 0, 255))
        p.setCompositionMode(QPainter.CompositionMode_DestinationIn)
        p.fillRect(fio.rect(), some)
    img = QImage(w, h, QImage.Format_ARGB32_Premultiplied)
    img.fill(QColor(tema.INK0))
    with QPainter(img) as p:
        p.setOpacity(FORCA)
        _anel(p, centro, raio, LUZ, _ANEL)
        p.drawImage(0, 0, fio)
    return img


_grao = None


def grao():
    """Granulado quase invisível: tira as faixas do degradê escuro e dá o aspecto fosco."""
    global _grao
    if _grao is None:
        sorteio = Random(7)
        pontos = bytearray()  # Direto na memória: ponto a ponto pelo Qt, custava 60 ms na abertura.
        for _ in range(96*96):
            tom = 255 if sorteio.random() > .5 else 0
            pontos += bytes((tom, tom, tom, sorteio.randrange(0, 6)))
        _grao = QPixmap.fromImage(QImage(bytes(pontos), 96, 96, 96*4, QImage.Format_ARGB32).copy())
    return _grao


def _encher(img, w, h):
    pm = QPixmap(w, h)
    with QPainter(pm) as p:
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.drawImage(QRectF(0, 0, w, h), img)
        p.fillRect(0, 0, w, h, QBrush(grao()))
    return pm


class Fundo(QWidget):
    """Base da janela. `fosco` é a mesma luz já desfocada, que as peças de vidro recortam."""
    def __init__(self):
        super().__init__()
        self.setAttribute(Qt.WA_OpaquePaintEvent)
        self.nitido = self.fosco = QPixmap()
        self.refazer = QTimer(self, singleShot=True, interval=90)
        self.refazer.timeout.connect(self._refazer)
        self.luzes = Luzes(self)

    def event(self, e):
        if e.type() in (QEvent.Show, QEvent.WindowActivate, QEvent.WindowDeactivate) and hasattr(self, "luzes"):
            QTimer.singleShot(0, self.luzes, self.luzes.conferir)
        return super().event(e)

    def preparar(self):
        """Arrastando a borda, estica a luz pronta; ela é refeita quando a janela para."""
        if self.nitido.size() == self.size():
            return
        if self.nitido.isNull() or not self.refazer.isActive():
            self._desenhar()
        elif self.nitido.width() < self.width() or self.nitido.height() < self.height():
            self.nitido, self.fosco = (pm.scaled(self.size()) for pm in (self.nitido, self.fosco))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if not self.nitido.isNull():
            self.refazer.start()

    def _refazer(self):
        """Sempre redesenha: a luz esticada já tem o tamanho certo, mas não o desenho certo."""
        self.refazer.stop()
        self._desenhar()
        self.update()

    def _desenhar(self):
        if not self.size().isEmpty():
            luz = desenhar_luz(self.width(), self.height())
            self.nitido = _encher(luz, self.width(), self.height())
            self.fosco = _encher(desfocar(luz, 32/REDUCAO), self.width(), self.height())

    def paintEvent(self, evento):
        self.preparar()
        with QPainter(self) as p:
            p.drawPixmap(evento.rect(), self.nitido, evento.rect())
            self.luzes.pintar(p, QPoint(), evento.rect())


def transparencia():
    """Preferência "Efeitos de transparência" do Windows. Desligada, o vidro vira cor lisa."""
    if sys.platform != "win32":
        return True
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
            return bool(winreg.QueryValueEx(k, "EnableTransparency")[0])
    except OSError:
        return True


_ligado = None


def ligado():
    global _ligado
    if _ligado is None:
        _ligado = transparencia()
    return _ligado


def reler():
    """Chamado quando a janela volta ao foco: a preferência pode ter mudado no Windows."""
    global _ligado
    antes, _ligado = _ligado, transparencia()
    return antes is not None and antes != _ligado


def pintar(p, w, r=None, raio=18, tinta=TINTA, contorno=True, realce=0., foco=False):
    """Pinta `w` como vidro: luz desfocada, véu escuro, brilho descendo do topo e contorno fino."""
    r = QRectF(w.rect()) if r is None else QRectF(r)
    if contorno:
        r = r.adjusted(.5, .5, -.5, -.5)
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    base = _base(w)
    if ligado() and base:
        base.preparar()
        onde = w.mapTo(base, w.rect().topLeft())
        luz = QBrush(base.fosco)
        luz.setTransform(QTransform.fromTranslate(-onde.x(), -onde.y()))
        p.setBrush(luz)
        p.drawRoundedRect(r, raio, raio)
        base.luzes.pintar(p, onde, r.toAlignedRect(), True, lambda: p.drawRoundedRect(r, raio, raio))
        p.setBrush(QColor(17, 18, 24, round(255*tinta)))
    else:
        p.setBrush(QColor(tema.PAINEL))
    p.drawRoundedRect(r, raio, raio)
    if contorno:
        brilho = QLinearGradient(0, r.top(), 0, r.bottom())
        brilho.setColorAt(0, QColor(255, 255, 255, round(14+12*realce)))
        brilho.setColorAt(.42, QColor(255, 255, 255, round(3+10*realce)))
        p.setBrush(brilho)
        p.drawRoundedRect(r, raio, raio)
        if foco:
            tom = QPen(QColor(tema.TEXT2), 1.4)
        else:
            borda = QLinearGradient(0, r.top(), 0, r.top()+min(60, r.height()))
            borda.setColorAt(0, QColor(255, 255, 255, 46))
            borda.setColorAt(1, QColor(255, 255, 255, 22))
            tom = QPen(QBrush(borda), 1)
        p.setPen(tom)
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(r, raio, raio)
    p.restore()


def _base(w):
    base = getattr(w.window(), "fundo", None)
    return base if isinstance(base, Fundo) and base.isAncestorOf(w) else None


def foto(w):
    """O que se vê no lugar de `w`, com a luz atrás. `w.grab()` sozinho sai transparente."""
    base = _base(w)
    if not base:
        return w.grab()
    with base.luzes.fora():  # A foto fica parada: as luzes passam por cima dela.
        return base.grab(QRect(w.mapTo(base, QPoint(0, 0)), w.size()))


def somar_luzes(p, w):
    """Para uma peça que cobre a janela com uma foto parada: as luzes continuam correndo nela."""
    base = _base(w)
    if base:
        base.luzes.pintar(p, w.mapTo(base, QPoint(0, 0)), w.rect(), True)


def cobrir(p, w):
    """Pinta a luz da janela no retângulo de `w`, para esconder o que está embaixo."""
    base = _base(w)
    if base:
        base.preparar()
        onde = w.mapTo(base, QPoint(0, 0))
        p.drawPixmap(w.rect(), base.nitido, QRect(onde, w.size()))
        base.luzes.pintar(p, onde, w.rect())
    else:
        p.fillRect(w.rect(), QColor(tema.INK0))


class Tras:
    """Foto desfocada da tela, para as janelas soltas. Fica só na memória, já ilegível."""
    def __init__(self, tela, reserva=None):
        self.img, self.area = None, QRectF()
        if not ligado() or tela is None:
            return
        foto = tela.grabWindow(0) if QGuiApplication.platformName() == "windows" else QPixmap()
        area = QRectF(tela.geometry())
        if foto.isNull() and reserva is not None and reserva.isVisible():
            foto, area = reserva.grab(), QRectF(reserva.geometry())
        if not foto.isNull():
            escala = foto.width()/area.width()
            self.img, self.area = desfocar(foto.toImage(), 30*escala), area

    def claridade(self, area):
        """De 0 a 1, o trecho mais claro atrás da janela. Papel branco pede um véu mais escuro."""
        if self.img is None:
            return 0.
        k, j = self.img.width()/self.area.width(), self.img.height()/self.area.height()
        r = QRectF((area.x()-self.area.x())*k, (area.y()-self.area.y())*j, area.width()*k, area.height()*j).toAlignedRect()
        parte = self.img.copy(r.intersected(self.img.rect())).scaled(8, 8, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        return max((QColor(parte.pixel(x, y)).lightnessF() for x in range(parte.width()) for y in range(parte.height())), default=0.)

    def pincel(self, canto):
        """Pincel alinhado à tela para uma janela cujo canto está em `canto`."""
        if self.img is None:
            return None
        b = QBrush(self.img)
        b.setTransform(QTransform.fromTranslate(self.area.x()-canto.x(), self.area.y()-canto.y())
                       .scale(self.area.width()/self.img.width(), self.area.height()/self.img.height()))
        return b
