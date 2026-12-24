"""Símbolos do Harkness: traço único de 1,75 em malha de 24, pontas redondas.

Parte dos desenhos adapta o painel OpenMouse (Lucide).
"""
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt, QSize
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QPushButton

from . import tema
from .movimento import MOVE, Transicao, permitido

TRACO = 1.75
TRACOS = {
    "geral": "M3 10.5 12 3l9 7.5V20a1 1 0 0 1-1 1h-5v-7H9v7H4a1 1 0 0 1-1-1Z",
    "mouse": "M12 2a7 7 0 0 1 7 7v6a7 7 0 0 1-14 0V9a7 7 0 0 1 7-7ZM12 6v4",
    "monitorPC": "M4 4h16a1 1 0 0 1 1 1v11a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V5a1 1 0 0 1 1-1ZM12 17v4M8 21h8",
    "volume": "M11 5 6 9H3v6h3l5 4ZM15.5 9a4 4 0 0 1 0 6M18.5 6a8.5 8.5 0 0 1 0 12",
    "mudo": "M11 5 6 9H3v6h3l5 4ZM16 9l6 6M22 9l-6 6",
    "teclado": "M4 5h16a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2ZM6 9h.01M10 9h.01M14 9h.01M18 9h.01M8 15h8M6 12h.01M10 12h.01M14 12h.01M18 12h.01",
    "jogos": "M6 11h4M8 9v4M15 12h.01M18 10h.01M7 5h10a5 5 0 0 1 5 5l.6 6a3 3 0 0 1-5.2 2.2L15 16H9l-2.4 2.2A3 3 0 0 1 1.4 16L2 10a5 5 0 0 1 5-5Z",
    "espelho": "M5 17H4a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2h-1M12 15l5 6H7Z",
    "pulso": "M2 12h4l3-8 5 16 3-8h5",
    "livro": "M12 6.5C10 4.5 7 4 3 4v14c4 0 7 .5 9 2.5 2-2 5-2.5 9-2.5V4c-4 0-7 .5-9 2.5ZM12 6.5v14",
    "atualizacoes": "M12 4v11M7 10.5l5 5 5-5M4 20h16",
    "ajustes": "M4 7h9M17 7h3M4 17h3M11 17h9M15 4.8v4.4M9 14.8v4.4",
    "expandir": "m9 6 6 6-6 6", "baixo": "m6 9 6 6 6-6",
    "mais": "M5 12h.01M12 12h.01M19 12h.01",
    "apps": "M4 4h6v6H4ZM14 4h6v6h-6ZM4 14h6v6H4ZM17 14v6M14 17h6", "barra": "m15 6-6 6 6 6",
    "recolher": "M5 4h14a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2ZM9 4v16M16 10l-2 2 2 2",
    "abrir": "M5 4h14a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2ZM9 4v16M14 10l2 2-2 2",
    "girar": "M20 11a8 8 0 0 0-14.5-3.7L4 9M4 4v5h5M4 13a8 8 0 0 0 14.5 3.7L20 15M20 20v-5h-5",
    "certo": "m5 12.5 4.5 4.5L19 7.5",
    "fechar": "M6 6l12 12M18 6 6 18",
    "chip": "M7 5h10a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2ZM9 2v3M15 2v3M9 19v3M15 19v3M2 9h3M2 15h3M19 9h3M19 15h3",
    "raio": "M13 2 4 14h7l-1 8 9-12h-7Z",
    "chave": "M14.5 6.5a4.5 4.5 0 0 0-6 5.8L3 17.8 6.2 21l5.5-5.5a4.5 4.5 0 0 0 5.8-6L14.5 12 12 9.5Z",
    "cabo": "M9 2v5M15 2v5M6 7h12v4a6 6 0 0 1-12 0ZM12 17v5",
    "disco": "M5 4h14a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2ZM3 14h18M7 17h.01M11 17h6",
    "pasta": "M4 5h5l2 2.5h9a1 1 0 0 1 1 1V18a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1Z",
    "arquivo": "M6 3h8l5 5v12a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1ZM14 3v5h5",
    "cadeado": "M6 11h12a1 1 0 0 1 1 1v7a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1v-7a1 1 0 0 1 1-1ZM8 11V8a4 4 0 0 1 8 0v3",
    "faisca": "M11 3l1.9 5.1L18 10l-5.1 1.9L11 17l-1.9-5.1L4 10l5.1-1.9ZM18.5 15.5v5M16 18h5",
    "armazem": "M4 4h16v5H4ZM4 9v10a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1V9M10 13h4",
    "wifi": "M2.5 9a14 14 0 0 1 19 0M6 12.7a9 9 0 0 1 12 0M9.3 16.3a4.2 4.2 0 0 1 5.4 0M12 19.5h.01",
    "relogio": "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18ZM12 7.5V12l3 2",
    "alerta": "M12 4 2.5 20h19ZM12 10v4M12 17h.01",
    "grafico": "M4 4v16h16M8 15l3.5-4 3 2.5L19 8",
    "info": "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18ZM12 16v-4.5M12 8h.01",
    "outro": "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18ZM9.3 9.3a2.8 2.8 0 1 1 4.6 2.1Q12 12.5 12 14M12 17h.01",
    "headset": "M3 14v-2a9 9 0 0 1 18 0v6a4 4 0 0 1-4 4h-5M3 13h3a1 1 0 0 1 1 1v4a1 1 0 0 1-1 1H5a2 2 0 0 1-2-2ZM21 13h-3a1 1 0 0 0-1 1v4a1 1 0 0 0 1 1h3",
    "microfone": "M9 5a3 3 0 0 1 6 0v7a3 3 0 0 1-6 0ZM5 10v2a7 7 0 0 0 14 0v-2M12 19v3M9 22h6",
    "receptor": "M7 10h10v11H7ZM9 10V3h6v7M11 6v1M13 6v1M10 17h4",
    "novidades": "M3 8h5l12-5v14L8 13H3a1 1 0 0 1-1-1V9a1 1 0 0 1 1-1ZM8 8v5M5 13l2 7a2 2 0 0 0 4-1l-2-5",
    "desempenho": "M12 20a8 8 0 1 1 8-8M12 12l4-4M4 12h2M12 4v2",
    "luz": "M9 18c0-5-4-4-4-9a7 7 0 0 1 14 0c0 5-4 4-4 9M9 18h6M10 22h4",
    "bateria": "M4 7h12a2 2 0 0 1 2 2v6a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V9a2 2 0 0 1 2-2ZM22 11v2",
    "botoes": "M4 4l2 2M10 2v3M2 10h3M15 4l-1 2M4 15l2-1M9 9l12 4-5 2 5 5-1 1-5-5-2 5Z",
    "avancado": "M8 6 2 12l6 6M16 6l6 6-6 6M14 4l-4 16",
    # Selos de compatibilidade
    "compativel": "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18ZM8.5 12.3l2.5 2.5 4.7-5",
    "parcial": '<path d="M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18Z"/><path d="M12 6.5a5.5 5.5 0 0 1 0 11Z" fill="{cor}" stroke="none"/>',
    "incompativel": "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18ZM9 9l6 6M15 9l-6 6",
    "verificando": '<circle cx="12" cy="12" r="9" stroke-dasharray="4 3.07"/>',
}
TRACOS["controle"] = TRACOS["jogos"]
TRACOS["fone"] = TRACOS["headset"]
TRACOS["alternar"] = "M3 8h18l-4-4M21 16H3l4 4"


