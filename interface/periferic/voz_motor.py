"""Capta a voz, trata e entrega: na saída de som, na gravação de teste e no Harkness Microphone."""
import ctypes as c
from array import array
from base64 import b64encode
from contextlib import ExitStack
from threading import Lock, Thread
from time import perf_counter

from .audio import Ptr, enumerador
from .fluxo import TAXA, Fila, Fluxo
from .voz import Voz

# entrada e saida são os identificadores do Windows; saida None não toca nada e "" usa a saída padrão.
# Com dividir, a entrada continua disponível para outros programas mesmo com a saída no modo exclusivo.
PADRAO = {"entrada": None, "saida": None, "exclusivo": False, "dividir": False, "volume": .15, "ganho": 1., "ajustes": None,
          "gravar": False, "mudo": False, "limpeza": None, "portao": False}
ABERTURA = ("entrada", "saida", "exclusivo", "dividir")  # Mudar um destes reabre o som.
ESPERA_ESGOTADA = 0x102


class Caminho:
    """O tratamento de cada bloco. Sem ajustes, a voz passa igual."""
    def __init__(self, limpeza=None):
        self.voz, self.pico, self.limpeza = Voz(TAXA), 0, limpeza
        self.limpando, self.antes = False, b""

    def processar(self, som, estado):
        limpar = bool(self.limpeza and estado["limpeza"]) and not estado["mudo"]
        if limpar and not self.limpando:
            self.limpeza.limpar()
        self.limpando = limpar
        if estado["mudo"]:
            return bytes(2*len(som))
        ganho = estado["ganho"]
        if ganho != 1:
            som = array("h", (int(x*ganho) for x in som))
        if limpar:
            som = self.limpeza.processar(som, estado["limpeza"], estado["portao"])
            self.antes = self.limpeza.original.tobytes()
        if estado["ajustes"]:
            pcm, pico = self.voz.processar(som.tobytes(), estado["ajustes"])
        else:
            pcm, pico = som.tobytes(), max(max(som), -min(som)) if som else 0
        self.pico = max(self.pico, pico)
        return pcm


def prioridade():
    """O Windows deixa o som passar na frente e não desacelera o processo por ele não ter janela."""
    try:
        k32 = c.windll.kernel32
        k32.SetProcessInformation(Ptr(-1), 4, (c.c_uint32*3)(1, 1, 0), 12)
        c.windll.avrt.AvSetMmThreadCharacteristicsW("Pro Audio", c.byref(c.c_uint32()))
    except (AttributeError, OSError):
        pass


class Motor:
    """Um fio só para o som. `avisar` recebe dicionários e é chamado a partir dele."""
    def __init__(self, avisar, limpeza=None):
        self.avisar, self.limpeza = avisar, limpeza
        self.trava, self.estado, self.fim = Lock(), dict(PADRAO), False
        self.filas = {}  # Outros destinos da voz já tratada.
        k32 = self.k32 = c.WinDLL("kernel32")
        k32.CreateEventW.restype = Ptr
        self.mudou = k32.CreateEventW(None, False, False, None)
        self.fio = Thread(target=self._rodar, name="voz", daemon=True)
        self.fio.start()

    def definir(self, **campos):
        with self.trava:
            novo = {**self.estado, **{k: v for k, v in campos.items() if k in PADRAO}}
            if novo == self.estado:
                return  # Sem novidade, não apressa a nova tentativa depois de uma falha.
            self.estado = novo
        self.k32.SetEvent(Ptr(self.mudou))

    def parar(self):
        self.fim = True
        self.k32.SetEvent(Ptr(self.mudou))
        self.fio.join(3)

    def _rodar(self):
        prioridade()
        while not self.fim:
            estado = self.estado
            if not estado["entrada"]:
                self.k32.WaitForSingleObject(Ptr(self.mudou), 0xffffffff)
                continue
            try:
                with enumerador() as enum, ExitStack() as pilha:
                    self._sessao(estado, enum, pilha)
            except OSError as erro:
                self.avisar({"falha": str(erro), "entrada": estado["entrada"]})
                self.k32.WaitForSingleObject(Ptr(self.mudou), 1000)

    def _abrir(self, estado, enum, pilha):
        """Tenta o modo exclusivo nas duas pontas e volta ao comum onde o aparelho não aceitar."""
        def um(uid, saida, exclusivo):
            if exclusivo:
                try:
                    return Fluxo(pilha, enum, uid, saida, True)
                except OSError:
                    pass
            return Fluxo(pilha, enum, uid, saida)
        saida = None if estado["saida"] is None else um(estado["saida"], True, estado["exclusivo"])
        return um(estado["entrada"], False, bool(saida and saida.exclusivo and not estado["dividir"])), saida

    def _sessao(self, estado, enum, pilha):
        captura, saida = self._abrir(estado, enum, pilha)
        caminho, fila = Caminho(self.limpeza), Fila()
        for outra in self.filas.values():
            outra.limpar()
        eventos = [self.mudou, captura.evento]+([saida.evento] if saida else [])
        lista = (Ptr*len(eventos))(*eventos)
        esperar, sinal = self.k32.WaitForMultipleObjects, self.k32.WaitForSingleObject
        if saida:
            saida.iniciar()
        captura.iniciar()
        ultima, atrasos, aviso, gravado = 0., [], perf_counter(), []
        antes = []
        while not self.fim:
            quem = esperar(len(eventos), lista, False, 1000)
            if quem == ESPERA_ESGOTADA:
                raise OSError("O aparelho parou de enviar som.")
            novo = self.estado
            if novo is not estado:
                if any(novo[k] != estado[k] for k in ABERTURA):
                    return
                estado = novo
            for som, ultima in captura.ler():
                pcm = caminho.processar(som, estado)
                if saida:
                    fila.por(pcm)
                for outra in list(self.filas.values()):
                    outra.por(pcm)
                if estado["gravar"]:
                    gravado.append(pcm)
                    if caminho.limpando:
                        antes.append(caminho.antes)
            if saida and (not saida.exclusivo or quem == 2 or not sinal(Ptr(saida.evento), 0)) and (n := saida.livre()):
                guardado, quando = len(fila), saida.toca_em()
                pcm, volume = fila.tirar(n), estado["volume"]
                saida.escrever(array("h", (int(x*volume) for x in array("h", pcm))).tobytes())
                if fila.pronta and ultima:
                    atrasos.append(quando-ultima+guardado/TAXA)
            if (t := perf_counter())-aviso >= .05:
                aviso = t
                dados = {"pico": caminho.pico, "entrada": estado["entrada"],
                         "cortes": sum(f.cortes for f in self.filas.values())}
                if atrasos:
                    dados.update(atraso=round(sorted(atrasos)[len(atrasos)//2]*1000, 1), cortes=fila.cortes,
                                 exclusivo=saida.exclusivo)
                    atrasos = atrasos[-100:]
                if gravado:
                    dados["pcm"] = b64encode(b"".join(gravado)).decode()
                    dados["antes"] = b64encode(b"".join(antes)).decode()
                    gravado, antes = [], []
                if caminho.limpando:
                    dados["limpeza"] = {"voz": self.limpeza.detector.estado, "ativa": self.limpeza.ativa,
                                        "uso": self.limpeza.ia.uso, "ia": self.limpeza.ia.quero or "gator",
                                        "estado": self.limpeza.ia.estado}
                caminho.pico = 0
                self.avisar(dados)
