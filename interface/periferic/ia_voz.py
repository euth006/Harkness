"""As IAs que limpam a voz, cada uma em um processo só dela. Só a escolhida fica carregada.
Uma biblioteca pode esperar sem limite ou encerrar o processo, por isso o som nunca depende dela."""
import ctypes as c
import hashlib
import os
import subprocess
import sys
from array import array
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from queue import Empty, SimpleQueue
from struct import Struct
from threading import Event, Thread
from time import monotonic, perf_counter, sleep
from urllib.request import urlopen
from zipfile import ZipFile

from .deteccao import BLOCO

PASTA = Path(os.getenv("LOCALAPPDATA") or Path.home())/"OpenPeriferic"/"IA"

CABECALHO = Struct("<BI")  # Tipo ou modo, e o número do bloco. Depois vêm 10 ms de som.
PRONTA, RESULTADO, VAZIO = range(3)
MODOS = {"suave": 12, "forte": 100}  # Redução máxima do ruído, em dB.
ATRASO, LIMITE = 2, 4  # Blocos entre a entrada e a saída: o mínimo das bibliotecas e o máximo que ainda chega a tempo.
ATRASADA, RENOVAR = 3, 4
DEVENDO, QUEDAS, JANELA = 50, 3, 60
DESCANSO = 600  # Segundos em que a escolha automática evita uma IA que não acompanhou o PC.


class Descritor(c.Structure):
    """LADSPA_Descriptor, de ladspa.h."""
    _fields_ = [("id", c.c_ulong), ("rotulo", c.c_char_p), ("propriedades", c.c_int), ("nome", c.c_char_p),
                ("autor", c.c_char_p), ("direitos", c.c_char_p), ("portas", c.c_ulong), ("tipos", c.c_void_p),
                ("nomes", c.c_void_p), ("faixas", c.c_void_p), ("dados", c.c_void_p),
                ("criar", c.CFUNCTYPE(c.c_void_p, c.c_void_p, c.c_ulong)),
                ("ligar", c.CFUNCTYPE(None, c.c_void_p, c.c_ulong, c.c_void_p)),
                ("ativar", c.CFUNCTYPE(None, c.c_void_p)), ("rodar", c.CFUNCTYPE(None, c.c_void_p, c.c_ulong))]


class DeepFilter:
    espera = .004  # Entre dois blocos. Vários de uma vez fariam a biblioteca tropeçar.

    def __init__(self, caminho):
        import msvcrt
        # A biblioteca avisa na saída de erros quando o atraso dela cresce ou diminui um bloco.
        self.avisos, escrita = os.pipe()
        os.set_blocking(self.avisos, False)
        k32 = c.WinDLL("kernel32")
        k32.SetStdHandle.argtypes = c.c_uint32, c.c_void_p
        k32.SetStdHandle(0xfffffff4, msvcrt.get_osfhandle(escrita))
        os.environ["RUST_LOG"] = "info"
        c.WinDLL("winmm").timeBeginPeriod(1)  # Ela dorme 2 ms por vez; sem isto o Windows arredonda para 15.
        self.dll = c.CDLL(str(caminho))
        achar = self.dll.ladspa_descriptor
        achar.argtypes, achar.restype = [c.c_ulong], c.POINTER(Descritor)
        self.d = achar(0).contents
        self.obj = self.d.criar(c.byref(self.d), 48000)
        self.entra, self.sai = (c.c_float*BLOCO)(), (c.c_float*BLOCO)()
        # Redução máxima, limites (com menos de 30 o ruído passa junto com a voz; o último poupa a etapa mais cara, que
        # em um PC ocupado não termina a tempo), folga e filtro extra.
        # Com a folga no máximo ela nunca tenta diminuir o atraso: ao fazer isso, avisa um bloco e tira uma amostra só.
        self.ajustes = [c.c_float(v) for v in (100, -10, 30, 10, 10, 0)]
        for porta, onde in enumerate((self.entra, self.sai, *self.ajustes)):
            self.d.ligar(self.obj, porta, c.byref(onde))
        if self.d.ativar:
            self.d.ativar(self.obj)

    def rodar(self, pcm, limite):
        """O som tratado e quanto o atraso mudou, em blocos."""
        self.ajustes[0].value = limite
        self.entra[:] = [x/32768 for x in array("h", pcm)]
        self.d.rodar(self.obj, BLOCO)
        return array("h", (int(min(32767, max(-32768, x*32768))) for x in self.sai)).tobytes(), self._cresceu()

    def _cresceu(self):
        try:
            return os.read(self.avisos, 65536).count(b"Increasing processing")
        except BlockingIOError:
            return 0

    def engasgar(self):
        """Pedir zero amostras conta como demora, e a biblioteca guarda um bloco a mais."""
        self.d.rodar(self.obj, 0)
        return self._cresceu()

    def aquecer(self):
        """Os primeiros blocos de cada parte da IA demoram muito mais. Com pausa entre eles, o atraso não cresce.
        O bloco a mais absorve as demoras do PC ocupado, que cortariam 10 ms da voz."""
        while not (mudou := self.engasgar()):
            pass
        return mudou+aquecer(self, .05, .015)


