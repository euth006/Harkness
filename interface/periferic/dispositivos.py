"""Identificação local. Uma entrada na referência não autoriza comandos HID."""
import json
import re
from pathlib import Path

REFERENCIA = json.loads(Path(__file__).with_name("referencia.json").read_text("utf8"))
MARCAS = {0x046d:"Logitech",0x1532:"Razer",0x1038:"SteelSeries",0x1b1c:"Corsair",
          0x054c:"Sony",0x045e:"Microsoft",0x0b05:"ASUS",0x03f0:"HP",0x413c:"Dell",
          0x17ef:"Lenovo",0x0951:"Kingston",0x04d9:"Holtek",0x2516:"Cooler Master",
          0x0300:"Ajazz",0x1377:"Sennheiser",0x24ae:"Rapoo",0x2dc8:"8BitDo",0x1462:"MSI",
          0x3434:"Keychron",0x1e7d:"ROCCAT",0x31e3:"Glorious",0x3142:"FIFINE",0x14ed:"Shure",
          0x17a0:"Samson",0x19f7:"RODE",0xb58e:"Blue",0x0909:"Audio-Technica"}

# Fabricantes que usam o próprio VID: o VID/PID já define o produto. Os demais VIDs são de
# chips vendidos a várias marcas ou não têm registro, então dependem do nome ou do canal.
PROPRIAS = frozenset({0x046d,0x1532,0x1038,0x1b1c,0x054c,0x045e,0x0b05,0x03f0,0x413c,0x17ef,0x05ac,
                      0x0951,0x2516,0x1395,0x24ae,0x2dc8,0x3434,0x1e7d,
                      0x3142,0x14ed,0x17a0,0x19f7,0xb58e,0x0909})

# Famílias com interfaces auxiliares de mouse ou teclado. A marca e o nome
# precisam concordar. Esta classificação nunca habilita escrita no dispositivo.
FAMILIAS = {
    0x046d: {"mouse": r"MX (?:Master|Anywhere|Ergo)|G Pro X Superlight",
             "teclado": r"MX (?:Keys|Mechanical)|G915|G815", "headset": r"G733|G435|Zone Vibe"},
    0x1532: {"mouse": r"DeathAdder|Basilisk|Viper|Naga|Orochi",
             "teclado": r"BlackWidow|Huntsman|DeathStalker|Ornata", "headset": r"Kraken|BlackShark|Barracuda"},
    0x1038: {"mouse": r"Aerox|Rival|Prime Wireless", "teclado": r"Apex", "headset": r"Arctis"},
    0x1b1c: {"mouse": r"Dark Core|Sabre|Scimitar", "teclado": r"K(?:55|60|65|70|95|100)",
             "headset": r"Virtuoso|HS(?:55|65|70|80)|Void RGB"},
    0x3434: {"teclado": r"Keychron (?:Q|K|V|C|B|Lemokey )\d+[a-z]*",
             "mouse": r"Keychron M\d+[a-z]*"},
}
SONY = {0x05c4:"DualShock 4",0x09cc:"DualShock 4",0x0ce6:"DualSense",0x0df2:"DualSense Edge"}
XBOX = {0x02d1:"Xbox One",0x02dd:"Xbox One",0x02ea:"Xbox One S",0x02e0:"Xbox One S",
        0x02e3:"Xbox Elite",0x0b00:"Xbox Elite Series 2",0x0b05:"Xbox Elite Series 2",
        0x0b12:"Xbox Series X|S",0x0b13:"Xbox Series X|S"}


def identificar(info,itens):
    marca = MARCAS.get(info.vid)
    categorias = {tipo for tipo, padrao in FAMILIAS.get(info.vid, {}).items()
                  if re.search(r"\b(?:" + padrao + r")\b", info.nome, re.I)}
    if len(categorias) == 1 and info.tipo != "controle":
        info.tipo = categorias.pop()
    modelos = {0x054c:SONY,0x045e:XBOX}.get(info.vid,{})
    if info.pid in modelos:
        info.tipo = "controle"
        info.nome = modelos[info.pid]
        info.marca = marca
    elif info.tipo == "outro" and any(d.get("usage_page")==1 and d.get("usage") in (4,5) for d in itens):
        info.tipo = "controle"
    elif marca and info.tipo=="mouse" and info.nome=="Mouse "+info.id.upper():
        candidatos = {x["model"] for x in REFERENCIA if x["brand"].casefold()==marca.casefold() and info.pid in x.get("pids",[])}
        if len(candidatos)==1:
            info.nome = next(iter(candidatos))
    if marca and not info.marca and not info.nome.casefold().startswith(marca.casefold()):
        info.marca = marca
    return info


