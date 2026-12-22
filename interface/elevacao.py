"""Inicialização normal com consentimento do Windows, antes de criar a interface."""
import ctypes
import subprocess
import sys
from pathlib import Path


def solicitar(entrada):
    shell = ctypes.windll.shell32
    if shell.IsUserAnAdmin():
        return False
    if "--elevacao-solicitada" in sys.argv:
        raise SystemExit("O Windows não concedeu privilégios administrativos.")
    exe = Path(sys.executable).resolve()
    args = [] if getattr(sys, "frozen", False) else [str(Path(entrada).resolve())]
    if "--aguardar-reinicio" in sys.argv:
        args.append("--aguardar-reinicio")
    args.append("--elevacao-solicitada")
    executar = shell.ShellExecuteW
    executar.restype = ctypes.c_void_p
    executar.argtypes = [ctypes.c_void_p] + [ctypes.c_wchar_p]*4 + [ctypes.c_int]
    pasta = exe.parent if getattr(sys, "frozen", False) else Path(entrada).resolve().parent
    resultado = executar(None, "runas", str(exe), subprocess.list2cmdline(args), str(pasta), 1)
    if not resultado or resultado <= 32:
        if resultado != 5:
            ctypes.windll.user32.MessageBoxW(None, "Não foi possível iniciar como administrador.",
                                            "Harkness", 16)
        raise SystemExit(1)
    return True
