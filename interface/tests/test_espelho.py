"""O receptor próprio do iPhone, de ponta a ponta: um iPhone falso neste PC manda imagem e som de verdade."""
import ctypes
import plistlib
import queue
import re
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/"tools"))
import preparar_espelho

VERMELHO = (63, 102, 240)
VERDE = (173, 42, 26)
CINZA = (128, 128, 128)


class Processo:
    def __init__(self, *args):
        self.p = subprocess.Popen([str(a) for a in args], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW)
        self.linhas, self.fila = [], queue.Queue()
        threading.Thread(target=self._ler, daemon=True).start()

    def _ler(self):
        for x in self.p.stdout:
            self.fila.put(x.decode("utf8", "replace").strip())
        self.fila.put(None)

    def mandar(self, texto):
        self.p.stdin.write((texto+"\n").encode())
        self.p.stdin.flush()

    def esperar(self, inicio, prazo=10):
        """A próxima linha que começa assim; falha com tudo o que veio antes."""
        fim = time.monotonic()+prazo
        while (falta := fim-time.monotonic()) > 0:
            try:
                x = self.fila.get(timeout=falta)
            except queue.Empty:
                break
            if x is None:
                break
            self.linhas.append(x)
            if x.startswith(inicio):
                return x
        raise AssertionError(f"Não veio {inicio!r}. Saída: {self.linhas[-15:]}")

    def pedir(self, texto, prazo=10):
        self.mandar(texto)
        r = self.esperar(("ok", "erro"), prazo)
        if r != "ok":
            raise AssertionError(f"O emissor falhou em {texto!r}")

    def fechar(self):
        if self.p.poll() is None:
            self.p.stdin.close()
            try:
                self.p.wait(10)
            except subprocess.TimeoutExpired:
                self.p.kill()
                self.p.wait()
        self.p.stdout.close()


@unittest.skipUnless(sys.platform == "win32" and preparar_espelho.compilador() and preparar_espelho.dlls(),
                     "Precisa do compilador C++ da Microsoft e do FFmpeg que vem com o scrcpy")
