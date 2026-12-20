"""Opções comuns aos dispositivos com iluminação RGB."""
import re

MODOS = ("Static", "Breathing single", "Neon", "Off")
CORES = MODOS[:2]
NIVEIS = tuple(range(10, 101, 10))


def painel(niveis=NIVEIS):
    return dict(mode="Static", modes=list(MODOS), colors=list(CORES),
                brightness=100, levels=list(niveis))


def validar(ajuste, niveis=NIVEIS):
    modo = ajuste.get("mode")
    brilho = ajuste.get("brightness")
    cor = ajuste.get("color")
    if modo not in MODOS or (modo != "Off" and brilho not in niveis):
        raise ValueError("Efeito ou brilho incompatível.")
    if modo in CORES and not re.fullmatch("#[0-9a-fA-F]{6}", cor or ""):
        raise ValueError("Informe uma cor hexadecimal válida.")
    return modo, int(brilho) if modo != "Off" else 0, bytes.fromhex(cor[1:]) if modo in CORES else None
