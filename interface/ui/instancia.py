"""Uma janela e um ícone por usuário e sessão do Windows."""
import os
import sys
from hashlib import sha256
from pathlib import Path
from time import monotonic, sleep

from PySide6.QtCore import QDir, QLockFile, QObject, Signal


def nome_local():
    sessao = 0
    if sys.platform == "win32":
        import ctypes
        numero = ctypes.c_ulong()
        if ctypes.windll.kernel32.ProcessIdToSessionId(os.getpid(), ctypes.byref(numero)):
            sessao = numero.value
    usuario = sha256(QDir.homePath().casefold().encode()).hexdigest()[:16]
    canal = "Desktop" if getattr(sys,"frozen",False) else "Preview"
    return f"OpenPeriferic-{canal}-{usuario}-{sessao}"


class Instancia(QObject):
    abrir = Signal()

    def __init__(self, nome=None):
        super().__init__()
        self.nome = nome or nome_local()
        self.trava = QLockFile(QDir.temp().filePath(self.nome + ".lock"))
        # Não expirar a trava de uma janela que ficou dias na bandeja.
        self.trava.setStaleLockTime(0)
        self.pedido = Path(QDir.temp().filePath(self.nome + ".abrir"))

    def iniciar(self, reinicio=False):
        # A nova Beta espera a anterior liberar os periféricos antes de assumir.
        limite = monotonic() + (20 if reinicio else 0)
        while not self.trava.tryLock(0):
            if self.trava.error() != QLockFile.LockFailedError:
                raise OSError("Sessão do OpenPeriferic indisponível.")
            if monotonic() >= limite:
                # O arquivo vazio representa apenas um pedido de ativação.
                # Vários cliques simultâneos são agrupados em um único pedido.
                try:
                    self.pedido.touch(exist_ok=False)
                except FileExistsError:
                    pass
                return False
            sleep(0.1)
        return True

    def verificar(self):
        if self.trava.isLocked() and self.pedido.exists():
            try:
                self.pedido.unlink()
            except OSError:
                return
            self.abrir.emit()

    def fechar(self):
        if self.trava.isLocked():
            self.trava.unlock()
