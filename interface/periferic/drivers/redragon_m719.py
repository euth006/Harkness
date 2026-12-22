"""Obra derivada de OpenMouse/mouse-protocol, AGPL-3.0.
Adaptado de src/redragon/m719-pro.ts. Vetores em docs/protocolo-m719-atk.md.
"""
from contrato import Evento, Conexao
from . import bateria


def notificacao(p):
    if p[0] != 10 or p[4] < 3:
        return []
    eventos = []
    if p[5] & 1 and (p[6] & 15) < 5:
        eventos.append(Evento("estagio_dpi", "25a7:fa7e", {"estagio": (p[6] & 15) + 1}))
    if p[5] & 2 and (p[7] & 15) < 5:
        eventos.append(Evento("perfil", "25a7:fa7e", {"perfil": (p[7] & 15) + 1}))
    return eventos


def consultar(canal, estado, eventos):
    def receber(p):
        eventos.extend(notificacao(p))

    cabo = estado.conexao == Conexao.COM_FIO
    if not cabo:
        p = canal.trocar(3, evento=receber)
    if not cabo and not (p[5] if p[4] == 1 else p[5] or p[4]):
        estado.online = False
        estado.avisos.append("Receptor detectado. O mouse pode estar dormindo ou desligado.")
        return
    try:
        p = canal.trocar(1, bytes.fromhex("17 2a 3d 50"), evento=receber)
        if p[5:9] == bytes([70, 145, 7, 87]):
            canal.trocar(2, b"\x01")
        else:
            estado.avisos.append("Resposta de inicialização inesperada.")
    except TimeoutError:
        estado.avisos.append("Inicialização sem resposta. Tentando consultar a bateria.")
    p = canal.trocar(4, evento=receber)
    if not (p[4] or p[5] or p[6]):
        raise ValueError("O receptor não informou a bateria.")
    bateria(estado, (p[5] & 127) * 10, bool(p[6] or p[5] & 128))
    for ev in eventos:
        if ev.tipo == "estagio_dpi":
            estado.estagio_ativo = ev.dados["estagio"]
        elif ev.tipo == "perfil":
            estado.perfil_ativo = ev.dados["perfil"]
