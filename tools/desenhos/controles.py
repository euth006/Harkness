"""Controles, joysticks e headset vistos de frente."""
from .base import BRANCO, CLARO, ESCURO, LINHA, MEDIO, Desenho


def alavanca(d, x, y, r=24, aro=MEDIO, topo=BRANCO):
    d.bola(x, y, r, cor=aro); d.bola(x, y, r * .76, cor=topo); d.bola(x, y, r * .5, cor=CLARO, esp=1.2)


def direcional(d, x, y, t=22, b=8, cor=BRANCO):
    d.forma([(x - b, y - t, 0), (x + b, y - t, 0), (x + b, y - b, 0), (x + t, y - b, 0), (x + t, y + b, 0), (x + b, y + b, 0),
             (x + b, y + t, 0), (x - b, y + t, 0), (x - b, y + b, 0), (x - t, y + b, 0), (x - t, y - b, 0), (x - b, y - b, 0)], cor=cor)
    d.bola(x, y, b * .55, cor=CLARO, esp=1)


def setas(d, x, y, t=25, b=8):
    """Direcional da Sony: quatro peças separadas que apontam para o centro."""
    for dx, dy in ((0, -1), (1, 0), (0, 1), (-1, 0)):
        def p(a, l):
            return x + dx * a - dy * l, y + dy * a + dx * l, 0
        d.forma([p(t, -b), p(t, b), p(10, b), p(4, 0), p(10, -b)], cor=BRANCO)


def botoes(d, x, y, passo=19, r=9.5):
    for dx, dy in ((0, -1), (1, 0), (0, 1), (-1, 0)):
        d.bola(x + dx * passo, y + dy * passo, r, cor=BRANCO)


def simbolos(d, x, y, passo, r):
    """Botões da Sony: as formas geométricas distinguem cada um."""
    botoes(d, x, y, passo, r)
    k = r * .42
    d.forma([(x, y - passo - k, 0), (x + k, y - passo + k * .8, 0), (x - k, y - passo + k * .8, 0)], cor=None, linha=ESCURO, esp=1.2)
    d.bola(x + passo, y, k, cor=None, linha=ESCURO, esp=1.2)
    d.caixa(x - passo - k, y - k, 2 * k, 2 * k, .5, None, ESCURO, 1.2)
    d.traco((x - k, y + passo - k), (x + k, y + passo + k), linha=ESCURO, esp=1.2); d.traco((x + k, y + passo - k), (x - k, y + passo + k), linha=ESCURO, esp=1.2)


def fio(d, x, altura):
    d.caixa(x - 3, 0, 6, altura, 2, MEDIO); d.caixa(x - 7, altura - 14, 14, 20, 4, LINHA)


XBOX = [(170, 34), (112, 34), (76, 36), (48, 54), (30, 100), (14, 162), (8, 218), (24, 250), (52, 242), (82, 210), (112, 194), (170, 192)]