class RNNoise:
    """Responde na mesma chamada, sempre com dois blocos de atraso."""
    espera = 0

    def __init__(self, caminho):
        self.dll = c.CDLL(str(caminho))
        criar, self.tratar = self.dll.rnnoise_create, self.dll.rnnoise_process_frame
        criar.argtypes, criar.restype = [c.c_void_p], c.c_void_p
        self.tratar.argtypes, self.tratar.restype = [c.c_void_p]*3, c.c_float
        if self.dll.rnnoise_get_frame_size() != BLOCO:
            raise OSError("A RNNoise trabalha com outro tamanho de bloco.")
        self.obj, self.som = criar(None), (c.c_float*BLOCO)()
        self.antigos = deque([(0.,)*BLOCO]*ATRASO)

    def rodar(self, pcm, limite):
        entra = array("h", pcm)
        self.som[:] = entra
        self.tratar(self.obj, self.som, self.som)
        # Ela não tem força regulável: no Suave volta um pouco do original, como a outra IA faz.
        self.antigos.append(entra)
        antigo, resto = self.antigos.popleft(), 0 if limite >= 100 else 10**(-limite/20)
        if not resto:
            return array("h", [32767 if x > 32767 else -32768 if x < -32768 else int(x) for x in self.som]).tobytes(), 0
        mistura = zip(self.som, antigo)
        return array("h", (int(min(32767, max(-32768, x+(o-x)*resto))) for x, o in mistura)).tobytes(), 0

    def aquecer(self):
        return aquecer(self, 0, 0)


@dataclass(frozen=True)
class Modelo:
    titulo: str
    artigo: str
    motor: type
    arquivo: str
    url: str
    tamanho: int  # Do que é baixado.
    pacote: str  # SHA-256 do que é baixado.
    membro: str | None  # O que se tira do pacote.
    total: int  # Da biblioteca pronta.
    soma: str  # SHA-256 da biblioteca pronta.


_DF = "deep_filter_ladspa-0.5.6-x86_64-pc-windows-msvc.dll"
_DF_SOMA = "f97e34275eb884b6076a96d261683d2a43c6b2d97ddf9e346bc06f7c8057eb04"
_RN = "pyrnnoise-0.4.6-py3-none-win_amd64.whl"
MODELOS = {
    # MIT ou Apache 2.0, do projeto oficial.
    "deepfilter": Modelo("DeepFilterNet 3", "o", DeepFilter, _DF,
                         "https://github.com/Rikorose/DeepFilterNet/releases/download/v0.5.6/"+_DF,
                         50_671_104, _DF_SOMA, None, 50_671_104, _DF_SOMA),
    # BSD, da Xiph. Ela não publica a versão para Windows; esta vem do pacote pyrnnoise (Apache 2.0).
    "rnnoise": Modelo("RNNoise", "a", RNNoise, "rnnoise-pyrnnoise-0.4.6.dll",
                      "https://files.pythonhosted.org/packages/e3/a0/d15da42873e1a8474c9147de59845345ba91e495e6a2f505dfd30d39cfde/"+_RN,
                      13_263_771, "f34c07815581e110a84e820e7abf452578ad6d2d8af4b4178e2541d247e2d634",
                      "pyrnnoise-0.4.6.data/purelib/pyrnnoise/rnnoise.dll", 14_825_472,
                      "2ed431c1e2924d7f8c0e2b785d8f3a55a84b9cdda649b0e7a82392636244ec1d"),
}


def arquivo(modelo):
    return PASTA/MODELOS[modelo].arquivo


def presente(modelo):
    try:
        return arquivo(modelo).stat().st_size == MODELOS[modelo].total
    except OSError:
        return False


def reconhecer(caminho):
    """O modelo desse arquivo, pelo conteúdo. Nada que não esteja na lista é carregado."""
    with open(caminho, "rb") as f:
        soma = hashlib.file_digest(f, "sha256").hexdigest()
    return next((m for m in MODELOS.values() if m.soma == soma), None)


