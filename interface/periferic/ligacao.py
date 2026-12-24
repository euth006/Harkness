"""Liga cada aparelho à família de protocolo e ao driver que a atende.
A família vem do aplicativo, do cadastro ou da ficha da HarknessHIDLib.
Os comandos ficam sempre no aplicativo: uma família sem driver usa só o HarknessU.
"""
from .drivers import familias, headsets, logitech, marcas, via

VIA = via.CANAL
DRIVERS = {**dict.fromkeys(familias.FAMILIA.values(), "familias"),
           **dict.fromkeys(headsets.FAMILIA.values(), "headsets"), "via": "via",
           **{nome: nome for nome in marcas.MARCAS}}
DO_DRIVER = {"redragon_m719": "compx-receptor", "atk": "soundmai", "x68": "attack-shark-x68"}
DA_FONTE = {"openrazer": "razer", "ckb-next": "corsair"}


def familia_do_cadastro(pid, d):
    """Família de um registro da base; None quando a fonte só traz o nome do produto."""
    conhecida = familias.FAMILIA.get(pid) or headsets.FAMILIA.get(pid)
    if conhecida or not d:
        return conhecida
    protocolo = d["protocolo"].casefold().replace("_", "-")
    return DO_DRIVER.get(d["driver"]) or DA_FONTE.get(d["origem"].split(":")[0]) or (
        protocolo if protocolo != "hid" else None)


def driver_do_cadastro(pid, d):
    """Driver do aplicativo que conversa com este registro, ou None se só o HarknessU o atende."""
    if d["driver"] != "HarknessU":
        return d["driver"]
    if pid in logitech.HEADSETS or pid in logitech.ANTIGOS:
        return "logitech"
    # Fora desses, os Logitech HID++ 1.0 só são lidos quando estão pareados a um receptor.
    pareado = pid[:4] == "046d" and 0x1000 <= int(pid[5:], 16) < 0x5000
    if d["tipo"] in ("mouse", "teclado") and d["protocolo"] == "hidpp20" or (d["protocolo"] == "hidpp10" and pareado):
        return "logitech"
    nome = familia_do_cadastro(pid, d)
    if nome in marcas.MARCAS and not marcas.MARCAS[nome].conhecido(pid):
        return None
    return DRIVERS.get(nome)


def familia(pid, ficha=None):
    from .base import registro
    return familia_do_cadastro(pid, registro(pid)) or (ficha.familia if ficha and ficha.pid == pid else None)
