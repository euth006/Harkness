"""Página Armazenamento: o que ela mostra e, acima de tudo, o que ela pede para apagar."""
import os
import time
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock, patch
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPushButton, QStackedWidget, QWidget
from ui import armazenamento, graficos
from ui.armazenamento import Armazenamento, Confirmar, Lista, tamanho
from ui.janela import Janela
from ui.lateral import NAV_EXPLODER

GB = 1 << 30


def item(nome, tam=GB, pasta=False, protegido="", programa=False):
    return {"nome": nome, "caminho": "C:\\Users\\ana\\"+nome, "bytes": tam, "arquivos": 1, "quando": time.time(), "pasta": pasta,
            "protegido": protegido, "programa": programa}


def resumo(**mais):
    dias = [(time.strftime("%Y-%m-%d", time.localtime(time.time()-d*86400)), d*GB//10) for d in range(29, -1, -1)]
    return {"raiz": "C:\\", "total": 200*GB, "livre": 20*GB, "usado": 180*GB, "lido": 170*GB, "arquivos": 1000, "pastas": 90,
            "negadas": 3, "segundos": 40, "categorias": [(n, 20*GB) for n in graficos.CORES], "dias": dias,
            "tipos": [("Programas", 80*GB, 900), ("Vídeos", 5*GB, 4)], "principais": [item("Videos", 9*GB, True)],
            "limpeza": [{"id": "temp", "nome": "Temporários da sua conta", "texto": "Sobras.", "bytes": 2*GB, "arquivos": 9, "marcado": True, "caminhos": []},
                        {"id": "video", "nome": "Cache da placa de vídeo", "texto": "Refaz.", "bytes": 3*GB, "arquivos": 9, "marcado": False, "caminhos": []}],
            "conferir": [{**item("modelo.part", 19*GB), "motivo": "Download incompleto"}],
            "ias": [{"nome": "Ollama", "bytes": 8*GB, "dados": 4*GB, "aberta": True, "itens": [{**item(".ollama", 8*GB, True), "dados": True}]}],
            "apps": [{"nome": "Discord", "bytes": GB, "medido": True, "versao": "1", "data": "2026-12-01", "pasta": "", "editor": ""}],
            "lixeira": {"bytes": GB, "itens": 4}, "mudancas": None, "so_leitura": False, **mais}


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def pagina(self, **mais):
        with patch.object(armazenamento, "discos", return_value=["C:\\"]):
            p = Armazenamento(SimpleNamespace(modo_simulado=False))
        p.motor.pedir = Mock()
        p.resize(1200, 900)
        p.show()
        self.addCleanup(p.deleteLater)
        p.receber({"resumo": resumo(**mais)})
        return p

    def pedidos(self, p, cmd):
        return [c.args[0] for c in p.motor.pedir.call_args_list if c.args[0]["cmd"] == cmd]


class TestPagina(Base):
    def test_tamanho_em_portugues(self):
        self.assertEqual([tamanho(x) for x in (0, 900, 1536, 5*GB//2, 200*GB, -GB)],
                         ["0 B", "900 B", "1,5 KB", "2,5 GB", "200 GB", "-1,0 GB"])

    def test_mostra_todas_as_abas_sem_erro(self):
        p = self.pagina()
        for aba in p.telas:
            p.abrir(aba)
            self.assertTrue(p.telas[aba].isVisible(), aba)
            self.assertFalse(p.grab().isNull())
        self.assertEqual(sum(t.isVisible() for t in p.telas.values()), 1)

    def test_nada_e_apagado_sem_confirmar(self):
        p = self.pagina()
        p.abrir("pastas")
        p.receber({"pasta": {"caminho": "C:\\Users\\ana", "bytes": GB, "arquivos": 1, "sobra": 0, "itens": [item("a.mp4")]}})
        p.lista_pastas.marcar([0])
        p.acoes_pastas.apagar.click()
        self.assertEqual(self.pedidos(p, "apagar"), [])
        p.dialogo.reject()
        self.assertEqual(self.pedidos(p, "apagar"), [])
        p.acoes_pastas.apagar.click()
        p.dialogo.lixeira.click()
        self.assertEqual(self.pedidos(p, "apagar"), [{"cmd": "apagar", "caminhos": ["C:\\Users\\ana\\a.mp4"], "modo": "lixeira"}])

    def test_apagar_de_vez(self):
        p = self.pagina()
        p.abrir("limpeza")
        p.lista_conferir.marcar([0])
        p.acoes_conferir.apagar.click()
        p.dialogo.vez.click()
        self.assertEqual(self.pedidos(p, "apagar")[0]["modo"], "vez")

    def test_protegido_nao_pode_ser_marcado(self):
        lista = Lista(marcavel=True)
        lista.definir([item("Windows", pasta=True, protegido="O Windows precisa deste item."), item("a.zip")])
        lista.marcar([0, 1])
        self.assertEqual([i["nome"] for i in lista.marcados()], ["a.zip"])

    def test_limpeza_comeca_so_com_o_seguro(self):
        p = self.pagina()
        p.abrir("limpeza")
        self.assertIn("2,0 GB", p.b_limpar.text())
        p.b_limpar.click()
        self.assertEqual(self.pedidos(p, "limpar"), [])
        p.dialogo.vez.click()
        self.assertEqual(self.pedidos(p, "limpar"), [{"cmd": "limpar", "itens": ["temp"]}])

    def test_escolha_da_limpeza_sobrevive_a_atualizacao(self):
        p = self.pagina()
        p.escolhas["temp"].setChecked(False)
        p.escolhas["video"].setChecked(True)
        p.receber({"resumo": resumo()})
        self.assertEqual({k: c.isChecked() for k, c in p.escolhas.items()}, {"temp": False, "video": True})

    def test_ocupado_bloqueia_as_acoes(self):
        p = self.pagina()
        p.lista_conferir.marcar([0])
        p.receber({"andamento": {"n": 0, "total": 2, "nome": "x"}})
        self.assertFalse(p.acoes_conferir.apagar.isEnabled())
        self.assertFalse(p.b_limpar.isEnabled())
        p.receber({"feito": {"acao": "apagar", "apagados": 1, "arquivos": 1, "bytes": GB, "falhas": [], "n_falhas": 0, "livre": 21*GB}})
        self.assertTrue(p.b_limpar.isEnabled())
        self.assertIn("21", p.recado.text())

    def test_falhas_aparecem(self):
        p = self.pagina()
        p.receber({"feito": {"acao": "apagar", "apagados": 0, "arquivos": 0, "bytes": 0, "livre": GB, "n_falhas": 1,
                             "falhas": [{"caminho": "C:\\x\\a.bin", "motivo": "Está em uso."}]}})
        self.assertIn("a.bin", p.recado.text())
        self.assertIn("em uso", p.recado.text())

    def test_simulado_nao_oferece_apagar(self):
        p = self.pagina(so_leitura=True)
        p.lista_conferir.marcar([0])
        self.assertFalse(p.acoes_conferir.apagar.isEnabled())
        self.assertFalse(p.b_limpar.isEnabled())

    def test_clicar_no_dia_mostra_os_arquivos_dele(self):
        p = self.pagina()
        dia = p.colunas.dados[-2][0]
        p.colunas.escolhido.emit(dia)
        self.assertEqual(self.pedidos(p, "arquivos")[-1], {"cmd": "arquivos", "tipo": None, "dia": dia})
        self.assertTrue(p.telas["arquivos"].isVisible())

    def test_queda_do_processo_avisa(self):
        p = self.pagina()
        p.caiu()
        self.assertFalse(p.telas["resumo"].isVisible())
        self.assertIn("Analis", p.b_analisar.text())


class TestLista(Base):
    def test_teclado(self):
        lista = Lista(marcavel=True)
        lista.definir([item("pasta", pasta=True), item("a.zip")])
        abriu = Mock()
        lista.abrir.connect(abriu)
        lista.resize(600, 300)
        lista.show()
        lista.setCurrentIndex(lista.model().index(0))
        QTest.keyClick(lista, Qt.Key_Space)
        self.assertEqual([i["nome"] for i in lista.marcados()], ["pasta"])
        QTest.keyClick(lista, Qt.Key_Return)
        self.assertEqual(abriu.call_args.args[0]["nome"], "pasta")

    def test_clique_na_caixa_marca(self):
        lista = Lista(marcavel=True)
        lista.definir([item("a.zip")])
        lista.resize(600, 300)
        lista.show()
        QTest.mouseClick(lista.viewport(), Qt.LeftButton, Qt.NoModifier, QPoint(20, 24))
        self.assertEqual(len(lista.marcados()), 1)


class TestConfirmar(Base):
    def test_diz_o_que_vai_sair(self):
        d = Confirmar(None, [item(f"f{n}") for n in range(9)], "apagar")
        texto = d.texto()
        self.assertIn("9 itens", texto)
        self.assertIn("9,0 GB", texto)
        self.assertIn("mais 4", texto)

    def test_avisa_quando_e_de_programa(self):
        self.assertIn("programa", Confirmar(None, [item("x", programa=True)], "apagar").texto())
        self.assertNotIn("programa", Confirmar(None, [item("x")], "apagar").texto())

    def test_mostra_o_caminho(self):
        self.assertIn("C:\\Users\\ana\\a.zip", Confirmar(None, [item("a.zip")], "apagar").texto())

    def test_apagar_dados_de_ia_avisa(self):
        p = self.pagina()
        p.abrir("ias")
        p.lista_ias.marcar([0])
        p.acoes_ias.apagar.click()
        self.assertIn("programa", p.dialogo.texto())


class TestGraficos(Base):
    def test_mapa_preenche_sem_sobrepor(self):
        r = graficos.quadros([50, 30, 10, 5, 5], 0, 0, 400, 300)
        self.assertAlmostEqual(sum(w*h for _, _, w, h in r), 400*300, delta=1)
        for i, a in enumerate(r):
            for b in r[i+1:]:
                self.assertFalse(a[0]+a[2] > b[0]+.01 and b[0]+b[2] > a[0]+.01 and a[1]+a[3] > b[1]+.01 and b[1]+b[3] > a[1]+.01)

    def test_sem_dados(self):
        self.assertEqual(graficos.quadros([], 0, 0, 10, 10), [])
        for g in (graficos.Mapa(), graficos.Colunas(), graficos.Fatias(), graficos.Barras()):
            g.definir([])
            g.resize(300, 100)
            self.assertFalse(g.grab().isNull())

    def test_fatia_minuscula_nao_some_nem_passa_do_fim(self):
        f = graficos.Fatias()
        f.definir([("a", 1, "#ffffff"), ("b", 10**12, "#ffffff"), ("c", 1, "#ffffff")])
        f.resize(300, 40)
        partes = f.partes()
        self.assertTrue(all(r.width() >= 2 for r, _ in partes))
        self.assertLessEqual(partes[-1][0].right(), 300.01)


class TestNavegacao(Base):
    def test_fica_na_barra_do_exploder(self):
        self.assertIn("armazenamento", [p for _, paginas in NAV_EXPLODER for p, *_ in paginas])

    def janela(self):
        pilha = QStackedWidget()
        nativo, central = QWidget(), QWidget()
        pilha.addWidget(central)
        pilha.addWidget(nativo)
        nativo.navegar, nativo.pagina, nativo.ativo = Mock(), "PageDash", True
        j = SimpleNamespace(ambientes=pilha, exploder=nativo, lateral=MagicMock(), _emoldurar=Mock(), armazenamento=None,
                            modo_simulado=False, setWindowTitle=Mock())
        j.pilha_ref = pilha
        return j

    def test_vai_e_volta(self):
        j = self.janela()
        with patch.object(armazenamento, "discos", return_value=["C:\\"]):
            Janela.pagina_exploder(j, "armazenamento")
        self.assertIs(j.ambientes.currentWidget(), j.armazenamento)
        j._emoldurar.assert_called_with(True)
        j.exploder.navegar.assert_not_called()
        j.lateral.trilhas["exp"].marcar.assert_called_with("armazenamento")
        Janela.pagina_exploder(j, "PageDisks")
        self.assertIs(j.ambientes.currentWidget(), j.exploder)
        j._emoldurar.assert_called_with(False)
        j.exploder.navegar.assert_called_once_with("PageDisks")


if __name__ == "__main__":
    unittest.main()
