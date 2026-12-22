"""Integração opcional com o iPhoneMirror de 64 bits já instalado no Windows."""
from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import psutil

PASTA=Path(os.environ.get("ProgramW6432","C:/Program Files"))/"iPhoneMirror"
CORE=PASTA/"iPhoneMirror.Core.dll"
AUXILIAR=PASTA/"iPhoneMirror.UsbConfigurationSwitch.exe"
HOST=PASTA/"Wireless"/"iPhoneMirror.WirelessHost.exe"
UX_HOST=HOST.parent/"UxPlay"/"iPhoneMirror.UxPlayHost.exe"
# Pares aceitos por im_wireless_receiver_start_ex na API 18.
# As capacidades de tela são negociadas; não são a dimensão do quadro recebido.
PERFIS_AIRPLAY=((960,540,30),(1280,720,30),(1920,1080,60),(2880,2880,60),(5120,2880,60))
# Plugins GStreamer do UxPlay independente. O modo automático delega a
# escolha ao decodebin; o runtime integrado tem sua própria saída de vídeo.
PLUGINS_UXPLAY={
    0:(),
    1:("-vd","d3d11h264dec","-vs","d3d11videosink"),
    2:("-vd","avdec_h264"),
}
COMPILADOR=Path(os.environ.get("SystemRoot","C:/Windows"))/"Microsoft.NET/Framework64/v4.0.30319/csc.exe"
FONTE=Path(__file__).with_name("AppleCapture.cs")


def disponivel(usb,uxplay=False):
    if usb:
        extras=(AUXILIAR,PASTA/"libusb0.dll",PASTA/"libusb-1.0.dll")
    elif uxplay:
        extras=(UX_HOST,UX_HOST.parent/"uxplay.exe")
    else:
        extras=(HOST,)
    return all(p.is_file() for p in (CORE,COMPILADOR,FONTE,*extras))


def diagnosticar():
    temp,exe=preparar(True)
    with temp:
        r=subprocess.run([str(exe),"probe","0"],cwd=exe.parent,capture_output=True,
                         timeout=15,creationflags=subprocess.CREATE_NO_WINDOW)
        return r.stdout.decode("utf8",errors="replace").strip()[:320] or "Diagnóstico indisponível."


def diagnosticar_airplay():
    """Verifica dependências e conflitos locais sem anunciar um receptor na rede."""
    resultado=[]
    try:
        ocupadas={c.laddr.port for c in psutil.net_connections(kind="tcp")
                  if c.status==psutil.CONN_LISTEN}
    except (psutil.Error,OSError):
        ocupadas=None
    for nome,host,portas in (("Padrão",HOST,(5001,7001,7100)),
                             ("UxPlay integrado",UX_HOST,(7000,7001,7100))):
        if not disponivel(False,uxplay=host==UX_HOST):
            resultado.append(f"{nome}: componente ausente.")
            continue
        try:
            r=subprocess.run([str(host),"--check-runtime"],cwd=host.parent,
                             stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                             timeout=8,creationflags=subprocess.CREATE_NO_WINDOW)
            estado="componentes OK" if r.returncode==0 else f"falha no componente ({r.returncode})"
        except (OSError,subprocess.TimeoutExpired):
            estado="não respondeu ao teste"
        if ocupadas is None:
            estado+="; portas não verificadas"
        else:
            conflito=", ".join(str(p) for p in portas if p in ocupadas)
            estado+="; TCP em uso: "+conflito if conflito else "; sem conflito TCP detectado"
        resultado.append(f"{nome}: {estado}.")
    if ocupadas and 5001 in ocupadas:
        resultado.append("O receptor padrão tentará uma porta livre de 5002 a 5010 se a versão permitir.")
    if ocupadas and ocupadas.intersection((7000,7001,7100)):
        resultado.append("Feche outras capturas antes de iniciar.")
    return "\n".join(resultado)


def preparar(usb,uxplay=False):
    if not disponivel(usb,uxplay):
        raise OSError("Verifique a instalação do receptor de vídeo com API 18 x64 e do .NET Framework 4.")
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
