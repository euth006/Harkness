"""Teclados vistos de cima. Cada fileira é uma lista de larguras em teclas; valor negativo é espaço vazio."""
from math import atan2, degrees

from .base import BRANCO, CLARO, ESCURO, LINHA, MEDIO, Desenho

U = 26
NUMEROS, TAB = [1] * 13 + [2], [1.5] + [1] * 12 + [1.5]
CAPS, SHIFT = [1.75] + [1] * 11 + [2.25], [2.25] + [1] * 10 + [2.75]
BASE = [1.25] * 3 + [6.25] + [1.25] * 4
ANSI = [NUMEROS, TAB, CAPS, SHIFT, BASE]
ISO = [NUMEROS, [1.5] + [1] * 12 + [-1.5], [1.75] + [1] * 12 + [-1.25], [1.25] + [1] * 11 + [2.75], BASE]
FUNCOES = [1, -1, 1, 1, 1, 1, -.5, 1, 1, 1, 1, -.5, 1, 1, 1, 1]


def teclas(d, x, y, linhas, u=U, h=None, vao=3, r=3.5, cor=BRANCO, esp=1.3):
    h = h or u
    for i, linha in enumerate(linhas):
        px = x
        for w in linha:
            if w > 0:
                d.caixa(px + vao / 2, y + i * h + vao / 2, w * u - vao, h - vao, r, cor, esp=esp)
            px += abs(w) * u


def enter_iso(d, x, y, u=U, vao=3, cor=BRANCO):
    """O Enter em L do padrão europeu, com o canto superior esquerdo em x, y."""
    a, b, m = x + vao / 2, x + 1.5 * u - vao / 2, x + .25 * u + vao / 2
    d.forma([(a, y + vao / 2, 0), (b, y + vao / 2, 0), (b, y + 2 * u - vao / 2, 0), (m, y + 2 * u - vao / 2, 0),
             (m, y + u - vao / 2, 0), (a, y + u - vao / 2, 0)], cor=cor, esp=1.3)


def setas(d, x, y, u=U, **k):
    teclas(d, x, y, [[-1, 1, -1], [1, 1, 1]], u, **k)


def navegacao(d, x, y, u=U, **k):
    teclas(d, x, y, [[1] * 3] * 2, u, **k)
    setas(d, x, y + 3 * u, u, **k)


def numerico(d, x, y, u=U, vao=3, r=3.5, cor=BRANCO, mais=1, **k):
    teclas(d, x, y, [[1] * 4, [1] * 3, [1] * 3, [1] * 3, [2, 1]], u, vao=vao, r=r, cor=cor, **k)
    px = x + 3 * u + vao / 2
    if mais == 1:
        d.caixa(px, y + u + vao / 2, u - vao, 2 * u - vao, r, cor, esp=1.3)
    else:
        teclas(d, x + 3 * u, y + u, [[1], [1]], u, vao=vao, r=r, cor=cor)
    d.caixa(px, y + 3 * u + vao / 2, u - vao, 2 * u - vao, r, cor, esp=1.3)


def completo(d, x, y, linhas=ANSI, folga=10, iso=False, funcoes=FUNCOES, vao_f=8, **k):
    """Teclado inteiro: funções, letras, navegação e números. Ocupa 22,5 teclas e duas folgas."""
    yy = y + U + vao_f
    teclas(d, x, y, [funcoes], **k)
    teclas(d, x, yy, linhas, **k)
    if iso:
        enter_iso(d, x + 13.5 * U, yy + U, cor=k.get("cor", BRANCO))
    nx = x + 15 * U + folga
    teclas(d, nx, y, [[1] * 3], **k)
    navegacao(d, nx, yy, **k)
    mx = nx + 3 * U + folga
    numerico(d, mx, yy, **k)
    return nx, mx, yy


def fio(d, x, altura=22):
    d.caixa(x - 2.5, 0, 5, altura, 2, MEDIO)
    d.caixa(x - 6, altura - 14, 12, 18, 3, LINHA)


def apple_pro():
    d = Desenho(640, 224); fio(d, 300)
    d.caixa(8, 20, 624, 196, 12, CLARO); d.caixa(16, 26, 608, 182, 8, MEDIO)
    x, y = 24, 34
    teclas(d, x, y, [[1] + [14 / 15] * 15], h=22, r=2)
    teclas(d, x, y + 28, ANSI, r=2)
    teclas(d, x + 398, y, [[1] * 3], h=22, r=2); navegacao(d, x + 398, y + 28, r=2)
    teclas(d, x + 484, y, [[1] * 4], h=22, r=2); numerico(d, x + 484, y + 28, r=2, mais=2)
    return d


