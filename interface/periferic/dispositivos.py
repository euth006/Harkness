"""Identificação local. Uma entrada na referência não autoriza comandos HID."""
import json
from pathlib import Path

REFERENCIA = json.loads(Path(__file__).with_name("referencia.json").read_text("utf8"))
MARCAS = {0x046d:"Logitech",0x1532:"Razer",0x1038:"SteelSeries",0x1b1c:"Corsair",
          0x054c:"Sony",0x045e:"Microsoft",0x0b05:"ASUS",0x03f0:"HP",0x413c:"Dell",
          0x17ef:"Lenovo",0x0951:"Kingston",0x04d9:"Holtek",0x2516:"Cooler Master"}
SONY = {0x05c4:"DualShock 4",0x09cc:"DualShock 4",0x0ce6:"DualSense",0x0df2:"DualSense Edge"}
XBOX = {0x02d1:"Xbox One",0x02dd:"Xbox One",0x02ea:"Xbox One S",0x02e0:"Xbox One S",
        0x02e3:"Xbox Elite",0x0b00:"Xbox Elite Series 2",0x0b05:"Xbox Elite Series 2",
        0x0b12:"Xbox Series X|S",0x0b13:"Xbox Series X|S"}


def identificar(info,itens):
    marca = MARCAS.get(info.vid)
    modelos = {0x054c:SONY,0x045e:XBOX}.get(info.vid,{})
    if info.pid in modelos:
        info.tipo = "controle"
        info.nome = modelos[info.pid]
        info.marca = marca
    elif info.tipo == "outro" and any(d.get("usage_page")==1 and d.get("usage") in (4,5) for d in itens):
        info.tipo = "controle"
    elif marca and info.tipo=="mouse" and info.nome=="Mouse "+info.id.upper():
        candidatos = {x["model"] for x in REFERENCIA if x["brand"]==marca and info.pid in x.get("pids",[])}
        if len(candidatos)==1:
            info.nome = next(iter(candidatos))
    if marca and not info.marca and not info.nome.casefold().startswith(marca.casefold()):
        info.marca = marca
    return info


def suporte(info):
    if info.id in ("25a7:fa7e","373b:11cb") or info.tipo=="controle" and info.vid in (0x054c,0x045e):
        return "🔵 Experimental"
    if info.tipo in ("mouse","teclado","headset"):
        return "🟡 Parcial"
    return "🔴 Sem suporte"
