"""Integração opcional com o iPhoneMirror de 64 bits já instalado no Windows."""
from pathlib import Path
import os
import shutil
import subprocess
import tempfile

PASTA=Path(os.environ.get("ProgramW6432","C:/Program Files"))/"iPhoneMirror"
CORE=PASTA/"iPhoneMirror.Core.dll"
AUXILIAR=PASTA/"iPhoneMirror.UsbConfigurationSwitch.exe"
HOST=PASTA/"Wireless"/"iPhoneMirror.WirelessHost.exe"
COMPILADOR=Path(os.environ.get("SystemRoot","C:/Windows"))/"Microsoft.NET/Framework64/v4.0.30319/csc.exe"
FONTE=Path(__file__).with_name("AppleCapture.cs")


def disponivel(usb):
    extras=(AUXILIAR,PASTA/"libusb0.dll",PASTA/"libusb-1.0.dll") if usb else (HOST,)
    return all(p.is_file() for p in (CORE,COMPILADOR,FONTE,*extras))


def diagnosticar():
    temp,exe=preparar(True)
    with temp:
        r=subprocess.run([str(exe),"probe","0"],cwd=exe.parent,capture_output=True,
                         timeout=15,creationflags=subprocess.CREATE_NO_WINDOW)
        return r.stdout.decode("utf8",errors="replace").strip()[:320] or "Diagnóstico indisponível."


def preparar(usb):
    if not disponivel(usb):
        raise OSError("Verifique a instalação do Mirract / iPhoneMirror com API 18 x64 e do .NET Framework 4.")
    temp=tempfile.TemporaryDirectory(prefix="OpenPeriferic-Apple-",ignore_cleanup_errors=True)
    pasta=Path(temp.name)
    try:
        exe=pasta/"AppleCapture.exe"
        r=subprocess.run([str(COMPILADOR),"/nologo","/platform:x64","/target:exe",
            "/codepage:65001","/optimize+","/out:"+str(exe),str(FONTE)],
            cwd=pasta,capture_output=True,timeout=25,creationflags=subprocess.CREATE_NO_WINDOW)
        if r.returncode:
            raise OSError(r.stdout.decode(errors="replace")[:360])
        if usb:
            for nome in (AUXILIAR.name,"libusb0.dll","libusb-1.0.dll"):
                shutil.copyfile(PASTA/nome,pasta/nome)
        return temp,exe
    except Exception:
        temp.cleanup()
        raise
