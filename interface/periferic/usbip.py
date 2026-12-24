"""Conversa com o usbip-win2, o driver assinado que liga um aparelho USB virtual ao Windows."""
import os
import re
import subprocess
from pathlib import Path

SITE = "https://github.com/vadimgrn/usbip-win2/releases/tag/v.0.9.8.1"
TESTADAS = {"0.9.8.1"}


def programa():
    base = os.environ.get("ProgramW6432") or os.environ.get("ProgramFiles") or ""
    exe = Path(base)/"USBip"/"usbip.exe"
    return str(exe) if base and exe.is_file() else None


def executar(args, **k):
    return subprocess.run(args, capture_output=True, text=True, errors="replace", timeout=25,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), **k)


def situacao(exe, executar=executar):
    """(pode usar, versão encontrada). Versões não testadas ficam de fora: um erro no driver derruba o Windows."""
    if not exe:
        return False, ""
    try:
        r = executar([exe, "--version"])
    except (OSError, subprocess.SubprocessError):
        return False, ""
    m = re.search(r"\d+(?:\.\d+)+", r.stdout)
    versao = m[0] if m else ""
    return versao in TESTADAS, versao


def ligar(exe, porta, executar=executar):
    """Devolve o número da porta USB usada."""
    # O modo padrão da 0.9.8.1 pode causar tela azul (vadimgrn/usbip-win2, issue 209).
    try:
        r = executar([exe, "--tcp-port", str(porta), "attach", "-r", "127.0.0.1", "-b", "1-1",
                      "--terse", "--once", "--receive-mode", "low-latency"])
    except subprocess.SubprocessError as erro:
        raise OSError("O driver USB virtual não respondeu.") from erro
    m = re.search(r"\d+", r.stdout)
    if r.returncode or not m:
        raise OSError("O driver USB virtual recusou o microfone.")
    return m[0]


def desligar(exe, entrada, executar=executar):
    try:
        executar([exe, "detach", "-p", entrada])
    except (OSError, subprocess.SubprocessError):
        pass  # Fechar o servidor também remove o aparelho.
