"""Mouses vistos de cima. Medidas em unidades do desenho, com o eixo do mouse perto de x=110."""
from math import cos, pi, sin

from .base import BRANCO, CLARO, ESCURO, LINHA, MEDIO, PONTO, Desenho


def tela(largura=220, altura=340, eixo=None, fator=1.35):
    d = Desenho(largura, altura)
    d.eixo, d.fator = eixo or largura / 2, fator
    return d


def cabo(d, x=110, y=26):
    d.caixa(x - 2.5, 0, 5, y + 4, 2, MEDIO)
    d.caixa(x - 5, y - 14, 10, 18, 3, LINHA)


def roda(d, x, y, w=14, h=40, folga=4, riscos=6):
    d.caixa(x - w / 2 - folga, y - folga, w + 2 * folga, h + 2 * folga, w / 2 + folga, MEDIO)
    d.caixa(x - w / 2, y, w, h, w / 2.4, BRANCO)
    for i in range(1, riscos):
        d.caixa(x - w / 2 + 2, y + h * i / riscos - .5, w - 4, 1, .5, LINHA, None)


def painel(d, x, y, linhas, colunas, w, h, passo=2.5, r=5):
    """Teclas laterais mostradas ao lado do mouse, já que de cima elas somem."""
    for i in range(linhas):
        for j in range(colunas):
            d.caixa(x + j * (w + passo), y + i * (h + passo), w, h, r, BRANCO)


# Contornos usados por mais de uma geração do mesmo formato.
DEATHADDER = [(66, 34, 0), (86, 26), (100, 30, 0), (120, 30, 0), (136, 26), (158, 36, 0), (163, 70), (156, 120),
              (155, 165), (165, 215), (163, 268), (142, 310), (110, 322), (76, 311), (54, 270), (50, 216),
              (59, 165), (59, 118), (56, 72)]
MX518 = [(76, 30), (110, 21), (142, 29), (158, 66), (158, 125), (168, 190), (167, 250), (144, 303), (106, 320),
         (68, 304), (45, 254), (46, 196), (61, 140), (62, 80)]
EXPLORER = [(76, 32), (108, 24), (142, 32), (158, 74), (158, 140), (170, 210), (164, 272), (134, 314), (98, 320),
            (64, 300), (47, 244), (52, 186), (56, 140), (54, 100), (62, 66)]
NAGA = [(70, 32, 0), (92, 24), (103, 28, 0), (119, 28, 0), (132, 24), (156, 34, 0), (165, 80), (166, 140), (178, 200),
        (176, 262), (150, 308), (112, 321), (76, 308), (54, 266), (50, 200), (53, 130), (58, 74)]


def m705():
    d = tela()
    d.forma([(80, 26), (112, 18), (142, 26), (160, 70), (160, 130), (170, 200), (164, 262), (136, 308), (100, 314),
             (62, 292), (40, 236), (44, 176), (58, 140), (60, 80)], cor=MEDIO)
    d.forma([(84, 27), (112, 19), (141, 27), (157, 70), (156, 130), (165, 200), (158, 258), (132, 300), (104, 302),
             (82, 262), (78, 200), (72, 140), (70, 76)])
    d.traco((111, 20), (111, 38)); d.traco((111, 112), (111, 134), (90, 150), (74, 150))
    d.traco((111, 134), (134, 150), (157, 146))
    roda(d, 111, 42, 17, 46); d.caixa(104, 97, 14, 12, 4, BRANCO)
    d.forma([(62, 112), (70, 112), (74, 140), (66, 142)], cor=BRANCO)
    d.forma([(58, 146), (72, 146), (77, 176), (64, 178)], cor=BRANCO)
    d.bola(60, 226, 9, 17, CLARO, giro=14)
    return d


def space_navigator():
    d = Desenho(240, 220)
    d.forma([(30, 132), (120, 112), (210, 132), (224, 168), (214, 200), (120, 214), (26, 200), (16, 168)], cor=MEDIO)
    d.bola(120, 136, 90, 24, BRANCO); d.bola(120, 133, 76, 18, LINHA)
    d.traco((18, 172), (120, 192), (222, 172), esp=1.2)
    d.forma([(66, 44), (120, 36), (174, 44), (176, 62), (164, 86), (172, 124), (120, 138), (68, 124), (76, 86), (64, 62)])
    d.bola(120, 44, 55, 14, BRANCO); d.bola(120, 43, 40, 9, CLARO)
    d.traco((73, 78), (120, 88), (167, 78)); d.traco((71, 110), (120, 121), (169, 110), esp=1.2)
    d.caixa(28, 150, 9, 22, 4.5, BRANCO, giro=16); d.caixa(203, 150, 9, 22, 4.5, BRANCO, giro=-16)
    return d


