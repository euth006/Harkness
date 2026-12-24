"""O Harkness Microphone: um microfone USB simulado, entregue ao Windows pelo protocolo USB/IP.
Só atende este computador. Referências: USB Audio 1.0 e Documentation/usb/usbip_protocol.rst do Linux."""
import ctypes as c
import socket
import struct
import sys
import threading
from collections import deque
from time import perf_counter, sleep

from . import usbip
from .fluxo import TAXA
from .microfones import VIRTUAL

NOME = "Harkness Microphone"
VID, PID = (int(n, 16) for n in VIRTUAL.split(":"))
AMOSTRAS = TAXA//1000  # Por pacote de 1 ms.
RECUSA, CANCELADO = -32, -104
# O número de série fixo faz o Discord e o OBS reencontrarem o mesmo microfone.
TEXTOS = ("Harkness", NOME, "HARKNESSMIC1")

_controle = (struct.pack("<BBBBHBBHBB", 12, 0x24, 2, 1, 0x0603, 0, 1, 0, 0, 0)  # Entrada de linha.
             + struct.pack("<BBBBHBBB", 9, 0x24, 3, 3, 0x0101, 0, 1, 0))  # Vai para o USB.
_controle = struct.pack("<BBBHHBB", 9, 0x24, 1, 0x0100, 9+len(_controle), 1, 1)+_controle
_corpo = (bytes([9, 4, 0, 0, 0, 1, 1, 0, 2])+_controle
          + bytes([9, 4, 1, 0, 0, 1, 2, 0, 0])+bytes([9, 4, 1, 1, 1, 1, 2, 0, 0])
          + struct.pack("<BBBBBH", 7, 0x24, 1, 3, 1, 1)
          + bytes([11, 0x24, 2, 1, 1, 2, 16, 1])+TAXA.to_bytes(3, "little")
          + struct.pack("<BBBBHBBB", 9, 5, 0x81, 5, AMOSTRAS*2+2, 1, 0, 0)+struct.pack("<BBBBBH", 7, 0x25, 1, 0, 0, 0))
CONFIGURACAO = struct.pack("<BBHBBBBB", 9, 2, 9+len(_corpo), 2, 1, 0, 0x80, 50)+_corpo
DISPOSITIVO = struct.pack("<BBHBBBBHHHBBBB", 18, 1, 0x0200, 0, 0, 0, 64, VID, PID, 0x0100, 1, 2, 3, 1)
FICHA = (b"/harkness/microfone".ljust(256, b"\0")+b"1-1".ljust(32, b"\0")
         + struct.pack(">IIIHHH6B", 1, 1, 2, VID, PID, 0x0100, 0, 0, 0, 1, 1, 2))


def quadro_atual():
    """O Windows calcula a idade do som pelos milissegundos desde que ligou."""
    if sys.platform != "win32":
        return 0
    n = c.c_ulonglong()
    c.WinDLL("kernelbase").QueryInterruptTime(c.byref(n))
    return n.value//10000 & 0x7fffffff


def texto(n):
    if n == 0:
        return b"\x04\x03\x09\x04"
    if n <= len(TEXTOS):
        dados = TEXTOS[n-1].encode("utf-16le")
        return bytes([len(dados)+2, 3])+dados


def responder_controle(tipo, pedido, valor):
    """Resposta do canal de controle; None quando o pedido não existe neste aparelho."""
    if (tipo, pedido) == (0x80, 6):
        return {1: DISPOSITIVO, 2: CONFIGURACAO, 3: texto(valor & 255)}.get(valor >> 8)
    if tipo in (0x80, 0x81, 0x82) and pedido == 0:
        return b"\0\0"
    if tipo in (0x80, 0x81) and pedido in (8, 10):
        return b"\x01"
    if tipo in (0, 1, 2) and pedido in (1, 3, 9, 11):
        return b""


