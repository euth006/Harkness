import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication
from periferic import compatibilidade as c
from ui import dados_biblioteca as d

app = QApplication.instance() or QApplication([])


class Limpar(unittest.TestCase):
    def setUp(self):
        self.pasta = Path(self.enterContext(TemporaryDirectory()))/"HarknessHIDLib"
        self.cat = c.Catalogo(self.pasta, Mock(side_effect=OSError("sem rede")), "1.0.8")

    def test_apaga_so_o_que_a_biblioteca_baixou(self):
        baixados = ["index.cache", "index-reserva.cache", "especificacoes.cache", "recursos.cache", "images/a.png",
                    "profiles/a.json.cache", "models/a.glb", "models/a.parts.json"]
        for nome in [*baixados, "anotacao.txt", "images/minha.txt"]:
            f = self.pasta/nome
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(b"x")
        vizinho = self.pasta.parent/"ajustes.ini"
        vizinho.write_text("x")
        self.cat.tabela, self.cat.revisao, self.cat.proxima = {"a": []}, 9, {"index.json": float("inf")}
        self.assertEqual(self.cat.limpar(), (8, 0))
        self.assertEqual((self.cat.tabela, self.cat.revisao, self.cat.proxima), (None, 0, {}))
        self.assertEqual(sorted(f.name for f in self.pasta.rglob("*") if f.is_file()), ["anotacao.txt", "minha.txt"])
        self.assertTrue(vizinho.exists())
        self.assertEqual(self.cat.limpar(), (0, 0))

    def test_arquivo_em_uso_e_contado(self):
        self.pasta.mkdir()
        (self.pasta/"index.cache").write_bytes(b"x")
        with patch.object(Path, "unlink", side_effect=PermissionError):
            self.assertEqual(self.cat.limpar(), (0, 1))

    def test_sem_rede_diz_que_o_github_nao_respondeu(self):
        r = d.limpar_e_consultar(self.cat, {})
        self.cat.obter.assert_called_once()
        self.assertIn("O GitHub não respondeu", d.resumo(r))

    def test_resumo_da_consulta(self):
        r = dict(apagados=1, presos=0, revisao=7, modelos=950, conectados=2, fichas=2, imagens=1, modelos3d=1)
        self.assertEqual(d.resumo(r), "1 arquivo apagado. O GitHub respondeu: revisão 7, com 950 modelos. "
                         "Aparelhos conectados: 2. Baixado para eles: 2 fichas, 1 imagem e 1 modelo 3D.")

    def test_botao_volta_depois_da_consulta(self):
        j = Mock(infos=[], catalogo_perfis=self.cat)
        j.backend._rotas = {}
        j.executar.side_effect = lambda fn, ok, falha: ok(fn())
        p = d.DadosBiblioteca(j)
        p.botao.click()
        self.assertTrue(p.botao.isEnabled())
        self.assertIn("GitHub", p.resultado.text())
        j.reler_perfis.assert_called_once()
        j.catalogo_perfis = None
        p.botao.click()
        self.assertIn("simulação", p.resultado.text())


if __name__ == "__main__":
    unittest.main()
