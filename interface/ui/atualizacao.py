from PySide6.QtCore import QObject, QTimer, QUrl, Slot
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QMessageBox
from periferic.atualizacao import verificar


class Atualizacao(QObject):
    def __init__(self, janela):
        super().__init__(janela)
        self.janela = janela
        self.ocupado = self.manual = False
        self.inicio = QTimer(self)
        self.inicio.setSingleShot(True)
        self.inicio.timeout.connect(self.consultar)
        if not janela.modo_simulado:
            self.inicio.start(1500)

    def consultar(self, manual=False):
        self.inicio.stop()
        self.manual |= manual
        if self.ocupado:
            return
        self.ocupado = True
        self.janela.atualizacoes.setToolTip("Consultando o GitHub…")
        self.janela.executar(verificar, self.resultado, self.falha)

    def falha(self):
        self.resultado((None, "Falha ao consultar o GitHub."))

    @Slot(object)
    def resultado(self, dados):
        link, mensagem = dados
        manual = self.manual
        self.ocupado = self.manual = False
        self.janela.atualizacoes.setToolTip("Atualizações")
        if not link and not manual:
            return
        caixa = QMessageBox(self.janela)
        caixa.setWindowTitle("Atualizações")
        caixa.setText(mensagem)
        if link:
            baixar = caixa.addButton("Baixar atualização", QMessageBox.AcceptRole)
            depois = caixa.addButton("Agora não", QMessageBox.RejectRole)
            caixa.setDefaultButton(depois)
            caixa.buttonClicked.connect(lambda b: self.baixar(link) if b == baixar else None)
        else:
            caixa.setStandardButtons(QMessageBox.Ok)
        self.caixa = caixa
        caixa.open()

    def baixar(self, link):
        if not QDesktopServices.openUrl(QUrl(link)):
            self.janela.aviso("Não foi possível abrir o navegador.", erro=True)