def intellimouse_optical():
    d = tela(); cabo(d)
    d.simetrica([(110, 26), (78, 32), (62, 70), (58, 130), (50, 190), (50, 250), (72, 304), (110, 318)], cor=MEDIO)
    d.par(d.forma, [(100, 34, 0), (82, 38), (69, 74), (66, 132, 0), (84, 140), (102, 152, 0), (96, 110), (96, 60)], cor=CLARO)
    d.simetrica([(110, 164), (84, 150), (74, 176), (60, 216), (60, 262), (80, 302), (110, 312)], cor=CLARO)
    roda(d, 110, 50, 19, 50)
    d.par(d.forma, [(58, 132), (68, 142), (74, 172), (62, 206), (52, 214), (57, 170)], cor=BRANCO)
    return d


def magic(porta):
    d = Desenho(360, 330)
    for x in (0, 180):
        d.forma([(40 + x, 26), (82 + x, 16), (124 + x, 26), (142 + x, 70), (146 + x, 165), (142 + x, 260), (124 + x, 304),
                 (82 + x, 314), (40 + x, 304), (22 + x, 260), (18 + x, 165), (22 + x, 70)], cor=CLARO if not x else MEDIO)
    d.traco((30, 60), (26, 165), (30, 270), esp=1.2); d.traco((134, 60), (138, 165), (134, 270), esp=1.2)
    for x in (202, 314):
        d.caixa(x, 50, 8, 230, 4, BRANCO)
    d.bola(262, 72, 8, cor=ESCURO)
    if porta:
        d.caixa(253, 98, 18, 30, 9, BRANCO); d.bola(262, 106, 6, cor=MEDIO)
        d.caixa(253, 282, 18, 7, 3.5, ESCURO)
        d.traco((230, 180), (294, 180), esp=1.2); d.traco((237, 192), (287, 192), esp=1.2)
    else:
        d.caixa(224, 110, 76, 176, 12, CLARO); d.caixa(251, 120, 22, 9, 4.5, LINHA)
        d.caixa(274, 65, 26, 14, 7, BRANCO); d.bola(281, 72, 6, cor=MEDIO)
        d.traco((224, 200), (300, 200), esp=1.2)
    return d


def mighty_mouse():
    d = tela(); cabo(d, y=22)
    d.simetrica([(110, 22), (72, 30), (52, 76), (48, 170), (52, 262), (74, 308), (110, 318)])
    d.simetrica([(110, 30), (78, 38), (61, 80), (57, 170)], cor=BRANCO, linha=None)
    d.traco((57, 172), (110, 192), (163, 172), esp=1.2)
    d.bola(110, 76, 11, cor=MEDIO); d.bola(110, 76, 7, cor=BRANCO)
    d.par(d.forma, [(48, 150), (55, 160), (56, 186), (49, 198)], cor=ESCURO)
    return d


def apple_puck():
    d = Desenho(250, 270); d.caixa(122, 0, 6, 30, 2, MEDIO); d.caixa(114, 14, 22, 22, 5, LINHA)
    d.bola(125, 145, 112, 112, CLARO)
    d.par(d.forma, [(58, 60, 0), (84, 100), (92, 145), (82, 192), (48, 226, 0), (20, 186), (13, 145), (24, 98)], cor=MEDIO)
    d.par(d.traco, [(52, 84), (70, 145), (48, 202)], esp=1.2)
    d.traco((68, 50), (125, 66), (182, 50)); d.traco((66, 214), (125, 200), (184, 214)); d.traco((56, 232), (125, 220), (194, 232), esp=1.2)
    d.bola(125, 128, 24, 24, BRANCO); d.bola(125, 128, 12, 12, MEDIO)
    d.bola(125, 48, 12, 4, MEDIO)
    return d


def explorer_3():
    d = tela(); cabo(d)
    d.forma(EXPLORER, cor=MEDIO)
    d.forma([(76, 35), (108, 26), (142, 34), (158, 76), (160, 140), (166, 208), (156, 262), (112, 298), (68, 266), (66, 200), (68, 140), (66, 80)])
    d.traco((109, 26), (109, 44)); d.traco((109, 106), (109, 142)); d.traco((67, 146), (109, 142), (160, 150))
    roda(d, 109, 50, 20, 48)
    d.forma([(52, 98), (63, 90), (67, 132), (56, 138)], cor=BRANCO)
    d.forma([(56, 144), (68, 139), (69, 184), (51, 192)], cor=BRANCO)
    d.forma([(84, 292), (110, 300), (138, 290), (130, 312), (110, 317), (92, 313)], cor=BRANCO)
    return d


def explorer_4():
    d = tela(); cabo(d)
    d.forma([(70, 40), (108, 24), (148, 38), (164, 90), (162, 150), (172, 220), (160, 284), (124, 320), (88, 314),
             (52, 276), (44, 216), (56, 160), (54, 96)], cor=LINHA)
    d.forma([(72, 41), (108, 25), (146, 39), (156, 92), (146, 150), (160, 214), (150, 270), (118, 304), (88, 290), (64, 226), (70, 156), (62, 96)])
    d.forma([(94, 28), (108, 25), (122, 28), (126, 84), (120, 128), (108, 138), (96, 128), (90, 84)], cor=MEDIO)
    roda(d, 108, 48, 19, 52, 3); d.traco((63, 118), (92, 130)); d.traco((152, 120), (124, 130))
    d.traco((74, 176), (110, 162), (148, 170), esp=1.2)
    d.forma([(55, 122), (66, 126), (69, 158), (57, 162)], cor=BRANCO); d.forma([(55, 168), (67, 164), (64, 200), (51, 202)], cor=BRANCO)
    return d


