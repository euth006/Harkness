"""Compila o Harkness Espelho, o receptor próprio do iPhone, com o compilador C++ da Microsoft.

Uso: python tools/preparar_espelho.py [saida.exe]
"""
import os
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
FONTE = RAIZ/"native"/"Espelho"
TERCEIROS = FONTE/"terceiros"
FFMPEG = ("avcodec-63", "avutil-61")
_AIRPLAY = TERCEIROS/"airplay"
INCLUDES = [f"/I{p}" for p in (_AIRPLAY/"lib"/"ed25519", TERCEIROS/"ffmpeg"/"include", _AIRPLAY/"lib", _AIRPLAY/"lib"/"crypto",
                               _AIRPLAY/"lib"/"curve25519", _AIRPLAY/"lib"/"playfair", _AIRPLAY/"include")]
DEFINICOES = ["/DWIN32", "/D_CRT_SECURE_NO_WARNINGS", "/DNDEBUG", "/D_LIB", "/DTARGET_OS_WIN32"]
SCRCPY = RAIZ/"interface"/"runtime"/"scrcpy"
SAIDA = RAIZ/"interface"/"runtime"/"espelho"/"Harkness.Espelho.exe"
OBJETOS = RAIZ/"build"/"espelho"
BIBLIOTECAS = ["ws2_32.lib", "dnsapi.lib", "iphlpapi.lib", "user32.lib", "gdi32.lib", "advapi32.lib", "d3d11.lib", "dxgi.lib", "dxguid.lib", "d3dcompiler.lib", "dwmapi.lib", "ole32.lib",
               "oleaut32.lib", "shell32.lib", "crypt32.lib", "bcrypt.lib", "winmm.lib", "windowscodecs.lib", "delayimp.lib",
               "legacy_stdio_definitions.lib", "uuid.lib"]
OCULTO = getattr(subprocess, "CREATE_NO_WINDOW", 0)


@lru_cache(1)
def compilador():
    """O vcvars64.bat do Visual Studio ou do Build Tools mais novo, ou None."""
    vswhere = Path(os.environ.get("ProgramFiles(x86)", ""))/"Microsoft Visual Studio"/"Installer"/"vswhere.exe"
    if not vswhere.is_file():
        return None
    r = subprocess.run([str(vswhere), "-latest", "-products", "*", "-property", "installationPath", "-utf8",
                        "-requires", "Microsoft.VisualStudio.Component.VC.Tools.x86.x64"],
                       capture_output=True, encoding="utf8", errors="replace", creationflags=OCULTO)
    bat = Path(r.stdout.strip() or "?")/"VC"/"Auxiliary"/"Build"/"vcvars64.bat"
    return bat if bat.is_file() else None


def _rodar(comandos, pasta):
    """Roda os comandos no ambiente do compilador; o primeiro que falhar para tudo."""
    linha = " && ".join(subprocess.list2cmdline(map(str, c)) for c in comandos)
    r = subprocess.run(f'cmd /d /s /c "set VSCMD_SKIP_SENDTELEMETRY=1&& "{compilador()}" >nul 2>nul && {linha}"',
                       capture_output=True, text=True, errors="replace", cwd=pasta, creationflags=OCULTO)
    if r.returncode:
        raise RuntimeError("O Espelho não compilou:\n"+r.stdout+r.stderr)


def _recentes(alvo, *pastas):
    """O alvo existe e é mais novo que todas as fontes."""
    return alvo.is_file() and all(f.stat().st_mtime <= alvo.stat().st_mtime
                                  for p in pastas for f in ([p] if p.is_file() else p.rglob("*")) if f.is_file())


