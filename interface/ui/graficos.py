"""Gráficos da página Armazenamento. Toda cor vem com nome e número ao lado, e todo valor aparece ao passar o ponteiro."""
from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QSizePolicy, QToolTip, QWidget

from . import tema
from .icones import desenho

# Ordem e tons validados para daltonismo sobre o fundo escuro. O verde fica de fora: aqui ele significa "ativo".
CORES = {"Windows": "#3987e5", "Programas": "#d28e05", "Jogos": "#9085e9", "IAs": "#e76624", "Arquivos pessoais": "#0f9fb5",
         "Temporários e caches": "#e24d8b", "Outros": "#8b8d99"}
SERIE = CORES["Windows"]


def tamanho(b):
    """1536 → "1,5 KB"."""
    v, n = abs(b), 0
    while v >= 1024 and n < 4:
        v, n = v/1024, n+1
    casas = 0 if n == 0 or v >= 100 else 1
    return ("-" if b < 0 else "")+f"{v:.{casas}f}".replace(".", ",")+" "+("B", "KB", "MB", "GB", "TB")[n]


def data(dia):
    """"2026-12-22" → "22/12"."""
    return f"{dia[8:]}/{dia[5:7]}"


def fonte(px, forte=False):
    f = QFont(tema.FONTE_FORTE if forte else tema.FONTE)
    f.setPixelSize(px)
    return f


def quadros(valores, x, y, w, h):
    """Mapa em retângulos o mais quadrados possível, do maior para o menor (algoritmo squarified)."""
    total, saida, i = sum(valores), [], 0
    if total <= 0 or w <= 0 or h <= 0:
        return []
    areas = [v*w*h/total for v in valores]
    while i < len(areas):
        lado, fila, pior = min(w, h), [], float("inf")
        while i+len(fila) < len(areas):
            nova = [*fila, areas[i+len(fila)]]
            s = sum(nova)
            forma = max(max(lado*lado*a/(s*s), s*s/(lado*lado*a)) if a else float("inf") for a in nova)
            if fila and forma > pior:
                break
            fila, pior = nova, forma
        s = sum(fila)
        fundo, onde = s/lado if lado else 0, 0
        for a in fila:
            comp = a/fundo if fundo else 0
            saida.append((x, y+onde, fundo, comp) if w >= h else (x+onde, y, comp, fundo))
            onde += comp
        if w >= h:
            x, w = x+fundo, max(0, w-fundo)
        else:
            y, h = y+fundo, max(0, h-fundo)
        i += len(fila)
    return saida


class Grafico(QWidget):
    """Base: guarda os dados e cuida do realce e da dica sob o ponteiro."""

    def __init__(self, altura):
        super().__init__()
        self.setMinimumHeight(altura)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.altura, self.dados, self.sobre = altura, [], None
        self.setMouseTracking(True)

    def sizeHint(self):
        return QSize(300, self.altura)

    def definir(self, dados):
        self.dados, self.sobre = list(dados), None
        self.updateGeometry()
        self.update()

    def partes(self):
        """[(retângulo, índice)] do que responde ao ponteiro."""
        return []

    def dica(self, i):
        return ""

    def em(self, pos):
        return next((i for r, i in self.partes() if r.contains(QPointF(pos))), None)

    def mouseMoveEvent(self, e):
        i = self.em(e.position())
        if i != self.sobre:
            self.sobre = i
            self.update()
        if i is None:
            QToolTip.hideText()
        else:
            QToolTip.showText(e.globalPosition().toPoint(), self.dica(i), self)

    def leaveEvent(self, e):
        self.sobre = None
        self.update()


class Fatias(Grafico):
    """Uma barra inteira dividida em partes: (nome, bytes, cor)."""

    def __init__(self):
        super().__init__(24)

    def partes(self):
        dados = [(i, d[1]) for i, d in enumerate(self.dados) if d[1] > 0]
        total = sum(v for _, v in dados)
        if not total:
            return []
        livre = max(1, self.width()-2*(len(dados)-1))
        larguras = [max(3, livre*v/total) for _, v in dados]
        sobra = sum(larguras)-livre
        larguras[larguras.index(max(larguras))] -= sobra  # As fatias mínimas saem da maior.
        x, saida = 0., []
        for (i, _), w in zip(dados, larguras):
            saida.append((QRectF(x, 0, w, self.height()), i))
            x += w+2
        return saida

    def dica(self, i):
        nome, valor, _ = self.dados[i]
        return f"{nome}: {tamanho(valor)} ({100*valor/sum(d[1] for d in self.dados):.0f}%)"

    def paintEvent(self, _):
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            forma = QPainterPath()
            forma.addRoundedRect(QRectF(self.rect()), 6, 6)
            p.setClipPath(forma)
            for r, i in self.partes():
                cor = QColor(self.dados[i][2])
                p.fillRect(r, cor.lighter(118) if i == self.sobre else cor)


