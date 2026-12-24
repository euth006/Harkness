"""Cria interface/ui/sons/abertura.wav, o som de carregamento tocado ao abrir o Harkness.

Tudo é calculado aqui; não há gravação de terceiros. Uso: python tools/gerar_som_abertura.py
As notas são as mesmas dos avisos de conexão (740 e 1109 Hz), para soarem como uma família.
"""
from array import array
from math import cos, exp, pi, sin
from pathlib import Path
import wave

TAXA, DURACAO = 48000, 2.6
N = int(TAXA*DURACAO)
FINAL = 1.62
DESTINO = Path(__file__).resolve().parents[1]/"interface/ui/sons/abertura.wav"


def nota(semitons):
    return 184.997*2**(semitons/12)  # Fá sustenido 3


def main():
    esq, dir_ = [0.]*N, [0.]*N

    def somar(inicio, dura, lado, fn):
        """`lado` vai de 0 (esquerda) a 1 (direita)."""
        e, d, i0 = cos(lado*pi/2), sin(lado*pi/2), int(inicio*TAXA)
        for i in range(min(int(dura*TAXA), N-i0)):
            v = fn(i/TAXA)
            esq[i0+i] += v*e
            dir_[i0+i] += v*d

    # Base grave que cresce enquanto carrega e solta no final.
    for semitons, afina, lado, forca in ((-12, -.35, .35, .13), (-5, .35, .65, .10), (0, -.5, .25, .09), (7, .5, .75, .06)):
        hz = nota(semitons)+afina

        def base(t, hz=hz, forca=forca):
            sobe = min(1., t/FINAL)
            volume = sobe*sobe*(3-2*sobe) if t < FINAL else exp(-3.4*(t-FINAL))
            return forca*volume*(sin(2*pi*hz*t)+.32*sobe*sin(4*pi*hz*t)+.12*sobe*sobe*sin(6*pi*hz*t))
        somar(0, DURACAO, lado, base)

    # Nove toques que sobem e atravessam da esquerda para a direita, como a luz no arco.
    escala = (0, 7, 12, 14, 19, 21, 24, 26, 28)
    for k, semitons in enumerate(escala):
        hz = nota(semitons)

        def toque(t, hz=hz, forca=.17+.008*k):
            return forca*min(1., t*220)*exp(-11*t)*(sin(2*pi*hz*t)+.22*exp(-20*t)*sin(4*pi*hz*t))
        somar(.10+k*.165, .6, .12+.76*k/(len(escala)-1), toque)

    # Pronto: as duas notas dos avisos de conexão e uma terça entre elas.
    for atraso, hz, lado, forca in ((0, 739.99, .4, .24), (.05, 932.33, .6, .13), (.09, 1108.73, .5, .22)):
        somar(FINAL+atraso, DURACAO-FINAL-atraso, lado,
              lambda t, hz=hz, forca=forca: forca*min(1., t*160)*exp(-5.2*t)*(sin(2*pi*hz*t)+.1*exp(-9*t)*sin(4*pi*hz*t)))

    # Eco curto e cruzado, para dar espaço.
    for atraso, ganho in ((.087, .22), (.131, .16), (.197, .10)):
        n = int(atraso*TAXA)
        for i in range(N-1, n-1, -1):
            esq[i], dir_[i] = esq[i]+ganho*dir_[i-n], dir_[i]+ganho*esq[i-n]

    pico = max(max(map(abs, esq)), max(map(abs, dir_)))
    pcm, fim = array("h"), int(.18*TAXA)
    for i in range(N):
        solta = min(1., (N-1-i)/fim)
        for canal in (esq, dir_):
            pcm.append(round(canal[i]/pico*.44*32767*solta))
    DESTINO.parent.mkdir(exist_ok=True)
    with wave.open(str(DESTINO), "wb") as w:
        w.setparams((2, 2, TAXA, 0, "NONE", ""))
        w.writeframes(pcm.tobytes())
    print(DESTINO, DESTINO.stat().st_size)


if __name__ == "__main__":
    main()