def protocolo(pasta):
    """airplay.lib e as pontes para o FFmpeg que o Harkness já leva com o scrcpy."""
    pasta = Path(pasta).resolve()
    lib = pasta/"airplay.lib"
    if _recentes(lib, TERCEIROS, Path(__file__)):
        return lib
    objetos = pasta/"airplay"
    objetos.mkdir(parents=True, exist_ok=True)
    fontes = [TERCEIROS/"airplay"/"compat.c", *sorted(p for p in (TERCEIROS/"airplay"/"lib").rglob("*") if p.suffix in (".c", ".cpp"))]
    lista = pasta/"airplay.rsp"
    lista.write_text("\n".join(f'"{f}"' for f in fontes), encoding="utf8")
    _rodar([["cl", "/nologo", "/c", "/MP", "/O2", "/MT", "/W0", "/utf-8", "/EHsc", *DEFINICOES, *INCLUDES,
             f"/Fo{objetos}\\", f"@{lista}"],
            *(["lib", "/nologo", "/machine:x64", f"/def:{TERCEIROS/'ffmpeg'/n}.def", f"/out:{pasta/n}.lib"]
              for n in FFMPEG),
            ["lib", "/nologo", f"/out:{lib}", objetos/"*.obj"]], pasta)
    return lib


def _cl(saida, fontes, bibliotecas, *opcoes):
    saida = Path(saida).resolve()
    saida.parent.mkdir(parents=True, exist_ok=True)
    _rodar([["cl", "/nologo", "/MP", "/std:c++20", "/EHsc", "/utf-8", "/O2", "/MT", "/W4", "/DUNICODE", *opcoes,
             f"/Fo{saida.parent}\\", f"/Fe{saida}", *fontes, *bibliotecas]], saida.parent)
    return saida


def compilar_teste(nome, saida):
    """Uma peça sozinha, com o programa de teste dela."""
    return _cl(saida, [FONTE/f"{nome}.cpp", FONTE/"testes"/f"{nome}_teste.cpp"], ["dnsapi.lib", "ws2_32.lib", "user32.lib"])


def dlls():
    """A pasta com o FFmpeg do scrcpy, que o Espelho usa, ou None."""
    return SCRCPY if all((SCRCPY/f"{n}.dll").is_file() for n in FFMPEG) else None


def compilar(saida=SAIDA):
    """O programa inteiro. Sem mudança nas fontes, reaproveita o que já está pronto."""
    saida = Path(saida).resolve()
    if _recentes(saida, FONTE, Path(__file__)):
        return saida
    lib = protocolo(OBJETOS)
    objetos = OBJETOS/"programa"
    objetos.mkdir(parents=True, exist_ok=True)
    saida.parent.mkdir(parents=True, exist_ok=True)
    recursos = objetos/"espelho.res"
    novo = objetos/saida.name
    _rodar([["rc", "/nologo", f"/I{FONTE}", f"/fo{recursos}", FONTE/"espelho.rc"],
            ["cl", "/nologo", "/MP", "/std:c++20", "/EHsc", "/utf-8", "/O2", "/MT", "/W4", "/external:W0", f"/external:I{TERCEIROS}",
             "/DUNICODE", "/D_UNICODE", "/DNOMINMAX", "/DWIN32_LEAN_AND_MEAN", *DEFINICOES, *INCLUDES, f"/Fo{objetos}\\", f"/Fe{novo}",
             *sorted(FONTE.glob("*.cpp")), recursos, lib, *(OBJETOS/f"{n}.lib" for n in FFMPEG), *BIBLIOTECAS,
             "/link", "/SUBSYSTEM:WINDOWS", "/ENTRY:wmainCRTStartup", "/MANIFEST:NO", "/DELAYLOAD:avcodec-63.dll",
             "/DELAYLOAD:avutil-61.dll", "/GUARD:CF"]], objetos)
    os.replace(novo, saida)
    return saida


def compilar_emissor(saida=None):
    """O iPhone falso dos testes. Não vai no aplicativo."""
    saida = Path(saida or OBJETOS/"emissor"/"emissor.exe").resolve()
    if _recentes(saida, FONTE/"testes", TERCEIROS, Path(__file__)):
        return saida
    lib = protocolo(OBJETOS)
    testes = FONTE/"testes"
    return _cl(saida, [testes/"emissor_teste.cpp", *sorted((testes/"emissor").glob("*.c")), lib,
                       *(OBJETOS/f"{n}.lib" for n in FFMPEG)], BIBLIOTECAS, *DEFINICOES, *INCLUDES)


if __name__ == "__main__":
    print(compilar(sys.argv[1] if len(sys.argv) > 1 else SAIDA))
