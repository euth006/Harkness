"""Compila o iniciador fixo do Harkness com o compilador C# que já vem no Windows.

Uso: python tools/preparar_iniciador.py [saida.exe]
"""
import os
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
FONTE = RAIZ/"native"/"Iniciador"/"Iniciador.cs"
ICONE = RAIZ/"interface"/"ui"/"OpenPeriferic.ico"
CSC = Path(os.environ.get("WINDIR", r"C:\Windows"))/"Microsoft.NET"/"Framework64"/"v4.0.30319"/"csc.exe"


def compilar(saida, fonte=FONTE, icone=ICONE):
    saida = Path(saida).resolve()
    saida.parent.mkdir(parents=True, exist_ok=True)
    args = [str(CSC), "/nologo", "/target:winexe", "/optimize+", "/platform:anycpu", "/codepage:65001",
            "/r:System.Windows.Forms.dll", f"/out:{saida}", *([f"/win32icon:{icone}"] if icone else []), str(fonte)]
    r = subprocess.run(args, capture_output=True, text=True, errors="replace", creationflags=subprocess.CREATE_NO_WINDOW)
    if r.returncode or not saida.is_file():
        raise RuntimeError("O iniciador não compilou:\n"+r.stdout+r.stderr)
    return saida


if __name__ == "__main__":
    print(compilar(sys.argv[1] if len(sys.argv) > 1 else RAIZ/"dist"/"Harkness.exe"))
