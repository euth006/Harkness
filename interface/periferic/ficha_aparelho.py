"""Ficha técnica de um aparelho sem suporte, para quem for escrever o driver.

Reúne só o que descreve o modelo. Número de série, caminho do Windows, ContainerID, nome dado pela pessoa e nome do
computador ficam de fora. O descritor vem do que o Windows já guarda: nenhuma tecla ou relatório é lido, e nada é
escrito no aparelho. Este módulo só monta os dados. Nada é enviado.
"""
import json

from . import conexoes
from .informacoes import limpo

FORMATO = 1


def descritor(path):
    """Descritor HID em hexadecimal, remontado a partir do Windows; vazio quando não dá para abrir."""
    import hid
    try:
        h = hid.device()
        h.open_path(path)
        try:
            return bytes(h.get_report_descriptor()).hex()
        finally:
            h.close()
    except (OSError, ValueError):
        return ""


def _de_fabrica(itens, campo):
    """Texto gravado pela fábrica. No Bluetooth a pessoa pode ter trocado o nome, então ele não entra."""
    for d in itens:
        texto = limpo(d.get(campo) or "")
        serie = limpo(d.get("serial_number") or "").lower()
        if texto and d.get("bus_type") == 1 and not (serie and serie in texto.lower()):
            return texto
    return ""


def montar(info, itens, firmware=""):
    interfaces, vistas = [], set()
    # O Raw Input repete as mesmas coleções sem o número da interface.
    numeradas = {(d.get("usage_page", 0), d.get("usage", 0)) for d in itens if d.get("interface_number", -1) >= 0}
    for d in sorted(itens, key=lambda d: (d.get("interface_number", -1), d.get("usage_page", 0), d.get("usage", 0))):
        chave = d.get("interface_number", -1), d.get("usage_page", 0), d.get("usage", 0)
        if chave in vistas or (chave[0] < 0 and chave[1:] in numeradas):
            continue
        vistas.add(chave)
        caminho = d.get("path")
        interfaces.append({"interface": chave[0], "usage_page": f"0x{chave[1]:04X}", "usage": f"0x{chave[2]:04X}",
                           "descritor": descritor(caminho) if caminho else ""})
    return {"formato": FORMATO, "vid_pid": info.vid_pid, "tipo": info.tipo, "conexao": info.conexao.value,
            "fabricante": _de_fabrica(itens, "manufacturer_string"), "produto": _de_fabrica(itens, "product_string"),
            "versao_usb": conexoes.versao_usb(itens), "firmware": limpo(firmware or ""), "interfaces": interfaces}


def texto(ficha):
    return json.dumps(ficha, ensure_ascii=False, indent=2)
