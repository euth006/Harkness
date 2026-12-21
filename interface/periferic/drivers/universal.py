"""Consulta os padrões do sistema antes de tentar um protocolo específico."""
from . import teclado, logitech_bateria, headsets, familias

TIPOS = {"teclado", "mouse", "headset"}


def consultar(hid, info, itens, estado):
    if info.tipo not in TIPOS:
        return
    inicio = len(estado.avisos)
    teclado.consultar_padrao(info.vid_pid, itens, estado)
    if info.conflitos:
        estado.avisos.extend(info.conflitos)
        return
    if estado.bateria_percent is not None:
        return
    if info.vid == 0x046d:
        try:
            logitech_bateria.consultar(hid, info, itens, estado)
        except (OSError, ValueError) as exc:
            estado.avisos.append(f"Falha na leitura HID++ · {exc}")
        if estado.bateria_percent is not None:
            del estado.avisos[inicio:]
    elif info.tipo == "headset":
        porta = headsets.canal(info.vid_pid, itens)
        if porta:
            try:
                fim = len(estado.avisos)
                headsets.consultar(hid, info.vid_pid, porta, estado)
                del estado.avisos[inicio:fim]
            except (OSError,ValueError) as exc:
                estado.avisos.append(f"Headset HID · {exc}")
    if estado.bateria_percent is None and info.vid_pid in (familias.IDS):
        try:
            familias.consultar(hid,info,itens,estado)
        except (OSError,ValueError) as exc:
            estado.avisos.append(f"Família HID · {exc}")
        if estado.bateria_percent is not None:
            del estado.avisos[inicio:]
    if info.tipo == "teclado":
        teclado.avisar_receptor(info.vid_pid, estado)