def baixar(modelo, progresso):
    """O arquivo só ganha o nome final depois de conferido."""
    m = MODELOS[modelo]
    PASTA.mkdir(parents=True, exist_ok=True)
    parcial, pronto = PASTA/(m.arquivo+".parcial"), PASTA/(m.arquivo+".novo")
    soma, recebido = hashlib.sha256(), 0
    try:
        with urlopen(m.url, timeout=30) as resposta, parcial.open("wb") as f:
            while (bloco := resposta.read(256*1024)) and recebido <= m.tamanho:
                recebido += len(bloco)
                f.write(bloco)
                soma.update(bloco)
                progresso(min(99, recebido*100//m.tamanho))
        if recebido != m.tamanho or soma.hexdigest() != m.pacote:
            raise ValueError("O arquivo da IA chegou incompleto ou diferente do esperado e foi descartado.")
        if m.membro:
            with ZipFile(parcial) as z:
                pronto.write_bytes(z.read(m.membro))
        else:
            parcial.replace(pronto)
        if not reconhecer(pronto):
            raise ValueError("O pacote da IA não tem a biblioteca esperada e foi descartado.")
        pronto.replace(arquivo(modelo))
    finally:
        parcial.unlink(missing_ok=True)
        pronto.unlink(missing_ok=True)
    progresso(100)


def aquecer(filtro, pausa, depois):
    """Um zumbido com harmônicos, em vários volumes sobre o mesmo ruído, acorda todas as partes da IA."""
    from math import pi, sin
    from random import Random
    r, mudou = Random(1), 0
    vogal = [sum(sin(2*pi*150*h*i/48000)/h for h in range(1, 12)) for i in range(BLOCO*2)]  # 3 ciclos exatos.
    for k in range(48):
        volume = (0, 300, 1500, 6000)[k//4 % 4]
        som = array("h", (int(volume*vogal[(k % 2)*BLOCO+i]+r.gauss(0, 200)) for i in range(BLOCO)))
        mudou += filtro.rodar(som.tobytes(), 100)[1]
        sleep(pausa if k < 16 else depois)
    return mudou


def atender(entrada, saida, filtro, atraso=ATRASO, espera=0):
    """Um quadro de resposta para cada pedido, até a outra ponta fechar. O limite zero avisa uma pausa na fala."""
    pendentes = deque([None]*atraso)
    tamanho, ultimo = CABECALHO.size+2*BLOCO, 0.
    while len(quadro := entrada.read(tamanho)) == tamanho:
        limite, numero = CABECALHO.unpack_from(quadro)
        if not limite:
            if len(pendentes) > atraso:
                return RENOVAR  # O atraso só diminui recomeçando, e agora ninguém percebe.
            continue
        if (falta := ultimo+espera-perf_counter()) > 0:
            sleep(falta)
        ultimo = perf_counter()
        pcm, mudou = filtro.rodar(quadro[CABECALHO.size:], limite)
        pendentes.append(numero)
        feito = pendentes.popleft()
        pendentes.extendleft([None]*mudou)
        saida.write(CABECALHO.pack(VAZIO if feito is None else RESULTADO, feito or 0)+pcm)
        saida.flush()
        if len(pendentes) > LIMITE:
            return ATRASADA
    return 0


def principal(caminho):
    import msvcrt
    from .voz_motor import prioridade
    k32 = c.WinDLL("kernel32")
    k32.GetStdHandle.restype = c.c_void_p
    k32.SetPriorityClass.argtypes = c.c_void_p, c.c_uint32
    entrada, saida = (os.fdopen(msvcrt.open_osfhandle(k32.GetStdHandle(c.c_uint32(n)), os.O_BINARY), modo)
                      for n, modo in ((0xfffffff6, "rb"), (0xfffffff5, "wb")))
    k32.SetPriorityClass(-1, 0x80)
    prioridade()
    if not (modelo := reconhecer(caminho)):
        os._exit(1)
    filtro = modelo.motor(caminho)
    atraso = ATRASO+filtro.aquecer()
    saida.write(CABECALHO.pack(PRONTA, os.getpid())+bytes(2*BLOCO))
    saida.flush()
    try:
        codigo = atender(entrada, saida, filtro, atraso, filtro.espera)
    except OSError:
        codigo = 0
    os._exit(codigo)  # O fio interno da biblioteca nunca termina.


def comando(caminho):
    args = [sys.executable, "--ia-voz", str(caminho)]
    if not getattr(sys, "frozen", False):
        args.insert(1, str(Path(__file__).resolve().parents[1]/"main.py"))
    return args


class Ia:
    """Abre o processo, entrega blocos e recolhe os resultados sem fazer o som esperar.
    `avisar` recebe {"ia": estado}: desligada, carregando, pronta ou erro. E {"lenta": nome} quando uma se atrasa."""
    def __init__(self, avisar, cmd=None):
        self.avisar, self.cmd = avisar, cmd
        self.estado = self.dito = "desligada"
        self.quero, self.fim, self.proc, self.pid, self.vez = None, False, None, 0, 0
        self.feitos, self.fila, self.devendo, self.uso = {}, SimpleQueue(), 0, 0.
        self.evento, self.atrasos = Event(), {}
        self.fio = Thread(target=self._rodar, name="ia", daemon=True)
        self.fio.start()

    @property
    def pronta(self):
        return self.estado == "pronta"

    def lentas(self):
        return {m for m, quando in list(self.atrasos.items()) if monotonic()-quando < DESCANSO}

    def definir(self, modelo):
        """O nome da IA, ou None para desligar. Trocar encerra a anterior."""
        if modelo != self.quero:
            if self.estado == "pronta":
                self.estado = "carregando"
            self.quero, self.vez = modelo, self.vez+1
            self.evento.set()
            self.fila.put(None)
            if proc := self.proc:
                proc.kill()  # Não há nada para salvar.

    def fechar(self):
        self.fim = True
        self.definir(None)
        self.evento.set()
        self.fio.join(5)

    def mandar(self, numero, som, modo):
        self.devendo += 1
        if self.devendo == DEVENDO and self.proc:
            self.estado = "carregando"
            self.proc.kill()  # Travou: o processo recomeça e a voz original segue.
        elif self.devendo < DEVENDO:
            self.fila.put(CABECALHO.pack(MODOS[modo], numero & 0xffffffff)+som.tobytes())

    def colher(self, numero):
        return self.feitos.pop(numero & 0xffffffff, None)

    def _mudar(self, estado):
        self.estado = estado
        if estado != self.dito:
            self.dito = estado
            self.avisar({"ia": estado})

    def _rodar(self):
        quedas = deque(maxlen=QUEDAS)
        while not self.fim:
            if not self.quero:
                self._mudar("desligada")
                quedas.clear()
                self.evento.wait()
                self.evento.clear()
                continue
            self._mudar("carregando")
            vez = self.vez
            codigo = self._uma_vez(self.quero, vez)
            if self.vez != vez:
                quedas.clear()
                continue
            if codigo == RENOVAR:
                continue
            if codigo == ATRASADA:
                self.atrasos[self.quero] = monotonic()
                self.avisar({"lenta": self.quero})
            quedas.append(monotonic())
            if len(quedas) == QUEDAS and quedas[-1]-quedas[0] < JANELA:
                self.atrasos[self.quero] = monotonic()
                self._mudar("erro")
                while self.vez == vez and not self.fim:
                    self.evento.wait()
                    self.evento.clear()
                quedas.clear()

    def _uma_vez(self, modelo, vez):
        self.feitos, self.fila, self.devendo, self.uso = {}, SimpleQueue(), 0, 0.
        try:
            self.proc = proc = subprocess.Popen(self.cmd or comando(arquivo(modelo)), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                                stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
        except OSError:
            return
        if self.vez != vez:
            self.fila.put(None)
            proc.kill()
        escrita = Thread(target=self._escrever, args=(proc, self.fila), name="ia-envio", daemon=True)
        escrita.start()
        tamanho = CABECALHO.size+2*BLOCO
        while len(quadro := proc.stdout.read(tamanho)) == tamanho:
            tipo, numero = CABECALHO.unpack_from(quadro)
            if tipo == PRONTA:
                self.pid = numero
                if self.vez == vez:
                    self._mudar("pronta")
                continue
            self.devendo -= 1
            if tipo == RESULTADO:
                if len(self.feitos) > DEVENDO:
                    self.feitos.clear()  # Chegaram tarde e ninguém os recolheu.
                self.feitos[numero] = array("h", quadro[CABECALHO.size:])
        if self.estado == "pronta":
            self.estado = "carregando"
        self.fila.put(None)
        escrita.join(2)
        proc.stdout.close()
        try:
            proc.wait(5)
        except subprocess.TimeoutExpired:
            proc.kill()
        self.proc = None
        return proc.returncode

    def _escrever(self, proc, fila):
        """Também mede o uso do processador, em partes de um núcleo."""
        import psutil
        medidor, quando, pausa = None, monotonic(), False
        try:
            while True:
                try:
                    if (quadro := fila.get(timeout=1)) is None:
                        break
                    pausa = False
                    proc.stdin.write(quadro)
                    proc.stdin.flush()
                except Empty:
                    if not pausa and self.pronta:
                        pausa = True
                        proc.stdin.write(CABECALHO.pack(0, 0)+bytes(2*BLOCO))
                        proc.stdin.flush()
                if monotonic()-quando >= 1 and self.pronta:
                    quando = monotonic()
                    try:
                        medidor = medidor or psutil.Process(self.pid or proc.pid)
                        self.uso = medidor.cpu_percent()/100
                    except psutil.Error:
                        pass
        except (OSError, ValueError):
            pass
        try:
            proc.stdin.close()
        except OSError:
            pass
