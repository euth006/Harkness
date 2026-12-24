import os
from pathlib import Path
import re
import sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import unittest

from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QApplication
from periferic import base
from ui.imagens import PASTA, Fotos, ilustracao

sys.path.insert(0, str(Path(__file__).parents[2]/"tools"))
import desenhos


class ImagensDosModelos(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.db = base.validar(base.EMBUTIDA.read_bytes())
        cls.antes, base.ATIVA = base.ATIVA, cls.db
        cls.addClassCleanup(lambda: setattr(base, "ATIVA", cls.antes))
        ilustracao.cache_clear()

    def test_modelos_com_desenho_proprio(self):
        for pid, fonte in {"046d:4082": "piper", "046d:c08b": "piper", "1532:0099": "harkness",
                           "1532:0228": "polychromatic", "1b1c:1b5d": "ckb-next", "1b1c:1b2e": "harkness",
                           # O Piper também tem estes dois: o desenho próprio vale mais.
                           "046d:402c": "harkness", "046d:4074": "harkness", "046d:c085": "piper", "1532:0084": "harkness", "3554:f58a": "harkness",
                           "1b1c:1b13": "ckb-next"}.items():
            d = self.db["dispositivos"][pid]
            with self.subTest(pid=pid, modelo=d["modelo"]):
                self.assertTrue((d["imagem"] or {}).get("origem", "").startswith(fonte + ":"), d["imagem"])
                self.assertFalse(ilustracao(pid, self.db["versao"]).isNull())

    def test_fundo_cobre_o_teclado_inteiro(self):
        for pid, d in self.db["dispositivos"].items():
            if d["imagem"] and d["imagem"]["arquivo"].startswith(("via-", "corsair-k")) and d["tipo"] == "teclado":
                img = ilustracao(pid, self.db["versao"]).toImage()
                meio, fim = img.height()//2, img.width()-2
                with self.subTest(pid=pid):
                    self.assertEqual([img.pixelColor(x, meio).alpha() for x in (1, fim)], [255, 255])

    def test_modelos_diferentes_com_o_mesmo_nome_nao_dividem_o_desenho(self):
        desenho = {p: self.db["dispositivos"][p]["imagem"]["arquivo"] for p in
                   ("045e:0202", "045e:0b12", "045e:02d1", "045e:02ea")}
        self.assertNotEqual(desenho["045e:0202"], desenho["045e:0b12"])
        self.assertNotEqual(desenho["045e:02d1"], desenho["045e:02ea"])

    def test_nenhum_modelo_usa_foto(self):
        # As imagens dos modelos são desenhos 2D. Os PNG do ckb-next são contornos ilustrados.
        for pid, d in self.db["dispositivos"].items():
            if d["imagem"] and not d["imagem"]["arquivo"].endswith(".svg"):
                with self.subTest(pid=pid):
                    self.assertTrue(d["imagem"]["origem"].startswith("ckb-next:"), d["imagem"])
        self.assertFalse([*(PASTA/"database").glob("commons*")])

    def test_desenho_da_biblioteca_nao_tira_a_imagem_local(self):
        # Os botões numerados da página do M719 são alinhados à imagem local.
        for pid, nome, tipo, arquivo in (("25a7:fa7e", "Redragon M719RGB-PRO", "mouse", "m719.webp"),
                                         ("373b:11cb", "ATK N9 PRO", "headset", "n9.png"),
                                         ("373b:11ca", "ATK N9 PRO", "headset", "n9.png")):
            with self.subTest(pid=pid):
                self.assertFalse(ilustracao(pid, self.db["versao"]).isNull())
                fotos = Fotos()
                # A ficha baixada do GitHub também traz o desenho.
                fotos.miniaturas[pid] = ilustracao(pid, self.db["versao"])
                foto, recorte = fotos.carregar(pid, nome, tipo)
                self.assertEqual(foto.toImage(), QPixmap(str(PASTA/arquivo)).toImage())
                self.assertEqual(recorte, pid == "25a7:fa7e")

    def test_desenhos_proprios_sao_brancos_e_diferentes(self):
        self.assertEqual(len(set(desenhos.MODELOS.values())), 106)
        vistos = {}
        for pid, nome in desenhos.MODELOS.items():
            with self.subTest(pid=pid, desenho=nome):
                imagem = self.db["dispositivos"][pid]["imagem"]
                self.assertEqual(imagem["origem"], f"harkness:harkness-{nome}.svg")
                bruto = (PASTA/"database"/imagem["arquivo"]).read_bytes()
                self.assertEqual(bruto, desenhos.desenhar(nome))
                self.assertEqual(vistos.setdefault(bruto, nome), nome)
                cores = set(re.findall(rb"#[0-9a-f]{6}", bruto))
                self.assertLessEqual(cores, {b"#eeeeec", b"#d3d3ce", b"#babdb6", b"#888a85", b"#ffffff", b"#2e3436"})
                img = ilustracao(pid, self.db["versao"]).toImage()
                pontos = [img.pixelColor(x, y) for x in range(0, img.width(), 9) for y in range(0, img.height(), 9)]
                # O cinza mais escuro só aparece em detalhes. As áreas grandes são brancas ou cinza-claras.
                claros = [c.lightness() > 170 for c in pontos if c.alpha() > 200]
                self.assertGreater(sum(claros)/len(claros), .85)

    def test_logo_da_marca_entra_onde_a_foto_mostra(self):
        from desenhos import logos
        self.assertNotIn("redragon-m719rgb-pro", logos.POSICOES)  # O M719 está pronto: não muda.
        for sem_logo in ("vxe-dragonfly-r1", "attack-shark-r11-ultra"):
            self.assertNotIn(sem_logo, logos.POSICOES)
        marca = {"razer": "razer", "corsair": "corsair", "logitech": "logitech", "logitechg": "logitech", "g602": "logitech",
                 "darmoshark": "darmoshark", "atk": "atk", "apple": "apple", "dell": "dell"}
        for nome, (forma, *_) in logos.POSICOES.items():
            with self.subTest(desenho=nome):
                self.assertTrue(nome.startswith(marca[forma] + "-"))
                svg = desenhos.desenhar(nome).decode()
                largura, altura = (float(re.search(rf'{k}="([\d.]+)"', svg)[1]) for k in ("width", "height"))
                # dx: alguns desenhos abrem espaço à esquerda para as teclas laterais.
                self.assertTrue(any(logos.caminho(nome, dx) in svg for dx in range(0, 121)))
                numeros = [float(v) for v in re.findall(r"-?\d+\.\d+", logos.caminho(nome))]
                self.assertTrue(all(0 < v < largura for v in numeros[::2]) and all(0 < v < altura for v in numeros[1::2]))

    def test_desenho_do_piper_ocupa_a_imagem_sem_linhas_de_legenda(self):
        img = ilustracao("046d:b034", self.db["versao"]).toImage()
        self.assertEqual(max(img.width(), img.height()), 512)
        # O MX Master 3S é mais alto que largo. As legendas do Piper alargavam o desenho.
        self.assertLess(img.width(), img.height())
        cheias = [sum(img.pixelColor(x, y).alpha() > 40 for y in range(0, img.height(), 4)) for x in (2, img.width()-3)]
        self.assertGreater(min(cheias), 0)

    def test_desenho_generico_nao_identifica_modelo(self):
        # O Piper usa o mesmo contorno para vários mouses ASUS.
        self.assertIsNone(self.db["dispositivos"]["0b05:1a92"]["imagem"])
        usados = {d["imagem"]["arquivo"] for d in self.db["dispositivos"].values() if d["imagem"]}
        self.assertFalse([a for a in usados if "generic" in a or "fallback" in a])

    def test_toda_imagem_tem_fonte_licenca_e_abre(self):
        for pid, d in self.db["dispositivos"].items():
            img = d["imagem"]
            if not img:
                continue
            with self.subTest(pid=pid):
                fonte = img["origem"].split(":", 1)[0]
                self.assertIn(fonte, self.db["fontes"])
                self.assertTrue((PASTA/"database"/(fonte + ".txt")).is_file())
                if img["licenca"].startswith("CC-BY"):
                    self.assertTrue(img["autor"])
                self.assertFalse(ilustracao(pid, self.db["versao"]).isNull())


if __name__ == "__main__":
    unittest.main()
