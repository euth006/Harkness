"""Abre o processo do áudio quando alguém precisa dele e conversa com ele por um canal local."""
import json
import sys
from pathlib import Path
from uuid import uuid4

from PySide6.QtCore import QObject, QProcess, Signal
from PySide6.QtNetwork import QLocalServer


class MotorVoz(QObject):
    """`teste` e `virtual` guardam o que cada um pede ao áudio; None desliga. Com os dois desligados, o processo sai."""
    teste = Signal(dict)
    virtual = Signal(dict)
    caiu = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.pedido = {"teste": None, "virtual": None}
        self.processo = self.servidor = self.canal = self.saindo = None

    def definir(self, **campos):
        self.pedido.update(campos)
        if not any(self.pedido.values()):
            self.saindo = self._largar() or self.saindo
        elif self.processo is None:
            self._abrir()
        elif self.canal:
            self._enviar()

    def _abrir(self):
        self._esperar()  # O anterior precisa soltar o microfone e o aparelho virtual.
        nome = f"harkness-voz-{uuid4().hex}"
        self.servidor = QLocalServer(self)
        self.servidor.setSocketOptions(QLocalServer.UserAccessOption)
        self.servidor.newConnection.connect(self._conectou)
        self.servidor.listen(nome)
        args = ["--motor-voz", nome]
        if not getattr(sys, "frozen", False):
            args.insert(0, str(Path(__file__).resolve().parents[1]/"main.py"))
        p = self.processo = QProcess(self)
        p.finished.connect(lambda *_: self._terminou(p))
        p.errorOccurred.connect(lambda *_: p.state() == QProcess.NotRunning and self._terminou(p))
        p.setProcessChannelMode(QProcess.ForwardedChannels)
        p.start(sys.executable, args)

    def _conectou(self):
        self.canal = self.servidor.nextPendingConnection()
        self.canal.readyRead.connect(self._ler)
        self.servidor.close()
        self._enviar()

    def _enviar(self):
        self.canal.write(json.dumps(self.pedido).encode()+b"\n")
        self.canal.flush()

    def _ler(self):
        while self.canal and self.canal.canReadLine():
            for rota, dados in json.loads(bytes(self.canal.readLine())).items():
                getattr(self, rota).emit(dados)

    def _terminou(self, p):
        p.deleteLater()
        if p is self.saindo:
            self.saindo = None
        if p is self.processo:  # Ninguém pediu para fechar.
            self._largar()
            self.pedido = {"teste": None, "virtual": None}
            self.caiu.emit()

    def _largar(self):
        p, canal, servidor = self.processo, self.canal, self.servidor
        self.processo = self.canal = self.servidor = None
        for item in (canal, servidor):
            if item:
                item.close()
                item.deleteLater()
        return p

    def _esperar(self):
        p, self.saindo = self.saindo, None
        if p and p.state() != QProcess.NotRunning and not p.waitForFinished(5000):
            p.kill()
            p.waitForFinished(1000)

    def fechar(self):
        """Fechar o canal já encerra o processo; ele solta o microfone e retira o aparelho antes de sair."""
        self.definir(teste=None, virtual=None)
        self._esperar()