def xbox_one(versao):
    d = Desenho(340, 262)
    gatilho = {"one": MEDIO, "s": LINHA, "elite": LINHA, "elite2": MEDIO, "series": MEDIO}[versao]
    d.par(d.forma, [(120, 36, 0), (112, 22), (78, 20), (52, 34), (42, 60, 0), (80, 48, 0)], cor=gatilho)
    if versao == "series":
        d.simetrica([(170, 32), (116, 34), (80, 38), (54, 58), (34, 104), (18, 160), (12, 210), (30, 242), (58, 232), (86, 204), (116, 192), (170, 190)])
    else:
        d.simetrica(XBOX)
    if versao == "one":
        d.simetrica([(170, 34), (118, 35, 0), (128, 74, 0), (170, 80)], cor=MEDIO)
        d.par(d.traco, [(36, 90), (62, 130), (48, 196), (28, 246)], esp=1.2)
    elif versao == "s":
        d.par(d.traco, [(118, 36), (134, 46), (170, 48)], esp=1.4)
        d.par(d.traco, [(20, 150), (44, 178), (52, 240)], esp=1.2)
    elif versao == "elite":
        d.simetrica([(170, 34), (112, 35, 0), (126, 66, 0), (170, 78)], cor=LINHA)
        d.par(d.forma, [(18, 150), (50, 160), (74, 208), (50, 240), (25, 248), (9, 218)], cor=MEDIO)
    elif versao == "elite2":
        d.par(d.forma, [(38, 82), (58, 130), (92, 164), (110, 192), (82, 209), (52, 241), (25, 248), (9, 218), (15, 162)], cor=MEDIO)
        d.par(d.traco, [(112, 35), (124, 48), (170, 50)], esp=1.4)
    else:
        d.par(d.traco, [(118, 34), (130, 44), (170, 46)], esp=1.2)
        for i in range(5):
            for j in range(3):
                d.par(d.traco, [(34 + j * 8 - i, 176 + i * 10), (34.4 + j * 8 - i, 176 + i * 10)], linha=LINHA, esp=2.4)
    d.bola(170, 58 if versao != "series" else 60, 14, cor=BRANCO); d.bola(170, 58 if versao != "series" else 60, 8, cor=MEDIO, esp=1)
    aro = LINHA if versao.startswith("elite") else MEDIO
    alavanca(d, 80, 92, 26, aro); alavanca(d, 220, 150, 26, aro)
    if versao == "series":
        d.bola(124, 150, 27, cor=MEDIO); d.bola(124, 150, 21, cor=CLARO); direcional(d, 124, 150, 20, 7)
        d.caixa(161, 106, 18, 13, 4, BRANCO)
    elif versao == "elite":
        d.bola(124, 152, 31, cor=MEDIO); direcional(d, 124, 152, 26, 8); d.caixa(156, 112, 28, 9, 4, BRANCO)
    elif versao == "elite2":
        d.bola(124, 152, 27, cor=MEDIO); direcional(d, 124, 152, 23, 8); d.caixa(161, 108, 18, 9, 4, BRANCO)
        for i in range(3):
            d.caixa(165, 142 + i * 8, 10, 3, 1.5, LINHA, None)
    else:
        if versao == "one":
            d.forma([(98, 126, 0), (150, 126, 0), (150, 178, 0), (98, 178, 0)], cor=MEDIO)
        direcional(d, 124, 152, 24, 8.5)
    d.bola(144, 92, 7, cor=BRANCO); d.bola(196, 92, 7, cor=BRANCO)
    botoes(d, 262, 92, 22 if versao != "elite2" else 20, 11 if versao != "series" else 10)
    return d


def xbox_360(fio_usb):
    d = Desenho(340, 270)
    if fio_usb:
        fio(d, 170, 34)
    d.par(d.forma, [(112, 42, 0), (104, 26), (76, 20), (50, 32), (40, 62, 0), (80, 50, 0)], cor=LINHA if fio_usb else MEDIO)
    d.simetrica([(170, 46), (128, 46), (92, 34), (58, 44), (36, 88), (16, 156), (8, 214), (22, 252), (50, 244), (84, 206), (118, 188), (170, 186)], cor=CLARO)
    d.par(d.forma, [(10, 190), (28, 214), (40, 246), (22, 252), (8, 226)], cor=MEDIO)
    if not fio_usb:
        d.simetrica([(170, 187), (120, 189), (112, 194), (134, 206), (170, 208)], cor=LINHA)
        d.caixa(161, 40, 18, 7, 3, BRANCO)
    d.bola(170, 82, 20, cor=MEDIO); d.bola(170, 82, 15, cor=BRANCO)
    for a, b in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
        d.traco((170 + a * 5, 82 + b * 5), (170 + a * 9, 82 + b * 9), esp=2)
    d.bola(134, 84, 7, cor=BRANCO); d.bola(206, 84, 7, cor=BRANCO)
    alavanca(d, 82, 84, 25, LINHA); alavanca(d, 218, 142, 25, LINHA)
    d.bola(122, 142, 30, cor=MEDIO); d.bola(122, 142, 24, cor=CLARO); direcional(d, 122, 142, 22, 8)
    botoes(d, 262, 88, 21, 11)
    return d


