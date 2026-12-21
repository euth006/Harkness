"""Agrupamento das coleções de cada receptor. Não lê eventos de entrada."""
import ctypes as c
import re
import sys
from uuid import UUID

from contrato import InfoDispositivo

# O Windows usa prefixos de dois ou quatro dígitos antes do VID Bluetooth.
VID_PID_BT = re.compile(r"VID&(?:[0-9A-F]{2}){1,2}([0-9A-F]{4})_PID&([0-9A-F]{4})", re.I)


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
        bt = VID_PID_BT.search(nome.value)
        match = match or bt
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
                                  usage_page=pagina, usage=uso, raw_path=nome.value, bus_type=2 if bt else 0))
    return resultado


def produto_windows(path, bluetooth=False):
    """Consulta o nome do pai USB ou Bluetooth sem abrir o teclado."""
    partes = path.split("#")
    if sys.platform != "win32" or len(partes) < 3:
        return ""
    cm = c.windll.cfgmgr32
    dev = c.c_uint()
    instancia = "\\".join(["HID", *partes[1:3]])
    if cm.CM_Locate_DevNodeW(c.byref(dev), instancia, 0):
        return ""
    guid, indice = ("a45c254e-df1c-4efd-8020-67d146a850e0", 14) if bluetooth else (
        "540b947e-8b40-45bc-a8a2-6a0b894cbda2", 4)
    chave = UUID(guid).bytes_le + indice.to_bytes(4, "little")
    for _ in range(2):
        pai = c.c_uint()
        buf = c.create_unicode_buffer(512)
        if cm.CM_Get_Parent(c.byref(pai), dev, 0) or cm.CM_Get_Device_IDW(pai, buf, len(buf), 0):
            break
        if bluetooth and buf.value.upper().startswith("BTHLEDEVICE\\"):
            dev = pai
            continue
        prefixo = ("BTHLE\\DEV_", "BTHENUM\\DEV_") if bluetooth else "USB\\VID_"
        if not buf.value.upper().startswith(prefixo):
            break
        tipo, tamanho = c.c_uint(), c.c_uint(c.sizeof(buf))
        if not cm.CM_Get_DevNode_PropertyW(pai, chave, c.byref(tipo), buf, c.byref(tamanho), 0):
            if tipo.value == 18 and buf.value.strip():
                return buf.value.strip()
        dev = pai
    return ""


X68 = re.compile(r"(?<![a-z0-9])x[\s_-]*68[\s_-]*he(?:[\s_-]*(pro|max|plus))?(?![a-z0-9])", re.I)
GENERICO = re.compile(r"(?:(?:hid|usb|bluetooth|wireless|compatible|compliant|standard|generic)[ -]+)*(?:mouse|keyboard|teclado|device|receiver|dongle)(?: device)?", re.I)


def completar_produto(itens):
    produtos = [(d.get("product_string") or "").strip() for d in itens]
    usos = {d.get("usage") for d in itens if d.get("usage_page") == 1}
    composto = {2, 6}.issubset(usos)
    if any(X68.search(n) for n in produtos) or (
            not composto and any(n and not GENERICO.fullmatch(n) for n in produtos)):
        return
    for d in itens:
        if d.get("raw_path") and d.get("usage_page") in (1, 0x0b, 0x0c):
            bt = d.get("bus_type") == 2
            nome = produto_windows(d["raw_path"], bt)
            if nome and not GENERICO.fullmatch(nome) and (X68.search(nome) or
                    not d.get("product_string") or GENERICO.fullmatch(d["product_string"])):
                d.update(product_string=nome, bus_type=2 if bt else 1)
                return


def uso_principal(itens):
    """Diferencia teclado com mouse auxiliar de mouse com atalhos de teclado."""
    principais = set()
    for d in itens:
        if d.get("usage_page") != 1 or d.get("usage") not in (2, 6):
            continue
        path = d.get("raw_path") or d.get("path") or ""
        if isinstance(path, bytes):
            path = path.decode(errors="replace")
        if d.get("interface_number") == 0 or re.search(r"&mi_00(?:&|#|$)", path, re.I):
            principais.add(d["usage"])
    return next(iter(principais)) if len(principais) == 1 else None


def generico(id, itens):
    def nomes(campo):
        return sorted({d[campo].strip() for d in itens if d.get(campo) and d[campo].strip()},
                      key=lambda n: (bool(GENERICO.fullmatch(n)), -len(n), n.casefold(), n))

    produtos = nomes("product_string")
    marca = next(iter(nomes("manufacturer_string")), "")
    nome = next(iter(produtos), "")
    ids = [int(x, 16) for x in id.split(":")]
    for produto in produtos:
        modelo = X68.search(produto)
        if modelo:
            variante = (" " + modelo[1].upper()) if modelo[1] else ""
            return InfoDispositivo(id, "Attack Shark", "X68 HE" + variante, "teclado", *ids, False)

    usos = {d.get("usage") for d in itens if d.get("usage_page") == 1}
    padroes = {
        "microfone": r"\b(?:microphone|microfone|usb mic|fifine am8)\b",
        "headset": r"headset|headphones?|earbuds?|earphones?|fones? de ouvido",
        "teclado": r"keyboard|teclado|gb68|tastatur|clavier|\bMX Keys\b",
        "mouse": r"\bmouse\b|trackball",
        "controle": r"gamepad|joystick|dualsense|dualshock",
    }
    pistas = {}
    for produto in produtos:
        if not GENERICO.fullmatch(produto):
            for categoria, rx in padroes.items():
                if re.search(rx, produto, re.I):
                    pistas.setdefault(categoria, produto)
    if not pistas and not usos.intersection({2, 4, 5, 6}):
        for categoria, rx in padroes.items():
            for produto in produtos:
                if re.search(rx, produto, re.I):
                    pistas.setdefault(categoria, produto)
    if "headset" in pistas:
        pistas.pop("microfone", None)
    if len(pistas) == 1:
        tipo, nome = next(iter(pistas.items()))
    elif 6 in usos and (2 not in usos or uso_principal(itens) != 2):
        tipo = "teclado"
    elif 2 in usos:
        tipo = "mouse"
    elif usos & {4, 5}:
        tipo = "controle"
    else:
        tipo = "outro"
    if GENERICO.fullmatch(nome) and not re.search(padroes.get(tipo, r"(?!)"), nome, re.I):
        nome = next((n for n in produtos if re.search(padroes.get(tipo, r"(?!)"), n, re.I)), "")
    if not nome:
        nome = {"mouse":"Mouse", "teclado":"Teclado", "outro":"HID", "controle":"Controle","microfone":"Microfone","headset":"Headset"}[tipo] + " " + id.upper()
    if nome.casefold().startswith(marca.casefold()):
        marca = ""
    return InfoDispositivo(id, marca, nome, tipo, *ids, False)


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