def normalizar(nome):
    return "".join(c for c in nome.casefold() if c.isalnum())


def corresponde(d, nome):
    marca = normalizar(d["marca"])
    chave = normalizar(nome).removeprefix(marca)
    return bool(chave) and chave == normalizar(d["modelo"]).removeprefix(marca)


# Critérios que confirmam o registro mesmo com outro nome no Windows.
POR_MARCA, POR_VIA = CONFIRMADOS = ("VID/PID da própria marca", "VID/PID e canal VIA")


def propria(pid):
    return int(pid[:4], 16) in PROPRIAS


def confirmado(pid, d, itens):
    """O registro vale para este aparelho mesmo que o Windows mostre outro nome."""
    from .ligacao import VIA
    return propria(pid) or d["protocolo"] == "VIA" and any(
        (i.get("usage_page"), i.get("usage")) == VIA for i in itens)


def classificar(info, itens, dedicado=False):
    from .inventario import GENERICO
    from .base import registro
    d = registro(info.vid_pid)
    usos = {i.get("usage") for i in itens if i.get("usage_page") == 1}
    nomes = {i["product_string"].strip() for i in itens if i.get("product_string")}
    especificos = {n for n in nomes if n and not GENERICO.fullmatch(n)}
    info.confianca = "média" if info.tipo != "outro" else "baixa"
    info.criterio = "Descritores e usos HID" if info.tipo != "outro" else "Sem categoria confirmada"
    if dedicado or info.pid in {0x054c:SONY,0x045e:XBOX}.get(info.vid,{}):
        info.confianca, info.criterio = "alta", "Modelo cadastrado no aplicativo"
        return
    if not d:
        return
    exato = any(corresponde(d,n) for n in especificos)
    certo = exato or confirmado(info.vid_pid, d, itens)
    uso = {"mouse":2,"teclado":6}.get(d["tipo"])
    if (uso and uso not in usos and usos.intersection({2,4,5,6})) or (
            d["tipo"] != info.tipo and info.tipo != "outro" and not certo and
            not (uso in usos and {2,6} <= usos and not especificos)):
        info.conflitos = ("Categoria do cadastro diverge dos descritores HID.",)
        info.confianca = "baixa"
        return
    if not certo and (especificos or info.vid in (0x258a,0x04d9,0x25a7)):
        return
    if not certo and not (uso and uso in usos):
        return
    info.tipo = d["tipo"]
    # Vários microfones se apresentam só como "Microphone" ou com o nome do chip de som.
    if exato or not especificos or certo and d["tipo"] == "microfone":
        info.nome = d["modelo"]
    info.marca = "" if info.nome.casefold().startswith(d["marca"].casefold()) else d["marca"]
    info.confianca = "alta" if exato else "média"
    info.criterio = ("VID/PID e nome exato" if exato else POR_MARCA if propria(info.vid_pid)
                     else POR_VIA if certo else "VID/PID e categoria HID")


def suporte(info, estado=None):
    if info.tipo == "outro":
        return "⚪ Desconhecida"
    if info.conflitos:
        return "🟠 Experimental"
    if estado and not estado.online and estado.avisos and not estado.capacidades:
        return "🔴 Incompatível" if any("protocolo incompatível" in a.casefold() for a in estado.avisos) else "🟠 Experimental"
    if info.driver != "HarknessU" or info.vid_pid in ("25a7:fa7e","373b:11cb","373b:11ca") or (
            estado and (estado.fonte_bateria or "").startswith(("Logitech","SteelSeries","FIFINE","HyperX"))):
        return "🟠 Experimental"
    if estado and estado.capacidades:
        return "🔵 Parcial"
    return "🟡 Genérica"
