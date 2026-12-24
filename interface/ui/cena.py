"""O periférico em destaque: leituras ligadas a ele no resumo e pontos numerados na tela de botões."""
from PySide6.QtCore import QEvent, QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPen, QRadialGradient
from PySide6.QtWidgets import QAbstractButton, QApplication, QWidget

from . import tema
from .movimento import Transicao
from .produto import Produto
from .vidro import pintar as vidro


def _fonte(px, familia=tema.FONTE):
    f = QFont(familia)
    f.setPixelSize(px)
    return f


class Leitura(QAbstractButton):
    """Um dado grande que também é a porta para a tela que o ajusta."""

    def __init__(self, cena, titulo, ancora, direita=False, embaixo=False):
        super().__init__(cena)
        self.titulo, self.ancora, self.direita, self.embaixo = titulo, ancora, direita, embaixo
        self.valor_texto = self.nota = ""
        self.grande = 28
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.TabFocus)
        self.hide()

    def definir(self, valor, nota=""):
        self.valor_texto, self.nota = valor or "", nota
        self.setAccessibleName(f"{self.titulo}: {valor or 'sem leitura'}. {nota}")
        self.setVisible(bool(valor))

    def medir(self, estreito, teto):
        self.grande = 22 if estreito else 28
        larg = max(QFontMetrics(_fonte(self.grande, tema.FONTE_TITULO)).horizontalAdvance(self.valor_texto),
                   QFontMetrics(_fonte(13)).horizontalAdvance(self.titulo), QFontMetrics(_fonte(13)).horizontalAdvance(self.nota))
        self.resize(min(teto, max(110 if estreito else 150, larg+30)), 82 if estreito else 96)

    def paintEvent(self, _):
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            if self.underMouse() or self.hasFocus():
                p.setPen(QPen(QColor(tema.TEXT2), 1.4) if self.hasFocus() else Qt.NoPen)
                p.setBrush(QColor(255, 255, 255, 15))
                p.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 14, 14)
            lado = Qt.AlignRight if self.direita else Qt.AlignLeft
            r = QRectF(14, 10, self.width()-28, self.height()-20)
            for texto, fonte, cor, onde in ((self.titulo, _fonte(13), tema.TEXT3, Qt.AlignTop),
                                            (self.valor_texto, _fonte(self.grande, tema.FONTE_TITULO), tema.TEXT1, Qt.AlignVCenter),
                                            (self.nota, _fonte(13), tema.TEXT3, Qt.AlignBottom)):
                p.setFont(fonte)
                p.setPen(QColor(cor))
                p.drawText(r, lado | onde, QFontMetrics(fonte).elidedText(texto, Qt.ElideRight, int(r.width())))

    def enterEvent(self, e):
        super().enterEvent(e)
        self.update()

    def leaveEvent(self, e):
        super().leaveEvent(e)
        self.update()


class _Fios(QWidget):
    """Por cima da foto. A mistura por diferença mantém a linha visível em aparelho claro ou escuro."""
    def __init__(self, cena):
        super().__init__(cena)
        self.cena = cena
        self.setAttribute(Qt.WA_TransparentForMouseEvents)

    def paintEvent(self, _):
        img = self.cena.imagem()
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            p.setCompositionMode(QPainter.CompositionMode_Difference)
            tom = QColor(255, 255, 255, 128)
            for l in self.cena.leituras:
                if l.isHidden():
                    continue
                g = l.geometry()
                x0 = g.left()-6 if l.direita else g.right()+6
                y0 = g.center().y()
                x1, y1 = img.left()+img.width()*l.ancora[0], img.top()+img.height()*l.ancora[1]
                fio = QPainterPath(QPointF(x0, y0))
                fio.lineTo(x0+(x1-x0)*.42, y0)
                fio.lineTo(x1, y1)
                p.setPen(QPen(tom, 1.3))
                p.setBrush(Qt.NoBrush)
                p.drawPath(fio)
                p.setPen(Qt.NoPen)
                p.setBrush(tom)
                p.drawEllipse(QPointF(x1, y1), 4, 4)
                p.drawEllipse(QPointF(x0, y0), 2.5, 2.5)