def xbox_duke():
    d = Desenho(380, 300); fio(d, 190, 28)
    d.simetrica([(190, 24), (140, 26), (96, 22), (48, 44), (20, 100), (8, 176), (14, 246), (42, 272), (78, 250), (106, 214), (140, 226), (190, 234)])
    d.par(d.traco, [(14, 190), (58, 178), (106, 214)])
    d.bola(190, 94, 50, cor=MEDIO); d.bola(190, 94, 42, cor=BRANCO)
    for a, b in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
        d.forma([(190 + a * 4, 94 + b * 2, 0), (190 + a * 26, 94 + b * 22, 0), (190 + a * 15, 94 + b * 24, 0)], cor=LINHA)
    alavanca(d, 86, 76, 27, LINHA); alavanca(d, 272, 162, 27, LINHA)
    d.bola(98, 146, 33, 29, MEDIO); d.bola(98, 146, 26, 22, CLARO); direcional(d, 98, 146, 20, 7)
    for x, y in ((276, 88), (302, 70), (288, 116), (314, 98)):
        d.bola(x, y, 14, 9.5, BRANCO, giro=-35)
    d.bola(302, 46, 9, 6, BRANCO, giro=-35); d.bola(326, 66, 9, 6, ESCURO, giro=-35)
    d.bola(166, 176, 10, 7, BRANCO); d.bola(214, 176, 10, 7, BRANCO); d.caixa(164, 206, 52, 7, 3, MEDIO)
    return d


def xbox_s():
    d = Desenho(350, 290); fio(d, 175, 36)
    d.simetrica([(175, 46), (138, 40), (100, 24), (58, 34), (30, 82), (12, 156), (8, 224), (28, 264), (62, 252), (88, 208), (120, 182), (175, 176)])
    d.par(d.traco, [(24, 122), (62, 160), (74, 236)], esp=1.2)
    d.forma([(175, 50), (212, 60), (218, 92), (175, 122), (132, 92), (138, 60)], cor=MEDIO); d.bola(175, 84, 24, cor=BRANCO)
    for a, b in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
        d.forma([(175 + a * 3, 84 + b * 2, 0), (175 + a * 15, 84 + b * 13, 0), (175 + a * 9, 84 + b * 15, 0)], cor=LINHA)
    alavanca(d, 86, 72, 26, LINHA); alavanca(d, 226, 142, 26, LINHA)
    d.bola(124, 142, 30, cor=MEDIO); direcional(d, 124, 142, 25, 8)
    botoes(d, 276, 82, 20, 10.5)
    d.bola(268, 130, 8, cor=BRANCO); d.bola(294, 122, 8, cor=ESCURO)
    d.bola(44, 104, 7, cor=BRANCO); d.bola(58, 122, 7, cor=BRANCO)
    return d


def dualshock_4(zct):
    d = Desenho(350, 250)
    d.par(d.forma, [(112, 34, 0), (106, 18), (76, 12), (50, 20), (44, 44, 0)], cor=LINHA)
    d.simetrica([(175, 34), (118, 32), (76, 26), (44, 44), (26, 100), (10, 170), (10, 222), (36, 240), (64, 220), (86, 178), (112, 164), (175, 160)])
    d.par(d.traco, [(12, 186), (40, 196), (78, 192)], esp=1.4)
    d.bola(80, 80, 37, cor=MEDIO); d.bola(270, 80, 37, cor=MEDIO)
    d.forma([(120, 26, 0), (230, 26, 0), (224, 94, 0), (126, 94, 0)], cor=BRANCO)
    if zct == 2:
        d.forma([(121, 34, 0), (229, 34, 0), (228, 41, 0), (122, 41, 0)], cor=LINHA)
        aro, topo = LINHA, CLARO
    else:
        d.traco((123, 60), (227, 60), linha=MEDIO, esp=1.2); aro, topo = MEDIO, BRANCO
    d.caixa(108, 48, 7, 17, 3.5, BRANCO); d.caixa(235, 48, 7, 17, 3.5, BRANCO)
    setas(d, 80, 80); simbolos(d, 270, 80, 21, 10.5)
    alavanca(d, 124, 138, 26, aro, topo); alavanca(d, 226, 138, 26, aro, topo)
    for i in range(3):
        for j in range(5 - i % 2):
            d.bola(163 + j * 6 + (i % 2) * 3, 104 + i * 6, 1.6, cor=ESCURO, linha=None)
    d.bola(175, 136, 8, cor=BRANCO)
    d.caixa(167, 152, 16, 5, 2, ESCURO)
    return d