class Colunas(Grafico):
    """Bytes por dia: (dia, bytes). Clicar num dia pede os arquivos dele."""
    escolhido = Signal(str)

    def __init__(self):
        super().__init__(168)
        self.setCursor(Qt.PointingHandCursor)

    def _area(self):
        return QRectF(0, 22, self.width(), self.height()-46)

    def partes(self):
        a = self._area()
        passo = a.width()/max(1, len(self.dados))
        return [(QRectF(i*passo, 0, passo, self.height()), i) for i in range(len(self.dados))]

    def dica(self, i):
        return f"{data(self.dados[i][0])}: {tamanho(self.dados[i][1])}"

    def mousePressEvent(self, e):
        i = self.em(e.position())
        if i is not None and self.dados[i][1]:
            self.escolhido.emit(self.dados[i][0])

    def paintEvent(self, _):
        a, maior = self._area(), max((d[1] for d in self.dados), default=0)
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(QPen(QColor(255, 255, 255, 30), 1))
            p.drawLine(QPointF(0, a.bottom()+.5), QPointF(a.width(), a.bottom()+.5))
            if not maior:
                return
            p.setFont(fonte(12))
            topo = next(i for i, d in enumerate(self.dados) if d[1] == maior)
            for r, i in self.partes():
                v = self.dados[i][1]
                w = min(24., r.width()-2)
                h = a.height()*v/maior
                meio = r.center().x()
                if h >= 1:
                    caixa = QRectF(meio-w/2, a.bottom()-h, w, h)
                    forma, q = QPainterPath(), min(4., w/2, h)
                    forma.setFillRule(Qt.WindingFill)
                    forma.addRoundedRect(caixa, q, q)
                    forma.addRect(caixa.adjusted(0, q, 0, 0))
                    p.fillPath(forma, QColor(SERIE).lighter(125) if i == self.sobre else QColor(SERIE))
                if i == topo or i == self.sobre:
                    p.setPen(QColor(tema.TEXT1))
                    largo = 90
                    x = min(max(0, meio-largo/2), a.width()-largo)
                    alinhar = Qt.AlignLeft if x == 0 else Qt.AlignRight if x == a.width()-largo else Qt.AlignHCenter
                    if i == self.sobre or self.sobre is None or abs(self.sobre-topo)*r.width() > largo:
                        p.drawText(QRectF(x, a.bottom()-h-19, largo, 16), alinhar | Qt.AlignVCenter, tamanho(v))
                n = len(self.dados)
                if (n-1-i) % 7 == 0:
                    p.setPen(QColor(tema.TEXT3))
                    x = min(max(0, meio-25), a.width()-50)
                    p.drawText(QRectF(x, a.bottom()+6, 50, 16), (Qt.AlignRight if x == a.width()-50 else Qt.AlignHCenter) | Qt.AlignVCenter,
                               "Hoje" if i == n-1 else data(self.dados[i][0]))


