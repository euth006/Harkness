"""Como cada modelo se conecta ao computador: USB, sem fio por receptor, Bluetooth ou híbrido.
O VID/PID e o nome mostram uma conexão por vez. A soma das variantes do modelo dá o conjunto.
"""
from collections import defaultdict
import re

NOMES = {"usb": "USB", "p2": "P2", "sem_fio": "sem fio", "bluetooth": "Bluetooth",
         "interno": "interno do notebook"}
RADIO = re.compile(r"\b(wireless|cordless|hyperspeed|receiver|receptor|dongle|transceiver|2\.4 ?ghz|WL\d?)\b", re.I)
INTERNO = re.compile(r"\b(internal|integrated|embedded)\b|^Razer (Blade|Book)\b", re.I)
# Marcas de conexão no nome. O restante identifica o produto.
MARCAS = re.compile(r"\((wired|wireless|receiver|bluetooth)\)", re.I)
# Conexões das especificações dos fabricantes que os identificadores da base não mostram.
MODELOS = [(re.compile(rx, re.I), tuple(t.split())) for rx, t in (
    (r"^Keychron K\d+ Pro\b|^Keychron Q1 Pro\b|^Keyboard 81 Pro", "usb bluetooth"),
    (r"^Razer (Basilisk X|Basilisk V3 X|DeathAdder V2 X) HyperSpeed|^Razer Orochi V2\b", "sem_fio bluetooth"),
    (r"^Razer Joro\b|^Razer Orochi \(Wired\)", "usb bluetooth"),
    (r"^Razer (Naga Epic|Ouroboros 2012|Basilisk Ultimate \(Wired\))$", "usb sem_fio"),
    (r"^Razer (DeathAdder V2 Pro|Naga Pro|Naga V2 Pro|Basilisk V3 Pro|Basilisk Mobile|Cobra Pro|Pro Click|"
     r"BlackWidow V3 Pro|BlackWidow V[34] Mini HyperSpeed|BlackWidow V4 .*Tenkeyless HyperSpeed|"
     r"DeathStalker V2 Pro)\b", "usb sem_fio bluetooth"),
    (r"^(DARK CORE|HARPOON WL|IRONCLAW W|K57 U|K63 NRGB WL)", "usb sem_fio bluetooth"),
    (r"^ASUS ROG (Chakram(?! Core)|Harpe Wireless|Keris Wireless)", "usb sem_fio bluetooth"),
    (r"^ASUS ROG (Spatha X|Strix Impact II Wireless)|^SteelSeries Rival 650 Wireless|^R1 NK", "usb sem_fio"),
    (r"^ASUS (ROG Strix Impact III Wireless|TUF GAMING MINI WL)", "sem_fio bluetooth"),
    (r"^Dragonfly R1 Pro$", "usb sem_fio bluetooth"),
    (r"^N9 PRO$", "p2 sem_fio bluetooth"),
    (r"^(INZONE H5|GSP 370|V9 Pro|Neptune N9 V2 Ultra|Logitech G733 Gaming Headset|G933 .*)$", "sem_fio"),
    (r"^Logitech (MX Master (3S|4)|MX Anywhere 3)", "sem_fio bluetooth"),
    (r"^Logitech G915\b", "usb sem_fio bluetooth"),
    (r"^Logitech G700s?$", "usb sem_fio"),
    (r"^DualShock 4|^DualSense", "usb bluetooth"),
    (r"^(MDR|WH|WF)-|MDR-1000X|Magic Mouse|^diNovo ", "bluetooth"),
    (r"^Xbox One S Controller|^Xbox One Wireless Controller|^Xbox Elite Series 2", "usb sem_fio bluetooth"),
    (r"^Xbox One (Elite )?Controller", "usb sem_fio"),
    (r"^Xbox Controller$", ""),  # O mesmo nome serve ao controle de 2001 e ao de 2020.
    (r"^E9260 ", "sem_fio bluetooth"),
    (r"Magic Keyboard|^(SF30 Pro|SN30/SF30|M30|F30|N30|SF30) ", "usb bluetooth"),
)]
CADASTRO = {"usb": "usb", "2.4ghz": "sem_fio", "bluetooth": "bluetooth"}


def do_registro(pid, d):
    """Conexões que este identificador comprova sozinho."""
    nome, n = d["modelo"], int(pid[5:], 16)
    for regra, tipos in MODELOS:
        if regra.search(nome):
            return set(tipos)
    if INTERNO.search(nome):
        return {"interno"}
    if pid[:4] == "046d" and 0x1000 <= n < 0x5000:
        return {"sem_fio"}
    if pid[:4] == "046d" and 0xc000 <= n < 0xc500 and "libratbag" in d["origem"]:
        return {"usb"}  # Nesta faixa o identificador é do próprio aparelho no cabo.
    if re.search(r"bluetooth", nome, re.I):
        return {"bluetooth"}
    if re.search(r"\(wired\)|\bcorded\b|plug & charge", nome, re.I):
        return {"usb"} | ({"sem_fio"} if RADIO.search(nome.replace("(Wired)", "")) else set())
    if RADIO.search(nome):
        return {"sem_fio"}
    cadastro = {CADASTRO[c] for c in d["conexoes"] if c in CADASTRO}
    # As fontes sem conexão declarada só listam identificadores USB.
    return cadastro or {"usb"}


def produto(d):
    return d["marca"], " ".join(MARCAS.sub("", d["modelo"]).split()).casefold()


def todos(dispositivos):
    grupos, produtos = defaultdict(set), {pid: produto(d) for pid, d in dispositivos.items()}
    for pid, d in dispositivos.items():
        grupos[produtos[pid]] |= do_registro(pid, d)
    return {pid: tuple(t for t in NOMES if t in grupos[p]) for pid, p in produtos.items()}


def descrever(tipos):
    nomes = [NOMES[t] for t in NOMES if t in tipos]
    if len(nomes) < 2:
        return nomes[0][:1].upper() + nomes[0][1:] if nomes else "Não informada"
    return "Híbrido: " + ", ".join(nomes[:-1]) + " e " + nomes[-1]
