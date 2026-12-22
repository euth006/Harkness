"""Peças de medida e estado: régua, régua pequena e selos.

A régua mostra valores reais: quando cabem, há um traço para cada valor que o dispositivo aceita.
"""
from math import exp

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import (QColor, QFont, QFontMetricsF, QPainter, QPainterPath, QPen, QRadialGradient)
from PySide6.QtWidgets import QAbstractSlider, QPushButton, QSizePolicy, QWidget

from contrato import EstadoBateria
from . import tema
from .icones import desenho
from .movimento import Transicao


def milhar(n):
    return f"{n:,}".replace(",", ".")


def cor_carga(p):
    """Verde, âmbar e vermelho sempre acompanham o número da carga."""
    return tema.TRACO if p is None else tema.BAD if p <= 15 else tema.WARN if p <= 30 else tema.OK


def _fonte(px, forte=False):
    f = QFont(tema.FONTE_FORTE if forte else tema.FONTE)
    f.setPixelSize(px)
    return f


class Marco(QPushButton):
    """Botão numerado sob a régua: um estágio salvo no dispositivo."""
    def __init__(self, dono, n):
        super().__init__(str(n), dono)
        self.n = n
        self.tom = None
        self.setCheckable(True)
        self.setFixedSize(26, 26)
        self.setCursor(Qt.PointingHandCursor)
        self.setObjectName("marco")

    def enterEvent(self, e):
        self.update()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self.update()
        super().leaveEvent(e)

    def paintEvent(self, _):
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
            sobre = self.isEnabled() and self.underMouse()
            if self.isChecked() or sobre:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor("#f0f0f0" if self.isChecked() else tema.TRACO))
                p.drawRoundedRect(r, 8, 8)
            if self.hasFocus():
                p.setPen(QPen(QColor(tema.TEXT2), 1.5))
                p.setBrush(Qt.NoBrush)
                p.drawRoundedRect(r, 8, 8)
            p.setFont(_fonte(12, True))
            p.setPen(QColor("#0f0f0f" if self.isChecked() else tema.TEXT1 if sobre else tema.TEXT3 if self.isEnabled() else tema.TEXT4))
            p.drawText(self.rect(), Qt.AlignCenter, self.text())


