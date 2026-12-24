"""Harkness Adaptive AI: escolhe quem limpa a voz conforme o ruído do ambiente e o uso do processador."""
from time import monotonic

ORDEM = ("deepfilter", "rnnoise", "gator")  # Da mais forte e pesada para a mais leve. O gator não precisa de download.
OCUPADO, CHEIO, FOLGA, SOBRA = 85, 95, 10, 70  # Uso do processador, em %.
QUIETO, RUIDOSO = -60, -55  # Ruído do ambiente, em dB.
CERTEZA, MINIMO = 6, 20  # Segundos com o mesmo motivo antes de trocar, e entre duas trocas.


class Adaptativo:
    def __init__(self, tem, relogio=monotonic):
        self.tem, self.relogio = tem, relogio
        self.atual = self.candidata = None
        self.desde = self.trocou = 0.

    def decidir(self, ruido, carga, falando, erros=()):
        """Chamado a cada 2 segundos. Troca só nas pausas, a não ser que a atual tenha parado."""
        possiveis = [m for m in ORDEM if m == "gator" or self.tem(m) and m not in erros]
        ideal, agora = self._ideal(possiveis, ruido, carga), self.relogio()
        if self.atual not in possiveis:
            self.atual, self.trocou = ideal, agora
        elif ideal == self.atual:
            self.candidata = None
        elif ideal != self.candidata:
            self.candidata, self.desde = ideal, agora
        elif not falando and agora-self.desde >= CERTEZA and agora-self.trocou >= MINIMO:
            self.atual, self.trocou, self.candidata = ideal, agora, None
        return self.atual

    def _ideal(self, possiveis, ruido, carga):
        # Voltar para uma mais pesada pede mais folga do que sair dela.
        i = ORDEM.index(self.atual) if self.atual else 0
        peso = 2 if carga >= (CHEIO if i < 2 else CHEIO-FOLGA) else 1 if carga >= (OCUPADO if i < 1 else SOBRA) else 0
        cabem = [m for m in possiveis if ORDEM.index(m) >= peso]
        quieto = ruido < (QUIETO if i == 0 else RUIDOSO)
        return "rnnoise" if quieto and "rnnoise" in cabem else cabem[0]