def pro_intellimouse():
    d = tela(); cabo(d)
    d.forma(EXPLORER)
    d.forma([(62, 72), (69, 100), (68, 150), (70, 210), (84, 270), (92, 318), (64, 300), (47, 244), (52, 186), (56, 140), (54, 100)], cor=MEDIO)
    d.forma([(153, 62), (150, 130), (158, 200), (150, 262), (134, 313), (164, 272), (170, 210), (158, 140), (158, 74)], cor=MEDIO)
    d.traco((109, 25), (109, 46)); d.traco((109, 104), (109, 150)); d.traco((69, 154), (109, 150), (156, 154))
    roda(d, 109, 52, 17, 46, 5, 8)
    d.forma([(52, 104), (63, 97), (65, 134), (56, 140)], cor=BRANCO); d.forma([(56, 146), (66, 142), (67, 184), (52, 190)], cor=BRANCO)
    for i in range(5):
        for j in range(3):
            d.bola(56 + j * 6 + i * 2.4, 216 + i * 14, 1.6, cor=LINHA, linha=None)
    d.traco((104, 306), (120, 302), (134, 292), linha=ESCURO, esp=3)
    return d


def g5(ano):
    d = tela(); cabo(d)
    d.forma(MX518, cor=MEDIO)
    d.forma([(78, 31), (110, 22), (140, 30), (153, 66), (150, 124), (156, 190), (152, 250), (134, 292), (106, 302), (84, 270), (74, 200), (70, 140), (70, 80)])
    d.traco((110, 22), (110, 40)); d.traco((110, 128), (110, 152)); d.traco((72, 156), (110, 152), (152, 156))
    d.caixa(103, 40, 14, 8, 3, BRANCO); roda(d, 110, 52, 16, 40); d.caixa(103, 98, 14, 9, 3, BRANCO); d.caixa(103, 110, 14, 9, 3, BRANCO)
    for i in range(3):
        d.bola(88, 100 + i * 9, 2.2, cor=ESCURO, linha=None)
    if ano == 2005:
        d.forma([(56, 132), (68, 126), (74, 176), (58, 184)], cor=BRANCO)
        d.forma([(76, 200), (114, 214), (155, 196), (152, 250), (134, 292), (106, 302), (84, 270)], cor=LINHA)
        d.traco((78, 214), (114, 228), (155, 210), esp=1.2); d.traco((80, 230), (114, 244), (154, 226), esp=1.2)
    else:
        d.forma([(58, 112), (69, 108), (71, 138), (59, 142)], cor=BRANCO); d.forma([(56, 148), (71, 144), (75, 180), (57, 186)], cor=BRANCO)
        for t in ([(74, 190), (96, 204), (90, 232), (112, 246), (106, 300)], [(96, 204), (124, 194), (154, 204)], [(112, 246), (138, 236), (154, 246)],
                  [(124, 194), (138, 236), (128, 292)], [(90, 232), (80, 244)], [(84, 160), (96, 204)], [(134, 158), (124, 194)]):
            d.traco(*[(*p, 0) for p in t], esp=1.3)
    return d


def mx400():
    d = tela(); cabo(d)
    d.simetrica([(110, 24), (78, 32), (62, 76), (62, 140), (54, 200), (58, 260), (80, 304), (110, 314)], cor=MEDIO)
    d.simetrica([(110, 25), (88, 32), (80, 76), (84, 140), (76, 210), (82, 262), (110, 288)])
    d.par(d.forma, [(78, 34), (66, 76), (66, 140), (58, 200), (62, 250), (74, 262), (70, 206), (78, 140), (74, 78)], cor=BRANCO)
    d.traco((110, 26), (110, 42)); d.traco((110, 108), (110, 150)); d.traco((84, 146), (110, 150), (136, 146))
    roda(d, 110, 47, 15, 40); d.caixa(105, 96, 10, 10, 5, BRANCO)
    d.forma([(56, 136), (63, 128), (64, 166), (55, 176)], cor=ESCURO)
    return d


def m100():
    d = tela(200, 310, fator=1.4); cabo(d, 100, 30)
    d.simetrica([(100, 30), (66, 38), (50, 84), (54, 150), (46, 210), (58, 268), (100, 288)])
    d.traco((100, 31), (100, 48)); d.traco((100, 98), (100, 140)); d.traco((53, 146), (100, 140), (147, 146))
    roda(d, 100, 53, 14, 38)
    d.par(d.forma, [(50, 156), (60, 176), (58, 236), (50, 236), (46, 206)], cor=MEDIO)
    d.traco((66, 270), (100, 278), (134, 270), esp=1.2)
    return d


