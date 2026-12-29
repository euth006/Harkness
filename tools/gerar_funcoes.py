"""Acrescenta a tools/especificacoes.json as funções de headsets e controles e o áudio dos microfones, com a origem de cada dado.

Só entram fatos (identificador e função), nunca código. O que a própria marca informa de formas diferentes fica de fora.
Rode depois de gerar_especificacoes.py e gerar_iluminacao.py.
Uso: python tools/gerar_funcoes.py <pasta com hc/lib/devices/ (HeadsetControl) e linux/xpad.c>
"""
import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ/"interface"), str(RAIZ/"tools")]
import gerar_iluminacao
from periferic import base

CITACAO = "somente citação"
LINUX, SDL = "ec4bfec84a86f7dc056c3d44d7bf27e394e2c2d7", "06b7a4570c46a175e1d3035aad861fd739d53d52"
FONTES = {
    "headsetcontrol": dict(licenca="GPL-3.0", url="https://github.com/Sapd/HeadsetControl/blob/17fc34ffe23904e6396646e036d8133670608d3e/lib/devices/"),
    "linux": dict(licenca="GPL-2.0-or-later", url=f"https://github.com/torvalds/linux/blob/{LINUX}/drivers/"),
    "sdl": dict(licenca="Zlib", url=f"https://github.com/libsdl-org/SDL/blob/{SDL}/src/joystick/hidapi/"),
    "samson": dict(licenca=CITACAO, url="https://samsontech.com/products/microphones/usb-microphones/"),
    "hyperx": dict(licenca=CITACAO, url="https://hyperx.com/blogs/press/"),
    "suporte-hyperx": dict(licenca=CITACAO, url="https://supportcenter.hyperx.com/articles/"),
    "shure": dict(licenca=CITACAO, url="https://pubs.shure.com/view/guide/"),
    "audio-technica": dict(licenca=CITACAO, url="https://docs.audio-technica.com/us/"),
    "rode": dict(licenca=CITACAO, url="https://rode.com/en/microphones/usb/"),
    "loja-razer": dict(licenca=CITACAO, url="https://www.razer.com/streaming-microphones/razer-seiren-v3-chroma"),
    "logitech": dict(licenca=CITACAO, url="https://www.logitech.com/en-us/products/headsets/"),
    "logitech-g": dict(licenca=CITACAO, url="https://www.logitechg.com/"),
}
CAPACIDADES = {
    "BATTERY_STATUS": "bateria", "SIDETONE": "retorno_voz", "MICROPHONE_VOLUME": "volume_microfone",
    "CHATMIX_STATUS": "mistura_jogo_chat", "EQUALIZER": "equalizador", "EQUALIZER_PRESET": "equalizador",
    "VOICE_PROMPTS": "avisos_voz", "INACTIVE_TIME": "desligamento_automatico", "LIGHTS": "luzes",
}
# O HeadsetControl descreve a família inteira; estes usam cabo e não têm bateria.
COM_FIO = {"046d:0a89", "046d:0aaa"}
# As luzes do arquivo podem ser só do Arctis Pro, que divide a lista com o Arctis 7.
FORA = {**dict.fromkeys(COM_FIO, {"bateria", "desligamento_automatico"}), **dict.fromkeys(("1038:1260", "1038:12ad"), {"luzes"})}
HEADSETS = {
    "atk_neptune_n9_v2_ultra": "373b", "fifine_ht6": "3142", "hyperx_cloud_2_wireless": "03f0", "hyperx_cloud_alpha_wireless": "03f0",
    "logitech_g535": "046d", "logitech_g633_g933_935": "046d", "logitech_gpro": "046d", "sennheiser_gsp370": "1395",
    "sony_inzone_h5": "054c", "steelseries_arctis_7": "1038",
}
SONY = ["vibracao", "giroscopio", "acelerometro", "touchpad", "bateria", "luzes"]
CARD, OMNI, BI, SUPER, ESTEREO = "cardioide", "omnidirecional", "bidirecional", "supercardioide", "estereo"


def funcoes(fonte, arquivo, lista):
    return {"funcoes": {"arquivo": arquivo, "fonte": fonte, "lista": list(lista)}}


def audio(fonte, arquivo, taxa=None, bits=None, padroes=()):
    d = dict(arquivo=arquivo, fonte=fonte, taxa_max_hz=taxa, bits_max=bits, padroes=list(padroes))
    return {"audio": {k: v for k, v in d.items() if v}}


def ler_headset(texto, pids, vid):
    """Funções declaradas em getCapabilities para os identificadores citados no arquivo."""
    achadas = [CAPACIDADES[x] for x in re.findall(r"B\(CAP_(\w+)\)", texto) if x in CAPACIDADES]
    ordem = [x for x in dict.fromkeys(CAPACIDADES.values()) if x in achadas]
    citados = {f"{vid}:{x.lower()}" for x in re.findall(r"0x([0-9a-fA-F]{4})\b", texto)} & set(pids)
    return {pid: [x for x in ordem if x not in FORA.get(pid, ())] for pid in sorted(citados)}


def ler_xpad(texto):
    """Só os controles da Microsoft: em outras marcas a tabela não diz se o aparelho tem motores."""
    saida = {}
    for pid, marcas, tipo in re.findall(r'\{ 0x045e, 0x(\w{4}), "[^"]*", ([\w| ]+), XTYPE_(\w+) \}', texto):
        if pid == "028f":  # Cabo de recarga do Xbox 360 sem fio: não leva os dados do controle.
            continue
        extras = [nome for marca, nome in (("MAP_PADDLES", "botoes_traseiros"), ("MAP_SHARE_BUTTON", "botao_compartilhar")) if marca in marcas]
        saida["045e:"+pid] = ["vibracao", *(["vibracao_gatilhos"] if tipo == "XBOXONE" else []), *extras]
    return saida


