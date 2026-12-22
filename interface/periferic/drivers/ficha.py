"""Executa leituras descritas por uma ficha da HarknessHIDLib.
A ficha só escolhe consultas de uma lista fechada. O Canal monta e confere os pacotes.
"""
from . import bateria


def dado(p, posicao):
    if posicao >= p[4]:
        raise ValueError("A resposta não traz o dado indicado pela ficha.")
    return p[5 + posicao]


def consultar_bateria(canal, leitura, estado):
    ligado = leitura["ligado"]
    if not dado(canal.trocar(ligado["consulta"]), ligado["posicao"]):
        estado.online = False
        estado.avisos.append("Receptor detectado. O dispositivo pode estar dormindo ou desligado.")
        return
    p = canal.trocar(leitura["consulta"])
    nivel = leitura["nivel"]
    carregando = any(dado(p, c["posicao"]) & c["mascara"] for c in leitura["carregando"])
    bateria(estado, (dado(p, nivel["posicao"]) & nivel["mascara"]) * nivel["fator"], carregando)
    estado.capacidades.add("bateria")
    estado.fonte_bateria = "HarknessHIDLib · Compx"
