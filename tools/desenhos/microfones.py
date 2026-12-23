"""Microfones."""
from .base import BRANCO, CLARO, ESCURO, LINHA, MEDIO, Desenho


def fifine_am8():
    d = Desenho(181, 382)

    def p(*pontos):
        return [(x / 2, y / 2, *resto) for x, y, *resto in pontos]

    # base redonda e haste
    d.bola(90.5, 353, 87, 27, cor=MEDIO)
    d.bola(90.5, 343, 87, 27, cor=BRANCO)
    d.bola(90.5, 341, 79, 22.5, cor=CLARO, esp=1)
    d.bola(90.5, 335, 18, 6, cor=LINHA)
    d.caixa(73, 317, 35, 18, 3, MEDIO)
    d.caixa(77, 278, 27, 41, 2, CLARO)
    d.traco((84, 282), (84, 316), linha=BRANCO, esp=3)
    # suporte em U: a parte de trás passa por baixo do corpo
    d.forma(p((66, 478, 0), (88, 478, 0), (90, 508), (112, 530), (222, 552), (258, 544), (276, 512), (278, 290, 0),
              (316, 290, 0), (314, 524), (290, 566), (236, 580), (108, 558), (72, 524)), cor=MEDIO)
    d.traco(*p((302, 300), (300, 520), (280, 553), (234, 566), (110, 544), (80, 512)), linha=CLARO, esp=3)
    # botão de ajuste do lado esquerdo
    d.caixa(21, 117, 19, 27, 5, MEDIO, giro=16)
    # corpo: frente com os controles e lateral com a marca
    d.forma(p((107, 168, 0), (285, 224, 0), (222, 498, 0), (112, 446, 0), (10, 426, 0)), cor=CLARO)
    d.forma(p((232, 206, 0), (285, 224, 0), (222, 498, 0), (150, 462, 0)), cor=MEDIO, linha=None)
    d.traco(*p((232, 206), (150, 462)), linha=BRANCO, esp=2.5)
    # espuma
    d.forma(p((166, 14, 0), (182, 6), (318, 46), (330, 62, 0), (285, 224, 0), (107, 168, 0)), cor=LINHA)
    d.traco(*p((262, 30), (232, 206)), linha=MEDIO, esp=1.4)
    for i in range(6):
        for j in range(8):
            x, y = 170 + j * 18 - i * 10, 36 + j * 5.6 + i * 24
            d.bola(x / 2, y / 2, .9, cor=ESCURO, linha=None)
    d.traco(*p((107, 168), (285, 224)), linha=ESCURO, esp=1.6)
    # faixa de luz e fundo com as entradas USB, fone e XLR
    d.forma(p((8, 446, 0), (106, 466, 0), (214, 520, 0), (168, 524), (62, 502), (14, 468)), cor=LINHA)
    d.forma(p((10, 426, 0), (112, 446, 0), (222, 498, 0), (216, 520, 0), (106, 467, 0), (6, 447, 0)), cor=BRANCO, linha=ESCURO, esp=1.4)
    d.bola(60, 243, 10, 6, cor=MEDIO, giro=16)
    d.bola(60, 243, 5.5, 3, cor=ESCURO, linha=None, giro=16)
    d.caixa(28, 233, 9, 3, 1.5, ESCURO, None, giro=14)
    d.bola(46, 238, 2, 1.4, cor=ESCURO, linha=None)
    # toque de mudo e botões de ganho e de fone
    d.bola(73.5, 111, 10.5, 10, cor=BRANCO)
    d.bola(73.5, 111, 2.6, cor=None, linha=ESCURO, esp=1.2)
    for x, y in ((60, 136), (47, 172)):
        d.bola(x - 5, y + 1, 12.5, 12, cor=LINHA)
        d.bola(x + 1, y - .5, 12, 11.5, cor=BRANCO)
        d.bola(x + 1, y - .5, 8, 7.6, cor=MEDIO, linha=None)
        d.traco((x - 3, y + 2), (x - 9, y + 5), linha=ESCURO, esp=1.6)
    # botão de ajuste do lado direito, na frente do suporte
    d.caixa(131, 124, 14, 28, 4, MEDIO, giro=10)
    d.caixa(140, 125, 22, 29, 6, BRANCO, giro=10)
    d.traco((157, 129), (154, 153), linha=MEDIO, esp=2)
    return d


DESENHOS = {"fifine-am8": fifine_am8}

MODELOS = {"3142:a008": "fifine-am8", "3142:a010": "fifine-am8"}