def apple_aluminio():
    d = Desenho(630, 200); fio(d, 330, 14)
    d.caixa(6, 14, 618, 180, 10, CLARO)
    x, y = 16, 22
    teclas(d, x, y, [[15 / 14] * 14], h=17, vao=5, r=3)
    teclas(d, x, y + 20, ISO, h=26, vao=5, r=4); enter_iso(d, x + 13.5 * U, y + 20 + U, vao=5)
    teclas(d, x + 398, y, [[1] * 3], h=17, vao=5, r=3); navegacao(d, x + 398, y + 20, vao=5, r=4)
    teclas(d, x + 484, y, [[1] * 4], h=17, vao=5, r=3); numerico(d, x + 484, y + 20, vao=5, r=4, mais=2)
    return d


def apple_mini():
    d = Desenho(420, 196); fio(d, 200, 14)
    d.caixa(6, 14, 408, 176, 12, MEDIO)
    x, y = 15, 22
    teclas(d, x, y, [[15 / 14] * 14], h=18, vao=5, r=3)
    teclas(d, x, y + 21, [NUMEROS, TAB, CAPS, SHIFT], vao=5, r=4)
    teclas(d, x, y + 21 + 4 * U, [[1, 1, 1, 1.25, 5, 1.25, 1, -3.5]], h=31, vao=5, r=4)
    teclas(d, x + 11.5 * U, y + 21 + 4 * U, [[-1.17, 1.16, -1.17], [1.17, 1.16, 1.17]], h=15.5, vao=4, r=3)
    return d


def apple_magic():
    d = Desenho(420, 184)
    d.caixa(6, 6, 408, 172, 11, CLARO)
    x, y = 15, 14
    teclas(d, x, y, [[1.5] + [1.0385] * 13], h=26, vao=4, r=5)
    teclas(d, x, y + 26, [[1] * 13 + [2], TAB, CAPS, SHIFT], vao=4, r=5)
    teclas(d, x, y + 26 * 5, [[1, 1, 1, 1.3, 5.1, 1.3, 1, -3.3]], h=27, vao=4, r=5)
    px = x + 11.7 * U
    teclas(d, px, y + 26 * 5, [[1.1, -1.1, 1.1]], h=27, vao=4, r=5); teclas(d, px + 1.1 * U, y + 26 * 5, [[1.1], [1.1]], h=13.5, vao=3, r=4)
    d.bola(x + 10, y + 26 * 3 + 6, 1.8, cor=ESCURO, linha=None)
    return d


def apple_usb():
    d = Desenho(560, 236); fio(d, 280, 26)
    d.caixa(14, 40, 532, 190, 16, MEDIO); d.caixa(60, 26, 440, 24, 5, CLARO)
    d.caixa(42, 24, 28, 14, 6, BRANCO); d.caixa(490, 24, 28, 14, 6, BRANCO)
    d.caixa(24, 50, 404, 172, 8, LINHA); d.caixa(436, 50, 102, 172, 8, LINHA)
    d.bola(424, 38, 8, cor=BRANCO)
    x, y = 31, 56
    teclas(d, x, y, [[1] + [14 / 15] * 15], h=20, r=2)
    teclas(d, x, y + 24, [NUMEROS, TAB, CAPS, SHIFT], r=2)
    teclas(d, x, y + 24 + 4 * U, [[1.25, 1.25, 1.5, 5.5, 1.5, 1, 1, 1, 1]], r=2)
    x = 435
    teclas(d, x, y, [[1] * 4], h=20, r=2); numerico(d, x, y + 24, r=2, mais=2)
    return d


