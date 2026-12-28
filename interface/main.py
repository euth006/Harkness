"""Harkness: interface. Uso:  python main.py [--simulado]

Sem --simulado, usa exclusivamente os dispositivos reais.
"""
import os
import signal
import sys
from threading import Thread

if __name__ == "__main__" and "--motor-voz" in sys.argv:
    from periferic.voz_processo import principal
    sys.exit(principal(sys.argv[sys.argv.index("--motor-voz")+1]))

if __name__ == "__main__" and "--ia-voz" in sys.argv:
    from periferic.ia_voz import principal
    principal(sys.argv[sys.argv.index("--ia-voz")+1])

if __name__ == "__main__" and "--analisar-disco" in sys.argv:
    from periferic.disco_processo import principal
    sys.exit(principal(sys.argv[sys.argv.index("--analisar-disco")+1], "--so-leitura" in sys.argv))

if __name__ == "__main__" and sys.platform == "win32" and "--simulado" not in sys.argv:
    from elevacao import ao_iniciar
    if ao_iniciar():
        sys.exit(0)

from PySide6.QtCore import QTimer
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QApplication

from contrato import BackendSimulado
from periferic import instalacao
from ui import motor_grafico, tema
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
        QMessageBox.warning(None, "Harkness", str(erro))
        sys.exit(1)
    app.setQuitOnLastWindowClosed(False)
    pasta = os.path.dirname(os.path.abspath(__file__))
    QFontDatabase.addApplicationFont(os.path.join(pasta, "fonts", "DMSans-Variable.ttf"))
    app.setFont(tema.fonte_base())
    instalacao.renovar_cache()
    backend, simulado = criar_backend("--simulado" in sys.argv)
    motor_grafico.escolher(gravar=not simulado)
    app.aboutToQuit.connect(motor_grafico.confirmar)
    janela = Janela(backend, simulado)
    app.setApplicationDisplayName(janela.nome_app)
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

    # Seis segundos com a janela viva bastam para confiar no motor escolhido.
    QTimer.singleShot(6000, lambda: motor_grafico.confirmar("abertura"))
    # O iniciador espera esta confirmação; sem ela, volta para a versão anterior.
    QTimer.singleShot(6000, instalacao.confirmar)
    QTimer.singleShot(30000, lambda: Thread(target=instalacao.limpar, daemon=True).start())
    signal.signal(signal.SIGINT, solicitar_saida)
    verificador = QTimer(janela)
    verificador.timeout.connect(instancia.verificar)
    verificador.timeout.connect(verificar_saida)
    verificador.start(200)
    if "--testar-exploder" in sys.argv and simulado:
        from PySide6.QtCore import Qt
        janela.setAttribute(Qt.WA_DontShowOnScreen)
        pagina=janela.pilha.currentWidget()
        janela.show()
        janela.abrir_exploder()
        def conferir_exploder():
            painel=janela.exploder
            # As páginas chegam uma a uma depois do pronto; o limite de 30 s abaixo encerra a espera.
            if painel.ativo and len(set(painel.paginas))<21:
                QTimer.singleShot(100,conferir_exploder)
                return
            if painel.ativo and len(set(painel.paginas))==21 and janela.ambientes.currentWidget()==painel:
                janela.voltar_perifericos()
                if janela.ambientes.currentIndex()==0 and janela.pilha.currentWidget()==pagina:
                    janela.sair()
                    return
            app.exit(2)
        janela.exploder.pronto.connect(lambda:QTimer.singleShot(600,conferir_exploder))
        QTimer.singleShot(30000,lambda:app.exit(3))
    else:
        janela.show()
        if "--aguardar-reinicio" not in sys.argv:
            QTimer.singleShot(0, janela.abertura)
        if "--exploder" in sys.argv:
            janela.abrir_exploder()
    if "--testar-instalacao" in sys.argv and simulado:
        def testar():
            if not janela.isVisible() or not janela.edicao.startswith(("Beta ","Estável ")):
                app.exit(1)
                return
            from ui.mouse3d import MODELOS, modelos_que_nao_abrem
            if not list(MODELOS.glob("*.glb")) or modelos_que_nao_abrem():
                app.exit(4)
                return
            janela.sair()
        QTimer.singleShot(1500, testar)
    codigo = app.exec()
    if not codigo:
        instalacao.confirmar()  # Fechado pela pessoa antes dos seis segundos.
    sys.exit(codigo)
