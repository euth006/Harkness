"""Processamento de PCM mono de 16 bits em blocos, sem armazenamento de áudio."""
from array import array
from collections import deque
from math import exp,pi,sqrt

PRESETS = {"Discord":(-48,-16,3,-2,2,True),"Streaming":(-52,-15,3,1,2,False),"Comunicação":(-46,-17,3,-2,2,True),"Jogos":(-39,-16,4,-3,3,True),
           "Gravação":(-60,-12,2,0,0,False)}


class Voz:
    def __init__(self,taxa):
        self.taxa = taxa
        self.grave = self.medio = 0.
        self.ganho = self.auto = 1.
        self.blocos = deque()
        self.a = 1-exp(-2*pi*220/taxa)
        self.b = 1-exp(-2*pi*3400/taxa)

    def processar(self,pcm,ajustes):
        amostras = array("h",pcm)
        if not amostras:
            return b"",0
        gate,limite,razao,grave,agudo,auto = ajustes
        # O volume vale para pelo menos 15 ms: em blocos menores, uma voz grave pareceria oscilar.
        self.blocos.append((sum(x*x for x in amostras),len(amostras)))
        while sum(n for _,n in self.blocos)-self.blocos[0][1]>=self.taxa*.015:
            self.blocos.popleft()
        rms = sqrt(sum(e for e,_ in self.blocos)/sum(n for _,n in self.blocos))/32768
        segundos = len(amostras)/self.taxa
        aberto = rms>=10**(gate/20)
        alvo = max(.5,min(3,.13/max(.001,rms))) if aberto and auto else 1.
        self.auto += (alvo-self.auto)*(1-exp(-segundos/.4))
        nivel = self.auto if auto else 1.
        teto = 10**(limite/20)
        if rms*nivel>teto:
            nivel *= (teto/(rms*nivel))**(1-1/razao)
        if not aberto:
            nivel = 0
        fim = self.ganho+(nivel-self.ganho)*(1-exp(-segundos/(.006 if aberto else .06)))
        passo = (fim-self.ganho)/len(amostras)
        baixo,alto = 10**(grave/20)-1,10**(agudo/20)-1
        g,m,ganho = self.grave,self.medio,self.ganho
        for i,x in enumerate(amostras):
            g += self.a*(x-g)
            m += self.b*(x-m)
            ganho += passo
            y = int((x+baixo*g+alto*(x-m))*ganho)
            amostras[i] = min(32767,max(-32768,y))
        self.grave,self.medio,self.ganho = g,m,fim
        return amostras.tobytes(),max(map(abs,amostras))