def dell(versao):
    """Três Dell de escritório: a base e o topo mudam de recorte entre eles."""
    d = Desenho(640, 262); fio(d, {"l100": 518, "rt7d50": 450, "sk8115": 420}[versao], 26 if versao == "l100" else 22)
    if versao == "l100":
        d.forma([(14, 30, 0), (626, 30, 0), (632, 60, 0), (632, 226, 0), (424, 226, 0), (410, 240, 0), (40, 240, 0), (26, 226, 0), (8, 226, 0), (8, 60, 0)])
        d.traco((12, 52, 0), (628, 52, 0)); d.bola(518, 42, 15, 7, BRANCO)
        teclado = dict(r=3)
    elif versao == "rt7d50":
        d.forma([(10, 40, 0), (400, 40, 0), (412, 24, 0), (490, 24, 0), (502, 40, 0), (630, 40, 0), (630, 228, 0), (430, 228, 0), (404, 246, 0), (74, 246, 0), (50, 228, 0), (10, 228, 0)], cor=MEDIO)
        d.bola(451, 40, 17, 8, BRANCO); teclado = dict(r=6)
    else:
        d.forma([(8, 34, 0), (374, 34, 0), (388, 20, 0), (454, 20, 0), (468, 34, 0), (632, 34, 0), (632, 222, 0), (420, 222, 0), (400, 236, 0), (44, 236, 0), (24, 222, 0), (8, 222, 0)])
        d.caixa(16, 90, 408, 138, 5, MEDIO); d.caixa(422, 90, 88, 138, 5, MEDIO); d.caixa(510, 90, 112, 138, 5, MEDIO)
        d.bola(432, 40, 16, 7, BRANCO); teclado = dict(r=2)
    _, mx, _ = completo(d, 22, 58, folga=9, iso=versao == "rt7d50", linhas=ISO if versao == "rt7d50" else ANSI, **teclado)
    for i in range(3):
        d.bola(mx + 22 + i * 30, 72, 2.6, cor=ESCURO, linha=None)
    return d


def g15_refresh():
    d = Desenho(700, 372); fio(d, 350, 18)
    d.forma([(24, 92), (120, 74), (232, 62), (262, 22, 0), (438, 22, 0), (468, 62), (580, 74), (676, 92), (692, 200), (690, 320), (620, 352), (350, 362), (80, 352), (10, 320), (8, 200)], cor=MEDIO)
    d.forma([(272, 28, 0), (428, 28, 0), (442, 74, 0), (258, 74, 0)], cor=LINHA); d.caixa(292, 34, 116, 34, 4, BRANCO)
    for i in range(4):
        d.caixa(306 + i * 23, 78, 18, 7, 3, BRANCO)
    d.forma([(28, 102), (120, 94), (350, 90), (580, 94), (672, 102), (686, 200), (680, 288), (560, 296), (400, 298), (350, 316), (300, 298), (140, 296), (20, 288), (14, 200)])
    for x, g in ((70, -7), (112, -6), (154, -5), (510, 5), (552, 6), (594, 7)):
        d.caixa(x, 78, 34, 9, 4, BRANCO, giro=g)
    for i in range(3):
        teclas(d, 24, 112 + i * 61, [[1], [1]], r=3)
    completo(d, 60, 112, folga=8)
    d.caixa(336, 292, 28, 16, 5, BRANCO)
    return d


def g15_v1():
    d = Desenho(760, 330); fio(d, 380, 10)
    d.caixa(296, 12, 168, 62, 8, ESCURO); d.caixa(318, 20, 124, 42, 3, BRANCO)
    d.forma([(28, 104), (160, 82), (270, 74, 0), (490, 74, 0), (600, 82), (732, 104), (750, 200), (744, 300), (560, 314), (380, 308), (200, 314), (16, 300), (10, 200)])
    d.forma([(276, 74, 0), (484, 74, 0), (470, 116, 0), (290, 116, 0)], cor=ESCURO)
    d.bola(380, 96, 15, cor=BRANCO); d.bola(380, 96, 8, cor=MEDIO)
    for i in (0, 1):
        for x in (316, 340, 406, 430):
            d.caixa(x, 84 + i * 13, 18, 9, 3, BRANCO)
    for x in (46, 66, 86, 106, 200, 222, 520, 542):
        d.bola(x, 104, 6, cor=BRANCO)
    # três blocos de seis teclas G à esquerda
    d.caixa(21, 116, 84, 176, 8, MEDIO)
    for i in range(3):
        teclas(d, 24, 119 + i * 58, [[1] * 3] * 2, u=26, r=3)
    completo(d, 122, 122, folga=8)
    return d


def g710():
    d = Desenho(700, 262); fio(d, 350, 18)
    d.forma([(26, 40), (180, 26), (350, 22), (520, 26), (674, 40), (690, 140), (680, 236), (500, 246), (420, 246, 0), (404, 256, 0), (296, 256, 0), (280, 246, 0), (200, 246), (20, 236), (10, 140)])
    d.caixa(16, 60, 34, 168, 7, ESCURO)
    teclas(d, 20, 68, [[1]] * 6, h=26, r=3)
    for x in (112, 138, 164, 190, 460, 486, 512, 538):
        d.caixa(x, 34, 21, 11, 3, BRANCO)
    d.caixa(596, 32, 58, 13, 6, MEDIO)
    for i in range(6):
        d.caixa(602 + i * 8, 35, 3, 7, 1, BRANCO, None)
    completo(d, 58, 56, folga=9, r=4)
    d.caixa(316, 246, 68, 6, 3, MEDIO)
    return d


