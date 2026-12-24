"""Junta a voz original com a tratada pela IA, com atraso fixo e sem nunca esperar por ela.
Se a IA faltar, sai a voz original."""
from array import array
from collections import deque
from math import gcd

from .deteccao import BLOCO, ESPERA, Detector
from .ia_voz import LIMITE

GUARDA = 5  # Blocos de atraso: 40 ms antes da fala mais o bloco atual.
PAUSA = {"suave": .25, "forte": .016}  # Ruído nas pausas: 12 e 36 dB a menos, como a IA deixa.
FECHA = 40  # Blocos que o portão espera depois da fala.
MINUTO = 6000


class Limpeza:
    def __init__(self, ia, detector=None):
        self.ia, self.detector = ia, detector or Detector()
        self.n, self.usos, self.usados = 0, deque(maxlen=MINUTO), 0
        self.limpar()

    @property
    def ativa(self):
        """Parte do último minuto em que a IA trabalhou."""
        return self.usados/len(self.usos) if self.usos else 0

    def limpar(self):
        """Esquece o som guardado, para o mudo não soltar um resto da fala anterior."""
        self.entra, self.sai, self.par = array("h"), array("h"), array("h")
        self.guardados = deque([None, array("h", bytes(2*BLOCO)), True, 1.] for _ in range(GUARDA))
        self.ganhos, self.fim, self.degrau, self.resto = (1., 0.), (0, 0), 0., 0
        self.original, self.comecou = array("h"), False

    def processar(self, som, modo, portao=False):
        """Devolve a mesma quantidade de som que recebeu. `original` fica com o trecho igual, sem tratamento.
        Com `portao`, enquanto não há IA pronta o som é abaixado nas pausas em vez de passar igual."""
        n = len(som)
        if not self.comecou and n:
            self.comecou, folga = True, BLOCO-gcd(n, BLOCO)  # Para blocos de outro tamanho.
            self.sai, self.par = array("h", bytes(2*folga)), array("h", bytes(2*folga))
        self.entra.extend(som)
        while len(self.entra) >= BLOCO:
            bloco = self.entra[:BLOCO]
            del self.entra[:BLOCO]
            self._bloco(bloco, modo, portao)
        if len(self.sai) < n:  # O tamanho dos blocos mudou no caminho.
            falta = array("h", bytes(2*(n-len(self.sai))))
            self.sai, self.par = falta+self.sai, falta+self.par
        fora, self.original = self.sai[:n], self.par[:n]
        del self.sai[:n], self.par[:n]
        return fora

    def _bloco(self, som, modo, portao):
        pronta = self.ia.pronta
        self.detector.espera = FECHA if portao and not pronta else ESPERA
        voz = self.detector.ouvir(som)
        # A IA só devolve o fim da fala depois de receber mais alguns blocos.
        self.resto = 0 if not pronta else LIMITE if voz else max(0, self.resto-1)
        trata = self.resto > 0
        # Guardado: número, som, se já foi para a IA e o volume do original se ela não responder.
        self.guardados.append([self.n, som, False, PAUSA[modo] if (pronta or portao) and not voz else 1.])
        self.n += 1
        if len(self.usos) == MINUTO:
            self.usados -= self.usos[0]
        self.usos.append(trata)
        self.usados += trata
        if voz or trata:
            for g in list(self.guardados)[1:]:  # O primeiro já está de saída.
                g[3] = 1. if voz else g[3]
                if trata and not g[2]:
                    g[2] = True
                    self.ia.mandar(g[0], g[1], modo)
        numero, som, _, volume = self.guardados.popleft()
        self._emendar(som, None if numero is None else self.ia.colher(numero), volume)

    def _emendar(self, som, tratado, volume):
        (a, b), alvo = self.ganhos, (volume, 0.) if tratado is None else (0., 1.)
        if tratado is None and b:
            # A IA parou de repente: segue do original e desfaz aos poucos a diferença entre os dois.
            self.degrau, a, b = self.fim[1]-self.fim[0]*volume, volume, 0.
        self.ganhos = alvo
        if (a, b) == alvo and not self.degrau:
            fora = tratado if tratado is not None else som if volume == 1 else array("h", (int(x*volume) for x in som))
        else:
            da, db, fora = (alvo[0]-a)/BLOCO, (alvo[1]-b)/BLOCO, array("h")
            degrau, resto = self.degrau, 1/BLOCO
            for i, x in enumerate(som):
                y = x*(a+da*i)+(tratado[i]*(b+db*i) if tratado is not None else 0)+degrau*(1-i*resto)
                fora.append(int(min(32767, max(-32768, y))))
            self.degrau = 0.
        self.fim = som[-1], fora[-1]
        self.sai.extend(fora)
        self.par.extend(som)
