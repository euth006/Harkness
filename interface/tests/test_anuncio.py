"""O anúncio do AirPlay na rede, perguntado como o iPhone pergunta (mDNS), em cada rede do PC."""
import os
import socket
import struct
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/"tools"))
import preparar_espelho

NOME = f"Harkness Teste {os.getpid()}"
ID = "02a1b2c3d4e5"


def redes():
    """Endereços IPv4 em uso, sem o interno."""
    achados = {i[4][0] for i in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)}
    return sorted(ip for ip in achados if not ip.startswith("127."))


def _nome(partes):
    return b"".join(bytes([len(p)])+p for p in (x.encode() for x in partes))+b"\0"


def _pular(d, i):
    while d[i]:
        if d[i] >= 192:
            return i+2
        i += d[i]+1
    return i+1


def perguntar(ip, instancia, tipo, espera=1.5):
    """Devolve (porta, textos) da instância, ou None se ninguém responder nessa rede."""
    pergunta = struct.pack(">6H", 7, 0, 2, 0, 0, 0)
    for registro in (33, 16):  # SRV e TXT.
        pergunta += _nome([instancia, *tipo.split("."), "local"])+struct.pack(">2H", registro, 0x8001)
    porta, textos = None, {}
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(ip))
        s.bind((ip, 0))
        s.sendto(pergunta, ("224.0.0.251", 5353))
        fim = time.monotonic()+espera
        while time.monotonic() < fim and (porta is None or not textos):
            s.settimeout(max(.01, fim-time.monotonic()))
            try:
                d = s.recv(9000)
            except OSError:
                break
            n = struct.unpack(">6H", d[:12])
            i = 12
            for _ in range(n[2]):
                i = _pular(d, i)+4
            for _ in range(n[3]+n[4]+n[5]):
                i = _pular(d, i)
                registro, _, _, tam = struct.unpack(">HHIH", d[i:i+10])
                i += 10
                if registro == 33:
                    porta = struct.unpack(">H", d[i+4:i+6])[0]
                elif registro == 16:
                    j = i
                    while j < i+tam:
                        chave, _, valor = d[j+1:j+1+d[j]].partition(b"=")
                        textos[chave.decode()] = valor.decode()
                        j += d[j]+1
                i += tam
    return (porta, textos) if porta else None


def insistir(ip, instancia, tipo, vezes=6):
    return next((r for _ in range(vezes) if (r := perguntar(ip, instancia, tipo))), None)


@unittest.skipUnless(sys.platform == "win32" and preparar_espelho.compilador(), "Precisa do compilador C++ da Microsoft")
class Anuncio(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pasta = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.addClassCleanup(cls.pasta.cleanup)
        cls.exe = preparar_espelho.compilar_teste("anuncio", Path(cls.pasta.name)/"anuncio.exe")

    def abrir(self, nome=NOME):
        p = subprocess.Popen([str(self.exe), nome, "47001", "47002", ID], stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW)
        self.addCleanup(p.stdout.close)
        self.addCleanup(p.wait, 10)
        self.addCleanup(p.stdin.close)
        self.assertEqual(p.stdout.readline().strip(), b"pronto")
        return p

    def setUp(self):
        if not redes():
            self.skipTest("PC sem rede")

    def test_aparece_em_todas_as_redes(self):
        self.abrir()
        for ip in redes():
            with self.subTest(rede=redes().index(ip)):
                porta, textos = insistir(ip, NOME, "_airplay._tcp") or (None, {})
                self.assertEqual(porta, 47002)
                self.assertEqual(textos.get("deviceid"), "02:a1:b2:c3:d4:e5")
                porta, textos = insistir(ip, f"{ID.upper()}@{NOME}", "_raop._tcp") or (None, {})
                self.assertEqual(porta, 47001)
                self.assertEqual(textos.get("cn"), "0,1,2,3")

    def test_some_ao_fechar(self):
        nome = NOME+" fim"
        p = self.abrir(nome)
        ip = redes()[0]
        self.assertTrue(insistir(ip, nome, "_airplay._tcp"))
        p.stdin.close()
        self.assertEqual(p.wait(10), 0)
        time.sleep(1)
        self.assertIsNone(perguntar(ip, nome, "_airplay._tcp"))

    def test_nome_com_acento_e_ponto(self):
        self.abrir("PC da João 2.0")
        self.assertTrue(insistir(redes()[0], "PC da João 2 0", "_airplay._tcp"))


if __name__ == "__main__":
    unittest.main()
