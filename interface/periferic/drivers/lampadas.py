"""Iluminação Dinâmica do Windows: o padrão HID LampArray (página 0x59). Só lê os atributos.
Referências: HID Usage Tables, "Lighting And Illumination", e microsoft/ArduinoHidForWindows (MIT).
O relatório que assume o controle das luzes nunca é enviado, então o Windows continua no comando.
"""
import ctypes as c

from . import familias
from .logitech import memoria

COLECAO = (0x59, 1)
FEATURE = 2
QUANTIDADE, INTERVALO = 0x03, 0x08  # Usos do relatório de atributos.


def relatorio(path):
    """(número, tamanho) do relatório de atributos, como está no descritor."""
    with familias.preparado(path) as (hid, dados):
        caps, total, limites = (c.c_ubyte * 72)(), c.c_ushort(1), (c.c_ushort * 32)()
        if (dados and hid.HidP_GetCaps(dados, limites) == 0x110000 and hid.HidP_GetSpecificValueCaps(
                FEATURE, COLECAO[0], 0, QUANTIDADE, caps, c.byref(total), dados) == 0x110000):
            return caps[2], limites[4]


def valores(path, dados_lidos):
    saida = {}
    with familias.preparado(path) as (hid, dados):
        for uso in (QUANTIDADE, INTERVALO):
            valor = c.c_ulong()
            if dados and hid.HidP_GetUsageValue(FEATURE, COLECAO[0], 0, uso, c.byref(valor), dados,
                                                dados_lidos, len(dados_lidos)) == 0x110000:
                saida[uso] = valor.value
    return saida


def ler(hid, path):
    pedido = relatorio(path)
    if not pedido:
        return {}
    dev = hid.device()
    try:
        dev.open_path(path)
        r = bytes(dev.get_feature_report(*pedido))
    finally:
        dev.close()
    v = valores(path, r) if r[:1] == bytes([pedido[0]]) else {}
    quantidade, intervalo = v.get(QUANTIDADE), v.get(INTERVALO)
    if not quantidade:
        return {}
    textos = {"Iluminação Dinâmica": f"{quantidade} luz" + ("es" if quantidade > 1 else "")}
    if intervalo:
        textos["Atualização das luzes"] = f"a cada {max(1, round(intervalo / 1000))} ms"
    return textos


def consultar(hid, itens, estado):
    caminhos = {i["path"] for i in itens if i.get("path") and (i.get("usage_page"), i.get("usage")) == COLECAO}
    if len(caminhos) != 1:
        return
    path = caminhos.pop()
    fixos = memoria(hid, "lampadas", path)
    if "lido" not in fixos:
        fixos["lido"] = ler(hid, path)
    if fixos["lido"]:
        estado.tecnicos.update(fixos["lido"])
        estado.detectados.add("iluminacao")
