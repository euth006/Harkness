"""Abre o processo que lê o disco e conversa com ele por um canal local, como o do áudio."""
import json
import sys
from pathlib import Path
from uuid import uuid4

from PySide6.QtCore import QObject, QProcess, Signal
from PySide6.QtNetwork import QLocalServer


class Analisador(QObject):
    recebido = Signal(dict)
    caiu = Signal()

    def __init__(self, so_leitura=False, parent=None):
        super().__init__(parent)
        self.so_leitura, self.processo, self.servidor, self.canal, self.fila = so_leitura, None, None, None, []

    def pedir(self, pedido):
        self.fila.append(json.dumps(pedido).encode()+b"\n")
        if self.processo is None:
            self._abrir()
        self._enviar()

    def _abrir(self):
        nome = f"harkness-disco-{uuid4().hex}"
        self.servidor = QLocalServer(self)
        self.servidor.setSocketOptions(QLocalServer.UserAccessOption)
        self.servidor.newConnection.connect(self._conectou)
        self.servidor.listen(nome)
        args = ["--analisar-disco", nome]
        if self.so_leitura:
            args.append("--so-leitura")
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
        if self.canal:
            for linha in self.fila:
                self.canal.write(linha)
            self.fila.clear()
            self.canal.flush()

    def _ler(self):
        while self.canal and self.canal.canReadLine():
            self.recebido.emit(json.loads(bytes(self.canal.readLine())))

    def _terminou(self, p):
        p.deleteLater()
        if p is self.processo:
            self._largar()
            self.caiu.emit()

    def _largar(self):
        p, canal, servidor = self.processo, self.canal, self.servidor
        self.processo = self.canal = self.servidor = None
        self.fila.clear()
        for item in (canal, servidor):
            if item:
                item.close()
                item.deleteLater()
        return p

    def fechar(self):
        """Fechar o canal encerra o processo."""
        p = self._largar()
        if p and p.state() != QProcess.NotRunning and not p.waitForFinished(3000):
            p.kill()
            p.waitForFinished(1000)
