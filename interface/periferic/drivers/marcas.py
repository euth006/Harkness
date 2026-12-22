"""Leituras próprias de cada marca. Um modelo fora da tabela da marca não recebe nada."""
from time import monotonic

from contrato import Conexao, EstadoDispositivo
from . import asus, corsair, razer, steelseries
from .logitech import memoria

MARCAS = {"razer": razer, "corsair": corsair, "asus": asus, "steelseries": steelseries}
VALIDADE = 10  # Segundos. Perguntas seguidas podem travar o ponteiro por instantes.
CAMPOS = ("dpi", "dpi_estagios", "estagio_ativo", "polling_hz", "firmware")
BATERIA = ("bateria_percent", "bateria_estado", "fonte_bateria")


def atende(info):
    marca = MARCAS.get(info.familia)
    return bool(marca and marca.conhecido(info.vid_pid) and not info.conflitos and info.conexao != Conexao.BLUETOOTH)


def conexao(pid):
    """Conexão que o identificador indica; None quando a fonte não a informa."""
    return next((c for m in MARCAS.values() if (c := m.conexao(pid))), None)


def consultar(hid, info, itens, estado):
    if not atende(info):
        return
    marca, pid = MARCAS[info.familia], info.vid_pid
    fixos = memoria(hid, info.familia, pid, tuple(sorted({i["path"] for i in itens if i.get("path")})))
    instante, lido = fixos.get("lido", (0, None))
    if lido is None or monotonic() - instante > VALIDADE:
        fixos["canal"] = canal = fixos.get("canal") or marca.canal(pid, itens)
        if not canal:
            raise OSError("O canal de controle não foi encontrado neste aparelho.")
        lido = EstadoDispositivo(estado.id, conexao=info.conexao)
        dev = hid.device()
        try:
            dev.open_path(canal[0])
            marca.ler(dev, info, canal[1], lido, fixos)
        finally:
            dev.close()
        if lido.online:
            fixos["lido"] = monotonic(), lido
    if not lido.online:
        estado.online = False
        estado.avisos.extend(lido.avisos)
        return
    com_bateria = lido.bateria_percent is not None
    for campo in CAMPOS + (BATERIA if com_bateria else ()):
        if valor := getattr(lido, campo):
            setattr(estado, campo, valor)
    estado.detectados |= lido.detectados
    if com_bateria:
        estado.capacidades.add("bateria")
