"""Cópia local da HarknessHIDLib contra o GitHub: nada antigo troca o novo, e a mesma revisão não esconde mudança."""
import json
import os
import unittest
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.error import HTTPError
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from periferic import compatibilidade as c
from ui.dados_biblioteca import situacao

ESPEC, INDICE = "especificacoes.json", "index.json"


def indice(revisao, nome="Mouse X"):
    return json.dumps(dict(schema=2, revisao=revisao, modelos=[dict(schema=2, id="marca-x", tipo="mouse", sha256="a"*64, variantes=[
        dict(pid="046d:c08b", conexao="com_fio", pagina=1, uso=2, nome=nome, nivel="experimental")])])).encode()


def espec(total):
    return json.dumps(dict(schema=1, modelos={"046d:c08b": {"botoes": {"total": total, "fonte": "x"}}})).encode()


def linha(*versoes):
    return json.dumps(dict(schema=1, versoes=[dict(versao=v, data=f"2026-12-{10+n}T10:00:00-03:00", titulo=f"Mudança {v}",
        arquivos={k: sha256(b).hexdigest() for k, b in arquivos.items()}) for n, (v, arquivos) in enumerate(versoes)])).encode()


class Versoes(unittest.TestCase):
    def setUp(self):
        self.pasta = Path(self.enterContext(TemporaryDirectory()))/"HarknessHIDLib"
        self.github = {}
        self.cat = self.abrir()

    def abrir(self):
        def obter(caminho, _):
            if caminho not in self.github:
                raise HTTPError(caminho, 404, "", None, None)
            return self.github[caminho]
        return c.Catalogo(self.pasta, obter, "1.0.8")

    def publicar(self, *versoes, com_linha=True):
        self.github = dict(versoes[-1][1])
        if com_linha:
            self.github["versoes.json"] = linha(*versoes)

    def test_linha_do_tempo_atualiza_e_confere(self):
        v1 = ("1.0", {INDICE: indice(1)})
        v2 = ("1.1", {INDICE: indice(1), ESPEC: espec(6)})
        self.publicar(v1)
        r = self.cat.comparar()
        self.assertEqual((r["situacao"], r["github"], r["conferidos"]), ("vazia", "1.0", True))
        self.assertEqual(self.cat.comparar()["situacao"], "igual")
        self.publicar(v1, v2)
        r = self.abrir().comparar()
        self.assertEqual((r["situacao"], r["local"], r["github"], r["diferentes"], r["conferidos"]), ("atrasada", "1.0", "1.1", [ESPEC], True))
        self.assertIn("Sua cópia estava na versão 1.0 e o GitHub está na versão 1.1. Diferença em: especificações.", situacao(r))
        self.assertIn("1.1  ·  11/12/2026, 10:00  ·  Mudança 1.1", situacao(r))

    def test_mesma_revisao_com_outro_conteudo(self):
        a, b = ("4.0", {INDICE: indice(4)}), ("4.1", {INDICE: indice(4, "Mouse Y")})
        self.publicar(a, com_linha=False)
        self.cat.comparar()
        self.publicar(b, com_linha=False)
        self.assertFalse(self.cat.comparar()["conferidos"])  # Sem linha do tempo, não dá para saber qual é a nova.
        self.publicar(a, b)
        r = self.cat.comparar()
        self.assertEqual((r["local"], r["github"], r["conferidos"]), ("4.0", "4.1", True))

    def test_copia_mais_nova_nao_e_trocada(self):
        a, b = ("1.0", {INDICE: indice(1), ESPEC: espec(5)}), ("2.0", {INDICE: indice(2), ESPEC: espec(6)})
        self.publicar(a, b)
        self.cat.comparar()
        self.publicar(a)
        r = self.cat.comparar()
        self.assertEqual((r["situacao"], self.cat.revisao), ("adiantada", 2))
        self.assertEqual(self.cat.especificacoes["046d:c08b"]["botoes"]["total"], 6)
        self.assertIn("Nada foi trocado", situacao(r))

    def test_arquivo_antigo_entregue_com_atraso_e_recusado(self):
        a, b = ("1.0", {INDICE: indice(1), ESPEC: espec(5)}), ("1.1", {INDICE: indice(1), ESPEC: espec(6)})
        self.publicar(a, b)
        self.cat.comparar()
        self.github[ESPEC] = espec(5)
        self.assertEqual(self.cat.comparar()["situacao"], "adiantada")
        cat = self.abrir()
        self.assertEqual(cat._especificacoes(True)["046d:c08b"]["botoes"]["total"], 6)

    def test_sem_linha_do_tempo_e_sem_rede(self):
        self.publicar(("8.0", {INDICE: indice(8), ESPEC: espec(6)}), com_linha=False)
        self.cat.comparar()
        t = situacao(self.cat.comparar())
        self.assertIn("Sua cópia está na revisão 8, igual ao GitHub.", t)
        self.assertIn("ainda não publica a linha do tempo", t)
        self.github = {}
        self.assertIsNone(self.cat.comparar())
        self.assertIn("Nada mudou", situacao(None))
        self.assertEqual(self.abrir().resolver({}, False), {})

    def test_linha_do_tempo_malformada(self):
        ok = ("1.0", {INDICE: indice(1)})
        for ruim in (linha(ok, ok), linha(("2.0", ok[1]), ok), b"{}", linha(("1", ok[1])), json.dumps(dict(schema=1, versoes=[])).encode()):
            with self.subTest(ruim=ruim[:60]), self.assertRaises(ValueError):
                c.versoes(ruim)


if __name__ == "__main__":
    unittest.main()