def m185():
    d = tela(200, 290, fator=1.4)
    d.simetrica([(100, 14), (62, 22), (42, 66), (46, 130), (38, 190), (54, 252), (100, 272)], cor=LINHA)
    d.simetrica([(100, 18), (68, 26), (52, 68), (60, 130), (48, 196), (62, 244), (100, 260)])
    d.simetrica([(100, 18), (68, 26), (52, 68), (60, 122), (100, 132)], cor=BRANCO)
    d.traco((100, 18), (100, 34)); d.traco((100, 86), (100, 132))
    roda(d, 100, 40, 15, 38); d.caixa(97, 98, 6, 12, 3, MEDIO)
    d.caixa(86, 236, 28, 5, 2.5, MEDIO)
    return d


def m570():
    d = tela(250, 330, fator=1.08)
    d.forma([(112, 26), (150, 18), (190, 30), (210, 80), (212, 150), (222, 220), (206, 284), (164, 314), (116, 304),
             (74, 262), (42, 204), (34, 140), (56, 92), (92, 70)], cor=MEDIO)
    d.forma([(114, 28), (150, 20), (188, 32), (205, 82), (204, 150), (212, 220), (194, 272), (158, 292), (128, 258), (120, 190), (112, 130), (104, 72)])
    d.traco((153, 20), (153, 40)); d.traco((153, 100), (153, 136)); d.traco((113, 142), (153, 136), (205, 142))
    roda(d, 153, 46, 16, 44)
    d.bola(72, 146, 35, cor=LINHA); d.bola(72, 146, 29, cor=BRANCO); d.bola(62, 134, 9, 6, CLARO, None, giro=-35)
    d.caixa(97, 44, 9, 24, 4, BRANCO, giro=10); d.caixa(94, 74, 9, 24, 4, BRANCO, giro=4)
    d.traco((60, 212), (92, 242), (128, 262), esp=1.2)
    return d


def mx300():
    d = tela(); cabo(d)
    d.simetrica([(110, 25), (76, 33), (58, 80), (62, 142), (52, 204), (56, 262), (78, 306), (110, 316)])
    d.simetrica([(110, 25), (76, 33), (58, 80), (62, 136), (84, 120), (110, 114)], cor=BRANCO)
    d.par(d.forma, [(62, 146), (72, 160), (66, 214), (72, 270), (66, 282), (54, 250), (53, 204)], cor=MEDIO)
    d.traco((110, 26), (110, 42)); roda(d, 110, 46, 14, 38); d.traco((110, 90), (110, 114))
    d.bola(110, 146, 25, 20, ESCURO); d.bola(110, 146, 19, 14, MEDIO); d.caixa(103, 94, 14, 12, 5, MEDIO)
    return d