def svg(nome, cor, traco=TRACO):
    desenho = TRACOS[nome].replace("{cor}", cor)
    if not desenho.startswith("<"):
        desenho = f'<path d="{desenho}"/>'
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{cor}" stroke-width="{traco}" '
            f'stroke-linecap="round" stroke-linejoin="round">{desenho}</svg>').encode()


@lru_cache(maxsize=512)
def desenho(nome, cor, tam=18, traco=TRACO):
    pm = QPixmap(2*tam, 2*tam)
    pm.fill(Qt.transparent)
    with QPainter(pm) as p:
        QSvgRenderer(svg(nome, cor, traco)).render(p)
    pm.setDevicePixelRatio(2)
    return pm


def com_folga(pm, folga):
    """O Qt cola o ícone no texto. A folga vai dentro da imagem."""
    if not folga:
        return pm
    w, h = pm.width()+2*folga, pm.height()
    fora = QPixmap(w, h)
    fora.setDevicePixelRatio(1)
    fora.fill(Qt.transparent)
    with QPainter(fora) as p:
        p.drawPixmap(QRectF(0, 0, pm.width(), h), pm, QRectF(pm.rect()))
    fora.setDevicePixelRatio(2)
    return fora


def icone(nome, tam=17, escuro=False, cor=None, folga=0):
    """Ícone de botão: cinza em repouso, claro quando marcado."""
    if nome == "marca":
        return QIcon(str(Path(__file__).with_name("marca.svg")))
    ic = QIcon()
    for estado, tom in ((QIcon.Off, cor or (tema.TEXT2 if escuro else tema.TEXT3)), (QIcon.On, cor or tema.TEXT1)):
        for modo in (QIcon.Normal, QIcon.Active):
            ic.addPixmap(com_folga(desenho(nome, tom, tam), folga), modo, estado)
    ic.addPixmap(com_folga(desenho(nome, tema.TEXT4, tam), folga), QIcon.Disabled)
    return ic


