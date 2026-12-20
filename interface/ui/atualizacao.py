"""Verificação periódica na Beta e manual em ambas as edições."""
import os
import subprocess
from PySide6.QtCore import QObject, Signal, Slot, Qt, QTimer
from PySide6.QtWidgets import QDialog, QHBoxLayout, QProgressBar, QPushButton, QVBoxLayout
from .widgets import rotulo
from periferic.atualizacao import verificar, instalar, edicao


class Atualizacao(QObject):
    progresso = Signal(str, int)

    def __init__(self, janela):
        super().__init__(janela)
        self.janela = janela
        self.ocupado = self.instalando = False
        self.pacote = self.exe = None
        self.caixa = QDialog(janela)
        self.caixa.setWindowTitle("Atualizações do OpenPeriferic")
        self.caixa.setMinimumWidth(425)
        v = QVBoxLayout(self.caixa)
        v.setContentsMargins(24, 22, 24, 22)
        v.setSpacing(15)
        v.addWidget(rotulo("Atualizações", "titulo"))
        self.texto = rotulo("", "valor", True)
        self.texto.setTextFormat(Qt.PlainText)
        v.addWidget(self.texto)
        self.barra = QProgressBar()
        self.barra.setRange(0, 100)
        v.addWidget(self.barra)
        self.detalhe = rotulo("", "meta", True)
        v.addWidget(self.detalhe)
        linha = QHBoxLayout()
        linha.addStretch()
        self.fechar = QPushButton("Fechar", objectName="btn")
        self.fechar.clicked.connect(self.caixa.hide)
        self.acao = QPushButton(objectName="primario")
        self.acao.clicked.connect(self.confirmar)
        linha.addWidget(self.fechar)
        linha.addWidget(self.acao)
        v.addLayout(linha)
        self.progresso.connect(self.andamento)
        self.automatica = edicao().startswith("Beta ") and not getattr(janela, "modo_simulado", False)
        self.informacao = ("Verificação automática a cada 30 minutos." if self.automatica
                           else "Verificação manual nesta edição.")
        self.silenciosa = False
        self.avisada = None
        self.inicio = QTimer(self)
        self.inicio.setSingleShot(True)
        self.periodica = QTimer(self)
        for timer in (self.inicio, self.periodica):
            timer.timeout.connect(self.verificar_em_segundo_plano)
        if self.automatica:
            self.inicio.start(1500)
            self.periodica.start(30 * 60 * 1000)

    def parar(self):
        self.inicio.stop()
        self.periodica.stop()

    def verificar_em_segundo_plano(self):
        if not self.automatica or self.ocupado or self.exe or self.caixa.isVisible():
            return
        self.silenciosa = self.ocupado = True
        self.janela.executar(verificar, self.resultado, self.falha)

    def mostrar(self):
        self.caixa.show()
        self.caixa.raise_()
        self.caixa.activateWindow()

    def consultar(self):
        self.inicio.stop()
        if self.silenciosa:
            self.silenciosa = False
            self.andamento("Consultando o GitHub…", -1)
        if not self.ocupado and not self.exe:
            self.ocupado = True
            self.pacote = None
            self.andamento("Verificando se há uma nova versão…", -1)
            self.janela.executar(verificar, self.resultado, self.falha)
        self.mostrar()

    @Slot(str, int)
    def andamento(self, texto, percentual):
        self.texto.setText(texto)
        self.barra.show()
        self.barra.setRange(0, 0 if percentual < 0 else 100)
        if percentual >= 0:
            self.barra.setValue(percentual)
        self.acao.hide()
        self.fechar.setText("Ocultar")
        self.detalhe.setText("Você pode continuar usando o aplicativo." if self.instalando
                             else self.informacao)

    @Slot(object)
    def resultado(self, dados):
        pacote, mensagem = dados
        automatica = self.silenciosa
        self.ocupado = self.silenciosa = False
        if automatica and (not pacote or pacote.versao == self.avisada):
            return
        self.pacote = pacote
        if pacote:
            self.avisada = pacote.versao
        self.barra.hide()
        self.texto.setText(mensagem)
        self.acao.setText("Atualizar agora")
        self.acao.setVisible(bool(self.pacote))
        self.fechar.setText("Mais tarde" if self.pacote else "Fechar")
        self.detalhe.setText("O aplicativo só reiniciará com sua confirmação." if self.pacote
                             else self.informacao)

        if automatica:
            self.mostrar()

    def confirmar(self):
        if self.ocupado:
            return
        if self.exe:
            try:
                subprocess.Popen([str(self.exe), "--aguardar-reinicio"], cwd=str(self.exe.parent),
                                 env=dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1"))
            except OSError:
                self.detalhe.setText("Não foi possível abrir a nova versão. Tente novamente.")
                return
            self.caixa.hide()
            self.janela.sair()
        elif self.pacote:
            self.ocupado = self.instalando = True
            self.andamento("Preparando download…", -1)
            self.janela.executar(self.tarefa, self.concluida)

    def tarefa(self):
        try:
            return instalar(self.pacote, self.progresso.emit), ""
        except Exception as erro:
            return None, str(erro)

    @Slot(object)
    def concluida(self, dados):
        self.exe, erro = dados
        self.ocupado = self.instalando = False
        if not self.exe:
            self.falha(erro)
            return
        self.parar()
        self.andamento("Versão " + self.pacote.versao + " instalada com sucesso.", 100)
        self.detalhe.setText("Reiniciar o OpenPeriferic agora para usar a nova versão?")
        self.acao.setText("Reiniciar agora")
        self.acao.show()
        self.fechar.setText("Mais tarde")
        self.mostrar()

    def falha(self, erro=""):
        if self.silenciosa:
            self.ocupado = self.silenciosa = False
            return
        self.ocupado = self.instalando = False
        self.barra.hide()
        self.texto.setText("Não foi possível concluir a atualização.")
        self.detalhe.setText(erro or "Verifique sua conexão e tente novamente.")
        self.fechar.setText("Fechar")
        self.acao.setText("Tentar novamente")
        self.acao.setVisible(bool(self.pacote))
        self.mostrar()
