"""Traço comum dos desenhos: paleta, curvas suaves e peças repetidas."""

from functools import wraps
from math import hypot

CLARO, MEDIO, LINHA, ESCURO, BRANCO, PONTO = "#eeeeec", "#d3d3ce", "#babdb6", "#888a85", "#ffffff", "#2e3436"


def num(v):
    return f"{v:.1f}".rstrip("0").rstrip(".")


def curva(pontos, fechada=True):
    """Curva suave pelos pontos. Um terceiro valor no ponto marca um canto vivo."""
    n = len(pontos)
    d = [f"M{num(pontos[0][0])} {num(pontos[0][1])}"]

    def tangente(i, lado):
        x, y = pontos[i][:2]
        if len(pontos[i]) > 2 or not fechada and i in (0, n - 1):
            j = (i + lado) % n
            return (pontos[j][0] - x) * lado / 1.5, (pontos[j][1] - y) * lado / 1.5
        a, b = pontos[i - 1], pontos[(i + 1) % n]
        return (b[0] - a[0]) / 2, (b[1] - a[1]) / 2

    for i in range(n if fechada else n - 1):
        j = (i + 1) % n
        p, q = pontos[i], pontos[j]
        # O puxão nunca passa de parte do trecho: sem isso, pontos muito desiguais criam pontas.
        limite = 1.2 * hypot(q[0] - p[0], q[1] - p[1])
        t, u = ((v[0] * k, v[1] * k) for v in (tangente(i, 1), tangente(j, -1))
                for k in [min(1, limite / (hypot(*v) or 1))])
        d.append("C" + " ".join(num(v) for v in (p[0] + t[0] / 3, p[1] + t[1] / 3,
                                                 q[0] - u[0] / 3, q[1] - u[1] / 3, q[0], q[1])))
    return "".join(d) + ("Z" if fechada else "")


def peca(papel):
    """Marca o que a função desenhou, para o gerador realista saber que material usar. O SVG não muda."""
    def marcar(funcao):
        @wraps(funcao)
        def desenhar(d, *a, **k):
            inicio = len(d.itens)
            funcao(d, *a, **k)
            d.marcas.append((inicio, len(d.itens), papel))
        return desenhar
    return marcar


class Desenho:
    def __init__(self, largura, altura):
        self.l, self.a = largura, altura
        self.itens = []
        self.marcas = []  # (início, fim, papel): só o gerador realista usa
        # Largura do corpo em relação ao eixo. As peças pequenas mudam de lugar, não de tamanho.
        self.eixo, self.fator = largura / 2, 1
        self.dx = 0  # abre espaço à esquerda para as teclas laterais

    def x(self, x):
        return self.eixo + (x - self.eixo) * self.fator + self.dx

    def _pontos(self, pontos):
        return [(self.x(p[0]), *p[1:]) for p in pontos]

    def _attr(self, cor, linha, esp):
        return f'fill="{cor or "none"}" stroke="{linha or "none"}" stroke-width="{num(esp)}"'

    def forma(self, pontos, cor=CLARO, linha=LINHA, esp=1.6):
        self.itens.append(f'<path d="{curva(self._pontos(pontos))}" {self._attr(cor, linha, esp)}/>')

    def traco(self, *pontos, linha=LINHA, esp=1.6):
        self.itens.append(f'<path d="{curva(self._pontos(pontos), False)}" {self._attr(None, linha, esp)}/>')

    def caixa(self, x, y, w, h, r=3, cor=CLARO, linha=LINHA, esp=1.6, giro=0):
        x = self.x(x + w / 2) - w / 2
        g = f' transform="rotate({num(giro)} {num(x + w / 2)} {num(y + h / 2)})"' if giro else ""
        self.itens.append(f'<rect x="{num(x)}" y="{num(y)}" width="{num(w)}" height="{num(h)}" rx="{num(r)}" '
                          f'{self._attr(cor, linha, esp)}{g}/>')

    def bola(self, x, y, rx, ry=None, cor=CLARO, linha=LINHA, esp=1.6, giro=0):
        x = self.x(x)
        g = f' transform="rotate({num(giro)} {num(x)} {num(y)})"' if giro else ""
        self.itens.append(f'<ellipse cx="{num(x)}" cy="{num(y)}" rx="{num(rx)}" ry="{num(ry or rx)}" '
                          f'{self._attr(cor, linha, esp)}{g}/>')

    def par(self, metodo, pontos, **k):
        """A mesma forma nos dois lados do eixo vertical."""
        espelho = [(self.l - p[0], *p[1:]) for p in pontos]
        for p in (pontos, espelho):
            metodo(p, **k) if metodo == self.forma else metodo(*p, **k)

    def simetrica(self, esquerda, **k):
        """Contorno fechado a partir da metade esquerda, de cima para baixo."""
        # Um ponto no próprio eixo não se repete, senão a curva forma um bico.
        direita = [(self.l - p[0], *p[1:]) for p in reversed(esquerda) if abs(p[0] - self.l / 2) > .01]
        self.forma([*esquerda, *direita], **k)

    def svg(self):
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{num(self.l)}" height="{num(self.a)}" '
                f'viewBox="0 0 {num(self.l)} {num(self.a)}" stroke-linejoin="round" stroke-linecap="round">\n'
                + "\n".join(self.itens) + "\n</svg>\n").encode()
