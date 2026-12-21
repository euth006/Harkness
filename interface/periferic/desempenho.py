"""Contadores de GPU do Windows. As instâncias são agrupadas por motor físico."""
import ctypes as c
import sys
import time
from collections import defaultdict


class Valor(c.Structure):
    _fields_=[("estado",c.c_uint32),("valor",c.c_double)]


class Item(c.Structure):
    _fields_=[("nome",c.c_wchar_p),("dados",Valor)]


def motores(valores):
    por_motor=defaultdict(float)
    for nome,percentual in valores:
        if "_luid_" in nome and percentual>=0:
            por_motor[nome.split("_luid_",1)[1]]+=percentual
    return round(min(100,max(por_motor.values())),1) if por_motor else None


def ler(pdh,contador):
    tamanho=c.c_uint32()
    numero=c.c_uint32()
    args=[contador,0x200,c.byref(tamanho),c.byref(numero)]
    pdh.PdhGetFormattedCounterArrayW(*args,None)
    if not 0<tamanho.value<=16*1024**2:
        return []
    buffer=c.create_string_buffer(tamanho.value)
    if pdh.PdhGetFormattedCounterArrayW(*args,buffer) or numero.value*c.sizeof(Item)>len(buffer):
        return []
    itens=(Item*numero.value).from_buffer(buffer)
    return [(i.nome,i.dados.valor) for i in itens if i.nome and i.dados.estado in (0,1)]


def gpu():
    if sys.platform!="win32":
        return None,None
    pdh=c.WinDLL("pdh")
    consulta=c.c_void_p()
    if pdh.PdhOpenQueryW(None,0,c.byref(consulta)):
        return None,None
    try:
        handles=[]
        for caminho in (r"\GPU Engine(*)\Utilization Percentage",r"\GPU Adapter Memory(*)\Dedicated Usage"):
            h=c.c_void_p()
            pdh.PdhAddEnglishCounterW(consulta,caminho,0,c.byref(h))
            handles.append(h)
        if pdh.PdhCollectQueryData(consulta):
            return None,None
        time.sleep(.15)
        if pdh.PdhCollectQueryData(consulta):
            return None,None
        uso,mem=[ler(pdh,h) if h.value else [] for h in handles]
        return motores(uso),round(sum(v for _,v in mem)/2**20) if mem else None
    finally:
        pdh.PdhCloseQuery(consulta)
