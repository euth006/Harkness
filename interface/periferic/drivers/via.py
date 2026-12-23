"""Teclados com firmware QMK/VIA por cabo. Só consultas.
Referência GPL: qmk/qmk_firmware, quantum/via.h e via.c, e the-via/app, src/utils/keyboard-api.ts.
O mesmo canal aceita gravar, apagar e reiniciar o teclado, por isso as perguntas são fixas.
O texto das macros não é lido, porque pode ter senhas.
"""
from time import monotonic

from . import familias
from ..hid_io import escrever
from .logitech import caminho, memoria

CANAL = (0xff60, 0x61)  # Canal que o próprio VIA usa para reconhecer um teclado.
PROTOCOLO, FIRMWARE, MACROS, CAMADAS = b"\x01", b"\x02\x04", b"\x0c", b"\x11"
# Brilho de cada tipo de luz do QMK: backlight, rgblight, RGB matrix e LED matrix.
LUZES = tuple(bytes([8, canal, 1]) for canal in (1, 2, 3, 5))


def porta(info, itens):
    if info.familia == "via" and info.tipo == "teclado" and not info.conflitos:
        return caminho([i for i in itens if i.get("bus_type") != 2], *CANAL)


def pedir(dev, pergunta, tamanho):
    """Bytes que seguem a pergunta na resposta; None quando o firmware não a conhece."""
    for _ in range(8):
        if not dev.read(32, 1):
            break
    escrever(dev, (b"\0" + pergunta).ljust(33, b"\0"), "Consulta VIA incompleta.")
    limite = monotonic() + .5
    while (tempo := limite - monotonic()) > 0:
        r = bytes(dev.read(32, max(1, int(tempo * 1000))))
        if not r:
            break
        if len(r) == 32 and r[0] == 0xff and r[1:len(pergunta)] == pergunta[1:]:
            return None
        if len(r) == 32 and r.startswith(pergunta):
            return r[len(pergunta):len(pergunta) + tamanho]
    raise OSError("O teclado não respondeu no canal VIA.")


def ler(dev):
    """(firmware, tecnicos, detectados) informados pelo teclado."""
    protocolo = int.from_bytes(pedir(dev, PROTOCOLO, 2) or b"", "big")
    if not protocolo:
        raise OSError("O teclado não informou a versão do protocolo VIA.")
    firmware, tecnicos, detectados = None, {"Protocolo do teclado": f"VIA {protocolo}"}, set()
    if protocolo >= 8:
        camadas, macros = pedir(dev, CAMADAS, 1), pedir(dev, MACROS, 1)
        if camadas and 1 <= camadas[0] <= 32:
            tecnicos["Camadas de teclas"] = str(camadas[0])
            detectados.add("memoria")
        if macros:
            tecnicos["Macros na memória"] = str(macros[0])
    if protocolo >= 11:  # Antes disto, o firmware e a luz usavam outros códigos.
        # Zero é o valor de fábrica do QMK quando o fabricante não numera o firmware.
        firmware = str(int.from_bytes(pedir(dev, FIRMWARE, 4) or b"", "big") or "") or None
        if any(pedir(dev, luz, 1) for luz in LUZES):
            detectados.add("iluminacao")
    return firmware, tecnicos, detectados


def consultar(hid, info, itens, estado):
    path = porta(info, itens)
    if not path:
        return
    fixos = memoria(hid, "via", path, info.vid_pid)
    if "lido" not in fixos:
        if (familias.descritor(path) or ())[:4] != (*CANAL, 33, 33):
            return
        dev = hid.device()
        try:
            dev.open_path(path)
            fixos["lido"] = ler(dev)
        finally:
            dev.close()
    estado.firmware, tecnicos, detectados = fixos["lido"]
    estado.tecnicos.update(tecnicos)
    estado.detectados |= detectados