def g910():
    d = Desenho(700, 330); fio(d, 350, 18)
    d.forma([(14, 30, 0), (250, 30, 0), (262, 22, 0), (438, 22, 0), (450, 30, 0), (686, 30, 0), (694, 52, 0), (694, 256, 0), (6, 256, 0), (6, 52, 0)])
    d.forma([(8, 262, 0), (150, 256, 0), (550, 256, 0), (692, 262, 0), (684, 312, 0), (500, 322, 0), (440, 306, 0), (220, 306, 0), (180, 322, 0), (16, 312, 0)], cor=MEDIO)
    d.forma([(150, 260, 0), (228, 260, 0), (216, 284, 0), (162, 284, 0)], cor=ESCURO); d.caixa(170, 266, 40, 10, 3, BRANCO)
    for i in range(5):
        d.caixa(18, 88 + i * 31, 26, 27, 2, BRANCO)
    teclas(d, 92, 34, [[1] * 4], h=17, r=2)
    for i in range(4):
        d.caixa(470 + i * 32, 36, 28, 12, 2, BRANCO)
    d.caixa(604, 34, 64, 14, 7, LINHA)
    d.traco((262, 30, 0), (438, 30, 0))
    completo(d, 58, 58, folga=9, r=2, cor=BRANCO)
    d.traco((8, 250, 0), (692, 250, 0))
    return d


def k120():
    d = Desenho(650, 238); fio(d, 380, 18)
    d.forma([(10, 40), (26, 24), (200, 20), (325, 19), (450, 20), (624, 24), (640, 40), (644, 190), (626, 220), (450, 229), (325, 231), (200, 229), (24, 220), (6, 190)])
    d.traco((12, 206), (200, 214), (325, 216), (450, 214), (638, 206))
    _, mx, _ = completo(d, 24, 34, folga=9, r=5)
    d.caixa(mx + 4, 38, 96, 17, 8, MEDIO)
    for i in range(3):
        d.bola(mx + 26 + i * 26, 46, 2.4, cor=BRANCO)
    return d


def natural_4000():
    d = Desenho(780, 392); fio(d, 520, 26)
    d.forma([(26, 66), (60, 46), (150, 34), (250, 48), (330, 56), (430, 44), (560, 32), (740, 34), (766, 60), (770, 160), (768, 280), (744, 316), (640, 318), (540, 318),
             (450, 342), (350, 380), (250, 366), (150, 322), (50, 304), (18, 270), (12, 160)], cor=MEDIO)
    d.forma([(26, 84), (70, 64), (150, 58), (250, 74), (330, 82), (430, 68), (560, 54), (744, 54), (758, 90), (758, 240), (740, 262), (560, 266), (450, 282), (340, 312),
             (240, 292), (130, 262), (40, 252), (22, 220), (20, 140)])
    d.forma([(296, 306), (345, 312), (392, 296), (366, 352), (346, 378), (324, 352)], cor=LINHA); d.caixa(322, 318, 46, 15, 6, BRANCO)

    def metade(x0, linhas, arco, u=26):
        """Cada tecla acompanha a curva da metade em que está."""
        for i, linha in enumerate(linhas):
            px = x0[i]
            for w in linha:
                if w > 0:
                    c = px + w * u / 2
                    d.caixa(px + 1.5, arco(c) + i * 27, w * u - 3, 24, 4, BRANCO, esp=1.3, giro=degrees(atan2(arco(c + 8) - arco(c - 8), 16)))
                px += abs(w) * u

    metade([36, 34, 34, 34, 34, 36], [[1, -.5, 1, 1, 1, 1, 1], [1] * 7 + [.9], [1.5] + [1] * 5 + [1.2], [1.8] + [1] * 5 + [1.1], [2.3] + [1] * 5 + [.8], [1.5, 1.2, 1.4, 4.2]],
           lambda x: 78 + .0011 * (x - 90) ** 2)
    metade([330, 322, 318, 318, 322, 322], [[1.08] * 7, [1] * 6 + [1.95], [1] * 7 + [1.1], [1] * 6 + [2.1], [1] * 5 + [2.95], [3.2, 1.3, 1.1, 1.2, 1.15]],
           lambda x: 70 + .0009 * (x - 540) ** 2)
    d.caixa(263, 150, 38, 98, 18, LINHA); d.caixa(272, 164, 20, 52, 9, BRANCO); d.traco((276, 190), (288, 190))
    for x, y, g in ((60, 50, -10), (98, 44, -4), (136, 43, 0), (174, 46, 6), (212, 51, 8), (400, 54, -7), (438, 50, -6), (476, 46, -5), (540, 40, -1)):
        d.caixa(x, y, 31, 9, 4, BRANCO, giro=g)
    for i in range(5):
        d.caixa(630 + i * 24, 40, 20, 9, 4, BRANCO)
    x = 552
    teclas(d, x, 68, [[1] * 3], u=26, r=4); navegacao(d, x, 100, r=4)
    teclas(d, x + 86, 68, [[1] * 4], u=26, r=4); numerico(d, x + 86, 100, r=4)
    return d


