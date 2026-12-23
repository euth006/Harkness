"""Captura e saída do Windows em blocos curtos, direto no Core Audio, para ouvir a voz quase sem atraso."""
import ctypes as c
from array import array
from threading import Lock
from time import perf_counter

from .audio import Ptr, U, call, enumerador, guid, obter

TAXA = 48000
I64, U64 = c.c_int64, c.c_uint64
EVENTO, CONVERTE, QUALIDADE = 0x40000, 0x80000000, 0x08000000


class Formato(c.Structure):
    _pack_ = 1
    _fields_ = [("tag", c.c_uint16), ("canais", c.c_uint16), ("taxa", U), ("bytes_s", U), ("bloco", c.c_uint16),
                ("bits", c.c_uint16), ("extra", c.c_uint16)]


def para_mono(dados, canais):
    """Decimais de -1 a 1 para 16 bits, com a média dos canais."""
    som = array("f", dados)
    escala = 32768/canais
    soma = som if canais == 1 else map(sum, zip(*(som[k::canais] for k in range(canais))))
    return array("h", (32767 if x*escala > 32767 else -32768 if x*escala < -32768 else int(x*escala+32768.5)-32768 for x in soma))


def para_flutuante(pcm, canais):
    som = array("f", (x/32768 for x in array("h", pcm)))
    if canais == 1:
        return som.tobytes()
    saida = array("f", bytes(4*canais*len(som)))
    for k in range(min(canais, 2)):  # Caixas extras ficam em silêncio.
        saida[k::canais] = som
    return saida.tobytes()