class Barras(Grafico):
    """Comparação em barras deitadas: (nome, bytes, detalhe). Clicar escolhe o nome."""
    escolhido = Signal(str)
    LINHA = 30

    def __init__(self, clicavel=True):
        super().__init__(self.LINHA)
        self.clicavel = clicavel
        if clicavel:
            self.setCursor(Qt.PointingHandCursor)

    def definir(self, dados):
        super().definir(dados)
        self.altura = max(1, len(self.dados))*self.LINHA
        self.setFixedHeight(self.altura)

    def partes(self):
        return [(QRectF(0, i*self.LINHA, self.width(), self.LINHA), i) for i in range(len(self.dados))]

    def dica(self, i):
        nome, valor, detalhe = self.dados[i]
        return f"{nome}: {tamanho(valor)}"+(f"\n{detalhe}" if detalhe else "")

    def mousePressEvent(self, e):
        i = self.em(e.position())
        if i is not None and self.clicavel:
            self.escolhido.emit(self.dados[i][0])

    def paintEvent(self, _):
        maior = max((d[1] for d in self.dados), default=0)
        nome_w = min(180., self.width()*.36)
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            m = QFontMetricsF(fonte(13))
            p.setFont(fonte(13))
            for r, i in self.partes():
                nome, valor, _ = self.dados[i]
                if i == self.sobre and self.clicavel:
                    p.setPen(Qt.NoPen)
                    p.setBrush(QColor(255, 255, 255, 13))
                    p.drawRoundedRect(r, 8, 8)
                p.setPen(QColor(tema.TEXT1 if i == self.sobre else tema.TEXT2))
                p.drawText(r.adjusted(6, 0, 0, 0).intersected(QRectF(0, r.y(), nome_w, r.height())), Qt.AlignVCenter, m.elidedText(nome, Qt.ElideRight, nome_w-12))
                cheio = r.width()-nome_w-78
                w = max(2., cheio*valor/maior) if maior else 0
                forma = QPainterPath()
                forma.setFillRule(Qt.WindingFill)
                caixa = QRectF(nome_w, r.center().y()-5, w, 10)
                forma.addRoundedRect(caixa, min(4, w/2), min(4, w/2))
                forma.addRect(caixa.adjusted(0, 0, -min(4, w/2), 0))
                p.fillPath(forma, QColor(SERIE).lighter(125) if i == self.sobre else QColor(SERIE))
                p.setPen(QColor(tema.TEXT1))
                p.drawText(QRectF(nome_w+w+8, r.y(), 72, r.height()), Qt.AlignVCenter, tamanho(valor))


class Mapa(Grafico):
    """Cada retângulo é um item da pasta, com área igual ao espaço que ocupa. Clicar abre a pasta."""
    escolhido = Signal(dict)
    MAXIMO = 24

    def __init__(self):
        super().__init__(300)

    def definir(self, itens):
        itens = [i for i in itens if i["bytes"] > 0]
        resto = itens[self.MAXIMO:]
        itens = itens[:self.MAXIMO]
        if resto:
            itens.append({"nome": f"Mais {len(resto)} itens", "bytes": sum(i["bytes"] for i in resto), "resto": True})
            itens.sort(key=lambda i: -i["bytes"])
        super().definir(itens)

    def partes(self):
        return [(QRectF(x, y, max(0, w-2), max(0, h-2)), i) for i, (x, y, w, h) in
                enumerate(quadros([d["bytes"] for d in self.dados], 0, 0, self.width()+2, self.height()+2))]

    def dica(self, i):
        d = self.dados[i]
        return f"{d['nome']}: {tamanho(d['bytes'])} ({100*d['bytes']/sum(x['bytes'] for x in self.dados):.0f}% desta pasta)"

    def mouseMoveEvent(self, e):
        super().mouseMoveEvent(e)
        self.setCursor(Qt.PointingHandCursor if self.sobre is not None and self.dados[self.sobre].get("pasta") else Qt.ArrowCursor)

    def mousePressEvent(self, e):
        i = self.em(e.position())
        if i is not None and not self.dados[i].get("resto"):
            self.escolhido.emit(self.dados[i])

    def paintEvent(self, _):
        maior = max((d["bytes"] for d in self.dados), default=1)
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            for r, i in self.partes():
                d = self.dados[i]
                # Um tom só: quanto maior o item, mais forte a cor.
                cor = QColor(tema.TRACO if d.get("resto") else tema.misturar(tema.SOLID2, SERIE, .18+.5*(d["bytes"]/maior)**.5))
                p.setPen(Qt.NoPen)
                p.setBrush(cor.lighter(122) if i == self.sobre else cor)
                p.drawRoundedRect(r, 5, 5)
                if r.width() < 60 or r.height() < 26:
                    continue
                x = r.x()+10
                if r.width() > 96 and not d.get("resto"):
                    p.drawPixmap(QPointF(x, r.y()+8), desenho("pasta" if d.get("pasta") else "arquivo", tema.TEXT1, 15))
                    x += 21
                p.setFont(fonte(13, True))
                p.setPen(QColor(tema.TEXT1))
                largo = r.right()-x-8
                p.drawText(QRectF(x, r.y()+6, largo, 19), Qt.AlignVCenter, QFontMetricsF(p.font()).elidedText(d["nome"], Qt.ElideRight, largo))
                if r.height() >= 46:
                    p.setFont(fonte(12))
                    p.drawText(QRectF(r.x()+10, r.y()+25, r.width()-18, 17), Qt.AlignVCenter, tamanho(d["bytes"]))