class Cena(QWidget):
    def __init__(self, info, nome):
        super().__init__()
        self.setMinimumHeight(372)
        self.produto = Produto(info.id, tipo=info.tipo, nome=nome, maximo=420)
        self.produto.setParent(self)
        self.produto.setToolTip("")
        self.leituras = []
        self.em_faixa = False
        self.fios = _Fios(self)

    def leitura(self, titulo, ancora, acao, direita=False, embaixo=False):
        l = Leitura(self, titulo, ancora, direita, embaixo)
        l.clicked.connect(lambda: acao())
        self.leituras.append(l)
        self.fios.raise_()
        return l

    def faixa(self, sim):
        """No 3D, o aparelho sai daqui e as leituras ficam em uma linha só."""
        self.em_faixa = sim
        self.produto.setVisible(not sim)
        self.fios.setVisible(not sim)
        self.setMinimumHeight(112 if sim else 372)
        self.setMaximumHeight(112 if sim else 16777215)
        self.organizar()

    def imagem(self):
        return self.produto.imagem().translated(QPointF(self.produto.pos()))

    def organizar(self):
        w, h = self.width(), self.height()
        if self.em_faixa:
            vistas = [l for l in self.leituras if not l.isHidden()]
            for i, l in enumerate(vistas):
                casa = w/len(vistas)
                l.medir(w < 620, int(casa)-8)
                l.move(round(casa*i+(casa-l.width())/2), (h-l.height())//2)
            self.update()
            return
        estreito = w < 620
        for l in self.leituras:
            l.medir(estreito, int(w*.38))
            dx, dy = round(w*(.02 if estreito else .04)), round(h*.07)
            l.move(w-l.width()-dx if l.direita else dx, h-l.height()-dy if l.embaixo else dy)
        self.produto.setGeometry(0, round(h*.08), w, round(h*.88))
        self.fios.setGeometry(self.rect())
        self.update()

    def resizeEvent(self, e):
        self.organizar()

    def paintEvent(self, _):
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            luz = QRadialGradient(QPointF(0, 0), 1)
            luz.setColorAt(0, QColor(255, 255, 255, 20))
            luz.setColorAt(.75, QColor(255, 255, 255, 0))
            vidro(p, self)
            corte = QPainterPath()
            corte.addRoundedRect(QRectF(self.rect()).adjusted(.5, .5, -.5, -.5), 18, 18)
            p.setClipPath(corte)
            p.save()
            p.translate(self.width()*.5, self.height()*.45)
            p.scale(self.width()*.6, self.height()*.7)
            p.fillRect(QRectF(-2, -2, 4, 4), luz)
            p.restore()


class Ponto(QAbstractButton):
    LADO = 40

    def __init__(self, mapa, n, nome):
        super().__init__(mapa)
        self.n = n
        self.aceso = False
        self.setFixedSize(self.LADO, self.LADO)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.TabFocus)
        self.setToolTip(nome)
        self.setAccessibleName(f"Botão {n}, {nome}")
        self.escala = Transicao(self, lambda _: self.update(), 1, ms=160)

    def acender(self, sim):
        if sim != self.aceso:
            self.aceso = sim
            self.escala.ir(1.2 if sim else 1)
            self.update()

    def paintEvent(self, _):
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            p.translate(self.LADO/2, self.LADO/2)
            p.scale(self.escala.valor, self.escala.valor)
            p.setPen(QPen(QColor(255, 255, 255, 230 if self.hasFocus() else 82), 1))
            p.setBrush(QColor(tema.CLARO if self.aceso else tema.POCO))
            p.drawEllipse(QPointF(0, 0), 14, 14)
            p.setFont(_fonte(12, tema.FONTE_FORTE))
            p.setPen(QColor("#111111" if self.aceso else "#eeeeee"))
            p.drawText(QRectF(-14, -14, 28, 28), Qt.AlignCenter, str(self.n))


