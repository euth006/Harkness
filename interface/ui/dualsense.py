"""DualSense visto de frente, desenhado do zero, com as entradas ao vivo."""
from math import hypot
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget
from periferic.controles import DIRECOES
from . import tema

LARGURA, ALTURA = 640, 428
# Área de cada entrada no desenho. Nenhuma pode encostar na outra.
PECAS = {nome: QRectF(*r) for nome, r in {
    "L2": (118, 4, 88, 30), "R2": (434, 4, 88, 30), "L1": (108, 38, 104, 22), "R1": (428, 38, 104, 22),
    "Touchpad": (206, 60, 228, 108), "Criar": (178, 74, 12, 26), "Opções": (450, 74, 12, 26),
    "↑": (122, 90, 28, 36), "↓": (122, 154, 28, 36), "←": (86, 126, 36, 28), "→": (150, 126, 36, 28),
    "△": (487, 87, 34, 34), "○": (523, 123, 34, 34), "×": (487, 159, 34, 34), "□": (451, 123, 34, 34),
    "L3": (212, 204, 56, 56), "R3": (372, 204, 56, 56), "PS": (305, 206, 30, 30), "Mudo": (299, 250, 42, 12)}.items()}
CORPO, SOMBRA, BORDA, PRETO, SIMBOLO = "#f3f4f7", "#d5d7df", "#b4b7c2", "#16171d", "#8d909d"


def espelhado(inicio, curvas):
    """Contorno simétrico: a metade esquerda, de cima para baixo, e o reflexo dela de volta."""
    p, atual, volta = QPainterPath(QPointF(*inicio)), inicio, []
    for a, b, fim in curvas:
        p.cubicTo(*a, *b, *fim)
        volta.append((b, a, atual))
        atual = fim
    p.lineTo(LARGURA-atual[0], atual[1])
    for tres in reversed(volta):
        p.cubicTo(*(v for x, y in tres for v in (LARGURA-x, y)))
    p.closeSubpath()
    return p


FORMA = espelhado((206, 58), [((156, 52), (102, 54), (80, 98)), ((56, 156), (42, 262), (42, 322)),
                              ((42, 368), (74, 396), (108, 388)), ((142, 380), (152, 338), (178, 310)),
                              ((186, 302), (198, 300), (212, 300))])
CENTRO = espelhado((224, 176), [((206, 180), (184, 204), (184, 236)), ((184, 264), (186, 282), (178, 310)),
                                ((186, 302), (198, 300), (212, 300))])
TOQUE = espelhado((214, 60), [((206, 60), (205, 64), (206, 72)), ((209, 100), (213, 130), (217, 156)),
                              ((218, 164), (222, 168), (230, 168))])


