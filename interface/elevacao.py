"""Administrador opcional. A pessoa decide, e negar nunca impede o aplicativo de abrir."""
import ctypes
import subprocess
import sys
from pathlib import Path

CHAVE = "administrador"
REPASSAR = ("--aguardar-reinicio", "--exploder")


def configuracoes():
    from PySide6.QtCore import QSettings
    return QSettings("OpenPeriferic", "OpenPeriferic")


def sempre():
    return str(configuracoes().value(CHAVE, "false")).lower() == "true"


def definir_sempre(ligado):
    configuracoes().setValue(CHAVE, bool(ligado))


def elevado():
    return sys.platform == "win32" and bool(ctypes.windll.shell32.IsUserAnAdmin())


def pedir(*extras):
    """Abre outra janela do Harkness como administrador. False se a pessoa negar ou o Windows recusar."""
    executar = ctypes.windll.shell32.ShellExecuteW
    executar.restype = ctypes.c_void_p
    executar.argtypes = [ctypes.c_void_p]+[ctypes.c_wchar_p]*4+[ctypes.c_int]
    exe, principal = Path(sys.executable).resolve(), Path(__file__).resolve().with_name("main.py")
    empacotado = getattr(sys, "frozen", False)
    args = [*([] if empacotado else [str(principal)]), *extras, "--elevacao-solicitada"]
    pasta = exe.parent if empacotado else principal.parent
    return (executar(None, "runas", str(exe), subprocess.list2cmdline(args), str(pasta), 1) or 0) > 32


def ao_iniciar():
    """True quando outra janela, já elevada, assume no lugar desta."""
    if "--elevacao-solicitada" in sys.argv or elevado() or not sempre():
        return False
    return pedir(*(a for a in REPASSAR if a in sys.argv))
