import socket
import struct
import subprocess
import unittest
from array import array
from queue import Queue

from periferic import usbip
from periferic.fluxo import Fila
from periferic.microfone_usb import CONFIGURACAO, NOME, Ligacao, Servidor
from periferic.microfones import VIRTUAL


class Cliente:
    """Faz os mesmos pedidos que o driver do Windows."""
    def __init__(self, servidor):
        self.s = socket.create_connection(("127.0.0.1", servidor.porta), 5)
        self.f = self.s.makefile("rb")

    def importar(self):
        self.s.sendall(struct.pack(">HHI", 0x111, 0x8003, 0)+b"1-1".ljust(32, b"\0"))
        _, _, situacao = struct.unpack(">HHI", self.f.read(8))
        if not situacao:
            self.f.read(312)
        return situacao

    def controle(self, tipo, pedido, valor, indice, tamanho):
        self.s.sendall(struct.pack(">5I5i", 1, 7, 0, tipo >> 7, 0, 0, tamanho, 0, 0, 0)
                       + struct.pack("<BBHHH", tipo, pedido, valor, indice, tamanho))
        cab = struct.unpack(">5I5i", self.f.read(40))
        self.f.read(8)
        return cab[5], self.f.read(cab[6]) if tipo >> 7 else b""

    def som(self, seq, pacotes=10):
        self.s.sendall(struct.pack(">5I5i", 1, seq, 0, 1, 1, 2, 98*pacotes, 0, pacotes, 1)+bytes(8)
                       + b"".join(struct.pack(">4I", 98*i, 98, 0, 0) for i in range(pacotes)))

    def resposta(self):
        cab = struct.unpack(">5I5i", self.f.read(40))
        self.f.read(8)
        dados = self.f.read(cab[6]) if cab[0] == 3 else b""
        blocos = [struct.unpack(">4I", self.f.read(16)) for _ in range(cab[8])] if cab[0] == 3 else []
        return cab, dados, blocos


class MicrofoneUsb(unittest.TestCase):
    def setUp(self):
        self.fila = Fila(folga=0)
        self.fonte = self.fila.tirar
        self.servidor = Servidor(lambda n: self.fonte(n))
        self.addCleanup(self.servidor.fechar)
        self.c = Cliente(self.servidor)
        self.addCleanup(self.c.s.close)

    def test_se_apresenta_como_entrada_de_linha_do_harkness(self):
        self.assertEqual(self.c.importar(), 0)
        _, d = self.c.controle(0x80, 6, 0x100, 0, 18)
        self.assertEqual("%04x:%04x" % struct.unpack("<HH", d[8:12]), VIRTUAL)
        _, nome = self.c.controle(0x80, 6, 0x302, 0x409, 255)
        self.assertEqual(nome[2:].decode("utf-16le"), NOME)
        _, conf = self.c.controle(0x80, 6, 0x200, 0, 255)
        self.assertEqual((conf, len(conf)), (CONFIGURACAO, struct.unpack("<H", conf[2:4])[0]))
        # Como microfone (0x0201), o Windows aplicaria o próprio redutor de ruído por cima.
        self.assertIn(struct.pack("<H", 0x0603), conf)
        self.assertNotIn(struct.pack("<BBBBH", 12, 0x24, 2, 1, 0x0201), conf)

    def test_pedido_desconhecido_e_recusado(self):
        self.c.importar()
        self.assertEqual(self.c.controle(0xc0, 0x51, 0, 0, 16)[0], -32)

    def test_entrega_a_voz_em_ordem(self):
        self.c.importar()
        som = array("h", range(1440))
        resto = iter(som)
        self.fonte = lambda n: array("h", (next(resto) for _ in range(n))).tobytes()
        tudo = b""
        for seq in range(3):
            self.c.som(100+seq)
        for seq in range(3):
            cab, dados, blocos = self.c.resposta()
            self.assertEqual((cab[1], cab[5], cab[8], len(dados)), (100+seq, 0, 10, 960))
            self.assertEqual([b[2] for b in blocos], [96]*10)
            tudo += dados
        self.assertEqual(array("h", tudo).tolist(), som.tolist())

    def test_sem_voz_entrega_silencio(self):
        self.c.importar()
        self.c.som(5)
        self.assertEqual(self.c.resposta()[1], bytes(960))

    def test_cancelamento(self):
        self.c.importar()
        for seq in range(20, 30):
            self.c.som(seq)
        self.c.s.sendall(struct.pack(">6I", 2, 99, 0, 0, 0, 29)+bytes(24))
        vistos = []
        while True:
            cab, *_ = self.c.resposta()
            if cab[0] == 4:
                self.assertEqual((cab[1], cab[5]), (99, -104))
                break
            vistos.append(cab[1])
        self.assertNotIn(29, vistos)

    def test_um_computador_por_vez(self):
        self.assertEqual(self.c.importar(), 0)
        outro = None
        try:
            outro = Cliente(self.servidor)
            self.assertNotEqual(outro.importar(), 0)
        except (OSError, struct.error):
            pass  # A porta já pode estar fechada, o que também impede o segundo.
        finally:
            if outro:
                outro.s.close()