def dualsense(edge):
    d = Desenho(370, 266)
    d.par(d.forma, [(118, 24, 0), (108, 10), (74, 8), (48, 20), (40, 44, 0)], cor=LINHA)
    d.simetrica([(185, 22), (120, 20), (76, 18), (44, 40), (24, 104), (8, 180), (12, 232), (42, 256), (66, 240), (84, 196), (112, 172), (185, 166)], cor=LINHA if edge else MEDIO)
    # as abas claras cobrem os lados e deixam o painel central em V
    d.par(d.forma, [(120, 22), (76, 19), (45, 41), (25, 104), (9, 180), (13, 231), (40, 254), (52, 214), (66, 168), (94, 116), (116, 98), (124, 60)], cor=CLARO)
    d.forma([(124, 18, 0), (246, 18, 0), (238, 84), (228, 94), (142, 94), (132, 84)], cor=MEDIO if edge else BRANCO)
    if edge:
        for i in range(5):
            for j in range(9):
                d.bola(145 + j * 10, 32 + i * 12, 1.4, cor=LINHA, linha=None)
    else:
        d.par(d.traco, [(122, 24), (130, 84), (140, 96)], linha=LINHA, esp=3)
    d.caixa(108, 32, 7, 17, 3.5, BRANCO, giro=-8); d.caixa(255, 32, 7, 17, 3.5, BRANCO, giro=8)
    setas(d, 80, 76, 25, 8.5); simbolos(d, 290, 76, 23, 11)
    alavanca(d, 132, 130, 27, LINHA if not edge else MEDIO); alavanca(d, 238, 130, 27, LINHA if not edge else MEDIO)
    for i in range(2):
        for j in range(5):
            d.bola(173 + j * 6, 102 + i * 6, 1.6, cor=BRANCO if edge else ESCURO, linha=None)
    d.forma([(177, 126), (185, 122), (193, 126), (191, 138), (179, 138)], cor=BRANCO)
    d.caixa(176, 148, 18, 5, 2.5, BRANCO)
    if edge:
        d.caixa(117, 162, 30, 12, 4, BRANCO); d.caixa(223, 162, 30, 12, 4, BRANCO)
    return d


def logitech_f(modelo):
    d = Desenho(360, 260)
    if modelo != 710:
        fio(d, 180, 40)
    d.par(d.forma, [(120, 44, 0), (112, 22), (82, 16), (54, 26), (44, 56, 0)], cor=LINHA)
    d.simetrica([(180, 48), (134, 46), (92, 26), (50, 42), (28, 100), (10, 172), (12, 228), (42, 246), (78, 226), (108, 196), (134, 200), (164, 178), (180, 176)],
                cor=CLARO if modelo == 310 else MEDIO)
    if modelo == 710:
        d.simetrica([(180, 54), (136, 54), (92, 38), (54, 60), (48, 102), (76, 132), (104, 142), (112, 172), (140, 178), (162, 150), (180, 142)], cor=BRANCO)
    elif modelo == 510:
        d.simetrica([(180, 54), (138, 54), (94, 36), (56, 58), (50, 100), (82, 134), (120, 138), (150, 134), (180, 136)], cor=CLARO)
    else:
        d.par(d.traco, [(136, 52), (142, 90), (118, 128), (66, 130)], esp=1.3)
    d.bola(92, 84, 33, cor=MEDIO if modelo != 310 else CLARO); d.bola(92, 84, 27, cor=CLARO if modelo != 310 else MEDIO); direcional(d, 92, 84, 23, 8)
    botoes(d, 268, 84, 23, 11.5)
    alavanca(d, 134, 162, 32, {310: MEDIO, 510: LINHA, 710: ESCURO}[modelo]); alavanca(d, 226, 162, 32, {310: MEDIO, 510: LINHA, 710: ESCURO}[modelo])
    if modelo == 310:
        d.caixa(143, 68, 18, 9, 4, BRANCO); d.caixa(199, 68, 18, 9, 4, BRANCO); d.caixa(150, 98, 18, 9, 4, BRANCO); d.bola(188, 102, 2.4, cor=ESCURO, linha=None)
        d.bola(180, 80, 10, 7, MEDIO)
    else:
        d.caixa(162, 68, 36, 26, 10, MEDIO)
        for x in (138, 202):
            d.caixa(x, 68, 20, 10, 4, BRANCO)
        d.caixa(146, 100, 18, 9, 4, BRANCO); d.caixa(196, 100, 18, 9, 4, BRANCO); d.bola(180, 105, 2.6, cor=ESCURO, linha=None)
    return d