class Servidor:
    """`tirar(n)` devolve n amostras de 16 bits e é chamado no ritmo do som."""
    def __init__(self, tirar):
        self.tirar = tirar
        self.escuta = socket.create_server(("127.0.0.1", 0))
        self.porta = self.escuta.getsockname()[1]
        self.trava, self.canal, self.fim = threading.Lock(), None, False
        self.fila, self.chegou = deque(), threading.Condition(self.trava)
        threading.Thread(target=self._aceitar, daemon=True).start()

    def _aceitar(self):
        while not self.fim:
            try:
                s, _ = self.escuta.accept()
            except OSError:
                return
            s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            threading.Thread(target=self._atender, args=(s,), daemon=True).start()

    def _atender(self, s):
        arquivo = s.makefile("rb")

        def ler(n):
            dados = arquivo.read(n)
            if len(dados) < n:
                raise EOFError
            return dados
        dono = False
        try:
            _, codigo, _ = struct.unpack(">HHI", ler(8))
            if codigo == 0x8005:
                s.sendall(struct.pack(">HHII", 0x0111, 5, 0, 1)+FICHA+b"\x01\x01\0\0\x01\x02\0\0")
            elif codigo == 0x8003:
                ler(32)
                with self.trava:
                    dono = self.canal is None and not self.fim
                    if dono:
                        self.canal = s
                s.sendall(struct.pack(">HHI", 0x0111, 3, int(not dono))+(FICHA if dono else b""))
                if dono:
                    threading.Thread(target=self._ritmo, name="microfone-usb", daemon=True).start()
                    while True:
                        self._pedido(ler)
        except (EOFError, OSError, struct.error, ValueError):
            pass
        finally:
            if dono:
                with self.chegou:
                    self.canal = None
                    self.fila.clear()
                    self.chegou.notify()
            arquivo.close()
            s.close()

    def _pedido(self, ler):
        q = ler(48)
        comando, seq, _, entrada, ep = struct.unpack(">5I", q[:20])
        if comando == 2:
            alvo, = struct.unpack(">I", q[20:24])
            with self.trava:
                achado = next((p for p in self.fila if p[0] == alvo), None)
                if achado:
                    self.fila.remove(achado)
                self.canal.sendall(struct.pack(">5Ii", 4, seq, 0, 0, 0, CANCELADO if achado else 0)+bytes(24))
            return
        tamanho, _, pacotes = struct.unpack(">3i", q[24:36])
        if comando != 1 or not 0 <= tamanho <= 1 << 16 or pacotes > 1024:
            raise EOFError
        if not entrada:
            ler(tamanho)
        if ep and pacotes > 0:
            blocos = [struct.unpack(">4I", ler(16))[:2] for _ in range(pacotes)]
            if ep == 1 and entrada:
                with self.chegou:
                    self.fila.append((seq, blocos))
                    self.chegou.notify()
                return
        r = None
        if ep == 0:
            tipo, pedido, valor, _, n = struct.unpack("<BBHHH", q[40:48])
            r = responder_controle(tipo, pedido, valor)
            r = r and r[:min(n, tamanho)]
        self._enviar(seq, RECUSA if r is None else 0, r if r and entrada else b"")

    def _enviar(self, seq, situacao, dados=b"", quadro=0, blocos=()):
        fim = b"".join(struct.pack(">4I", o, t, AMOSTRAS*2, 0) for o, t in blocos)
        with self.trava:
            if self.canal:
                self.canal.sendall(struct.pack(">5I5i", 3, seq, 0, 0, 0, situacao, len(dados), quadro, len(blocos), 0)
                                   + bytes(8)+dados+fim)

    def _ritmo(self):
        """Devolve cada pedido de som quando o tempo dele termina, como um aparelho de verdade."""
        from .voz_motor import prioridade
        prioridade()
        prazo = 0.
        while True:
            with self.chegou:
                while not self.fila and self.canal:
                    self.chegou.wait()
                if not self.canal:
                    return
                n = len(self.fila[0][1])
            if prazo < perf_counter()-.05:
                prazo = perf_counter()
            prazo += n/1000
            if (falta := prazo-perf_counter()) > 0:
                sleep(falta)
            with self.trava:
                if not self.fila:
                    continue
                seq, blocos = self.fila.popleft()
            try:
                self._enviar(seq, 0, self.tirar(len(blocos)*AMOSTRAS), quadro_atual()-len(blocos) & 0x7fffffff, blocos)
            except OSError:
                return

    def fechar(self):
        self.fim = True
        self.escuta.close()
        with self.trava:
            canal = self.canal
        if canal:
            try:
                canal.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass


class Ligacao:
    """Liga e desliga o microfone USB em um fio próprio, porque o Windows pode demorar segundos."""
    def __init__(self, tirar, avisar, driver=usbip):
        self.tirar, self.avisar, self.driver = tirar, avisar, driver
        self.quero = self.fim = False
        self.evento = threading.Event()
        self.fio = threading.Thread(target=self._rodar, name="usb", daemon=True)
        self.fio.start()

    def definir(self, quero):
        if quero != self.quero:
            self.quero = quero
            self.evento.set()

    def fechar(self):
        self.fim = True
        self.evento.set()
        self.fio.join(5)

    def _ligar(self):
        exe = self.driver.programa()
        pode, versao = self.driver.situacao(exe)
        if not pode:
            raise OSError(f"A versão {versao} do driver USB virtual ainda não foi testada com o Harkness."
                          if versao else "O driver USB virtual não está instalado.")
        servidor = Servidor(self.tirar)
        try:
            return servidor, exe, self.driver.ligar(exe, servidor.porta)
        except OSError:
            servidor.fechar()
            raise

    def _rodar(self):
        servidor = exe = entrada = None
        while True:
            self.evento.wait(1 if servidor else None)
            self.evento.clear()
            if servidor and (self.fim or not self.quero):
                self.driver.desligar(exe, entrada)
                servidor.fechar()
                servidor = None
                self.avisar({"situacao": "desligado"})
            if self.fim:
                return
            if self.quero and not servidor:
                self.avisar({"situacao": "ligando"})
                try:
                    servidor, exe, entrada = self._ligar()
                    self.avisar({"situacao": "ligado"})
                except OSError as erro:
                    self.quero = False
                    self.avisar({"situacao": "erro", "erro": str(erro)})
            elif servidor and not servidor.canal:
                servidor.fechar()
                servidor, self.quero = None, False
                self.avisar({"situacao": "erro", "erro": "O Windows desconectou o Harkness Microphone. Ligue de novo."})
