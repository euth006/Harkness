"""HID++ 2.0, endereço direto. Consultas de bateria sem alterar configurações."""
from contrato import Conexao, EstadoBateria
from .logitech_g203 import Hidpp


def ler(canal):
    # 0x1004 só fornece porcentagem quando a capacidade State of Charge existe.
    indice = canal.indice(0x1004)
    if 0 < indice < 0xff and canal.pedir(indice, 0)[1] & 2:
        nivel, _, status = canal.pedir(indice, 1)[:3]
        if nivel <= 100:
            return nivel, status, "1004"
    indice = canal.indice(0x1000)
    if 0 < indice < 0xff:
        nivel, _, status = canal.pedir(indice, 0)[:3]
        if nivel <= 100:
            return nivel, status, "1000"


def consultar(hid, info, itens, estado):
    if info.vid != 0x046d or info.tipo not in ("mouse", "teclado"):
        return
    if 0xc500 <= info.pid <= 0xc5ff:
        return
    bt = info.conexao == Conexao.BLUETOOTH
    if not bt and info.conexao != Conexao.COM_FIO:
        return
    if any(t in info.nome.casefold() for t in ("receiver", "receptor", "dongle", "unifying", "bolt")):
        return
    uso = (0xff43, 0x0202) if bt else (0xff00, 2)
    caminhos = {d["path"] for d in itens if d.get("path") and
                (d.get("usage_page"), d.get("usage")) == uso}
    if len(caminhos) != 1:
        return
    dev = hid.device()
    try:
        dev.open_path(caminhos.pop())
        resposta = ler(Hidpp(dev, bluetooth=bt))
    finally:
        dev.close()
    if resposta is None:
        return
    nivel, status, recurso = resposta
    estado.bateria_percent = nivel
    estado.fonte_bateria = f"Logitech HID++ · 0x{recurso}"
    estado.capacidades.add("bateria")
    estado.bateria_estado = {
        0: EstadoBateria.DESCARREGANDO, 1: EstadoBateria.CARREGANDO,
        2: EstadoBateria.CARREGANDO, 3: EstadoBateria.CHEIA,
    }.get(status, EstadoBateria.DESCONHECIDO)