def wired_200():
    d = Desenho(660, 246); fio(d, 470, 22)
    d.forma([(18, 58), (36, 40), (200, 27), (330, 24), (460, 27), (624, 40), (642, 58), (652, 200), (638, 230), (460, 238), (330, 240), (200, 238), (22, 230), (8, 200)], cor=MEDIO)
    d.forma([(22, 60), (38, 46), (200, 34), (330, 31), (460, 34), (622, 46), (638, 60), (646, 196), (632, 218), (460, 224), (330, 226), (200, 224), (28, 218), (14, 196)])
    _, mx, _ = completo(d, 28, 50, folga=10, r=2)
    for i in range(3):
        d.bola(mx + 22 + i * 28, 64, 5, cor=MEDIO); d.bola(mx + 22 + i * 28, 64, 1.8, cor=ESCURO, linha=None)
    return d


def digital_media_pro():
    d = Desenho(700, 312); fio(d, 350, 16)
    d.forma([(48, 62), (180, 42), (230, 20, 0), (380, 20, 0), (430, 38), (550, 44), (650, 62), (682, 130), (692, 236), (656, 280), (500, 298), (350, 302), (200, 298), (44, 280), (8, 236), (18, 130)])
    d.forma([(44, 70), (200, 52), (350, 48), (500, 50), (656, 66), (668, 140), (668, 244), (500, 250), (350, 254), (200, 250), (32, 244), (32, 140)], cor=MEDIO)
    d.caixa(236, 24, 138, 22, 8, LINHA)
    for i in range(5):
        d.caixa(242 + i * 26, 28, 22, 14, 4, BRANCO)
    for i in range(5):
        d.caixa(84 + i * 29, 55 - i * 2.4, 23, 9, 4, BRANCO, giro=-6); d.caixa(400 + i * 30, 48 + i * 1.6, 23, 9, 4, BRANCO, giro=4)
    for i in range(3):
        d.bola(26 - i * 2, 140 + i * 24, 5, cor=BRANCO)
    completo(d, 44, 72, folga=9, r=4)
    return d


def blade_stealth():
    d = Desenho(460, 430)
    d.caixa(30, 6, 400, 226, 9, MEDIO); d.caixa(48, 20, 364, 196, 3, BRANCO); d.bola(230, 13, 2.2, cor=ESCURO, linha=None)
    d.caixa(90, 230, 280, 9, 3, ESCURO)
    d.forma([(30, 238, 0), (430, 238, 0), (452, 416, 0), (446, 424, 0), (14, 424, 0), (8, 416, 0)])
    u, x, y = 20, 80, 250
    teclas(d, x, y, [[15 / 14] * 14], u, h=13, r=2)
    teclas(d, x, y + 14, [NUMEROS, TAB, CAPS, SHIFT], u, h=17, r=2)
    teclas(d, x, y + 82, [[1, 1, 1, 1.2, 5, 1.2, 1, 1, -2.6]], u, h=17, r=2)
    teclas(d, x + 12.4 * u, y + 82, [[-.87, .86, -.87], [.87, .86, .87]], u, h=8.5, vao=2, r=1)
    for lx in (46, 392):
        for i in range(11):
            for j in range(3):
                d.bola(lx + j * 10, 256 + i * 9, 1.3, cor=LINHA, linha=None)
    d.caixa(170, 358, 120, 58, 4, MEDIO)
    return d