class Regua(QAbstractSlider):
    """Seletor de valor exato. `valor` é sempre um item de `valores`."""
    escolhido = Signal(int)      # valor, só quando a pessoa mexe
    estagio = Signal(int)        # número do marco clicado
    TOPO, ALTO = 52, 56

    def __init__(self, valores=(0, 1), valor=None, nome="Valor", formato=str, cor=None, resumo=None, tracos=50):
        super().__init__()
        self.setOrientation(Qt.Horizontal)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAccessibleName(nome)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setMinimumWidth(180)
        self.setCursor(Qt.PointingHandCursor)
        self.formato, self.resumo = formato, resumo or formato
        self.cor = cor or (lambda v: tema.OK)
        self.maximo_tracos = tracos
        self.marcos, self.limites = [], []
        self.botoes = []
        self.movimento = Transicao(self, lambda _: self.update(), ms=170)
        self.valores = [0, 1]
        self.definir_valores(valores, valor)
        self.valueChanged.connect(self._mudou)

    # ---------- valores ----------
    @property
    def valor(self):
        return self.valores[self.value()]

    def definir_valores(self, valores, valor=None):
        valores = sorted(set(valores)) or [0]
        if len(valores) < 2:
            valores = [valores[0], valores[0]+1]
        self.valores = valores
        self.blockSignals(True)
        self.setRange(0, len(valores)-1)
        self.setPageStep(5)
        self.blockSignals(False)
        self.definir(valores[0] if valor is None else valor, animar=False)
        self._altura()

    def indice(self, valor):
        """Valor aceito mais próximo. Em empate, o menor."""
        return min(range(len(self.valores)), key=lambda i: (abs(self.valores[i]-valor), i))

    def definir(self, valor, animar=True):
        """Atualiza pelo programa, sem emitir `escolhido`."""
        self.blockSignals(True)
        self.setValue(self.indice(valor))
        self.blockSignals(False)
        self._anunciar()
        self.movimento.ir(self.value(), animar)

    def _anunciar(self):
        self.setAccessibleDescription(self.formato(self.valor))

    def _mudou(self, i):
        self._anunciar()
        self.movimento.ir(i, not getattr(self, "_teclado", False))
        self.escolhido.emit(self.valor)

    # ---------- marcos ----------
    def definir_marcos(self, itens=(), limites=()):
        """itens: (número, valor, ativo, dica). limites: (valor, dica), desenhados como losango."""
        self.marcos, self.limites = list(itens), list(limites)
        while len(self.botoes) > len(self.marcos):
            self.botoes.pop().deleteLater()
        while len(self.botoes) < len(self.marcos):
            b = Marco(self, len(self.botoes)+1)
            b.clicked.connect(lambda _=False, w=b: self.estagio.emit(w.n))
            self.botoes.append(b)
        for b, (n, valor, ativo, dica) in zip(self.botoes, self.marcos):
            b.n = n
            b.setText(str(n))
            b.setChecked(ativo)
            b.setToolTip(dica)
            b.setAccessibleName(dica)
            b.show()
        self._altura()
        self._posicionar()
        self.update()

    def _altura(self):
        self.setFixedHeight(self.TOPO+self.ALTO+(32 if self.marcos or self.limites else 6)+20)

    def _posicionar(self):
        """Marcos vizinhos se afastam em vez de se cobrirem."""
        ordem = sorted(range(len(self.botoes)), key=lambda i: (self.marcos[i][1], i))
        xs = [self.x(self.indice(self.marcos[i][1])) for i in ordem]
        passo, borda = 28, 13
        for i in range(1, len(xs)):
            xs[i] = max(xs[i], xs[i-1]+passo)
        for i in range(len(xs)-1, -1, -1):
            teto = self.width()-borda if i == len(xs)-1 else xs[i+1]-passo
            xs[i] = max(borda+i*passo, min(xs[i], teto))
        for i, x in zip(ordem, xs):
            self.botoes[i].move(round(x-13), self.TOPO+self.ALTO+6)

    # ---------- geometria ----------
    def tracos(self):
        cabem = max(12, int(self.width()/7))
        return len(self.valores) if len(self.valores) <= min(cabem, 70) else min(self.maximo_tracos, cabem)

    def x(self, i):
        return 1.5+(self.width()-3)*i/max(1, self.maximum())

    def _do_ponteiro(self, x):
        return round((x-1.5)/max(1, self.width()-3)*self.maximum())

    def sizeHint(self):
        return QSize(460, self.height())

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._posicionar()

    # ---------- interação ----------
    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and e.position().y() <= self.TOPO+self.ALTO+4:
            self.setSliderDown(True)
            self.setValue(self._do_ponteiro(e.position().x()))

    def mouseMoveEvent(self, e):
        if self.isSliderDown():
            self.setValue(self._do_ponteiro(e.position().x()))

    def mouseReleaseEvent(self, e):
        self.setSliderDown(False)

    def wheelEvent(self, e):
        e.ignore()  # Rolar a página não pode mudar um ajuste.

    def keyPressEvent(self, e):
        self._teclado = True
        try:
            super().keyPressEvent(e)
        finally:
            self._teclado = False

    def focusInEvent(self, e):
        super().focusInEvent(e)
        self._foco_visivel = e.reason() != Qt.MouseFocusReason
        self.update()

    def changeEvent(self, e):
        super().changeEvent(e)
        self.update()

    # ---------- desenho ----------
    def paintEvent(self, _):
        n, pos = self.tracos(), self.movimento.valor
        ligado = self.isEnabled()
        cor = self.cor(self.valor) if ligado else tema.TEXT4
        base = self.TOPO+self.ALTO
        k = pos/max(1, self.maximum())*(n-1)
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(Qt.NoPen)
            for i in range(n):
                d = i-k
                g = exp(-(d*d)/(9 if d < 0 else 5))
                alto = self.ALTO*(.29+.71*g)
                p.setBrush(QColor(tema.misturar(tema.PAINEL, cor, .48+.52*exp(min(0, d)/9)) if d <= .01 else tema.TRACO))
                p.drawRoundedRect(QRectF((self.width()-3)*i/max(1, n-1), base-alto, 3, alto), 1.5, 1.5)
            p.setBrush(QColor("#f0f0f0"))
            for valor, _dica in self.limites:
                x = self.x(self.indice(valor))
                p.drawPolygon([QPointF(x, base+9), QPointF(x+6, base+15), QPointF(x, base+21), QPointF(x-6, base+15)])
            # Guia fina quando o marco precisou sair de baixo do próprio valor.
            for b, (_n, valor, *_r) in zip(self.botoes, self.marcos):
                x, meio = self.x(self.indice(valor)), b.x()+13
                if abs(x-meio) > 3:
                    p.setPen(QPen(QColor(tema.TRACO), 1))
                    p.drawLine(QPointF(x, base+1), QPointF(meio, base+7))
            p.setFont(_fonte(13))
            p.setPen(QColor(tema.TEXT3 if ligado else tema.TEXT4))
            pe = QRectF(0, self.height()-19, self.width(), 19)
            p.drawText(pe, Qt.AlignLeft | Qt.AlignVCenter, self.formato(self.valores[0]))
            p.drawText(pe, Qt.AlignRight | Qt.AlignVCenter, self.formato(self.valores[-1]))
            self._pilula(p, self.x(pos), cor, ligado)
            if self.hasFocus() and getattr(self, "_foco_visivel", False):
                p.setPen(QPen(QColor(tema.TEXT1), 1.5))
                p.setBrush(Qt.NoBrush)
                p.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 8, 8)

    def _pilula(self, p, x, cor, ligado):
        texto = self.resumo(self.valor)
        f = _fonte(15, True)
        largura = max(52., QFontMetricsF(f).horizontalAdvance(texto)+28)
        x = max(largura/2+2, min(x, self.width()-largura/2-2))
        r = QRectF(x-largura/2, 8, largura, 36)
        p.setPen(Qt.NoPen)
        if ligado:
            p.save()
            p.translate(x, 29)
            p.scale(1, 34/(largura*.85))
            raio = largura*.85
            luz = QRadialGradient(QPointF(0, 0), raio)
            c = QColor(cor)
            c.setAlphaF(.34)
            luz.setColorAt(0, c)
            c.setAlphaF(0)
            luz.setColorAt(1, c)
            p.setBrush(luz)
            p.drawEllipse(QPointF(0, 0), raio, raio)
            p.restore()
        p.setBrush(QColor(cor if ligado else tema.TRACO))
        p.drawRoundedRect(r, 18, 18)
        p.setFont(f)
        p.setPen(QColor("#0c0c0c" if ligado else tema.TEXT2))
        p.drawText(r, Qt.AlignCenter, texto)