class BotaoIcone(QPushButton):
    """Botão cujo ícone responde ao clique. O movimento diz o que aconteceu, por isso dura pouco.

    efeito: "volta" (refazer), "cai" (baixar), "certo" (concluir) ou None.
    """
    def __init__(self, texto, simbolo, nome="btn", efeito=None, acao=None, tam=18):
        super().__init__(texto, objectName=nome)
        self.simbolo, self.efeito, self.tam = simbolo, efeito, tam
        self.setCursor(Qt.PointingHandCursor)
        self.folga = 5 if texto.strip() else 0
        self.setIconSize(QSize(tam+self.folga, tam))
        self.giro = Transicao(self, self._girar, ms=300)
        self.queda = Transicao(self, self._cair, ms=280)
        self.traco = Transicao(self, self._tracar, 1, ms=240, curva=MOVE)
        self.volta = Transicao(self, self._girar, ms=800)
        self.volta.setLoopCount(-1)
        self.trabalhando = False
        self.desenhar()
        self.clicked.connect(self._efeito)
        if acao:
            self.clicked.connect(lambda: acao())

    def definir_folga(self, folga):
        self.folga = folga
        self.setIconSize(QSize(self.tam+folga, self.tam))
        self.desenhar()

    @property
    def cor(self):
        return tema.SOBRE_CLARO if self.objectName() == "primario" else tema.TEXT1 if self.objectName() == "btn" else tema.TEXT2

    def desenhar(self, angulo=0., dy=0., revelado=1.):
        base = desenho(self.simbolo, self.cor, self.tam)
        if angulo or dy or revelado < 1:
            pm = QPixmap(base.size())
            pm.setDevicePixelRatio(2)
            pm.fill(Qt.transparent)
            m = self.tam/2
            with QPainter(pm) as p:
                p.setRenderHint(QPainter.SmoothPixmapTransform)
                p.translate(m, m+dy)
                p.rotate(angulo)
                p.setClipRect(QRectF(-m, -m, self.tam*revelado, self.tam))
                p.drawPixmap(QPointF(-m, -m), base)
            base = pm
        base = com_folga(base, self.folga)
        ic = QIcon(base)
        ic.addPixmap(com_folga(desenho(self.simbolo, "#7d7d7d" if self.objectName() == "primario" else tema.TEXT4, self.tam), self.folga), QIcon.Disabled)
        if self.trabalhando:
            ic.addPixmap(base, QIcon.Disabled)
        self.setIcon(ic)

    def trocar(self, simbolo, tracar=False):
        self.simbolo = simbolo
        if tracar:
            self.traco.valor = 0.
            self.traco.ir(1)
        else:
            self.desenhar()

    def ocupar(self, sim):
        """Gira enquanto um trabalho real acontece. Parado, não gasta nada."""
        self.trabalhando = sim
        self.volta.stop()
        if sim and permitido(self) and self.isVisible():
            self.volta.setEasingCurve(self.volta.easingCurve().Type.Linear)
            self.volta.setStartValue(0.)
            self.volta.setEndValue(360.)
            self.volta.start()
        else:
            self.desenhar()

    def hideEvent(self, e):
        self.volta.stop()
        super().hideEvent(e)

    def _efeito(self):
        if self.trabalhando:
            return
        if self.efeito == "volta":
            self.giro.valor = -200.
            self.giro.ir(0)
        elif self.efeito == "cai":
            self.queda.valor = -6.
            self.queda.ir(0)

    def _girar(self, v):
        self.desenhar(angulo=v)

    def _cair(self, v):
        self.desenhar(dy=v)

    def _tracar(self, v):
        self.desenhar(revelado=v)
