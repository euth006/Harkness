"""Recepção do iPhone: o Harkness Espelho (AirPlay próprio) e, enquanto ele não cobre tudo, o iPhoneMirror já instalado."""
from pathlib import Path
import ctypes
import os
import re
import shutil
import subprocess
import tempfile
import winreg
import _winapi
import psutil

PASTA=Path(os.environ.get("ProgramW6432","C:/Program Files"))/"iPhoneMirror"
CORE=PASTA/"iPhoneMirror.Core.dll"
AUXILIAR=PASTA/"iPhoneMirror.UsbConfigurationSwitch.exe"
HOST=PASTA/"Wireless"/"iPhoneMirror.WirelessHost.exe"
UX_HOST=HOST.parent/"UxPlay"/"iPhoneMirror.UxPlayHost.exe"
# Pares aceitos por im_wireless_receiver_start_ex na API 18.
# As capacidades de tela são negociadas; não são a dimensão do quadro recebido.
PERFIS_AIRPLAY=((960,540,30),(1280,720,30),(1920,1080,60),(2880,2880,60),(5120,2880,60))
ESPELHO=Path(__file__).resolve().parents[1]/"runtime"/"espelho"/"Harkness.Espelho.exe"
# O receptor próprio pede a resolução e os FPS em separado. O iPhone decide o que envia.
# A área é quadrada para o iPhone em pé não ficar limitado pela altura de uma tela deitada.
RESOLUCOES_ESPELHO=((1280,1280,"720p"),(1920,1920,"1080p"),(2880,2880,"Alta"),(5120,2880,"Máxima"))
FPS_ESPELHO=("30","60","120")
# iPhones com tela ProMotion, pelo identificador que o aparelho informa ao conectar.
PROMOTION={"14,2":"13 Pro","14,3":"13 Pro Max","15,2":"14 Pro","15,3":"14 Pro Max","16,1":"15 Pro","16,2":"15 Pro Max",
           "17,1":"16 Pro","17,2":"16 Pro Max","18,1":"17 Pro","18,2":"17 Pro Max","18,3":"17","18,4":"Air"}
# Plugins GStreamer do UxPlay independente. O modo automático delega a
# escolha ao decodebin; o runtime integrado tem sua própria saída de vídeo.
PLUGINS_UXPLAY={
    0:(),
    1:("-vd","d3d11h264dec","-vs","d3d11videosink"),
    2:("-vd","avdec_h264"),
}
COMPILADOR=Path(os.environ.get("SystemRoot","C:/Windows"))/"Microsoft.NET/Framework64/v4.0.30319/csc.exe"
FONTE=Path(__file__).with_name("AppleCapture.cs")


def proprio():
    """O receptor próprio, se veio com esta instalação."""
    return ESPELHO if ESPELHO.is_file() and (ESPELHO.parents[1]/"scrcpy"/"avcodec-63.dll").is_file() else None


def modelo(identificador):
    """(nome, tela de 120 Hz?). None quando o modelo é mais novo que esta lista."""
    m=re.fullmatch(r"iPhone((\d+),\d+)",identificador)
    if m and m[1] in PROMOTION:
        return "iPhone "+PROMOTION[m[1]],True
    return "iPhone",False if m and int(m[2])<=18 else None


def filtro_instalado():
    """O filtro libusb0 está em algum iPhone já ligado neste PC? Lê só o registro."""
    raiz=r"SYSTEM\CurrentControlSet\Enum\USB"
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,raiz) as usb:
            for modelo_usb in (winreg.EnumKey(usb,i) for i in range(winreg.QueryInfoKey(usb)[0])):
                if not modelo_usb.upper().startswith("VID_05AC&PID_12") or "&MI_" in modelo_usb.upper():
                    continue
                with winreg.OpenKey(usb,modelo_usb) as pasta:
                    for serie in (winreg.EnumKey(pasta,i) for i in range(winreg.QueryInfoKey(pasta)[0])):
                        with winreg.OpenKey(pasta,serie) as aparelho:
                            try:
                                if "libusb0" in [f.lower() for f in winreg.QueryValueEx(aparelho,"UpperFilters")[0]]:
                                    return True
                            except FileNotFoundError:
                                continue
    except OSError:
        pass
    return False


def driver_trocado():
    """O iPhone ligado está com o libusb-win32 no lugar do driver da Apple? Lê só o registro, sem falar com o aparelho."""
    raiz=r"SYSTEM\CurrentControlSet\Enum\USB"
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,raiz) as usb:
            for modelo_usb in (winreg.EnumKey(usb,i) for i in range(winreg.QueryInfoKey(usb)[0])):
                if not modelo_usb.upper().startswith("VID_05AC&PID_12") or "&MI_" in modelo_usb.upper():
                    continue
                with winreg.OpenKey(usb,modelo_usb) as pasta:
                    for serie in (winreg.EnumKey(pasta,i) for i in range(winreg.QueryInfoKey(pasta)[0])):
                        with winreg.OpenKey(pasta,serie) as aparelho:
                            try:
                                servico=winreg.QueryValueEx(aparelho,"Service")[0]
                            except FileNotFoundError:
                                continue
                        ligado=ctypes.windll.cfgmgr32.CM_Locate_DevNodeW(ctypes.byref(ctypes.c_ulong()),f"USB\\{modelo_usb}\\{serie}",0)==0
                        if ligado and servico.lower() in ("libusb0","libusbk","winusb"):
                            return True
    except OSError:
        pass
    return False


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
    resultado=["Harkness: "+("pronto." if proprio() else "componente ausente.")]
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


def preparar(usb,uxplay=False,harkness=False):
    if harkness:
        return tempfile.TemporaryDirectory(prefix="OpenPeriferic-Apple-",ignore_cleanup_errors=True),proprio()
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
            # O modo USB • AirPlay lê a orientação por tools/iUsbBridge.exe, ao lado do adaptador.
            # A junção evita copiar 207 MB; a limpeza remove só a junção.
            if (PASTA/"tools"/"iUsbBridge.exe").is_file():
                _winapi.CreateJunction(str(PASTA/"tools"),str(pasta/"tools"))
        return temp,exe
    except Exception:
        temp.cleanup()
        raise
