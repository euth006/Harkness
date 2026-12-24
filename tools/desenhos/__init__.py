"""Desenhos 2D próprios do Harkness, em branco e cinza, um para cada aparelho.

Cada função desenha as formas do modelo do zero. Nenhuma foto entra no SVG. A logo da marca entra por cima, de logos.py,
onde a foto de consulta mostra que ela aparece no aparelho.
"""
from . import controles, logos, microfones, mouses, teclados
from .base import ESCURO

# Identificador USB e nome do desenho.
MODELOS = {**mouses.MODELOS, **teclados.MODELOS, **controles.MODELOS, **microfones.MODELOS}


def desenhar(nome):
    for modulo in (mouses, teclados, controles, microfones):
        if nome in modulo.DESENHOS:
            d = modulo.DESENHOS[nome]()
            if nome in logos.POSICOES:
                d.itens.append(f'<path d="{logos.caminho(nome, d.dx)}" fill="{ESCURO}"/>')
            return d.svg()
    raise KeyError(nome)
