"""Consulta os recursos padronizados de bateria sem comandos proprietários."""
from .. import bateria_windows
from . import teclado

TIPOS = {"teclado", "mouse", "headset"}


def consultar(hid, info, itens, estado):
    if info.tipo == "teclado":
        teclado.consultar(info.vid_pid, itens, estado)
    else:
        bateria_windows.consultar(itens, estado)