def conferidos():
    """Lido nas páginas e nos manuais das marcas em 29/12/2026."""
    saida = {}
    for pid in ("054c:05c4", "054c:09cc", "054c:0ba0"):
        saida[pid] = funcoes("linux", "hid/hid-playstation.c", SONY)
    saida["054c:0ce6"] = funcoes("sdl", "SDL_hidapi_ps5.c", [*SONY, "gatilhos_adaptaveis"])
    saida["054c:0df2"] = funcoes("sdl", "SDL_hidapi_ps5.c", [*SONY, "gatilhos_adaptaveis", "botoes_traseiros"])
    for pid in ("045e:02e0", "045e:02fd"):  # Os mesmos controles por Bluetooth, fora do xpad.
        saida[pid] = funcoes("sdl", "SDL_hidapi_xboxone.c", ["vibracao", "vibracao_gatilhos"])
    for pid in ("046d:c219", "046d:c21f"):
        saida[pid] = funcoes("logitech-g", "en-us/products/gamepads/f710-wireless-gamepad.html", ["vibracao"])
    saida["291d:385d"] = funcoes("headsetcontrol", "mchose_v9_pro.hpp", ["bateria"])
    saida["046d:0a44"] = funcoes("logitech", "h390-usb-headset.html", ["controles_cabo"])
    for pids, pagina, *dados in (
            ("17a0:0301 17a0:0304", "q2u", 48000, 16, [CARD]), ("17a0:0302 17a0:0305", "gomic", 48000, 16, [CARD, OMNI]),
            ("17a0:0303", "c01upro", 48000, 16, [SUPER]), ("17a0:0001", "c01u", 48000, 16), ("17a0:0100", "c03u", 48000, 16),
            ("17a0:0310", "meteormic", 48000, 16, [CARD]), ("17a0:0120", "meteorite", 48000, 16, [CARD]),
            ("17a0:0130", "gomicdirect", 44100, 16, [OMNI]), ("17a0:0241", "gtrackpro", None, 24, [CARD, BI, OMNI]),
            ("17a0:0311", "satellite", 96000, 24, [CARD, BI, OMNI]), ("17a0:0101", "ub1", 48000, 16, [OMNI])):
        for pid in pids.split():
            saida[pid] = audio("samson", pagina+"/", *dados)
    quatro = [ESTEREO, OMNI, CARD, BI]
    saida["0951:16df"] = audio("suporte-hyperx", "quadcast/hyperx-quadcast-microphone-specifications/68d6a71b1498c079f6b33ab0", 48000, 16, quatro)
    for pid in ("0951:171f", "03f0:0f8b", "03f0:048c"):
        saida[pid] = audio("suporte-hyperx", "quadcast-s/hyperx-quadcast-s-microphone-specifications/6ac68d30c21402d8fcd9fa65", 48000, 16, quatro)
    noticia = "new-duocast-gaming-microphone-and-white-variations-for-quadcast-s-and-solocast"
    saida["03f0:098c"] = audio("hyperx", noticia, 96000, 24, [CARD, OMNI])
    saida["03f0:0b8b"] = audio("hyperx", noticia, padroes=[CARD])  # A taxa e os bits dependem do firmware.
    saida["b58e:9e84"] = audio("logitech-g", "en-ch/products/streaming-gear/yeti-premium-usb-microphone.html", 48000, 16, [CARD, BI, OMNI, ESTEREO])
    saida["1532:056f"] = audio("loja-razer", None, 96000, 24, [SUPER])
    saida["14ed:1000"] = audio("shure", "MV5/en-US.pdf", 48000, 24, [CARD])
    saida["14ed:1002"] = audio("shure", "MV51/en-US.pdf", 48000, 24, [CARD])
    saida["0909:001c"] = audio("audio-technica", "AT2020USBplus_UM_V1_EN_web_211117.pdf", 48000, 16, [CARD])
    saida["19f7:0001"] = audio("rode", "podcaster", padroes=[CARD])  # As páginas da marca divergem na taxa e nos bits.
    return saida


def juntar(dados, novos, dispositivos):
    """Troca só os dois campos deste gerador; o resto do arquivo fica como está."""
    modelos = {pid: {k: v for k, v in m.items() if k not in ("funcoes", "audio")} for pid, m in dados["modelos"].items()}
    for pid, campos in novos.items():
        if pid in dispositivos:
            modelos.setdefault(pid, {}).update(campos)
    modelos = {pid: m for pid, m in sorted(modelos.items()) if m}
    usadas = {d["fonte"] for m in modelos.values() for d in m.values()}
    return {**dados, "fontes": {k: v for k, v in sorted((dados["fontes"] | FONTES).items()) if k in usadas}, "modelos": modelos}


def main(pasta):
    dispositivos = base.obter()["dispositivos"]
    novos = {pid: funcoes("linux", "input/joystick/xpad.c", x) for pid, x in ler_xpad((pasta/"linux/xpad.c").read_text("utf-8")).items()}
    for nome, vid in HEADSETS.items():
        texto = (pasta/f"hc/lib/devices/{nome}.hpp").read_text("utf-8")
        novos |= {pid: funcoes("headsetcontrol", nome+".hpp", x) for pid, x in ler_headset(texto, dispositivos, vid).items()}
    novos |= conferidos()
    dados = juntar(json.loads(gerar_iluminacao.DESTINO.read_text("utf-8")), novos, dispositivos)
    gerar_iluminacao.escrever(dados)
    print(sum("funcoes" in m for m in dados["modelos"].values()), "com funções,", sum("audio" in m for m in dados["modelos"].values()), "com áudio")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