def ornata():
    d = Desenho(650, 236); fio(d, 325, 18)
    d.forma([(8, 22, 0), (642, 22, 0), (642, 214, 0), (630, 230, 0), (20, 230, 0), (8, 214, 0)])
    d.caixa(16, 30, 618, 186, 4, MEDIO)
    _, mx, _ = completo(d, 22, 36, folga=9, r=4, vao=4)
    for i in range(4):
        d.bola(mx + 14 + i * 25, 49, 7, cor=CLARO)
    d.traco((250, 223, 0), (400, 223, 0), linha=ESCURO)
    return d


def thinkpad():
    d = Desenho(440, 372); fio(d, 220, 14)
    d.caixa(6, 14, 428, 350, 12, CLARO); d.caixa(16, 24, 408, 200, 5, MEDIO)
    x, y = 25, 30
    teclas(d, x, y, [[1.3, -7.2, 1.1, 1.1, 1.1, 1.1, 1.05, 1.05]], h=17, r=2)
    for i, w in enumerate((14, 14, 14, 26)):
        d.caixa(x + 48 + i * 22, y + 2, w, 12, 6, BRANCO)
    d.bola(x + 158, y + 8, 6, cor=BRANCO)
    teclas(d, x, y + 18, [[1] * 4 + [-.2] + [1] * 4 + [-.2] + [1] * 4 + [-.4, 1.1, 1.1]], h=17, r=2)
    y += 38
    teclas(d, x, y, [NUMEROS, TAB, CAPS, SHIFT], r=2)
    teclas(d, x, y + 4 * U, [[1.2, 1.2, 1, 1.2, 4.6, 1.2, 1.3]], r=2)
    teclas(d, x + 11.9 * U, y + 4 * U - 1, [[1.03] * 3, [1.03] * 3], h=17, r=2)
    d.bola(x + 6.25 * U, y + 3 * U, 6.5, cor=ESCURO)
    d.caixa(134, 226, 152, 40, 6, MEDIO); teclas(d, 140, 230, [[1.9, 1.6, 1.9]], h=28, r=4)
    for i in range(3):
        d.traco((203, 239 + i * 5), (219, 239 + i * 5), esp=1.2)
    d.traco((16, 352, 0), (424, 352, 0), esp=1.2)
    return d


DESENHOS = {
    "apple-pro-keyboard": apple_pro, "apple-aluminium-keyboard": apple_aluminio, "apple-aluminium-mini-keyboard": apple_mini,
    "apple-magic-keyboard": apple_magic, "apple-usb-keyboard": apple_usb, "dell-l100": lambda: dell("l100"),
    "dell-rt7d50": lambda: dell("rt7d50"), "dell-sk-8115": lambda: dell("sk8115"), "logitech-g15-refresh": g15_refresh,
    "logitech-g15": g15_v1, "logitech-g710": g710, "logitech-g910": g910, "logitech-k120": k120,
    "microsoft-natural-ergonomic-4000": natural_4000, "microsoft-wired-keyboard-200": wired_200,
    "microsoft-digital-media-pro": digital_media_pro, "razer-blade-stealth-late-2017": blade_stealth,
    "razer-ornata-chroma": ornata, "lenovo-thinkpad-keyboard-trackpoint": thinkpad}

MODELOS = {
    "05ac:020b": "apple-pro-keyboard", "05ac:0221": "apple-aluminium-keyboard", "05ac:0250": "apple-aluminium-keyboard",
    "05ac:021d": "apple-aluminium-mini-keyboard", "05ac:0267": "apple-magic-keyboard", "05ac:0201": "apple-usb-keyboard",
    "413c:2105": "dell-l100", "413c:2005": "dell-rt7d50", "413c:2003": "dell-sk-8115", "046d:c226": "logitech-g15-refresh",
    "046d:c227": "logitech-g15-refresh", "046d:c222": "logitech-g15", "046d:c24d": "logitech-g710", "046d:c32b": "logitech-g910",
    "046d:c335": "logitech-g910", "046d:c31c": "logitech-k120", "045e:00db": "microsoft-natural-ergonomic-4000",
    "045e:07b9": "microsoft-wired-keyboard-200", "045e:0080": "microsoft-digital-media-pro", "045e:00b0": "microsoft-digital-media-pro",
    "1532:0232": "razer-blade-stealth-late-2017", "1532:021e": "razer-ornata-chroma", "17ef:6009": "lenovo-thinkpad-keyboard-trackpoint"}