class MapaBotoes(QWidget):
    """Foto do mouse com os botões numerados. Apertar o botão de verdade acende o número."""
    apontou = Signal(int)     # 0 quando o ponteiro sai
    escolheu = Signal(int)
    LUGARES = {1: (.24, .16), 2: (.76, .16), 3: (.5, .19), 4: (-.02, .36), 5: (-.02, .52), 6: (.1, .27), 7: (.5, .37), 8: (.5, .49)}
    FISICOS = {Qt.LeftButton: 1, Qt.RightButton: 2, Qt.MiddleButton: 3, Qt.ForwardButton: 4, Qt.BackButton: 5}

    def __init__(self, info, nomes):
        super().__init__()
        self.setMinimumSize(260, 380)
        self.produto = Produto(info.id, tipo=info.tipo, nome=f"{info.marca} {info.nome}", maximo=430)
        self.produto.setParent(self)
        self.pontos = {}
        for n, nome in enumerate(nomes, 1):
            p = self.pontos[n] = Ponto(self, n, nome)
            p.clicked.connect(lambda _=False, n=n: self.escolheu.emit(n))
            p.installEventFilter(self)
        self.apagar = QTimer(self, singleShot=True, interval=320)
        self.apagar.timeout.connect(lambda: self.apontou.emit(0))

    def realcar(self, n):
        for k, p in self.pontos.items():
            p.acender(k == n)

    def showEvent(self, e):
        super().showEvent(e)
        QApplication.instance().installEventFilter(self)

    def hideEvent(self, e):
        QApplication.instance().removeEventFilter(self)
        super().hideEvent(e)

    def eventFilter(self, alvo, e):
        tipo = e.type()
        if tipo in (QEvent.Enter, QEvent.FocusIn) and isinstance(alvo, Ponto):
            self.apagar.stop()
            self.apontou.emit(alvo.n)
        elif tipo in (QEvent.Leave, QEvent.FocusOut) and isinstance(alvo, Ponto):
            self.apontou.emit(0)
        elif tipo == QEvent.MouseButtonPress and isinstance(alvo, QWidget) and alvo.window() is self.window():
            n = self.FISICOS.get(e.button())
            if n in self.pontos:
                self.apontou.emit(n)
                self.apagar.start()
        return False

    def sizeHint(self):
        return QSize(380, 480)

    def resizeEvent(self, _):
        self.produto.setGeometry(self.rect().adjusted(24, 6, -10, -6))
        img = self.produto.imagem().translated(QPointF(self.produto.pos()))
        for n, p in self.pontos.items():
            x, y = self.LUGARES[n]
            p.move(round(img.left()+img.width()*x-Ponto.LADO/2), round(img.top()+img.height()*y-Ponto.LADO/2))

    def paintEvent(self, _):
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            vidro(p, self)


class PreviaLuz(QWidget):
    """Brilho atrás do aparelho com a cor escolhida. É só uma prévia: não envia nada."""
    def __init__(self, info):
        super().__init__()
        self.setMinimumSize(240, 340)
        self.cor, self.modo, self.brilho = "#ffffff", "Off", 100
        self.roda = None
        self.produto = Produto(info.id, tipo=info.tipo, nome=f"{info.marca} {info.nome}", maximo=400)
        self.produto.setParent(self)

    def iluminar(self, cor, modo, brilho):
        self.cor, self.modo, self.brilho = cor, modo, brilho
        self.update()

    def iluminar_roda(self, luz):
        """(cor, efeito) da roda, quando ela tem luz própria: um segundo brilho, na frente do mouse."""
        self.roda = luz
        self.update()

    def resizeEvent(self, _):
        self.produto.setGeometry(self.rect().adjusted(10, 10, -10, -10))

    def paintEvent(self, _):
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            corte = QPainterPath()
            corte.addRoundedRect(QRectF(self.rect()).adjusted(.5, .5, -.5, -.5), 18, 18)
            vidro(p, self)
            # Centro, tamanho, cor e força de cada brilho.
            focos = [] if self.modo == "Off" else [(.5, .55, .55, .55, self.cor, self.brilho)] if self.modo != "Neon" else [
                (x, .55, .32, .55, cor, self.brilho) for x, cor in ((.25, "#ff5459"), (.42, "#ffbb45"), (.58, "#5dde89"), (.75, "#67a8ff"))]
            if self.roda and self.roda[1] != "Off":
                focos = [(x, .72, l, .42, cor, b) for x, _, l, _, cor, b in focos]+[(.5, .16, .42, .26, self.roda[0], 100)]
            if focos:
                p.setClipPath(corte)
                for x, y, largura, altura, cor, forca in focos:
                    p.save()
                    p.translate(self.width()*x, self.height()*y)
                    p.scale(self.width()*largura, self.height()*altura)
                    luz = QRadialGradient(QPointF(0, 0), 1)
                    dentro, fora = QColor(cor), QColor(cor)
                    dentro.setAlphaF(.5*forca/100)
                    fora.setAlpha(0)
                    luz.setColorAt(0, dentro)
                    luz.setColorAt(1, fora)
                    p.fillRect(QRectF(-1, -1, 2, 2), luz)
                    p.restore()
                p.setClipping(False)