class Espelho(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.exe = preparar_espelho.compilar()
        cls.emissor = preparar_espelho.compilar_emissor()

    def setUp(self):
        self.pasta = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.pasta.cleanup)
        # A prévia mora em uma janela que nunca aparece.
        self.painel = ctypes.windll.user32.CreateWindowExW(0, "Static", "teste", 0x80000000, 0, 0, 300, 500, None, None, None, None)
        self.addCleanup(ctypes.windll.user32.DestroyWindow, self.painel)

    def abrir(self, *extras, fps=60, largura=1920, altura=1080, decoder=2):
        e = Processo(self.exe, "airplay", "50", fps, self.painel, "0", largura, "Teste", altura, decoder, "1",
                     f"--dados={self.pasta.name}", f"--imagens={self.pasta.name}", "--anunciar=0", *extras)
        self.addCleanup(e.fechar)
        porta = e.esperar("PORTAS|").split("|")[1]
        e.esperar("READY|")
        return e, porta

    def ligar(self, porta):
        iphone = Processo(self.emissor, porta)
        self.addCleanup(iphone.fechar)
        iphone.pedir("ligar")
        return iphone

    def foto(self, espelho):
        """Cores do meio da metade de cima e da de baixo, na captura salva pelo programa."""
        from PySide6.QtGui import QImage
        espelho.mandar("shot")
        nome = espelho.esperar("Imagem salva").split("/")[-1].strip()
        img = QImage(str(Path(self.pasta.name)/nome))
        cor = lambda y: img.pixelColor(img.width()//2, int(img.height()*y)).getRgb()[:3]
        return (img.width(), img.height()), cor(.25), cor(.75)

    def assertCor(self, vista, certa):
        self.assertTrue(all(abs(a-b) <= 4 for a, b in zip(vista, certa)), f"{vista} não é {certa}")

    def test_imagem_chega_igual(self):
        e, porta = self.abrir()
        iphone = self.ligar(porta)
        iphone.pedir("video 160 320")
        iphone.pedir("foto 160 320 %d %d %d" % VERMELHO)
        e.esperar("PANEL")
        self.assertEqual(e.esperar("STATS|").split("|")[1:3], ["160", "320"])
        tamanho, cima, baixo = self.foto(e)
        self.assertEqual(tamanho, (160, 320))
        self.assertCor(cima, (255, 0, 0))
        self.assertCor(baixo, CINZA)

    def test_girar_troca_so_o_decodificador(self):
        e, porta = self.abrir()
        iphone = self.ligar(porta)
        iphone.pedir("video 160 320")
        iphone.pedir("foto 160 320 %d %d %d" % VERMELHO)
        e.esperar("STATS|160|320")
        iphone.pedir("video 320 160")
        iphone.pedir("foto 320 160 %d %d %d" % VERDE)
        e.esperar("STATS|320|160")
        tamanho, cima, baixo = self.foto(e)
        self.assertEqual(tamanho, (320, 160))
        self.assertCor(cima, (0, 255, 0))
        self.assertCor(baixo, CINZA)
        self.assertNotIn("ESPERA", " ".join(e.linhas))

    def test_giro_nao_espera_a_placa_de_video(self):
        """A placa leva quase 1 s para abrir um formato novo. A imagem sai antes, pelo processador, e depois troca."""
        e, porta = self.abrir(decoder=1)
        iphone = self.ligar(porta)
        for l, a, cor, certa in ((160, 320, VERMELHO, (255, 0, 0)), (320, 160, VERDE, (0, 255, 0))):
            iphone.pedir(f"video {l} {a}")
            foto = f"foto {l} {a} %d %d %d" % cor
            iphone.pedir(foto)
            self.assertEqual(e.esperar("VIDEO|"), "VIDEO|processador")
            fim = time.monotonic()+5
            while "VIDEO|placa" not in e.linhas[-3:]:
                if time.monotonic() > fim:
                    self.skipTest("Este PC não decodifica H.264 pela placa de vídeo")
                iphone.pedir(foto)
                try:
                    e.esperar("VIDEO|placa", .2)
                except AssertionError:
                    pass
            iphone.pedir(foto)
            tamanho, cima, baixo = self.foto(e)
            self.assertEqual(tamanho, (l, a))
            self.assertCor(cima, certa)
            self.assertCor(baixo, CINZA)

    def test_desconectar_e_voltar(self):
        e, porta = self.abrir()
        iphone = self.ligar(porta)
        for cor in (VERMELHO, VERDE):
            iphone.pedir("video 160 320")
            iphone.pedir("foto 160 320 %d %d %d" % cor)
            e.esperar("STATS|160|320")
            iphone.pedir("desligar")
            e.esperar("ESPERA|")
            iphone.pedir("ligar")

    def test_som_e_volume(self):
        e, porta = self.abrir()
        iphone = self.ligar(porta)
        iphone.pedir("video 160 320")
        iphone.pedir("foto 160 320 %d %d %d" % VERMELHO)
        iphone.pedir("som 100")
        iphone.pedir("volume")
        fim = time.monotonic()+5
        while not (linha := e.esperar("STATS|")).split("|")[5:7] == ["44100", "2"]:
            self.assertLess(time.monotonic(), fim, linha)

    def test_fps_e_tamanho_pedidos(self):
        e, porta = self.abrir(fps=30, largura=1280, altura=720)
        iphone = self.ligar(porta)
        iphone.mandar("info")
        info = plistlib.loads(bytes.fromhex(iphone.esperar("62706c")))
        tela = info["displays"][0]
        self.assertEqual((tela["width"], tela["height"], tela["maxFPS"], info["maxFPS"]), (1280, 720, 30, 30))
        self.assertEqual(info["name"], "Teste")

    def test_120_fps_chega_ao_iphone_como_pedido(self):
        _, porta = self.abrir(fps=120)
        iphone = self.ligar(porta)
        iphone.mandar("info")
        info = plistlib.loads(bytes.fromhex(iphone.esperar("62706c")))
        self.assertEqual((info["displays"][0]["maxFPS"], info["maxFPS"]), (120, 120))
        self.assertAlmostEqual(info["refreshRate"], 1/120)

    def test_diz_o_modelo_que_conectou(self):
        e, porta = self.abrir()
        iphone = self.ligar(porta)
        iphone.pedir("video 160 320")
        self.assertRegex(e.esperar("APARELHO|"), r"^APARELHO\|[^|]*\|[^|]*$")

    def test_atraso_total_usa_o_relogio_do_iphone(self):
        """O iPhone de teste carimba cada quadro 40 ms antes de enviar."""
        e, porta = self.abrir()
        iphone = self.ligar(porta)
        iphone.pedir("video 160 320")
        self.assertEqual(e.esperar("REDE|"), "REDE|outra|0")
        fim, total = time.monotonic()+6, -1
        while total < 0 and time.monotonic() < fim:
            iphone.pedir("foto 160 320 %d %d %d" % VERMELHO)
            total = float(e.esperar("STATS|").split("|")[8])
        self.assertGreaterEqual(total, 38)
        self.assertLess(total, 120)

    def test_taxa_de_bits_medida_e_limitada(self):
        """Cada foto tem ~0,6 Mbit. Com limite de 1 Mbps, o iPhone precisa esperar para mandar quatro."""
        e, porta = self.abrir()
        iphone = self.ligar(porta)
        iphone.pedir("video 160 320")
        foto = "foto 160 320 %d %d %d" % VERMELHO
        iphone.pedir(foto)
        e.esperar("STATS|")
        e.mandar("bitrate 1")
        t = time.monotonic()
        for _ in range(4):
            iphone.pedir(foto)
        medidas = []
        while time.monotonic()-t < 4:
            medidas.append(float(e.esperar("STATS|").split("|")[7]))
        self.assertGreater(max(medidas), .3)
        self.assertLess(max(medidas), 2.6)
        self.assertGreaterEqual(sum(m > .3 for m in medidas), 3)  # Espalhado no tempo, e não de uma vez.

    def test_identidade_fica_guardada_e_protegida(self):
        ids = []
        for _ in range(2):
            e, porta = self.abrir()
            iphone = self.ligar(porta)
            iphone.mandar("info")
            info = plistlib.loads(bytes.fromhex(iphone.esperar("62706c")))
            ids.append((info["deviceID"], info["pk"]))
            iphone.fechar()
            e.fechar()
        self.assertEqual(ids[0], ids[1])
        self.assertRegex(ids[0][0], re.compile("^([0-9a-f]{2}:){5}[0-9a-f]{2}$", re.I))
        self.assertGreater(next(Path(self.pasta.name).glob("*.bin")).stat().st_size, 100)  # Não são os 32 bytes puros.

    def test_duas_capturas_usam_portas_diferentes(self):
        _, a = self.abrir()
        _, b = self.abrir()
        self.assertNotEqual(a, b)

    def test_parar_encerra_tudo_rapido(self):
        e, porta = self.abrir()
        iphone = self.ligar(porta)
        iphone.pedir("video 160 320")
        iphone.pedir("foto 160 320 %d %d %d" % VERMELHO)
        e.esperar("STATS|")
        t = time.monotonic()
        e.mandar("stop")
        e.esperar("STOPPING")
        self.assertEqual(e.p.wait(5), 0)
        self.assertLess(time.monotonic()-t, 2)


if __name__ == "__main__":
    unittest.main()