def m30():
    d = Desenho(360, 190)
    d.par(d.forma, [(134, 26, 0), (120, 10), (80, 8), (54, 22, 0)], cor=LINHA)
    d.simetrica([(180, 30), (136, 22), (88, 12), (38, 34), (12, 86), (14, 142), (48, 174), (92, 160), (134, 134), (180, 128)])
    d.bola(84, 78, 42, cor=MEDIO); d.bola(84, 78, 33, cor=CLARO); direcional(d, 84, 78, 27, 9)
    for i in range(3):
        d.bola(238 + i * 29, 62 - i * 3 + abs(i - 1) * 2, 11.5, cor=BRANCO); d.bola(244 + i * 29, 96 - i * 3 + abs(i - 1) * 2, 13, cor=BRANCO)
    d.caixa(163, 52, 34, 13, 5, BRANCO)
    for x in (148, 170, 192):
        d.bola(x + 4, 92, 6.5, cor=BRANCO)
    d.bola(180, 112, 4, cor=MEDIO)
    return d


def sf30():
    d = Desenho(370, 176)
    d.par(d.forma, [(146, 26, 0), (132, 8), (90, 2), (50, 8), (42, 30, 0)], cor=LINHA)
    d.simetrica([(185, 24), (140, 22), (92, 10), (38, 28), (10, 84), (36, 142), (92, 162), (138, 142), (185, 140)], cor=MEDIO)
    d.simetrica([(185, 32), (142, 30), (92, 19), (44, 35), (20, 84), (42, 135), (92, 152), (136, 134), (185, 132)])
    direcional(d, 86, 86, 31, 10.5)
    d.bola(284, 86, 50, cor=MEDIO); botoes(d, 284, 86, 27, 14)
    d.caixa(142, 92, 32, 11, 5.5, BRANCO, giro=-32); d.caixa(180, 92, 32, 11, 5.5, BRANCO, giro=-32)
    for i in range(4):
        d.bola(167 + i * 12, 122, 2, cor=ESCURO, linha=None)
    return d


def attack_3():
    d = Desenho(270, 350)
    # base em estrela com quatro ventosas
    for x, y in ((34, 236), (236, 236), (46, 322), (224, 322)):
        d.bola(x, y, 20, 14, ESCURO)
    d.forma([(28, 226, 0), (60, 214, 0), (90, 204, 0), (180, 204, 0), (210, 214, 0), (242, 226, 0), (250, 246, 0), (226, 266, 0), (244, 312, 0), (222, 334, 0), (184, 318, 0), (86, 318, 0),
             (48, 334, 0), (26, 312, 0), (44, 266, 0), (20, 246, 0)], cor=MEDIO)
    d.forma([(84, 222, 0), (186, 222, 0), (212, 256, 0), (190, 302, 0), (80, 302, 0), (58, 256, 0)])
    d.bola(135, 238, 40, 16, LINHA); d.bola(135, 232, 28, 11, CLARO)
    for i in range(3):
        d.caixa(66 + i * 7, 254 + i * 15, 22, 11, 3, BRANCO); d.caixa(182 - i * 7, 254 + i * 15, 22, 11, 3, BRANCO)
    d.caixa(118, 270, 34, 22, 5, BRANCO); d.traco((135, 272), (135, 290))
    d.forma([(116, 232, 0), (120, 180), (112, 130), (106, 84), (112, 42), (136, 24), (160, 42), (166, 84), (156, 130), (150, 180), (154, 232, 0)])
    d.forma([(110, 60), (120, 34), (136, 27), (152, 34), (162, 60), (152, 84), (136, 90), (118, 84)], cor=MEDIO)
    d.bola(136, 46, 9, 7, BRANCO); d.bola(136, 70, 9, 7, BRANCO); d.bola(119, 58, 7, 8, BRANCO); d.bola(153, 58, 7, 8, BRANCO)
    d.forma([(108, 96), (99, 104), (100, 132), (112, 136)], cor=LINHA)
    d.traco((122, 110), (128, 160), (126, 216), esp=1.2); d.traco((152, 110), (144, 160), (146, 216), esp=1.2)
    return d


