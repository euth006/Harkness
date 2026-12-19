"""Agrupamento das coleções de cada receptor. Não lê eventos de entrada."""
import ctypes as c
import re
import sys

from contrato import InfoDispositivo


def raw_input():
    if sys.platform != "win32":
        return []
    class Item(c.Structure):
        _fields_ = [("handle", c.c_void_p), ("tipo", c.c_uint)]
    api = c.windll.user32
    n = c.c_uint()
    if api.GetRawInputDeviceList(None, c.byref(n), c.sizeof(Item)) < 0:
        return []
    itens = (Item * n.value)()
    count = api.GetRawInputDeviceList(itens, c.byref(n), c.sizeof(Item))
    resultado = []
    for item in itens[:max(0, count)]:
        nome = c.create_unicode_buffer(1024)
        tamanho = c.c_uint(len(nome))
        if api.GetRawInputDeviceInfoW(c.c_void_p(item.handle), 0x20000007, nome, c.byref(tamanho)) < 0:
            continue
        match = re.search(r"VID_([0-9A-F]{4})&PID_([0-9A-F]{4})", nome.value, re.I)
        if not match and item.tipo==1 and re.search(r"ACPI#(?:PNP03|VEN_PNP&DEV_03)",nome.value,re.I):
            resultado.append({"acpi_teclado":True})
        if match:
            pagina, uso = 1, {0:2,1:6}.get(item.tipo,0)
            if item.tipo == 2:
                # RID_DEVICE_INFO contém a página e o uso da coleção HID.
                class Info(c.Structure):
                    _fields_ = [("size",c.c_uint),("kind",c.c_uint),("vid",c.c_uint),
                                ("pid",c.c_uint),("version",c.c_uint),("page",c.c_ushort),
                                ("usage",c.c_ushort),("padding",c.c_uint*2)]
                info = Info(c.sizeof(Info))
                tamanho = c.c_uint(info.size)
                if api.GetRawInputDeviceInfoW(c.c_void_p(item.handle),0x2000000b,c.byref(info),c.byref(tamanho)) >= 0:
                    pagina, uso = info.page, info.usage
            resultado.append(dict(vendor_id=int(match[1],16), product_id=int(match[2],16),
                                  usage_page=pagina, usage=uso, raw_path=nome.value))
    return resultado


def generico(id, itens):
    def texto(campo):
        return next((d[campo].strip() for d in itens if d.get(campo)), "")
    nome = texto("product_string")
    marca = texto("manufacturer_string")
    usos = {d.get("usage") for d in itens if d.get("usage_page") == 1}
    if re.search(r"headset|headphone|earbud|fone de ouvido",nome,re.I):
        tipo = "headset"
    elif re.search(r"keyboard|teclado|gb68",nome,re.I):
        tipo = "teclado"
    elif "mouse" in nome.lower() or 2 in usos:
        tipo = "mouse"
    elif 6 in usos:
        tipo = "teclado"
    else:
        tipo = "outro"
    if not nome:
        nome = {"mouse":"Mouse", "teclado":"Teclado", "outro":"HID"}[tipo] + " " + id.upper()
    if nome.casefold().startswith(marca.casefold()):
        marca = ""
    return InfoDispositivo(id, marca, nome, tipo, *[int(x,16) for x in id.split(":")], False)


def teclado_acpi():
    """O SMBIOS identifica o computador, não o fabricante da matriz do teclado."""
    modelo = "Teclado ACPI"
    if sys.platform=="win32":
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,r"HARDWARE\DESCRIPTION\System\BIOS") as k:
                dados = [winreg.QueryValueEx(k,n)[0] for n in ("SystemManufacturer","SystemProductName")]
                host = " ".join(v.strip() for v in dados if v.strip().casefold() not in
                                ("default string","system product name","to be filled by o.e.m."))
                if host:
                    modelo += " · PC "+host
        except OSError:
            pass
    return InfoDispositivo("acpi-teclado","",modelo,"teclado",0,0,False)
