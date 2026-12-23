"""Saídas ativas e volume do Windows Core Audio, sem dependências extras."""
from contextlib import contextmanager, ExitStack
import ctypes as c
from dataclasses import dataclass
import re
import sys
from uuid import UUID

Ptr = c.c_void_p
U = c.c_uint32


def guid(text):
    return (c.c_ubyte * 16).from_buffer_copy(UUID(text).bytes_le)


class Key(c.Structure):
    _fields_ = [("fmt", c.c_ubyte * 16), ("pid", U)]


class Variant(c.Structure):
    _fields_ = [("vt", c.c_ushort), ("reserved", c.c_ushort * 3),
                ("value", Ptr), ("extra", Ptr)]


def call(obj, index, types=(), *args):
    table = c.cast(obj, c.POINTER(c.POINTER(Ptr))).contents
    fn = c.WINFUNCTYPE(c.c_long, Ptr, *types)(table[index])
    status = fn(obj, *args)
    if status < 0:
        raise OSError(f"Core Audio 0x{status & 0xffffffff:08X}")


@contextmanager
def enumerador():
    if sys.platform != "win32":
        raise OSError("Áudio disponível no Windows.")
    ole = c.OleDLL("ole32")
    # A interface Qt já inicializa COM no thread principal.
    init = c.windll.ole32.CoInitializeEx(None, 2)
    try:
        enum = Ptr()
        ole.CoCreateInstance(guid("bcde0395-e52f-467c-8e3d-c4579291692e"), None, 1,
                             guid("a95664d2-9614-4f35-a746-de8db63617e6"), c.byref(enum))
        try:
            yield enum
        finally:
            call(enum, 2)
    finally:
        if init >= 0:
            c.windll.ole32.CoUninitialize()


def obter(stack, obj, index, types=(), *args):
    ref = Ptr()
    call(obj, index, (*types, Ptr), *args, c.byref(ref))
    stack.callback(call, ref, 2)
    return ref


def identificador(dev):
    ref = Ptr()
    call(dev, 5, (Ptr,), c.byref(ref))
    try:
        return c.wstring_at(ref)
    finally:
        c.windll.ole32.CoTaskMemFree(ref)


def propriedade(store, fmt, pid):
    var = Variant()
    call(store, 5, (Ptr,Ptr), c.byref(Key(guid(fmt),pid)), c.byref(var))
    try:
        if var.vt == 31 and var.value:
            return c.wstring_at(var.value)
        if var.vt == 72 and var.value:
            return str(UUID(bytes_le=c.string_at(var.value, 16)))
        if var.vt == 19:
            return var.value or 0
    finally:
        c.windll.ole32.PropVariantClear(c.byref(var))


@dataclass(frozen=True)
class Saida:
    id: str
    nome: str
    headset: bool
    padrao: bool
    container_id: str = ""
    barramento: str = ""
    usb: str = ""  # VID:PID do aparelho que fornece este som; vazio fora do USB.


def associar(info, dispositivos, saidas):
    from .conexoes import normalizar_container

    chave = normalizar_container(info.container_id)
    if chave:
        diretas = [s.id for s in saidas if normalizar_container(s.container_id) == chave]
        if diretas:
            return diretas[0] if len(diretas) == 1 else None

    def palavras(nome):
        return " ".join(re.findall(r"[\w]+", nome.casefold().replace("_", " ")))

    modelo = palavras(info.nome)
    if not modelo or modelo in {"headset", "headphones", "fone de ouvido", "usb headset", "bluetooth headset"}:
        return None
    if sum(d.tipo == "headset" and palavras(d.nome) == modelo for d in dispositivos) > 1:
        return None
    candidatas = [s.id for s in saidas if s.headset and not (chave and normalizar_container(s.container_id))
                  and f" {modelo} " in f" {palavras(s.nome)} "]
    return candidatas[0] if len(candidatas) == 1 else None


def codigo_usb(instancia):
    m = re.match(r"USB\\VID_([0-9A-F]{4})&PID_([0-9A-F]{4})", instancia, re.I)
    return f"{m[1]}:{m[2]}".lower() if m else ""