class DualSense(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumHeight(ALTURA)
        self.cor = None
        self.amostra = None
        self.hide()

    def mostrar(self, botoes, xy, g, contatos):
        dados = (botoes, xy, g, contatos, self.cor)
        if dados != self.amostra:
            self.amostra = dados
            self.update()
        self.show()

    def paintEvent(self, _):
        if not self.amostra:
            return
        botoes, xy, g, toques, led = self.amostra
        # Na diagonal, o controle informa as duas direções em um nome só.
        ativos = {*botoes, *(c for b in botoes for c in b if c in DIRECOES)}
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            escala = min(self.width()/LARGURA, self.height()/ALTURA)
            p.translate((self.width()-LARGURA*escala)/2, 0)
            p.scale(escala, escala)
            self._desenhar(p, ativos, xy, g, toques, led)

    def _desenhar(self, p, ativos, xy, g, toques, led):
        destaque, sobre, preto = QColor(tema.ACCENT), QColor(tema.ON_ACCENT), QColor(PRETO)
        fonte = p.font()
        fonte.setPixelSize(12)
        p.setFont(fonte)

        def cor(nome, solta):
            return destaque if nome in ativos else QColor(solta)

        def traco(nome, solta=SIMBOLO, largura=2):
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(sobre if nome in ativos else QColor(solta), largura, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))

        for i, lado in enumerate("LR"):
            r2, r1 = PECAS[lado+"2"], PECAS[lado+"1"]
            gatilho = QPainterPath()
            gatilho.addRoundedRect(r2, 13, 13)
            p.setPen(QPen(QColor(tema.TRACO), 1))
            p.setBrush(cor(lado+"2", PRETO))
            p.drawPath(gatilho)
            if lado+"2" not in ativos and g[i]:
                p.save()
                p.setClipPath(gatilho)
                p.fillRect(QRectF(r2.x(), r2.y(), r2.width()*g[i]/255, r2.height()), destaque)
                p.restore()
            p.setBrush(cor(lado+"1", PRETO))
            p.drawRoundedRect(r1, 9, 9)
            for nome, r in ((lado+"2", r2), (lado+"1", r1.adjusted(0, -2, 0, -5))):
                p.setPen(sobre if nome in ativos else QColor(tema.TEXT1))
                p.drawText(r, Qt.AlignCenter, nome)

        luz = QLinearGradient(0, 58, 0, 390)
        luz.setColorAt(0, QColor(CORPO))
        luz.setColorAt(1, QColor(SOMBRA))
        p.setPen(QPen(QColor(BORDA), 1.5))
        p.setBrush(luz)
        p.drawPath(FORMA)
        p.setPen(Qt.NoPen)
        p.setBrush(preto)
        p.drawPath(CENTRO)

        p.setPen(QPen(QColor(BORDA), 1.2))
        p.setBrush(cor("Touchpad", "#fbfbfd"))
        p.drawPath(TOQUE)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(led or "#8fb4ff"), 4, Qt.SolidLine, Qt.RoundCap))
        for x in (1, -1):
            faixa = QPainterPath(QPointF(320-x*121, 68))
            faixa.cubicTo(320-x*118, 104, 320-x*114, 136, 320-x*109, 166)
            p.drawPath(faixa)
        p.setPen(QPen(QColor("#ffffff"), 1.5))
        p.setBrush(destaque)
        for x, y in toques:
            p.drawEllipse(QPointF(224+192*x, 70+88*y), 7, 7)

        p.setPen(QPen(QColor(BORDA), 1.2))
        for nome in ("Criar", "Opções"):
            p.setBrush(cor(nome, SOMBRA))
            p.drawRoundedRect(PECAS[nome], 6, 6)

        for i, nome in enumerate("↑→↓←"):
            c = PECAS[nome].center()
            p.save()
            p.translate(c)
            p.rotate(90*i)
            seta = QPainterPath(QPointF(-9, -18))
            seta.quadTo(-14, -18, -14, -13)
            for x, y in ((-14, 5), (0, 18), (14, 5), (14, -13)):
                seta.lineTo(x, y)
            seta.quadTo(14, -18, 9, -18)
            seta.closeSubpath()
            p.setPen(QPen(QColor(BORDA), 1.2))
            p.setBrush(cor(nome, "#ffffff"))
            p.drawPath(seta)
            p.setPen(Qt.NoPen)
            p.setBrush(sobre if nome in ativos else QColor(SIMBOLO))
            p.drawPolygon([QPointF(0, -11), QPointF(4, -5), QPointF(-4, -5)])
            p.restore()

        for nome in "△○×□":
            r = PECAS[nome]
            c = r.center()
            p.setPen(QPen(QColor(BORDA), 1.2))
            p.setBrush(cor(nome, "#ffffff"))
            p.drawEllipse(r)
            traco(nome)
            if nome == "△":
                p.drawPolygon([c+QPointF(0, -8), c+QPointF(8, 6), c+QPointF(-8, 6)])
            elif nome == "○":
                p.drawEllipse(c, 7.5, 7.5)
            elif nome == "□":
                p.drawRect(QRectF(c.x()-6.5, c.y()-6.5, 13, 13))
            else:
                p.drawLine(c+QPointF(-6, -6), c+QPointF(6, 6))
                p.drawLine(c+QPointF(6, -6), c+QPointF(-6, 6))

        for i, lado in enumerate("LR"):
            nome, (a, b) = lado+"3", xy[i*2:i*2+2]
            centro = PECAS[nome].center()
            p.setPen(QPen(QColor("#3a3c48"), 1.5))
            p.setBrush(QColor("#0b0c10"))
            p.drawEllipse(centro, 42, 42)
            topo = centro+QPointF(12*a, -12*b)
            p.setBrush(cor(nome, "#2a2c36"))
            p.drawEllipse(topo, 28, 28)
            p.setBrush(cor(nome, "#1c1d25"))
            p.drawEllipse(topo, 20, 20)
            p.setPen(sobre if nome in ativos else QColor(tema.TEXT3))
            p.drawText(QRectF(topo.x()-20, topo.y()-10, 40, 20), Qt.AlignCenter, nome)

        p.setPen(QPen(QColor("#3a3c48"), 1.2))
        for nome, raio in (("PS", 15), ("Mudo", 6)):
            p.setBrush(cor(nome, "#2a2c36"))
            p.drawRoundedRect(PECAS[nome], raio, raio)
        p.setPen(sobre if "PS" in ativos else QColor(tema.TEXT1))
        p.drawText(PECAS["PS"], Qt.AlignCenter, "PS")

        for i in range(2):
            a, b = xy[i*2:i*2+2]
            meio = 252+136*i
            p.setPen(QColor(tema.TEXT1))
            p.drawText(QRectF(meio-66, 318, 132, 18), Qt.AlignCenter, f"X {a:+.3f}   Y {b:+.3f}")
            p.setPen(QColor(tema.TEXT2))
            p.drawText(QRectF(meio-66, 338, 132, 18), Qt.AlignCenter, f"Desvio {hypot(a, b)*100:.1f}%")
        p.drawText(QRectF(0, 404, LARGURA, 20), Qt.AlignCenter,
                   "Solte os analógicos. Desvio persistente acima da zona morta pode indicar drift.")