class DriverFalso:
    def __init__(self, aceita=True, erro=None):
        self.aceita, self.erro, self.feito, self.canal = aceita, erro, [], None

    def programa(self):
        return "usbip.exe"

    def situacao(self, exe):
        return self.aceita, "0.9.7.8"

    def ligar(self, exe, porta):
        if self.erro:
            raise OSError(self.erro)
        s = self.canal = socket.create_connection(("127.0.0.1", porta), 5)
        s.sendall(struct.pack(">HHI", 0x111, 0x8003, 0)+b"1-1".ljust(32, b"\0"))
        s.recv(4096)
        self.feito.append("ligar")
        return "1"

    def desligar(self, exe, entrada):
        self.feito.append("desligar "+entrada)
        self.canal.close()


class LigarNoWindows(unittest.TestCase):
    def abrir(self, driver):
        self.avisos = Queue()
        ligacao = Ligacao(lambda n: bytes(2*n), self.avisos.put, driver)
        self.addCleanup(ligacao.fechar)
        return ligacao

    def proximo(self):
        return self.avisos.get(timeout=5)

    def test_liga_e_desliga(self):
        d = DriverFalso()
        ligacao = self.abrir(d)
        ligacao.definir(True)
        self.assertEqual([self.proximo()["situacao"] for _ in range(2)], ["ligando", "ligado"])
        ligacao.definir(False)
        self.assertEqual(self.proximo()["situacao"], "desligado")
        self.assertEqual(d.feito, ["ligar", "desligar 1"])

    def test_fechar_retira_o_aparelho(self):
        d = DriverFalso()
        ligacao = self.abrir(d)
        ligacao.definir(True)
        self.proximo(), self.proximo()
        ligacao.fechar()
        self.assertEqual(d.feito, ["ligar", "desligar 1"])

    def test_versao_nao_testada_nao_e_usada(self):
        d = DriverFalso(aceita=False)
        self.abrir(d).definir(True)
        self.proximo()
        aviso = self.proximo()
        self.assertEqual(aviso["situacao"], "erro")
        self.assertIn("0.9.7.8", aviso["erro"])
        self.assertEqual(d.feito, [])

    def test_recusa_e_perda_sao_avisadas(self):
        self.abrir(DriverFalso(erro="recusou")).definir(True)
        self.proximo()
        self.assertEqual(self.proximo(), {"situacao": "erro", "erro": "recusou"})
        d = DriverFalso()
        self.abrir(d).definir(True)
        self.proximo(), self.proximo()
        d.canal.close()
        self.assertEqual(self.proximo()["situacao"], "erro")


class Driver(unittest.TestCase):
    def rodar(self, saida, codigo=0):
        self.chamadas = []

        def falso(args, **_):
            self.chamadas.append(args)
            return subprocess.CompletedProcess(args, codigo, saida, "")
        return falso

    def test_so_aceita_versao_testada(self):
        for texto, aceita in (("0.9.8.1\n", True), ("v.0.9.8.1", True), ("0.9.7.8", False), ("", False)):
            with self.subTest(versao=texto):
                self.assertEqual(usbip.situacao("usbip.exe", self.rodar(texto))[0], aceita)
        self.assertFalse(usbip.situacao(None)[0])

    def test_liga_sempre_no_modo_sem_o_defeito_de_tela_azul(self):
        self.assertEqual(usbip.ligar("usbip.exe", 4321, self.rodar("2\n")), "2")
        args = self.chamadas[0]
        self.assertEqual(args[args.index("--receive-mode")+1], "low-latency")
        self.assertIn("--once", args)
        with self.assertRaises(OSError):
            usbip.ligar("usbip.exe", 4321, self.rodar("erro", 1))


if __name__ == "__main__":
    unittest.main()