def origem_usb(uid):
    """Código do aparelho USB por trás da entrada ou saída, sem abrir o som."""
    cm = c.windll.cfgmgr32
    dev, pai, texto = U(), U(), c.create_unicode_buffer(512)
    if (cm.CM_Locate_DevNodeW(c.byref(dev), "SWD\\MMDEVAPI\\" + uid, 0) or cm.CM_Get_Parent(c.byref(pai), dev, 0)
            or cm.CM_Get_Device_IDW(pai, texto, len(texto), 0)):
        return ""
    return codigo_usb(texto.value)


def listar(fluxo=0):
    with enumerador() as enum, ExitStack() as stack:
        lista = obter(stack, enum, 3, (U,U), fluxo, 1)
        total = U()
        call(lista, 3, (Ptr,), c.byref(total))
        try:
            padrao = identificador(obter(stack, enum, 4, (U,U), fluxo, 1))
        except OSError:
            padrao = None
        saidas = []
        for i in range(total.value):
            try:
                dev = obter(stack, lista, 4, (U,), i)
                uid = identificador(dev)
                store = obter(stack, dev, 4, (U,), 0)
                nome = propriedade(store, "a45c254e-df1c-4efd-8020-67d146a850e0", 14) or f"Saída {i+1}"
                tipo = propriedade(store, "1da5d803-d492-4edd-8c23-e0c0ffee7f0e", 0)
                fone = tipo in (3,5) or any(x in nome.casefold() for x in ("headset","headphone","fone de ouvido","fones de ouvido","earbuds"))
                virtual = any(x in nome.casefold() for x in ("virtual", "steelseries sonar", "voicemeeter"))
                try:
                    container = propriedade(store, "8c7ed206-3f8a-4827-b3ab-ae9e1faefc6c", 2)
                except OSError:
                    container = None
                saidas.append(Saida(uid, nome, not virtual and (fone or "atk n9 pro" in nome.casefold()),
                                    uid == padrao, container or "",
                                    propriedade(store, "a45c254e-df1c-4efd-8020-67d146a850e0", 24) or "",
                                    origem_usb(uid)))
            except OSError:
                continue
        return sorted(saidas, key=lambda item: not item.padrao)


def integrada(saida, entradas):
    from .conexoes import normalizar_container
    grupo = normalizar_container(saida.container_id) if saida else ""
    if not grupo or not saida.headset:
        return None
    itens = [m.id for m in entradas if normalizar_container(m.container_id)==grupo]
    return itens[0] if len(itens)==1 else None


def balanco(uid,valor=None):
    with enumerador() as enum, ExitStack() as stack:
        dev = obter(stack, enum, 5, (c.c_wchar_p,), uid)
        endpoint = obter(stack, dev, 3, (Ptr,U,Ptr),
                         guid("5cdf2c82-841e-4546-9722-0cf74078229a"), 23, None)
        total=U()
        call(endpoint,5,(Ptr,),c.byref(total))
        if total.value!=2:
            raise OSError("Saída sem dois canais")
        niveis=[]
        for canal in range(2):
            v=c.c_float()
            call(endpoint,13,(U,Ptr),canal,c.byref(v))
            niveis.append(v.value)
        pico=max(niveis)
        if not pico:
            raise OSError("Volume zerado")
        if valor is None:
            return round(100*(niveis[1]-niveis[0])/pico)
        if not -100<=valor<=100:
            raise ValueError("Balanço inválido")
        for canal,ganho in enumerate((1-max(0,valor)/100,1+min(0,valor)/100)):
            call(endpoint,11,(U,c.c_float,Ptr),canal,pico*ganho,None)


def volume(uid, nivel=None, mudo=None):
    """Sem argumentos opcionais faz só leitura. Nunca ativa o som ao mover o slider."""
    with enumerador() as enum, ExitStack() as stack:
        dev = obter(stack, enum, 5, (c.c_wchar_p,), uid)
        endpoint = obter(stack, dev, 3, (Ptr,U,Ptr),
                         guid("5cdf2c82-841e-4546-9722-0cf74078229a"), 23, None)
        if nivel is not None:
            if not 0 <= nivel <= 100:
                raise ValueError("Volume inválido.")
            call(endpoint, 7, (c.c_float,Ptr), nivel / 100, None)
        if mudo is not None:
            call(endpoint, 14, (c.c_int,Ptr), int(mudo), None)
        valor, silencio = c.c_float(), c.c_int()
        call(endpoint, 9, (Ptr,), c.byref(valor))
        call(endpoint, 15, (Ptr,), c.byref(silencio))
        return round(valor.value * 100), bool(silencio.value)
