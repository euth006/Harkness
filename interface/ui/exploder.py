"""Superfície nativa do Exploder, controlada pelo ciclo de vida do Qt."""
import os
from pathlib import Path
from PySide6.QtCore import QProcess, QTimer, Qt, Signal
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QMessageBox
from . import movimento, tema, vidro

MOTOR=Path(__file__).resolve().parents[1]/"runtime/exploder-v8/OpenPeriferic.Exploder.exe"

def paleta():
    return ",".join((tema.INK0,tema.INK1,tema.PAINEL,tema.SOLID2,tema.TEXT1,
                     tema.TEXT2,tema.TEXT3,tema.misturar(tema.INK1,tema.TEXT1,.14),
                     tema.misturar(tema.INK1,tema.TEXT1,.28),tema.INK0,tema.ACCENT,tema.ON_ACCENT))

class Exploder(QWidget):
    voltar=Signal()
    indisponivel=Signal()
    terminou=Signal()
    pronto=Signal()
    rgb=Signal(bool)
    pagina_mudou=Signal(str)

    def __init__(self,simulado=False):
        super().__init__()
        self.simulado=simulado
        self.cores=None
        self.ativo=False
        self.saindo=False
        self.erro=""
        self.paginas=[]
        self.pagina="PageDash"
        self.motor=QProcess(self)
        self.motor.readyReadStandardOutput.connect(self.receber)
        self.motor.readyReadStandardError.connect(self.diagnostico)
        self.motor.finished.connect(self.fim)
        self.motor.errorOccurred.connect(self.falha)
        self.ajustar=QTimer(self,interval=40,singleShot=True)
        self.ajustar.timeout.connect(self.acomodar)
        self.espera=QTimer(self,interval=30000,singleShot=True)
        self.espera.timeout.connect(self.demora)
        v=QVBoxLayout(self)
        v.setContentsMargins(0,0,0,0)
        self.aviso=QWidget()
        h=QHBoxLayout(self.aviso)
        self.status=QLabel("Carregando Exploder…")
        self.status.setWordWrap(True)
        h.addWidget(self.status,1)
        for texto,fn in [("Tentar novamente",self.iniciar),
                         ("⇄  Periferic",self.voltar.emit)]:
            b=QPushButton(texto,objectName="btn")
            b.clicked.connect(lambda checked=False,f=fn:f())
            h.addWidget(b)
        v.addWidget(self.aviso)
        self.area=QWidget()
        self.area.setAttribute(Qt.WA_DontCreateNativeAncestors)
        self.area.setAttribute(Qt.WA_NativeWindow)
        self.area.setAttribute(Qt.WA_NoSystemBackground)
        v.addWidget(self.area,1)

    def iniciar(self):
        if self.motor.state()!=QProcess.NotRunning:
            return
        if not MOTOR.is_file():
            self.status.setText("Componente Exploder ausente. Na versão de desenvolvimento, execute python tools/preparar_exploder.py.")
            self.indisponivel.emit()
            return
        self.paginas.clear()
        self.erro=""
        self.status.setText("Verificando páginas…" if self.simulado else "Carregando o painel Exploder…")
        self.motor.setWorkingDirectory(str(MOTOR.parent))
        self.cores=paleta()
        args=[str(int(self.area.winId())),str(os.getpid()),self.cores]
        if self.simulado:
            args.append("--verify")
        self.motor.start(str(MOTOR),args)
        self.espera.start()

    def enviar(self,cmd):
        if self.motor.state()==QProcess.Running:
            self.motor.write((cmd+"\n").encode("utf8"))

    def navegar(self,pagina):
        self.pagina=pagina
        self.pagina_mudou.emit(pagina)
        self.enviar("nav "+pagina)

    def iluminar(self):
        """Conta ao painel onde ele está na janela, para a luz de trás continuar sem emenda."""
        j=self.window()
        onde,k=self.area.mapTo(j,self.area.rect().topLeft()),self.devicePixelRatioF()
        n=[round(v*k) for v in (onde.x(),onde.y(),j.width(),j.height())]
        self.enviar("luz "+" ".join(map(str,[*n,int(vidro.ligado()),int(movimento.permitido(self))])))

    def acomodar(self):
        self.enviar("resize")
        self.iluminar()

    def showEvent(self,e):
        super().showEvent(e)
        if self.ativo:
            self.ativar_painel()

    def ativar_painel(self):
        cores=paleta()
        if self.cores!=cores:
            self.cores=cores
            self.enviar("palette "+cores)
        self.iluminar()
        self.enviar("show")

    def hideEvent(self,e):
        self.enviar("hide")
        super().hideEvent(e)

    def resizeEvent(self,e):
        super().resizeEvent(e)
        if self.ativo and self.isVisible():
            self.ajustar.start()

    def receber(self):
        while self.motor.canReadLine():
            msg=bytes(self.motor.readLine()).decode("utf8","replace").strip()
            if msg.startswith("READY "):
                self.ativo=True
                self.espera.stop()
                self.aviso.hide()
                # A tela de espera já pode estar aberta após uma inicialização lenta.
                if self.isVisible():
                    self.ativar_painel()
                self.pronto.emit()
                if not self.isVisible():
                    self.enviar("hide")
            elif msg.startswith("PAGE "):
                self.paginas.append(msg[5:])
            elif msg.startswith("NAV "):
                self.pagina=msg[4:]
                self.pagina_mudou.emit(self.pagina)
            elif msg=="BACK":
                self.voltar.emit()
            elif msg in ("RGB ON","RGB OFF"):
                self.rgb.emit(msg=="RGB ON")
            elif msg=="BUSY":
                if QMessageBox.question(self.window(),"Encerrar Exploder",
                    "Há uma sessão ativa. Deseja interrompê-la e sair do Harkness?",
                    QMessageBox.Yes|QMessageBox.No,QMessageBox.No)==QMessageBox.Yes:
                    self.enviar("exit")
                else:
                    self.saindo=False

    def diagnostico(self):
        self.erro=(self.erro+bytes(self.motor.readAllStandardError()).decode("utf8","replace"))[-3000:]

    def demora(self):
        self.aviso.show()
        if not self.saindo:
            self.indisponivel.emit()
        self.status.setText("O painel ainda está carregando. Você pode voltar aos periféricos.")

    def falha(self,tipo):
        if tipo==QProcess.FailedToStart:
            self.fim()

    def fim(self,*args):
        self.espera.stop()
        self.rgb.emit(False)
        self.ativo=False
        self.aviso.show()
        if not self.saindo:
            self.indisponivel.emit()
        self.status.setText("O módulo Exploder encerrou. Verifique a instalação ou tente novamente.")
        if self.saindo:
            self.saindo=False
            self.terminou.emit()

    def encerrar(self):
        if self.motor.state()==QProcess.NotRunning:
            return True
        if not self.saindo:
            self.saindo=True
            if self.motor.state()==QProcess.Starting:
                self.motor.started.connect(lambda:self.enviar("quit"),Qt.SingleShotConnection)
            else:
                self.enviar("quit")
        return False

