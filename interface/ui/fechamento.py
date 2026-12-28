"""O que acontece ao fechar a janela: encerrar, minimizar ou continuar em segundo plano."""
import time

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QPushButton, QVBoxLayout

from . import tema
from .halo import ARO, JanelaHalo, Opcao
from .icones import desenho
from .widgets import rotulo

MODOS = {
    "sair": ("Fechar completamente", "fechar", "Encerra o microfone virtual, os remapeamentos e os avisos."),
    "minimizar": ("Apenas minimizar", "baixo", "Fica na barra de tarefas e continua funcionando."),
    "segundo_plano": ("Rodar em segundo plano", "recolher", "Fica só no ícone ao lado do relógio e continua funcionando."),
}


class Escolha(Opcao):
    """Opção com uma linha dizendo o que continua ligado."""
    def __init__(self, texto, simbolo, descricao, acao):
        super().__init__(texto, simbolo, acao=acao)
        self.descricao = descricao
        self.setAccessibleDescription(descricao)
        self.setFixedHeight(62)

    def paintEvent(self, _):
        aceso, w, h = self.hasFocus(), self.width(), self.height()
        with QPainter(self) as p:
            p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
            if aceso:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(255, 255, 255, 30 if self.isDown() else 23))
                p.drawRoundedRect(QRectF(8, 0, w-16, h), 11, 11)
            p.drawPixmap(QRectF(22, h/2-9, 18, 18).topLeft(), desenho(self.simbolo, tema.TEXT1 if aceso else tema.TEXT2, 18))
            f = QFont(tema.FONTE)
            for texto, tam, cor, y in ((self.text(), 15, tema.TEXT1, 10), (self.descricao, 13, tema.TEXT2, 32)):
                f.setPixelSize(tam)
                p.setFont(f)
                p.setPen(QColor(cor))
                p.drawText(QRectF(56, y, w-72, 20), Qt.AlignVCenter | Qt.AlignLeft, texto)


class Pergunta(JanelaHalo):
    MODOS = MODOS
    TITULO, TEXTO = "Fechar o Harkness", "Escolha o que fazer com o programa."
    CANCELAR = "Cancelar"

    def __init__(self, janela, modos):
        super().__init__(janela, self.TITULO, 460, (ARO, 26, ARO, 22))
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.v.setSpacing(4)
        cab = QVBoxLayout()
        cab.setContentsMargins(22, 0, 22, 10)
        cab.setSpacing(4)
        cab.addWidget(rotulo(self.TITULO, "tituloPainel"))
        cab.addWidget(rotulo(self.TEXTO, "meta", True))
        self.v.addLayout(cab)
        self.opcoes = {}
        for modo in modos:
            nome, simbolo, descricao = self.MODOS[modo]
            self.opcoes[modo] = Escolha(nome, simbolo, descricao, lambda _=0, m=modo: self.escolher(m))
            self.v.addWidget(self.opcoes[modo])
        fim = QHBoxLayout()
        fim.setContentsMargins(22, 12, 22, 0)
        self.lembrar = QCheckBox("Não perguntar de novo")
        self.lembrar.setToolTip("Para mudar depois, abra Configurações e vá até Comportamento.")
        fim.addWidget(self.lembrar, 1)
        cancelar = QPushButton(self.CANCELAR, objectName="btn")
        cancelar.setAutoDefault(False)
        cancelar.clicked.connect(self.reject)
        fim.addWidget(cancelar)
        self.v.addLayout(fim)

    def escolher(self, modo):
        janela = self.parentWidget()
        self.accept()
        if self.lembrar.isChecked():
            caixa = janela.preferencias.fechar
            caixa.setCurrentIndex(caixa.findData(modo))
        executar(janela, modo)


def executar(janela, modo):
    {"sair": janela.sair, "minimizar": janela.showMinimized, "segundo_plano": janela.hide}[modo]()


def fechar(janela):
    """Atende ao X da janela."""
    if time.monotonic() < janela.fim_sessao:
        return janela.hide()  # O Windows está desligando: uma pergunta seguraria o PC.
    modos = [m for m in MODOS if m != "segundo_plano" or janela.bandeja.isVisible()]
    modo = janela.ao_fechar
    if modo in modos and not (modo == "minimizar" and janela.isMinimized()):
        return executar(janela, modo)
    janela.restaurar()
    Pergunta(janela, modos).open()