def sidewinder_ff2():
    d = Desenho(310, 400)
    d.forma([(155, 234), (232, 246), (284, 288), (296, 336), (266, 376), (155, 392), (44, 376), (14, 336), (26, 288), (78, 246)], cor=MEDIO)
    d.traco((22, 344), (80, 372), (155, 380), (230, 372), (288, 344), esp=1.3); d.traco((155, 312), (155, 391))
    d.bola(155, 276, 66, 34, LINHA); d.bola(155, 270, 54, 26, CLARO); d.bola(155, 264, 34, 15, ESCURO)
    for i in range(4):
        d.bola(52 + i * 11, 292 - i * 12, 7, 5, BRANCO, giro=-45)
    d.caixa(44, 324, 52, 20, 6, BRANCO, giro=10)
    for i in range(4):
        d.caixa(68 + i * 6, 326 + i, 2, 16, 1, LINHA, None, giro=10)
    d.forma([(112, 230), (155, 218), (198, 230), (188, 250), (155, 256), (122, 250)], cor=MEDIO)
    d.forma([(134, 236, 0), (138, 190), (128, 150), (130, 104), (124, 62), (130, 26), (155, 12), (180, 26), (186, 62), (176, 104), (180, 150), (170, 190), (176, 236, 0)])
    d.forma([(130, 48), (136, 24), (155, 15), (174, 24), (180, 48), (172, 86), (155, 96), (138, 86)], cor=MEDIO)
    d.bola(155, 30, 11, cor=BRANCO); d.bola(155, 30, 5, cor=CLARO); d.bola(140, 52, 6.5, cor=BRANCO); d.bola(170, 52, 6.5, cor=BRANCO)
    d.forma([(143, 68), (155, 64), (167, 68), (163, 82), (155, 86), (147, 82)], cor=BRANCO)
    d.traco((152, 104), (148, 150), (154, 214), esp=1.2)
    d.forma([(180, 88), (189, 96), (187, 124), (178, 128)], cor=LINHA)
    return d


def g35():
    d = Desenho(320, 350)
    d.simetrica([(160, 14), (94, 26), (54, 74), (44, 140), (62, 146), (74, 88), (106, 50), (160, 40)], cor=MEDIO)
    d.simetrica([(160, 14), (108, 22), (92, 34, 0), (102, 56, 0), (160, 42)])
    # as três almofadas trocáveis do arco
    for x, y, g in ((112, 47, -24), (160, 40, 0), (208, 47, 24)):
        d.caixa(x - 21, y - 3, 42, 14, 6, LINHA, giro=g)
    d.par(d.forma, [(40, 124, 0), (68, 124, 0), (72, 172, 0), (38, 172, 0)], cor=CLARO)
    d.par(d.traco, [(43, 138), (68, 138)]); d.par(d.traco, [(42, 148), (69, 148)], esp=1.2)
    d.par(d.forma, [(82, 170), (106, 182), (114, 226), (106, 270), (82, 282), (72, 226)], cor=LINHA)
    d.par(d.forma, [(30, 170, 0), (72, 162, 0), (88, 180, 0), (90, 272, 0), (72, 292, 0), (32, 284, 0), (14, 256, 0), (14, 196, 0)])
    d.par(d.forma, [(34, 184, 0), (66, 178, 0), (76, 192, 0), (76, 262, 0), (66, 276, 0), (36, 270, 0), (26, 250, 0), (26, 202, 0)], cor=MEDIO)
    for i in range(3):
        d.caixa(37, 194 + i * 17, 28, 12, 3, BRANCO)
    d.bola(51, 256, 8, cor=BRANCO)
    d.bola(66, 288, 10, cor=LINHA)
    d.traco((66, 290), (96, 318), (150, 330), linha=ESCURO, esp=8); d.traco((66, 290), (96, 318), (150, 330), linha=MEDIO, esp=5)
    d.caixa(144, 321, 38, 17, 8, BRANCO, giro=4)
    return d