class MiniRegua(QWidget):
    """Leitura rápida, sem interação. O número ao lado sempre diz o valor."""
    def __init__(self, percent=None, cor=None, alto=26, onda=True):
        super().__init__()
        self.onda, self.percent, self.tom = onda, percent, cor
        self.setFixedHeight(alto)
        self.setMinimumWidth(60)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.movimento = Transicao(self, lambda _: self.update(), percent or 0, ms=240)

    def definir(self, percent, cor=None):
        self.percent, self.tom = percent, cor
        self.movimento.ir(percent or 0)
        self.update()

    def paintEvent(self, _):
        n = max(8, int(self.width()/7.2))
        cor = self.tom or cor_carga(self.percent)
        k = self.movimento.valor/100*(n-1)
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(Qt.NoPen)
            for i in range(n):
                d = i-k
                g = exp(-d*d/5) if self.percent is not None and self.onda else 0
                alto = self.height()*(.36+.6*g) if self.onda else self.height()
                cheio = self.percent is not None and d <= .01
                p.setBrush(QColor(tema.misturar(tema.PAINEL, cor, .5+.5*exp(min(0, d)/8)) if cheio else tema.TRACO))
                p.drawRoundedRect(QRectF((self.width()-2.5)*i/(n-1), self.height()-alto, 2.5, alto), 1.25, 1.25)


