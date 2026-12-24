import importlib.util
import json
import os
from pathlib import Path
from types import SimpleNamespace
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ARQUIVO = Path(__file__).resolve().parents[2] / "tools/preparar_hidlib.py"
spec = importlib.util.spec_from_file_location("preparar_hidlib", ARQUIVO)
p = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)
from contrato import InfoDispositivo
from periferic.informacoes import coletar


class Pastas(unittest.TestCase):
    def test_nome_legivel_do_modelo(self):
        for marca, modelo, pasta in (
                ("Redragon", "M719RGB-PRO", "Redragon M719RGB-PRO"),
                ("Logitech", "M585/M590", "Logitech M585-M590"),
                ("AULA", "SC580 / SC580X", "AULA SC580 - SC580X")):
            self.assertEqual(p.nome_pasta(marca, modelo), pasta)


class AparelhosReais(unittest.TestCase):
    """Descritores lidos dos aparelhos em 22/12/2026."""
    COMPX = "2.4g wireless receiver"
    TECLADO = frozenset([(1, 2), (1, 6), (1, 128), (12, 1), (0xff01, 0), (0xff02, 2)])
    M719 = TECLADO | {(0xff03, 0), (0xff04, 2)}

    @classmethod
    def setUpClass(cls):
        cls.app = p.QApplication.instance() or p.QApplication([])
        db = json.loads(p.base.EMBUTIDA.read_bytes())
        pids = ("25a7:fa7e", "25a7:fab0", "373b:11ca", "373b:11cb")
        db["dispositivos"] = {k: db["dispositivos"][k] for k in pids}
        todos = p.gerar(db)
        cls.arquivos = {k: v for k, v in todos.items() if k.endswith(".json")}
        cls.imagens = {k for k in todos if k.endswith(".png")}
        cls.tabela = p.c.indice(cls.arquivos["index.json"])[1]

    def pasta(self, pid, tipo, conexao, interfaces, nome):
        par = p.c.escolher(self.tabela, p.c.Alvo(pid, tipo, conexao, frozenset(interfaces), frozenset([nome]), ""))
        return par and par[0]["pasta"]

    def test_m719_pelo_receptor(self):
        self.assertEqual(self.pasta("25a7:fa7e", "mouse", "sem_fio", self.M719, self.COMPX),
                         "Redragon M719RGB-PRO")

    def test_so_o_receptor_do_m719_tem_leitura_confirmada(self):
        for caminho, dados in self.arquivos.items():
            for v in json.loads(dados).get("variantes", ()):
                confirmada = v["identificacao"]["pid"] == "25a7:fa7e"
                self.assertEqual("leituras" in v, confirmada, caminho)
                self.assertEqual(v["recursos"]["bateria"], "suportada" if confirmada else "desconhecida")

    def test_m719_e_n9_pro_tem_desenho_proprio(self):
        fichas = [q for q in map(json.loads, self.arquivos.values()) if "imagem" in q]
        self.assertEqual({q["modelo"]: q["imagem"]["origem"].rsplit("/", 1)[1] for q in fichas},
                         {"M719RGB-PRO": "harkness-redragon-m719rgb-pro.svg", "N9 PRO": "harkness-atk-n9-pro.svg"})
        self.assertEqual({f"images/{q['imagem']['sha256']}.png" for q in fichas}, self.imagens)

    def test_ficha_informa_as_conexoes(self):
        conexoes = {q["modelo"]: q["conexoes"] for q in map(json.loads, self.arquivos.values()) if "conexoes" in q}
        self.assertEqual(conexoes, {"M719RGB-PRO": ["usb", "sem_fio"], "N9 PRO": ["p2", "sem_fio", "bluetooth"]})

    def test_receptor_do_teclado_nao_vira_m719(self):
        self.assertIsNone(self.pasta("25a7:fa70", "teclado", "sem_fio", self.TECLADO, self.COMPX))
        self.assertIsNone(self.pasta("25a7:fa7e", "mouse", "sem_fio", self.TECLADO, self.COMPX))

    def test_n9_pro_com_e_sem_fio(self):
        self.assertEqual(self.pasta("373b:11ca", "headset", "com_fio", [(12, 1)], "atk n9 pro"), "ATK N9 PRO")
        self.assertEqual(self.pasta("373b:11cb", "headset", "sem_fio", [(12, 1), (0xff02, 2)], "atk n9 pro dongle"),
                         "ATK N9 PRO")


class Paginas(unittest.TestCase):
    def test_pagina_do_modelo_mostra_foto_conexao_e_credito(self):
        db = json.loads(p.base.EMBUTIDA.read_bytes())
        db["dispositivos"] = {k: db["dispositivos"][k] for k in ("046d:4082", "046d:b023", "373b:1154", "373b:1155")}
        for pid in ("373b:1154", "373b:1155"):  # exemplo de modelo sem imagem, mesmo que o catálogo já tenha uma
            db["dispositivos"][pid]["imagem"] = None
        app = p.QApplication.instance() or p.QApplication([])
        antes, p.base.ATIVA = p.base.ATIVA, db
        self.addCleanup(setattr, p.base, "ATIVA", antes)
        p.ilustracao.cache_clear()
        arquivos = p.gerar(db)
        paginas = {k: v.decode() for k, v in p.paginas(arquivos).items()}
        mouse = paginas["profiles/Logitech MX Master 3/README.md"]
        imagem = next(k for k in arquivos if k.startswith("images/"))
        self.assertIn(f"../../{imagem}", mouse)
        self.assertIn("**Conexão:** Híbrido: sem fio e Bluetooth", mouse)
        self.assertIn("GPL-2.0", mouse)
        self.assertIn("046D:4082", mouse)
        sem = paginas["profiles/ATK Zero/README.md"]
        self.assertNotIn("<img", sem)
        self.assertIn("ainda não tem imagem", sem)
        self.assertTrue(all(p.PERMITIDO.fullmatch(k) for k in paginas))


