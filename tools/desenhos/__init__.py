"""Desenhos 2D próprios do Harkness, em branco e cinza, um para cada aparelho.

Cada função desenha as formas do modelo do zero. Nenhuma foto ou logotipo entra no SVG.
"""
from . import controles, mouses, teclados

# Identificador USB e nome do desenho.
MODELOS = {**mouses.MODELOS, **teclados.MODELOS, **controles.MODELOS}


def desenhar(nome):
    for modulo in (mouses, teclados, controles):
        if nome in modulo.DESENHOS:
            return modulo.DESENHOS[nome]().svg()
    raise KeyError(nome)
