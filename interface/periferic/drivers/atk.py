"""Obra derivada de OpenMouse/mouse-protocol, AGPL-3.0.
Formato de bateria documentado em docs/protocolo-m719-atk.md.
"""
from . import bateria


def consultar(canal, estado, eventos):
    estado.avisos.append("N9 PRO fora do catálogo de referência. Somente bateria experimental.")
    p = canal.trocar(4)
    if not 4 <= p[4] <= 10:
        raise ValueError("Resposta de bateria ATK incompleta.")
    bateria(estado, p[5], bool(p[6]))
    estado.bateria_mv = int.from_bytes(p[7:9], "big") or None
