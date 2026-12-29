"""Funções de headsets e controles e áudio dos microfones na HarknessHIDLib: só informam, sempre com a fonte."""
import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ/"tools"))
import gerar_funcoes as g
import preparar_hidlib as p
from periferic import base, compatibilidade as c, funcoes as f, informacoes


def ler(campos):
    return c.especificacoes(json.dumps(dict(schema=1, modelos={"1:2": campos})).encode()).get("1:2", {})


class Leitura(unittest.TestCase):
    def test_app_le_e_mostra_com_a_fonte(self):
        campos = ler({"funcoes": {"lista": ["bateria", "retorno_voz"], "fonte": "headsetcontrol", "arquivo": "x.hpp"},
                      "audio": {"taxa_max_hz": 44100, "bits_max": 16, "padroes": ["cardioide"], "fonte": "samson"}})
        self.assertEqual(campos["funcoes"], {"lista": ["bateria", "retorno_voz"], "fonte": "headsetcontrol"})
        ficha = SimpleNamespace(modelo="Y", revisao=11, especificacoes=campos)
        dados = dict(informacoes.da_biblioteca(SimpleNamespace(tipo="headset"), None, ficha))
        self.assertEqual(dados["Funções do aparelho"], "bateria e retorno da própria voz (fonte: HeadsetControl)")
        self.assertEqual(dados["Áudio do modelo"], "até 44,1 kHz, até 16 bits, captação cardioide (fonte: Samson)")

    def test_dado_ruim_e_ignorado_sem_perder_o_resto(self):
        bom = {"lista": ["bateria"], "fonte": "a"}
        for campo, ruim in (("funcoes", {"lista": [], "fonte": "a"}), ("funcoes", {"lista": ["A b"], "fonte": "a"}), ("funcoes", 3),
                            ("audio", {"fonte": "a"}), ("audio", {"taxa_max_hz": -1, "fonte": "a"}), ("audio", {"bits_max": True, "fonte": "a"}),
                            ("audio", {"padroes": ["<b>"], "fonte": "a"})):
            with self.subTest(ruim=ruim):
                self.assertEqual(ler({campo: ruim, "botoes": {"total": 2, "fonte": "a"}}), {"botoes": {"total": 2, "fonte": "a"}})
        self.assertIn("funcoes", ler({"funcoes": bom}))

    def test_funcao_futura_nao_quebra(self):
        self.assertEqual(f.resumo({"lista": ["bateria", "holograma_3d"]}), "bateria e holograma 3d")


class Gerador(unittest.TestCase):
    def test_headsetcontrol(self):
        texto = "\n".join(("0x0a5b, // G933", "0x0a89, // G635", "return B(CAP_SIDETONE) | B(CAP_BATTERY_STATUS) | B(CAP_LIGHTS);"))
        self.assertEqual(g.ler_headset(texto, {"046d:0a89", "046d:0a5b"}, "046d"),
                         {"046d:0a5b": ["bateria", "retorno_voz", "luzes"], "046d:0a89": ["retorno_voz", "luzes"]})  # G635 usa cabo.
        self.assertEqual(g.ler_headset("0x1260 B(CAP_SIDETONE) B(CAP_LIGHTS)", {"1038:1260"}, "1038"), {"1038:1260": ["retorno_voz"]})

    def test_xpad(self):
        texto = '{ 0x045e, 0x0b00, "Elite 2", MAP_PADDLES, XTYPE_XBOXONE },\n{ 0x046d, 0xc21d, "F310", 0, XTYPE_XBOX360 },'
        texto += '\n{ 0x045e, 0x028f, "360 v2", 0, XTYPE_XBOX360 },\n{ 0x045e, 0x028e, "360", 0, XTYPE_XBOX360 },'
        self.assertEqual(g.ler_xpad(texto), {"045e:0b00": ["vibracao", "vibracao_gatilhos", "botoes_traseiros"], "045e:028e": ["vibracao"]})


class Publicados(unittest.TestCase):
    def setUp(self):
        self.dados, self.db = p.especificacoes(), base.obter()["dispositivos"]

    def test_dados_validos_e_no_tipo_certo(self):
        p.validar_especificacoes(self.dados, self.db)
        for pid, m in self.dados["modelos"].items():
            self.assertTrue("funcoes" not in m or self.db[pid]["tipo"] in ("headset", "controle"), pid)
            self.assertTrue("audio" not in m or self.db[pid]["tipo"] == "microfone", pid)
        trocado = {k: d | {"tipo": "mouse"} for k, d in self.db.items()}
        with self.assertRaises(ValueError):
            p.validar_especificacoes(self.dados, trocado)

    def test_cobertura_e_casos_conferidos(self):
        com = lambda tipo, *campos: sum(self.db[k]["tipo"] == tipo and any(x in m for x in campos) for k, m in self.dados["modelos"].items())
        self.assertGreaterEqual(com("headset", "funcoes"), 16)
        self.assertGreaterEqual(com("microfone", "audio"), 24)
        self.assertGreaterEqual(com("controle", "funcoes"), 17)
        m = self.dados["modelos"]
        self.assertNotIn("bateria", m["046d:0aaa"]["funcoes"]["lista"])  # G PRO X com cabo.
        self.assertNotIn("046d:c216", m)  # O F310 não vibra.
        self.assertIn("gatilhos_adaptaveis", m["054c:0ce6"]["funcoes"]["lista"])

    def test_lista_inteira_cabe_no_painel_com_a_fonte(self):
        for pid, campos in c.especificacoes(p.ESPECIFICACOES.read_bytes()).items():
            ficha = SimpleNamespace(modelo="Y", revisao=11, especificacoes=campos)
            for nome, valor in informacoes.da_biblioteca(SimpleNamespace(tipo="x"), None, ficha):
                if nome in ("Funções do aparelho", "Áudio do modelo"):
                    self.assertEqual(informacoes.limpo(valor), valor, pid)
                    self.assertNotIn(" mais ", valor)

    def test_arquivo_no_formato_dos_outros_geradores(self):
        self.assertEqual(g.gerar_iluminacao.formatar(self.dados), p.ESPECIFICACOES.read_text("utf-8"))

    def test_pagina_da_biblioteca(self):
        texto = "\n".join(p.linhas_especificacoes(self.dados, ["1038:1260"]))
        self.assertIn("**Funções do aparelho:** bateria", texto)
        texto = "\n".join(p.linhas_especificacoes(self.dados, ["17a0:0311"]))
        self.assertIn("**Áudio:** até 96 kHz, até 24 bits, captação cardioide, bidirecional e omnidirecional", texto)

    def test_gerar_de_novo_nao_muda_o_que_ja_existia(self):
        antes = {k: {c: v for c, v in m.items() if c not in ("funcoes", "audio")} for k, m in self.dados["modelos"].items()}
        novo = g.juntar(self.dados, {}, self.db)
        self.assertEqual({k: v for k, v in antes.items() if v}, novo["modelos"])


if __name__ == "__main__":
    unittest.main()
