"""Microfones USB que o Windows mostra só como entrada de áudio, sem canal HID."""
import re

from contrato import Conexao, InfoDispositivo
from . import audio, base
from .dispositivos import classificar

VIRTUAL = "1209:0001"  # Harkness Microphone. Código reservado a testes: trocar antes de publicar.


def produto(entrada):
    """O Windows escreve "Microfone (2- Nome do aparelho)"."""
    m = re.search(r"\((?:\d+- )?(.+)\)$", entrada)
    return m[1].strip() if m else entrada


def do_windows(conhecidos):
    """Só entram modelos do cadastro. As outras entradas continuam na lista com o nome do Windows."""
    try:
        entradas = audio.listar(1)
    except OSError:
        return []
    vistos = {i.vid_pid for i in conhecidos}
    infos = []
    for e in entradas:
        d = base.registro(e.usb) if e.usb and e.usb not in vistos else None
        if not d or d["tipo"] != "microfone":
            continue
        nome = produto(e.nome)
        info = InfoDispositivo(e.usb, "", nome, "microfone", *(int(n, 16) for n in e.usb.split(":")), False,
                               Conexao.COM_FIO, e.container_id)
        classificar(info, [{"product_string": nome}])
        if info.criterio.startswith("VID/PID"):
            vistos.add(e.usb)
            infos.append(info)
    return infos
