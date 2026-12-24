"""Percebe quando há voz, em blocos de 10 ms, para a IA trabalhar só nesses momentos."""
from math import log10

BLOCO = 480
LIGA, SEGURA, MINIMO = 6, 3, -58  # dB acima do ruído do ambiente, e o volume mínimo para ligar.
CONFIRMAR, CONFIRMADO, ESPERA = 8, 2, 100  # Blocos.


def confirmador():
    """WebRTC VAD no modo 2, o melhor equilíbrio medido entre fala perdida e alarme falso."""
    from webrtcvad import Vad
    vad = Vad(2)
    return lambda som: vad.is_speech(som.tobytes(), 48000)


class Detector:
    """O volume liga na hora; a confirmação de voz decide se continua ligado."""
    def __init__(self, confirmar=None):
        self.confirmar = confirmar or confirmador()
        self.estado, self.ruido, self.espera = "espera", -60., ESPERA
        self.blocos = self.vozes = 0

    def ouvir(self, som):
        """Verdadeiro enquanto a IA deve tratar o som."""
        volume = 10*log10(sum(x*x for x in som)/len(som)/2**30+1e-10)
        voz, acima = self.confirmar(som), volume-self.ruido
        # O ruído medido desce rápido e sobe devagar. Durante a voz quase não sobe.
        self.ruido += acima*.3 if acima < 0 else min(acima*.05, .01) if voz else acima*.05
        if self.estado == "espera":
            if acima < LIGA or volume < MINIMO:
                return False
            self.estado, self.blocos, self.vozes = "ativando", 0, 0
        self.blocos += 1
        if self.estado == "ativando":
            self.vozes += voz
            if self.vozes >= CONFIRMADO:
                self.estado = "processando"
            elif self.blocos >= CONFIRMAR:
                self.estado = "espera"
        elif voz and acima >= SEGURA:
            self.estado = "processando"
        elif self.estado == "processando":
            self.estado, self.blocos = "encerrando", 1
        elif self.blocos > self.espera:
            self.estado = "espera"
        return self.estado != "espera"