def n9_pro():
    d = Desenho(330, 350)
    # arco largo com almofada contínua
    d.simetrica([(165, 14), (104, 24), (62, 66), (46, 134), (66, 136), (80, 82), (114, 48), (165, 40)])
    d.simetrica([(165, 38), (114, 46), (80, 80), (67, 132), (77, 134), (90, 88), (120, 60), (165, 54)], cor=LINHA)
    # hastes que seguram as conchas redondas
    d.par(d.forma, [(38, 124, 0), (80, 128, 0), (78, 172, 0), (34, 168, 0)], cor=BRANCO)
    d.par(d.traco, [(30, 158), (18, 178), (24, 200)], linha=LINHA, esp=3)
    for x in (47, 283):
        d.bola(x, 139, 3, cor=MEDIO); d.bola(x + (22 if x < 165 else -22), 142, 3, cor=MEDIO)
    d.par(d.forma, [(84, 166), (108, 182), (118, 232), (108, 282), (84, 298), (74, 232)], cor=LINHA)
    for x in (58, 272):
        d.bola(x, 232, 40, 68, BRANCO); d.bola(x, 232, 32, 58, MEDIO); d.bola(x, 232, 28, 53, CLARO)
    d.par(d.forma, [(40, 168), (58, 160), (76, 168), (70, 178), (58, 174), (46, 178)], cor=MEDIO)
    d.caixa(33, 278, 5, 13, 2.5, LINHA, giro=-24)
    # microfone destacável na concha esquerda
    d.bola(64, 292, 9, cor=LINHA)
    d.traco((66, 296), (92, 324), (140, 334), linha=LINHA, esp=8); d.traco((66, 296), (92, 324), (140, 334), linha=BRANCO, esp=5)
    d.caixa(134, 323, 40, 20, 9, BRANCO, giro=3); d.caixa(150, 329, 16, 8, 4, MEDIO, giro=3)
    return d


DESENHOS = {
    "8bitdo-m30": m30, "8bitdo-sf30": sf30, "sony-dualsense-edge": lambda: dualsense(True), "sony-dualsense": lambda: dualsense(False),
    "sony-dualshock-4-zct1": lambda: dualshock_4(1), "sony-dualshock-4-zct2": lambda: dualshock_4(2), "logitech-attack-3": attack_3,
    "logitech-f310": lambda: logitech_f(310), "logitech-f510": lambda: logitech_f(510), "logitech-f710": lambda: logitech_f(710),
    "microsoft-xbox-one": lambda: xbox_one("one"), "microsoft-xbox-one-s": lambda: xbox_one("s"), "microsoft-xbox-one-elite": lambda: xbox_one("elite"),
    "microsoft-xbox-elite-series-2": lambda: xbox_one("elite2"), "microsoft-xbox-series": lambda: xbox_one("series"),
    "microsoft-xbox-360": lambda: xbox_360(True), "microsoft-xbox-360-wireless": lambda: xbox_360(False), "microsoft-xbox-duke": xbox_duke,
    "microsoft-xbox-controller-s": xbox_s, "microsoft-sidewinder-force-feedback-2": sidewinder_ff2, "logitech-g35": g35,
    "atk-n9-pro": n9_pro}

MODELOS = {
    "2dc8:5006": "8bitdo-m30", "2dc8:ab20": "8bitdo-sf30", "2dc8:ab21": "8bitdo-sf30", "054c:0df2": "sony-dualsense-edge",
    "054c:0ce6": "sony-dualsense", "054c:05c4": "sony-dualshock-4-zct1", "054c:09cc": "sony-dualshock-4-zct2", "046d:c214": "logitech-attack-3",
    "046d:c216": "logitech-f310", "046d:c21d": "logitech-f310", "046d:c218": "logitech-f510", "046d:c21e": "logitech-f510",
    "046d:c219": "logitech-f710", "046d:c21f": "logitech-f710", "045e:02d1": "microsoft-xbox-one", "045e:02dd": "microsoft-xbox-one",
    "045e:02ea": "microsoft-xbox-one-s", "045e:02fd": "microsoft-xbox-one-s", "045e:02e3": "microsoft-xbox-one-elite",
    "045e:0b00": "microsoft-xbox-elite-series-2", "045e:0b12": "microsoft-xbox-series", "045e:028e": "microsoft-xbox-360",
    "045e:028f": "microsoft-xbox-360-wireless", "045e:0202": "microsoft-xbox-duke", "045e:0285": "microsoft-xbox-controller-s",
    "045e:0289": "microsoft-xbox-controller-s", "045e:001b": "microsoft-sidewinder-force-feedback-2", "046d:0a15": "logitech-g35",
    "373b:11ca": "atk-n9-pro", "373b:11cb": "atk-n9-pro"}
