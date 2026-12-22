"""HarknessU, o driver genérico: atende qualquer aparelho pelos padrões do Windows e do HID."""
from . import teclado, logitech, headsets, familias, lampadas, marcas, via

TIPOS = {"teclado", "mouse", "headset"}
# Funções feitas pelo Windows, sem comando próprio do modelo.
FUNCOES = {"mouse": ("remapeamento", "ponteiro"), "teclado": ("remapeamento",),
           "headset": ("volume", "microfone"), "microfone": ("microfone",)}


def funcoes(tipo):
    return FUNCOES.get(tipo, ())


def consultar(hid, info, itens, estado):
    if info.tipo not in TIPOS:
        return
    inicio = len(estado.avisos)
    if not info.numero:  # As coleções do receptor não dizem de qual aparelho é a bateria.
        teclado.consultar_padrao(info.vid_pid, itens, estado)
    if info.conflitos:
        estado.avisos.extend(info.conflitos)
        return
    try:
        lampadas.consultar(hid, itens, estado)
    except (OSError, ValueError) as exc:
        estado.avisos.append(f"Iluminação Dinâmica · {exc}")
    try:
        via.consultar(hid, info, itens, estado)
    except (OSError, ValueError) as exc:
        estado.avisos.append(f"VIA · {exc}")
    try:
        fim = len(estado.avisos)
        marcas.consultar(hid, info, itens, estado)
        if estado.bateria_percent is not None or not estado.online:
            del estado.avisos[inicio:fim]
    except (OSError, ValueError) as exc:
        estado.avisos.append(f"{marcas.MARCAS[info.familia].NOME} · {exc}")
    if estado.bateria_percent is not None and info.vid != 0x046d:
        return
    if info.vid == 0x046d:
        try:
            logitech.consultar(hid, info, itens, estado)
        except (OSError, ValueError) as exc:
            estado.avisos.append(f"Falha na leitura HID++ · {exc}")
        if estado.bateria_percent is not None:
            del estado.avisos[inicio:]
    elif info.tipo == "headset":
        porta = headsets.canal(info.vid_pid, itens, info.familia)
        if porta:
            try:
                fim = len(estado.avisos)
                headsets.consultar(hid, info.vid_pid, porta, estado, info.familia)
                del estado.avisos[inicio:fim]
            except (OSError,ValueError) as exc:
                estado.avisos.append(f"Headset HID · {exc}")
    if estado.bateria_percent is None and familias.atende(info.vid_pid, info.familia):
        try:
            familias.consultar(hid,info,itens,estado)
        except (OSError,ValueError) as exc:
            estado.avisos.append(f"Família HID · {exc}")
        if estado.bateria_percent is not None:
            del estado.avisos[inicio:]
    if info.tipo == "teclado":
        teclado.avisar_receptor(info.vid_pid, estado)