class Selo(QWidget):
    """Estado curto: cor, ícone e texto juntos, nunca só a cor."""
    CORES = {"ok": tema.OK, "atencao": tema.WARN, "ruim": tema.BAD, "info": tema.INFO, "neutro": tema.NEUTRO}

    def __init__(self, tipo="neutro", simbolo="info", texto="", dica=""):
        super().__init__()
        self.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
        self.setFixedHeight(28)
        self.definir(tipo, simbolo, texto, dica)

    def definir(self, tipo, simbolo, texto, dica=""):
        self.tipo, self.simbolo, self._texto = tipo, simbolo, texto
        self.setToolTip(dica)
        self.setAccessibleName(texto)
        self.setAccessibleDescription(dica)
        self.updateGeometry()
        self.update()

    def text(self):
        return self._texto

    def sizeHint(self):
        return QSize(int(QFontMetricsF(_fonte(13)).horizontalAdvance(self._texto))+44, 28)

    def minimumSizeHint(self):
        return QSize(44, 28)

    def paintEvent(self, _):
        cor = self.CORES[self.tipo]
        claro = tema.misturar(cor, "#ffffff", .12)
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            fundo = QColor(cor)
            fundo.setAlphaF(.15)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(10, 11, 16, 110))  # Mantém o texto legível onde a luz passa.
            p.drawRoundedRect(self.rect(), 9, 9)
            p.setBrush(fundo)
            p.drawRoundedRect(self.rect(), 9, 9)
            p.drawPixmap(8, 6, desenho(self.simbolo, claro, 16, 2))
            f = _fonte(13)
            p.setFont(f)
            p.setPen(QColor(claro))
            r = QRectF(31, 0, self.width()-38, 28)
            p.drawText(r, Qt.AlignVCenter | Qt.AlignLeft, QFontMetricsF(f).elidedText(self._texto, Qt.ElideRight, r.width()))


COMPAT = {
    "compativel": ("ok", "compativel", "Compatível"),
    "parcial": ("atencao", "parcial", "Parcialmente compatível"),
    "incompativel": ("ruim", "incompativel", "Incompatível"),
    "verificando": ("info", "verificando", "Em verificação"),
}
DE_NIVEL = {
    "completa": ("compativel", "Todos os recursos foram validados em um aparelho real."),
    "parcial": ("parcial", "Parte dos recursos funciona com este modelo."),
    "generica": ("parcial", "Reconhecido pelo Windows. Recursos comuns funcionam, ajustes do fabricante não."),
    "experimental": ("verificando", "Protocolo implementado, ainda sem validação física completa."),
    "incompativel": ("incompativel", "O dispositivo respondeu com um protocolo que o Harkness não conhece."),
    "desconhecida": ("verificando", "Modelo ainda não identificado na biblioteca."),
}


def compatibilidade(nivel):
    """Nível detalhado da biblioteca → argumentos de um dos quatro selos."""
    chave, dica = DE_NIVEL.get(nivel, DE_NIVEL["desconhecida"])
    return (*COMPAT[chave], dica)


def selo_compatibilidade(info, estado=None):
    from periferic.dispositivos import suporte
    from periferic.indice import normal
    return compatibilidade(normal(suporte(info, estado).split(" ", 1)[-1]))


def selo_conexao(estado):
    """Argumentos do selo de conexão, do estado mais importante para o menos."""
    from contrato import NOME_CONEXAO, Conexao
    if estado is None:
        return "neutro", "info", "Identificado pelo Windows", ""
    if not estado.online:
        if any("Consultando" in a for a in estado.avisos):
            return "neutro", "relogio", "Lendo dispositivo", ""
        sem = "Desconectado" if estado.capacidades else "Sem leitura"
        return "ruim" if estado.capacidades else "neutro", "alerta" if estado.capacidades else "info", sem, "\n".join(estado.avisos)
    if estado.bateria_estado == EstadoBateria.CARREGANDO:
        return "info", "raio", "Carregando", estado.tempo_carga
    fio = estado.conexao == Conexao.COM_FIO
    return "ok", "cabo" if fio else "wifi", (
        "Conectado" if estado.conexao == Conexao.DESCONHECIDA else NOME_CONEXAO[estado.conexao]), ""
