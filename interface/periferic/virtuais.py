"""Reconhece controles criados por programas, como o DSX, pelo driver que está acima deles no Windows.

O VirtualPad da Nefarius é comercial e não tem kit público: o Harkness identifica e lê os controles dele,
mas não cria controles por ele. O ViGEmBus é o antecessor de código aberto.
"""
import ctypes as c
from functools import lru_cache
import sys

from .informacoes import propriedade

DRIVERS = {"nssvpd": "Nefarius VirtualPad", "vigembus": "ViGEmBus"}
SERVICO = "a45c254e-df1c-4efd-8020-67d146a850e0", 6


def servicos(path):
    """Serviços do Windows que atendem o aparelho e cada nó acima dele."""
    partes = path.removeprefix("\\\\?\\").split("#")
    if sys.platform != "win32" or len(partes) < 3:
        return []
    cm, no, nomes = c.windll.cfgmgr32, c.c_uint(), []
    if cm.CM_Locate_DevNodeW(c.byref(no), "\\".join(partes[:3]), 0):
        return []
    for _ in range(12):
        nomes.append(propriedade(cm, no, SERVICO) or "")
        pai = c.c_uint()
        if cm.CM_Get_Parent(c.byref(pai), no, 0):
            break
        no = pai
    return nomes


@lru_cache(256)
def barramento(path):
    """Driver que criou o aparelho, ou vazio quando ele é físico. O caminho muda a cada conexão nova."""
    return next((DRIVERS[s.lower()] for s in servicos(path) if s.lower() in DRIVERS), "")