class Especificacoes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dados = p.especificacoes()

    def test_arquivo_real_e_valido_e_so_da_dpi_a_mouses(self):
        db = json.loads(p.base.EMBUTIDA.read_bytes())["dispositivos"]
        p.validar_especificacoes(self.dados, db)
        with self.assertRaises(ValueError):
            p.validar_especificacoes(self.dados, {k: d | {"tipo": "teclado"} for k, d in db.items()})

    def test_o_aplicativo_le_todos_os_dados(self):
        lidos = p.c.especificacoes(p.ESPECIFICACOES.read_bytes())
        self.assertEqual({k: set(v) for k, v in lidos.items()}, {k: set(v) for k, v in self.dados["modelos"].items()})
        # O painel corta textos longos, e a fonte fica no fim.
        for pid, campos in lidos.items():
            ficha = SimpleNamespace(modelo="X", revisao=7, especificacoes=campos)
            info = InfoDispositivo(pid, "X", "X", "mouse", 1, 2, True)
            valores = [d.valor for d in coletar(info, [], ficha=ficha) if d.nome != "Ficha do modelo"]
            self.assertEqual(len(valores), len(campos))
            self.assertTrue(all(v.endswith(")") for v in valores), valores)

    def test_recusa_valor_sem_fonte_ou_fora_do_formato(self):
        db = {"1:2": {"tipo": "mouse"}}
        fontes = {"x": {"licenca": "MIT", "url": "https://exemplo/"}}
        def conferir(campos):
            p.validar_especificacoes({"schema": 1, "fontes": fontes, "modelos": {"1:2": campos}}, db)
        conferir({"dpi": {"minimo": 100, "maximo": 200, "fonte": "x"}})
        luz = {"zonas": [{"zona": "logo", "leds": 1}], "fonte": "x"}
        conferir({"iluminacao": luz, "efeitos_luz": {"zonas": {"logo": ["fixo"]}, "fonte": "x"}})
        for ruim in ({"dpi": {"maximo": 200}}, {"dpi": {"maximo": 200, "fonte": "y"}}, {"peso": {"fonte": "x"}},
                     {"dpi": {"minimo": 300, "maximo": 200, "fonte": "x"}}, {"dpi": {"fonte": "x"}},
                     {"botoes": {"total": 0, "fonte": "x"}}, {"botoes": {"total": 3, "configuraveis": 3, "fonte": "x"}},
                     {"taxa_hz": {"valores": [1000, 125], "fonte": "x"}},
                     {"dpi": {"maximo": 200, "fonte": "x", "arquivo": "../a"}}, {},
                     {"iluminacao": {"zonas": [], "fonte": "x"}}, {"iluminacao": {"zonas": [{"zona": "turbo"}], "fonte": "x"}},
                     {"iluminacao": {"zonas": [{"zona": "logo"}, {"zona": "logo"}], "fonte": "x"}},
                     {"iluminacao": {"zonas": [{"zona": "logo", "leds": 0}], "fonte": "x"}},
                     {"efeitos_luz": {"zonas": {"logo": ["fixo"]}, "fonte": "x"}},
                     {"iluminacao": luz, "efeitos_luz": {"zonas": {"logo": ["explosao"]}, "fonte": "x"}}):
            with self.subTest(ruim), self.assertRaises(ValueError):
                conferir(ruim)

    def test_pagina_mostra_valores_e_origem(self):
        texto = "\n".join(p.linhas_especificacoes(self.dados, ["046d:c08b"]))
        self.assertIn("**DPI:** 100 a 25.600", texto)
        self.assertIn("**Botões:** 11", texto)
        self.assertNotIn("Taxa", texto)
        self.assertIn("[wikipedia](https://en.wikipedia.org/", p.origem_especificacoes(self.dados, ["046d:c08b"]))

    def test_pagina_separa_variantes_diferentes(self):
        texto = "\n".join(p.linhas_especificacoes(self.dados, ["1532:00c0", "1532:00c1"]))
        self.assertIn("**DPI:** até 35.000  ", texto)
        self.assertIn("125, 500 e 1.000 Hz (`1532:00C0`)", texto)
        self.assertIn("4.000 e 8.000 Hz (`1532:00C1`)", texto)

    def test_modelo_sem_dado_nao_ganha_linha(self):
        self.assertEqual(p.linhas_especificacoes(self.dados, ["045e:0040"]), [])
        self.assertIsNone(p.origem_especificacoes(self.dados, ["045e:0040"]))