def mx_revolution():
    d = tela(240, 340, eixo=128, fator=1.12)
    d.forma([(98, 28), (132, 18), (166, 28), (184, 74), (184, 140), (194, 206), (184, 270), (150, 314), (108, 316), (64, 286),
             (28, 236), (22, 190), (48, 158), (74, 130), (80, 76)], cor=MEDIO)
    d.forma([(100, 30), (132, 20), (164, 30), (178, 76), (176, 140), (186, 206), (174, 262), (144, 300), (116, 288), (100, 230), (94, 150), (90, 80)])
    d.traco((132, 20), (132, 38)); d.traco((132, 128), (132, 146)); d.traco((96, 154), (132, 146), (177, 150))
    d.caixa(119, 36, 26, 60, 10, LINHA); d.caixa(123, 40, 18, 52, 6, BRANCO)
    for i in range(1, 9):
        d.traco((125, 40 + i * 5.8), (139, 40 + i * 5.8), esp=1)
    d.bola(132, 112, 11, 11, BRANCO); d.bola(130, 110, 4, 4, None)
    d.caixa(78, 146, 10, 34, 5, BRANCO, giro=-8); d.caixa(76, 108, 9, 32, 4, BRANCO, giro=4)
    for i in range(4):
        for j in range(4 - i // 3):
            d.bola(44 + j * 12 + i * 6, 196 + i * 16, 2, cor=LINHA, linha=None)
    return d


def mx518():
    d = tela(); cabo(d)
    d.forma(MX518, cor=MEDIO)
    d.forma([(76, 32), (110, 23), (144, 31), (154, 74), (146, 140), (156, 204), (160, 256), (138, 300), (104, 312), (70, 294), (56, 250), (62, 200), (74, 140), (68, 80)])
    for x, y, a, b in ((78, 58, 6, 9), (143, 58, 6, 9), (79, 92, 6, 8), (143, 92, 6, 8), (80, 126, 5, 7), (141, 128, 5, 7), (72, 210, 6, 9), (148, 214, 6, 9),
                       (68, 246, 6, 9), (150, 250, 6, 9), (78, 276, 8, 6), (136, 280, 8, 6), (94, 294, 8, 5), (118, 296, 8, 5)):
        d.bola(x, y, a * 1.3, b, MEDIO, None)
    d.forma([(98, 28), (110, 24), (122, 28), (124, 80), (118, 126), (110, 136), (102, 126), (96, 80)], cor=LINHA)
    d.caixa(102, 32, 16, 10, 4, BRANCO); roda(d, 110, 48, 15, 34, 2); d.caixa(102, 88, 16, 10, 4, BRANCO); d.caixa(105, 104, 10, 14, 5, BRANCO)
    d.forma([(55, 112), (66, 106), (70, 140), (60, 146)], cor=BRANCO); d.forma([(57, 152), (69, 147), (62, 188), (48, 194)], cor=BRANCO)
    d.bola(109, 184, 25, 25, ESCURO); d.bola(109, 184, 20, 20, MEDIO)
    return d


def sidewinder():
    d = tela(); cabo(d)
    d.forma([(66, 44, 0), (96, 26, 0), (124, 26, 0), (156, 44, 0), (164, 120), (174, 200), (170, 262), (138, 312, 0), (84, 312, 0),
             (50, 266), (42, 206), (50, 150), (56, 100)], cor=LINHA)
    d.forma([(70, 46, 0), (97, 30, 0), (99, 136, 0), (72, 150, 0), (62, 100)]); d.forma([(152, 46, 0), (123, 30, 0), (121, 136, 0), (150, 150, 0), (158, 100)])
    d.forma([(72, 156, 0), (110, 140, 0), (150, 156, 0), (162, 206), (156, 256), (132, 300, 0), (88, 300, 0), (62, 258), (60, 206)], cor=MEDIO)
    roda(d, 110, 44, 15, 44, 3)
    for i in range(3):
        d.caixa(103, 97 + i * 13, 14, 10, 2, BRANCO)
    d.caixa(88, 184, 44, 9, 2, BRANCO); d.caixa(93, 200, 34, 60, 3, CLARO)
    d.caixa(44, 136, 10, 34, 3, BRANCO, giro=6); d.caixa(39, 178, 11, 36, 3, BRANCO, giro=4); d.caixa(50, 226, 14, 28, 2, PONTO, giro=-8)
    return d


def sidewinder_x5():
    d = tela(); cabo(d)
    d.forma([(74, 32, 0), (110, 24), (146, 32, 0), (160, 76), (154, 146), (168, 206), (158, 274), (110, 316), (60, 276), (48, 206), (64, 146), (60, 76)], cor=MEDIO)
    d.forma([(76, 34, 0), (98, 28, 0), (98, 160, 0), (72, 148), (66, 78)]); d.forma([(144, 34, 0), (122, 28, 0), (122, 160, 0), (148, 148), (154, 78)])
    d.forma([(70, 160), (110, 172), (150, 160), (158, 208), (148, 264), (110, 298), (70, 264), (58, 208)])
    roda(d, 110, 40, 15, 42, 3)
    for i in range(3):
        d.bola(110, 100 + i * 18, 8, 7, BRANCO)
    d.forma([(56, 118, 0), (66, 130, 0), (62, 166, 0), (50, 160, 0)], cor=BRANCO); d.forma([(49, 166, 0), (61, 172, 0), (56, 206, 0), (45, 200, 0)], cor=BRANCO)
    d.traco((84, 262), (110, 278), (136, 262), linha=ESCURO, esp=3)
    return d


def abyssus():
    d = tela(); cabo(d)
    d.simetrica([(102, 30, 0), (78, 34), (60, 66), (58, 130), (55, 200), (58, 262), (80, 306), (110, 316)])
    d.par(d.forma, [(59, 110), (68, 140), (68, 220), (60, 262), (55, 200)], cor=MEDIO)
    d.traco((102, 31), (102, 104), (110, 138)); d.traco((118, 31), (118, 104), (110, 138))
    roda(d, 110, 40, 15, 40, 3); d.caixa(105, 90, 10, 22, 4, BRANCO)
    d.bola(110, 236, 17, cor=BRANCO); d.bola(110, 236, 9, cor=MEDIO)
    return d


def deathadder(versao):
    sem_fio = versao == "v2 pro"
    d = tela()
    if not sem_fio:
        cabo(d, y=30)
    d.forma(DEATHADDER, cor=MEDIO if versao in ("2013", "v2 pro") else CLARO)
    if versao in ("2013", "v2 pro"):
        d.forma([(70, 36, 0), (86, 29), (100, 33, 0), (120, 33, 0), (136, 29), (154, 38, 0), (157, 70), (148, 120), (145, 165), (152, 215), (150, 262),
                 (134, 298), (110, 308), (84, 298), (66, 262), (64, 215), (71, 165), (68, 118), (62, 72)])
    if versao == "2013":
        for i in range(7):
            for x in (57, 160):
                d.traco((x - 4, 196 + i * 11), (x + 4, 199 + i * 11), esp=1.4)
        d.traco((100, 34), (101, 120), (110, 130)); d.traco((120, 34), (119, 120), (110, 130)); roda(d, 110, 46, 14, 44, 3)
    elif versao == "chroma":
        d.par(d.traco, [(68, 130), (66, 190), (74, 262), (92, 304)])
        d.traco((100, 32), (100, 112), (110, 150)); d.traco((120, 32), (120, 112), (110, 150)); roda(d, 110, 46, 14, 44, 4, 9)
        d.bola(110, 246, 15, cor=BRANCO); d.bola(110, 246, 8, cor=MEDIO)
    elif versao == "elite":
        d.traco((100, 32), (100, 150), (110, 164)); d.traco((120, 32), (120, 150), (110, 164)); roda(d, 110, 44, 14, 42, 4)
        d.caixa(104, 96, 12, 18, 3, BRANCO); d.caixa(104, 118, 12, 18, 3, BRANCO)
        d.par(d.forma, [(60, 172), (70, 180), (66, 230), (74, 278), (62, 268), (53, 218)], cor=MEDIO)
    else:
        d.forma([(70, 36, 0), (86, 29), (100, 33, 0), (100, 142, 0), (71, 154, 0), (68, 118), (62, 72)], cor=BRANCO)
        d.forma([(154, 38, 0), (136, 29), (120, 33, 0), (120, 142, 0), (146, 154, 0), (148, 120), (157, 70)], cor=BRANCO)
        roda(d, 110, 42, 15, 44, 3); d.caixa(105, 96, 10, 16, 3, BRANCO); d.caixa(105, 115, 10, 16, 3, BRANCO); d.bola(110, 142, 3, cor=ESCURO)
    d.forma([(56, 112), (63, 104), (66, 138), (58, 144)], cor=BRANCO); d.forma([(57, 150), (66, 146), (62, 186), (53, 192)], cor=BRANCO)
    return d


def mamba_te():
    d = tela(); cabo(d, y=30)
    d.forma([(64, 38, 0), (84, 28), (101, 32, 0), (119, 32, 0), (138, 28), (158, 40, 0), (162, 90), (155, 150), (168, 214), (164, 270), (140, 310),
             (110, 321), (78, 310), (54, 270), (49, 214), (60, 150), (57, 90)])
    d.traco((68, 120), (66, 170), (60, 214), (66, 268), (86, 302), linha=ESCURO, esp=4); d.traco((68, 120), (66, 170), (60, 214), (66, 268), (86, 302), linha=BRANCO, esp=2)
    d.traco((150, 120), (150, 170), (158, 214), (152, 268), (132, 302), linha=ESCURO, esp=4); d.traco((150, 120), (150, 170), (158, 214), (152, 268), (132, 302), linha=BRANCO, esp=2)
    d.forma([(101, 33, 0), (119, 33, 0), (121, 130), (110, 176), (99, 130)], cor=MEDIO)
    roda(d, 110, 44, 14, 42, 2); d.forma([(104, 98, 0), (116, 98, 0), (115, 114, 0), (105, 114, 0)], cor=BRANCO); d.forma([(105, 118, 0), (115, 118, 0), (113, 136, 0), (107, 136, 0)], cor=BRANCO)
    d.forma([(54, 112), (61, 106), (63, 140), (56, 146)], cor=BRANCO); d.forma([(55, 152), (62, 148), (59, 184), (52, 190)], cor=BRANCO)
    return d


def m719():
    d = tela(fator=1.25)
    # três botões laterais à esquerda, sob a borda do corpo
    for y, h in ((86, 30), (130, 38), (172, 38)):
        d.caixa(43, y, 14, h, 4, BRANCO)
    d.simetrica([(110, 22), (78, 25), (55, 48), (50, 100), (48, 170), (54, 236), (74, 290), (110, 312)], cor=MEDIO)
    d.simetrica([(110, 22), (79, 26), (58, 50), (54, 100), (53, 170), (59, 234), (78, 284), (110, 304)])
    d.par(d.forma, [(97, 24, 0), (78, 27), (59, 50), (54, 116, 0), (74, 129), (97, 134, 0), (97, 110, 0), (94, 98, 0), (94, 40, 0)], cor=BRANCO)
    d.forma([(95, 24, 0), (125, 24, 0), (125, 98, 0), (121, 108, 0), (121, 178, 0), (117, 183, 0), (103, 183, 0), (99, 178, 0), (99, 108, 0), (95, 98, 0)], cor=MEDIO)
    roda(d, 110, 52, 18, 42, 3, 7)
    d.caixa(103, 116, 14, 27, 7, BRANCO); d.caixa(103, 148, 14, 27, 7, BRANCO)
    return d


def solto(d, desenhar_peca):
    """Desenha uma peça ao lado do mouse, sem o ajuste de largura do corpo."""
    fator, d.fator = d.fator, 1
    desenhar_peca()
    d.fator = fator


def naga(versao):
    """O teclado do polegar aparece ao lado, na posição em que fica no mouse."""
    d = tela(320, eixo=211); eixo = 100
    corpo = [(p[0] + eixo, *p[1:]) for p in NAGA]
    x = 111 + eixo
    if versao != "epic":
        cabo(d, x, 28)
    if versao == "2009":
        d.forma([(74 + eixo, 32), (111 + eixo, 24), (150 + eixo, 34), (164 + eixo, 90), (168 + eixo, 150), (180 + eixo, 214), (168 + eixo, 280), (116 + eixo, 320),
                 (70 + eixo, 300), (48 + eixo, 230), (52 + eixo, 130), (58 + eixo, 70)])
        d.traco((x, 26), (x, 44)); d.traco((x, 136), (x, 150)); d.traco((153, 160), (x, 150), (267, 158))
        roda(d, x, 48, 15, 42); d.caixa(x - 8, 98, 16, 15, 4, BRANCO); d.caixa(x - 8, 117, 16, 15, 4, BRANCO)
        solto(d, lambda: [d.caixa(8 + j * 33, 104 + i * 34 + abs(j - 1) * 4, 28, 29, 11, BRANCO) for i in range(4) for j in range(3)])
    elif versao == "2014":
        d.forma(corpo); d.forma([(162, 34, 0), (190, 26), (203, 30, 0), (201, 140, 0), (156, 156), (158, 80)], cor=BRANCO)
        d.forma([(254, 36, 0), (232, 26), (219, 30, 0), (221, 140, 0), (264, 150), (262, 80)], cor=BRANCO)
        roda(d, x, 44, 15, 42, 3); d.caixa(x - 6, 98, 12, 15, 3, BRANCO); d.caixa(x - 6, 116, 12, 15, 3, BRANCO)
        d.forma([(240, 170), (268, 180), (274, 230), (256, 280), (248, 230)], cor=MEDIO)
        solto(d, lambda: [d.forma([(14 + j * 33, 104 + i * 34, 0), (42 + j * 33, 108 + i * 34 - j * 2, 0), (40 + j * 33, 134 + i * 34, 0), (12 + j * 33, 132 + i * 34, 0)], cor=BRANCO) for i in range(4) for j in range(3)])
    elif versao == "chroma":
        d.forma(corpo, cor=MEDIO)
        d.forma([(164, 34, 0), (190, 27), (203, 31, 0), (219, 31, 0), (232, 27), (252, 37, 0), (256, 90), (252, 150), (262, 204), (256, 262), (234, 298), (206, 304), (176, 272), (166, 204), (164, 130)])
        d.traco((203, 32), (203, 134), (x, 148)); d.traco((219, 32), (219, 134), (x, 148)); roda(d, x, 44, 15, 42, 3, 9)
        d.caixa(x - 5, 98, 10, 14, 3, BRANCO); d.caixa(x - 5, 116, 10, 14, 3, BRANCO); d.bola(x, 236, 15, cor=BRANCO); d.bola(x, 236, 8, cor=MEDIO)
        solto(d, lambda: [painel(d, 10, 108, 4, 3, 28, 27, 5, 4),
                          *(d.bola(24 + j * 33, 121 + i * 32, 3, cor=LINHA, linha=None) for i in range(4) for j in range(3))])
    else:
        d.forma([(166, 36), (188, 22), (201, 24, 0), (202, 48, 0), (220, 48, 0), (221, 24, 0), (236, 22), (256, 38), (268, 92), (266, 150), (280, 216), (268, 280), (214, 322), (170, 304), (146, 240), (150, 140), (156, 70)], cor=MEDIO)
        d.forma([(170, 38), (188, 26), (198, 28, 0), (200, 52, 0), (222, 52, 0), (224, 28, 0), (236, 26), (250, 40), (258, 92), (254, 150), (266, 214), (252, 270), (214, 300), (180, 270), (166, 204), (166, 130), (162, 74)])
        d.traco((x, 134), (x, 158)); d.traco((166, 168), (x, 158), (255, 164)); roda(d, x, 46, 17, 42)
        d.caixa(x - 9, 97, 18, 14, 6, BRANCO); d.caixa(x - 9, 115, 18, 14, 6, BRANCO); d.caixa(x - 14, 312, 28, 6, 3, ESCURO)
        
        solto(d, lambda: [d.caixa(6, 98, 104, 146, 14, MEDIO), painel(d, 13, 106, 4, 3, 26, 28, 5, 8)])
    return d


def naga_hex(v2):
    d = tela(320, eixo=211); x = 211; cabo(d, x, 28)
    corpo = [(p[0] + 100, *p[1:]) for p in NAGA]
    d.forma(corpo, cor=CLARO if v2 else MEDIO)
    if v2:
        d.traco((203, 30), (203, 140), (x, 156)); d.traco((219, 30), (219, 140), (x, 156))
        d.forma([(248, 160), (270, 190), (274, 240), (256, 286), (244, 230)], cor=MEDIO)
        roda(d, x, 44, 14, 42, 3); d.caixa(x - 5, 98, 10, 15, 3, BRANCO); d.caixa(x - 5, 117, 10, 15, 3, BRANCO)
        solto(d, lambda: [d.bola(66, 176, 56, cor=MEDIO), d.bola(66, 176, 21, cor=CLARO)])
        n, raio, tam = 7, 38, 13
    else:
        d.forma([(164, 36, 0), (190, 27), (203, 31, 0), (219, 31, 0), (232, 27), (252, 38, 0), (258, 96), (250, 150), (264, 210), (250, 274), (x, 304), (178, 276), (166, 206), (170, 140), (160, 90)])
        d.traco((x, 31), (x, 42)); d.traco((x, 132), (x, 172)); d.traco((171, 160), (x, 172), (251, 160)); roda(d, x, 46, 17, 40)
        d.caixa(x - 8, 95, 16, 14, 5, BRANCO); d.caixa(x - 8, 113, 16, 14, 5, BRANCO)
        solto(d, lambda: [d.forma([(66, 112, 0), (120, 144, 0), (120, 208, 0), (66, 240, 0), (12, 208, 0), (12, 144, 0)], cor=MEDIO), d.bola(66, 176, 15, cor=CLARO)])
        n, raio, tam = 6, 38, 14
    angulos = [2 * pi * i / n - pi / 2 for i in range(n)]
    solto(d, lambda: [d.bola(66 + raio * cos(a), 176 + raio * sin(a), tam, cor=BRANCO) for a in angulos])
    return d


DESENHOS = {
    "redragon-m719rgb-pro": m719, "logitech-m705": m705, "3dconnexion-space-navigator": space_navigator, "microsoft-intellimouse-optical": intellimouse_optical,
    "apple-magic-mouse": lambda: magic(False), "apple-magic-mouse-2": lambda: magic(True), "apple-mighty-mouse": mighty_mouse,
    "apple-usb-mouse": apple_puck, "microsoft-intellimouse-explorer-3": explorer_3, "microsoft-intellimouse-explorer-4": explorer_4,
    "microsoft-pro-intellimouse": pro_intellimouse, "logitech-g5": lambda: g5(2005), "logitech-g5-2007": lambda: g5(2007),
    "logitech-mx400": mx400, "logitech-m100": m100, "logitech-m185": m185, "logitech-m570": m570, "logitech-mx300": mx300,
    "logitech-mx-revolution": mx_revolution, "logitech-mx518": mx518, "microsoft-sidewinder-mouse": sidewinder,
    "microsoft-sidewinder-x5": sidewinder_x5, "razer-abyssus-v2": abyssus, "razer-deathadder-2013": lambda: deathadder("2013"),
    "razer-deathadder-chroma": lambda: deathadder("chroma"), "razer-deathadder-elite": lambda: deathadder("elite"),
    "razer-deathadder-v2-pro": lambda: deathadder("v2 pro"), "razer-mamba-tournament-edition": mamba_te,
    "razer-naga": lambda: naga("2009"), "razer-naga-2014": lambda: naga("2014"), "razer-naga-chroma": lambda: naga("chroma"),
    "razer-naga-epic-chroma": lambda: naga("epic"), "razer-naga-hex": lambda: naga_hex(False), "razer-naga-hex-v2": lambda: naga_hex(True)}

MODELOS = {
    "25a7:fa7e": "redragon-m719rgb-pro", "25a7:fab0": "redragon-m719rgb-pro",
    "046d:101b": "logitech-m705", "046d:406d": "logitech-m705", "046d:c626": "3dconnexion-space-navigator",
    "045e:0029": "microsoft-intellimouse-optical", "045e:0039": "microsoft-intellimouse-optical", "05ac:030d": "apple-magic-mouse",
    "05ac:0269": "apple-magic-mouse-2", "05ac:0304": "apple-mighty-mouse", "05ac:0301": "apple-usb-mouse",
    "045e:0047": "microsoft-intellimouse-explorer-3", "045e:0095": "microsoft-intellimouse-explorer-4",
    "045e:082a": "microsoft-pro-intellimouse", "046d:c041": "logitech-g5", "046d:c049": "logitech-g5-2007",
    "046d:c043": "logitech-mx400", "046d:c05a": "logitech-m100", "046d:c542": "logitech-m185", "046d:1028": "logitech-m570",
    "046d:c024": "logitech-mx300", "046d:c525": "logitech-mx-revolution", "046d:c01e": "logitech-mx518", "046d:c051": "logitech-mx518",
    "045e:0724": "microsoft-sidewinder-mouse", "045e:0736": "microsoft-sidewinder-x5", "1532:005b": "razer-abyssus-v2",
    "1532:0037": "razer-deathadder-2013", "1532:0043": "razer-deathadder-chroma", "1532:005c": "razer-deathadder-elite",
    "1532:007c": "razer-deathadder-v2-pro", "1532:007d": "razer-deathadder-v2-pro", "1532:0046": "razer-mamba-tournament-edition",
    "1532:0015": "razer-naga", "1532:0040": "razer-naga-2014", "1532:0053": "razer-naga-chroma", "1532:003e": "razer-naga-epic-chroma",
    "1532:003f": "razer-naga-epic-chroma", "1532:0041": "razer-naga-hex", "1532:0050": "razer-naga-hex-v2"}
