"""OpenPeriferic: interface. Uso:  python main.py [--simulado]

Sem --simulado, usa exclusivamente os dispositivos reais.
"""
import os
import signal
import sys

from PySide6.QtCore import QTimer
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QApplication

from contrato import BackendSimulado
from ui import tema
from ui.janela import Janela
from ui.instancia import Instancia


def criar_backend(forcar_simulado):
    if forcar_simulado:
        return BackendSimulado(), True
    from periferic.backend import BackendHid
    return BackendHid(), False


if __name__ == "__main__":
    if sys.platform == "win32":
        from ctypes import windll
        windll.shell32.SetCurrentProcessExplicitAppUserModelID("OpenPeriferic.Desktop" if getattr(sys, "frozen", False) else "OpenPeriferic.Preview")
    app = QApplication(sys.argv)
    instancia = Instancia()
    try:
        if not instancia.iniciar("--aguardar-reinicio" in sys.argv):
            sys.exit(0)
    except OSError as erro:
        from PySide6.QtWidgets import QMessageBox
        QMessageBox.warning(None, "OpenPeriferic", str(erro))
        sys.exit(1)
    app.setQuitOnLastWindowClosed(False)
    pasta = os.path.dirname(os.path.abspath(__file__))
    QFontDatabase.addApplicationFont(os.path.join(pasta, "fonts", "DMSans-Variable.ttf"))
    app.setFont(QFont("DM Sans", 10))
    app.setStyleSheet(tema.ESTILO)
    backend, simulado = criar_backend("--simulado" in sys.argv)
    janela = Janela(backend, simulado)
    instancia.abrir.connect(janela.restaurar)
    app.aboutToQuit.connect(janela.bandeja.hide)
    app.aboutToQuit.connect(instancia.fechar)
    # O Qt pode consumir KeyboardInterrupt dentro de um callback.
    # Faça a limpeza na próxima passagem pelo loop da interface.
    interrompido = False

    def solicitar_saida(signum, frame):
        global interrompido
        interrompido = True

    def verificar_saida():
        if interrompido:
            verificador.stop()
            janela.sair()

    signal.signal(signal.SIGINT, solicitar_saida)
    verificador = QTimer(janela)
    verificador.timeout.connect(instancia.verificar)
    verificador.timeout.connect(verificar_saida)
    verificador.start(200)
    janela.show()
    if "--testar-instalacao" in sys.argv and simulado:
        def testar():
            if not janela.isVisible() or not janela.edicao.startswith(("Beta ","Estável ")):
                app.exit(1)
                return
            janela.sair()
        QTimer.singleShot(1500, testar)
    sys.exit(app.exec())