def media(som, canais):
    return som if canais == 1 else array("h", (sum(q)//canais for q in zip(*(som[k::canais] for k in range(canais)))))


def repetir(pcm, canais):
    if canais == 1:
        return pcm
    som, saida = array("h", pcm), array("h", bytes(len(pcm)*canais))
    for k in range(canais):
        saida[k::canais] = som
    return saida.tobytes()


class Fila:
    """Junta dois relógios de áudio com o menor atraso que não corta o som.

    Rápida, conta com o som chegando sempre no mesmo ponto do ciclo. Se faltar som uma vez, passa a ser firme:
    guarda um bloco a mais e mede o atraso pela hora da chegada, que não salta quando os ciclos se cruzam.
    Para seguir os relógios, estica ou encurta um bloco em uma amostra, só quando sai da tolerância."""
    JANELA, TOLERANCIA = 4800, 48

    def __init__(self, folga=96, firme=False, maximo=4800, relogio=perf_counter):
        self.folga, self.firme, self.maximo, self.relogio = folga, firme, maximo, relogio
        self.som, self.trava = array("h"), Lock()
        self.pronta, self.chegou, self.bloco = False, 0., 0
        self.cortes = self.corrigidos = self.pendente = 0
        self.medidas = []

    def __len__(self):
        return len(self.som)

    def por(self, pcm):
        with self.trava:
            self.chegou = self.relogio()
            self.bloco = max(self.bloco, len(pcm)//2)
            self.som.frombytes(pcm)

    def limpar(self):
        with self.trava:
            del self.som[:]
            self._recomecar()

    def _recomecar(self):
        self.pronta, self.pendente = False, 0
        self.medidas.clear()

    def _nivel(self):
        """Quanto som há guardado. A firme soma o que já foi captado e ainda não chegou."""
        return len(self.som)+(min((self.relogio()-self.chegou)*TAXA, self.bloco) if self.firme else 0)

    def _medir(self, n):
        self.medidas.append(self._nivel())
        if len(self.medidas)*n < self.JANELA:
            return
        nivel = sum(self.medidas)/len(self.medidas) if self.firme else min(self.medidas)
        self.medidas.clear()
        erro = nivel-self.alvo
        limite = max(1, self.JANELA//n)
        self.pendente = 0 if abs(erro) <= self.TOLERANCIA else max(-limite, min(limite, round(erro/4)))

    @property
    def alvo(self):
        return self.folga+self.bloco*self.firme

    def tirar(self, n):
        with self.trava:
            som, sobra = self.som, self._nivel()-self.alvo-n
            comeco = not self.pronta
            if comeco and (sobra < 0 or len(som) < n):
                return bytes(2*n)
            if sobra > (self.maximo if self.pronta else n*(not self.firme)):
                del som[:max(0, min(int(sobra), len(som)-n))]
            self.pronta = True
            passo = (self.pendente > 0)-(self.pendente < 0)
            k = n+passo
            if len(som) < k:
                self.cortes += 1
                # Já firme, só falta margem para o atraso do próprio Windows.
                self.folga = min(self.folga+48, 1920) if self.firme else self.folga
                self.firme = True
                resto = som[:]
                del som[:]
                self._recomecar()
                total = len(resto)
                return array("h", (int(x*(total-i)/total) for i, x in enumerate(resto))).tobytes()+bytes(2*(n-total))
            bloco = som[:k]
            del som[:k]
            self.pendente -= passo
            self._medir(n)
        if passo:
            self.corrigidos += 1
            razao, novo = (k-1)/(n-1), array("h")
            for i in range(n):
                p = i*razao
                j = min(int(p), k-2)
                novo.append(round(bloco[j]+(bloco[j+1]-bloco[j])*(p-j)))
            bloco = novo
        if comeco:
            m = min(96, n)
            for i in range(m):
                bloco[i] = bloco[i]*i//m
        return bloco.tobytes()


def _metodo(obj, indice, *tipos):
    """Prepara a chamada uma vez só: procurá-la a cada bloco custaria mais que o próprio áudio."""
    tabela = c.cast(obj, c.POINTER(c.POINTER(Ptr))).contents
    fn = c.WINFUNCTYPE(c.c_long, Ptr, *tipos)(tabela[indice])

    def chamar(*args):
        r = fn(obj, *args)
        if r < 0:
            raise OSError(f"Core Audio 0x{r & 0xffffffff:08X}")
        return r
    return chamar


class Fluxo:
    """Uma entrada ou saída aberta no menor período que o aparelho aceita.
    No modo exclusivo o som não passa pelo misturador do Windows, e os outros programas perdem o aparelho."""

    def __init__(self, pilha, enum, uid, saida=False, exclusivo=False):
        dev = obter(pilha, enum, 5, (c.c_wchar_p,), uid) if uid else obter(pilha, enum, 4, (U, U), int(not saida), 1)
        self.saida, self.escritos, self.exclusivo = saida, 0, exclusivo
        k32 = c.WinDLL("kernel32")
        k32.CreateEventW.restype = Ptr
        self.evento = k32.CreateEventW(None, False, False, None)
        pilha.callback(k32.CloseHandle, Ptr(self.evento))
        self.cliente = None
        if exclusivo:
            self._exclusivo(pilha, dev)
        else:
            try:
                self._curto(pilha, dev)
            except OSError:
                self._comum(pilha, dev)
        n = U()
        call(self.cliente, 4, (Ptr,), c.byref(n))
        self.tamanho = n.value
        call(self.cliente, 13, (Ptr,), Ptr(self.evento))
        servico = obter(pilha, self.cliente, 14, (Ptr,), guid(
            "f294acfc-3146-4483-a7bf-addca7c260e2" if saida else "c8adbd64-e71e-48a0-a4de-185c395cd317"))
        if saida:
            self._pegar = _metodo(servico, 3, U, Ptr)
            self._soltar = _metodo(servico, 4, U, U)
            relogio = obter(pilha, self.cliente, 14, (Ptr,), guid("cd63314f-3fba-4a1b-812c-ef96358728e7"))
            f = U64()
            call(relogio, 3, (Ptr,), c.byref(f))
            self.frequencia, self._posicao = f.value, _metodo(relogio, 4, Ptr, Ptr)
        else:
            self._pegar = _metodo(servico, 3, Ptr, Ptr, Ptr, Ptr, Ptr)
            self._soltar = _metodo(servico, 4, U)
            self._proximo = _metodo(servico, 5, Ptr)
        self._ocupado = _metodo(self.cliente, 6, Ptr)
        self._parar = pilha.callback(self._encerrar)

    def _encerrar(self):
        try:
            call(self.cliente, 11)
        except OSError:
            pass  # O aparelho pode já ter sido desconectado.

    def _exclusivo(self, pilha, dev):
        periodo = 0
        for _ in range(2):  # O Windows pode pedir um bloco alinhado; aí o cliente precisa ser aberto de novo.
            cliente = obter(pilha, dev, 3, (Ptr, U, Ptr), guid("1cb9ad4c-dbfa-4c32-b178-c2f568a703b2"), 23, None)
            padrao, minimo, n = I64(), I64(), U()
            call(cliente, 9, (Ptr, Ptr), c.byref(padrao), c.byref(minimo))
            periodo = periodo or max(minimo.value, 30000)
            for canais in (2, 1) if self.saida else (1, 2):
                f = Formato(1, canais, TAXA, TAXA*2*canais, 2*canais, 16, 0)
                try:
                    call(cliente, 7, (U, Ptr, Ptr), 1, c.byref(f), None)
                    break
                except OSError:
                    continue
            else:
                raise OSError("O aparelho não aceita 48 kHz em 16 bits no modo exclusivo.")
            try:
                call(cliente, 3, (U, U, I64, I64, Ptr, Ptr), 1, EVENTO, periodo, periodo, c.byref(f), None)
                break
            except OSError as erro:
                if "88890019" not in str(erro):
                    raise
                call(cliente, 4, (Ptr,), c.byref(n))
                periodo = round(1e7*n.value/TAXA)
        else:
            raise OSError("O aparelho recusou o modo exclusivo.")
        call(cliente, 4, (Ptr,), c.byref(n))
        self.cliente, self.canais, self.decimal, self.periodo = cliente, canais, False, n.value

    def _curto(self, pilha, dev):
        cliente = obter(pilha, dev, 3, (Ptr, U, Ptr), guid("7ed4ee07-8e67-4cd4-8c1a-2b7a5987ad42"), 23, None)
        ref = Ptr()
        call(cliente, 8, (Ptr,), c.byref(ref))
        pilha.callback(c.windll.ole32.CoTaskMemFree, ref)
        f = Formato.from_address(ref.value)
        decimal = f.tag == 3 or f.tag == 0xfffe and c.c_uint16.from_address(ref.value+24).value == 3
        if f.taxa != TAXA or f.bits != 32 or not decimal:
            raise OSError("O formato do aparelho pede conversão do Windows.")
        padrao, fundamental, minimo, maximo = U(), U(), U(), U()
        call(cliente, 18, (Ptr,)*5, ref, *(c.byref(x) for x in (padrao, fundamental, minimo, maximo)))
        call(cliente, 20, (U, U, Ptr, Ptr), EVENTO, minimo.value, ref, None)
        self.cliente, self.canais, self.decimal, self.periodo = cliente, f.canais, True, minimo.value

    def _comum(self, pilha, dev):
        self.cliente = obter(pilha, dev, 3, (Ptr, U, Ptr), guid("1cb9ad4c-dbfa-4c32-b178-c2f568a703b2"), 23, None)
        f = Formato(1, 1, TAXA, TAXA*2, 2, 16, 0)
        call(self.cliente, 3, (U, U, I64, I64, Ptr, Ptr), 0, EVENTO | CONVERTE | QUALIDADE, 0, 0, c.byref(f), None)
        self.canais, self.decimal, self.periodo = 1, False, TAXA//100

    def iniciar(self):
        if self.saida:
            self.escrever(bytes(2*self.periodo))
        call(self.cliente, 10)

    def ler(self):
        """Blocos prontos: (som mono de 16 bits, instante da última amostra)."""
        n, dados, marca, pos, quando = U(), Ptr(), U(), U64(), U64()
        while True:
            self._proximo(c.byref(n))
            if not n.value:
                return
            self._pegar(c.byref(dados), c.byref(n), c.byref(marca), c.byref(pos), c.byref(quando))
            total = n.value
            try:
                if marca.value & 2:
                    som = array("h", bytes(2*total))
                else:
                    bruto = c.string_at(dados, total*self.canais*(4 if self.decimal else 2))
                    som = para_mono(bruto, self.canais) if self.decimal else media(array("h", bruto), self.canais)
            finally:
                self._soltar(total)
            yield som, quando.value/1e7+total/TAXA

    def livre(self):
        """Quantas amostras escrever agora, mantendo na saída só o necessário para não falhar."""
        if self.exclusivo:
            return self.periodo
        n = U()
        self._ocupado(c.byref(n))
        return max(0, min(self.tamanho, self.periodo)-n.value)

    def escrever(self, pcm):
        n = len(pcm)//2
        dados = Ptr()
        self._pegar(n, c.byref(dados))
        bruto = para_flutuante(pcm, self.canais) if self.decimal else repetir(pcm, self.canais)
        c.memmove(dados, bruto, len(bruto))
        self._soltar(n, 0)
        self.escritos += n

    def toca_em(self):
        """Instante em que a próxima amostra escrita será ouvida."""
        pos, quando = U64(), U64()
        self._posicao(c.byref(pos), c.byref(quando))
        return quando.value/1e7+self.escritos/TAXA-pos.value/self.frequencia

