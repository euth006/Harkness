"""Leitura de bateria publicada pelo Windows ou pelo descritor HID."""
import ctypes as c
import sys
from uuid import UUID


def propriedade(path):
    partes = path.split("#")
    if len(partes) < 3 or sys.platform != "win32":
        return
    cm = c.windll.cfgmgr32
    dev = c.c_uint()
    if cm.CM_Locate_DevNodeW(c.byref(dev), "HID\\" + "\\".join(partes[1:3]), 0):
        return
    chave = UUID("104ea319-6ee2-4701-bd47-8ddbf425bbe5").bytes_le + (2).to_bytes(4,"little")
    for _ in range(3):
        tipo, valor, tam = c.c_uint(), c.c_uint(), c.c_uint(4)
        if not cm.CM_Get_DevNode_PropertyW(dev,chave,c.byref(tipo),c.byref(valor),c.byref(tam),0):
            if tipo.value in (3,5,7) and valor.value <= 100:
                return valor.value
        pai = c.c_uint()
        if cm.CM_Get_Parent(c.byref(pai),dev,0):
            break
        dev = pai


class Valor(c.Structure):
    _fields_ = [("pagina", c.c_ushort), ("relatorio", c.c_ubyte),
                ("campos", c.c_ubyte * 37), ("minimo", c.c_int), ("maximo", c.c_int),
                ("restante", c.c_ubyte * 24)]


def padrao(path):
    # Consultar exclusivamente o uso Battery Strength declarado pelo dispositivo.
    if sys.platform != "win32":
        return
    hid = c.windll.hid
    abrir = c.WinDLL("kernel32", use_last_error=True).CreateFileW
    abrir.restype = c.c_void_p
    h = c.c_void_p(abrir(path,0,3,None,3,0,None))
    if h.value == c.c_void_p(-1).value:
        raise c.WinError(c.get_last_error())
    dados = c.c_void_p()
    try:
        if not hid.HidD_GetPreparsedData(h,c.byref(dados)):
            return
        caps = (c.c_ushort * 32)()
        ok = 0x110000
        if hid.HidP_GetCaps(dados,caps) != ok:
            return
        for tipo, indice, obter in [(2,4,hid.HidD_GetFeature),(0,2,hid.HidD_GetInputReport)]:
            tamanho = caps[indice]
            if not tamanho:
                continue
            item, n = Valor(), c.c_ushort(1)
            if hid.HidP_GetSpecificValueCaps(tipo,6,0,0x20,c.byref(item),c.byref(n),dados) != ok or n.value != 1:
                continue
            buf = (c.c_ubyte * tamanho)()
            buf[0] = item.relatorio
            if not obter(h,buf,tamanho):
                continue
            valor = c.c_uint()
            if hid.HidP_GetUsageValue(tipo,6,0,0x20,c.byref(valor),dados,buf,tamanho) == ok:
                if item.minimo == 0 and 0 < item.maximo and valor.value <= item.maximo:
                    return round(100 * valor.value / item.maximo)
    finally:
        if dados:
            hid.HidD_FreePreparsedData(dados)
        c.windll.kernel32.CloseHandle(h)


def consultar(itens, estado):
    caminhos = set()
    for d in itens:
        path = d.get("raw_path") or d.get("path")
        if isinstance(path, bytes):
            path = path.decode(errors="replace")
        if isinstance(path, str):
            caminhos.add(path)
    erro = None
    for fn in (propriedade, padrao):
        for path in caminhos:
            try:
                nivel = fn(path)
            except OSError as exc:
                erro = exc
                continue
            if nivel is not None:
                estado.online = True
                estado.bateria_percent = nivel
                estado.capacidades.add("bateria")
                return
    estado.capacidades.discard("bateria")
    estado.avisos.append("Bateria indisponível. " + (str(erro) if erro else "Sem nível informado pelo Windows ou HID."))
