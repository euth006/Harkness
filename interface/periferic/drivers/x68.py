"""Iluminação do Attack Shark X68 HE USB, interface de configuração MI_02."""
from time import sleep
from . import rgb

PID = "3151:502d"
NIVEIS = (25, 50, 75, 100)
EFEITOS = {"Off": 0, "Static": 1, "Breathing single": 2, "Neon": 3}


def caminho(itens):
    caminhos = {d["path"] for d in itens if d.get("path") and d.get("usage_page") == 0xffff
                and (d.get("interface_number") == 2 or "&mi_02#" in str(d["path"]).lower()
                     or "&mi_02&" in str(d["path"]).lower())}
    if len(caminhos) != 1:
        raise OSError("Interface RGB do X68 HE ausente ou ambígua. Use o cabo USB.")
    return caminhos.pop()


def enviar(dev, dados):
    quadro = bytes([0]) + (dados + bytes([255 - sum(dados) % 256])).ljust(64, b"\0")
    if dev.send_feature_report(quadro) != len(quadro):
        raise OSError("Falha no envio da iluminação.")


def ler(dev):
    for espera in (0.01, 0.025):
        enviar(dev, b"\x87")
        sleep(espera)
        r = bytes(dev.get_feature_report(0, 65))
        if len(r) == 65 and r[0] == 0:
            r = r[1:]
        if len(r) == 64 and r[0] == 0x87 and r[1] <= 25 and r[2] <= 4 and r[3] <= 4:
            return r
    raise OSError("Resposta de iluminação incompatível com o X68 HE.")


def aplicar(hid, itens, cor):
    return configurar(hid, itens, dict(mode="Static", brightness=100, color=cor), preservar=True)["color"]


def configurar(hid, itens, ajuste, preservar=False):
    modo, brilho, canais = rgb.validar(ajuste, NIVEIS)
    path = caminho(itens)
    dev = hid.device()
    dev.open_path(path)
    try:
        atual = ler(dev)
        nivel = (atual[3] or 4) if preservar or modo == "Off" else brilho // 25
        opcao = (atual[4] & 0xf0) | (8 if modo == "Neon" else 7)
        dados = bytes([7, EFEITOS[modo], atual[2], nivel, opcao]) + (canais or atual[5:8])
        enviar(dev, dados)
        sleep(0.45)
        novo = ler(dev)
        if (novo[1] != EFEITOS[modo] or (modo != "Off" and novo[3] != nivel)
                or (canais and (novo[4] & 15 != 7 or novo[5:8] != canais))):
            raise OSError("O teclado não confirmou a iluminação.")
        return dict(mode=modo, brightness=nivel * 25, color="#" + novo[5:8].hex())
    finally:
        dev.close()
