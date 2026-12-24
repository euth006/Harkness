import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from PySide6.QtWidgets import QApplication
from contrato import BackendSimulado
from periferic import compatibilidade as c, zonas_luz
from ui.imagens import fotos
from ui.janela import Janela

RAIZ = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("gerar_iluminacao", RAIZ / "tools/gerar_iluminacao.py")
g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)
M719 = "25a7:fa7e"


def ler(**campos):
    return c.especificacoes(json.dumps({"schema": 1, "fontes": {}, "modelos": {"1:2": campos}}).encode()).get("1:2", {})


class Biblioteca(unittest.TestCase):
    def test_arquivo_real_tem_as_duas_luzes_do_m719(self):
        dados = c.especificacoes((RAIZ / "tools/especificacoes.json").read_bytes())
        for pid in (M719, "25a7:fab0"):
            self.assertEqual([z["zona"] for z in dados[pid]["iluminacao"]["zonas"]], ["traseira", "roda"])
            self.assertEqual(dados[pid]["efeitos_luz"]["zonas"]["roda"], ["fixo", "respiracao"])
        # Um exemplo conhecido de cada tipo de aparelho.
        zonas = lambda pid: [z["zona"] for z in dados[pid]["iluminacao"]["zonas"]]
        self.assertEqual(set(zonas("1532:0084")), {"logo", "roda"})
        self.assertEqual(zonas("03f0:048c"), ["superior", "inferior"])
        self.assertEqual(zonas("046d:0a89"), ["logo", "faixa"])
        self.assertEqual(zonas("054c:0ce6"), ["barra", "jogador"])
        self.assertEqual(dados["1b1c:1b3f"]["iluminacao"]["zonas"], [{"zona": "teclas", "cor": "unica"}])
        self.assertNotIn("iluminacao", dados.get("1532:00c0", {}))  # Viper V3 Pro: nenhuma fonte fala em luz.

    def test_dado_invalido_nao_derruba_os_outros(self):
        luz = {"zonas": [{"zona": "logo", "leds": 1}], "fonte": "openrgb"}
        dpi = {"maximo": 800, "fonte": "x"}
        self.assertEqual(ler(iluminacao=dict(luz, arquivo="a", novo=1)), {"iluminacao": luz})
        for ruim in ({}, [], None, {"zonas": []}, {"zonas": luz["zonas"]}, dict(luz, zonas=[{"zona": "<b>"}]), dict(luz, zonas=["logo"]),
                     dict(luz, zonas=[{"zona": "logo", "leds": 0}]), dict(luz, zonas=[{"zona": "logo", "leds": True}]),
                     dict(luz, zonas=luz["zonas"] * 2), dict(luz, zonas=[{"zona": f"z{i}"} for i in range(17)])):
            with self.subTest(ruim):
                self.assertEqual(ler(iluminacao=ruim, dpi=dpi), {"dpi": dpi})
        for ruim in ({}, {"zonas": {}, "fonte": "x"}, {"zonas": {"logo": []}, "fonte": "x"}, {"zonas": {"logo": [1]}, "fonte": "x"},
                     {"zonas": {"logo": "fixo"}, "fonte": "x"}):
            with self.subTest(ruim):
                self.assertEqual(ler(efeitos_luz=ruim, dpi=dpi), {"dpi": dpi})

    def test_textos(self):
        self.assertEqual(zonas_luz.resumo({"zonas": [{"zona": "logo", "leds": 1}, {"zona": "faixa", "leds": 9}]}), "Logo e Faixa (9 LEDs)")
        self.assertEqual(zonas_luz.resumo({"zonas": [{"zona": "teclas", "cor": "unica"}]}), "Teclas (uma cor)")
        self.assertEqual(zonas_luz.nome("zona-nova"), "Zona nova")
        self.assertIn("próprio aparelho", zonas_luz.resumo({"zonas_do_aparelho": True}))
        muitos = zonas_luz.resumo_efeitos({"zonas": {"a": list(zonas_luz.EFEITOS)}})
        self.assertIn(f"mais {len(zonas_luz.EFEITOS) - 4}", muitos)


class Gerador(unittest.TestCase):
    def test_vocabulario_do_gerador_tem_nome_no_aplicativo(self):
        self.assertLessEqual(set(g.ZONAS.values()), zonas_luz.NOMES.keys())
        self.assertEqual(set(g.EFEITOS), zonas_luz.EFEITOS.keys())

    def test_tabela_com_comentario_e_matriz(self):
        texto = ('static const razer_zone a_zone =\n{\n    "Logo",   //nota, com virgula\n    ZONE_TYPE_SINGLE,\n    1,\n    1\n};\n'
                 'static const razer_zone b_zone =\n{\n    ZONE_EN_KEYBOARD,\n    ZONE_TYPE_MATRIX,\n    6,\n    22\n};\n'
                 'static const razer_device x_device =\n{\n    "X",\n    X_PID,\n    {\n        &a_zone,\n        &b_zone,\n        NULL\n    },\n    NULL\n};\n')
        self.assertEqual(g.tabela(texto, "razer", "1532", {"X_PID": 0x84}, "f"),
                         {"1532:0084": ([("Logo", {"leds": 1}), ("Keyboard", {"linhas": 6, "colunas": 22})], "f")})

    def test_zona_desconhecida_interrompe(self):
        with self.assertRaises(KeyError):
            g.zona("Turbo Fin")


class Pagina(unittest.TestCase):
    def setUp(self):
        self.app = QApplication.instance() or QApplication([])
        self.b = BackendSimulado()
        self.w = Janela(self.b, True)
        self.w.pool.waitForDone()
        self.app.processEvents()
        self.w.mostrar_dispositivo(M719)
        self.pg = self.w.pagina_disp
        self.e = self.w.estados[M719]

    def tearDown(self):
        self.w.timer.stop()
        self.w.bandeja.hide()
        self.b.fechar()
        self.w.deleteLater()

    def test_m719_tem_duas_luzes_com_cores_e_gravacoes_separadas(self):
        pg, ed = self.pg, self.pg.editor_luz
        self.assertEqual([b.text() for b in pg.zonas.botoes.values()], ["Luz traseira", "Luz da roda"])
        self.assertIsNone(pg.zonas_modelo)
        self.assertEqual(ed.luzes["principal"][0], self.e.cor)
        self.assertEqual(ed.luzes["roda"][0], self.e.cor_estagio)
        backend = self.w.backend
        with patch.object(pg, "_ajustar") as envio:
            ed.usar("#ff0000")
            ed.enviar()
            self.assertTrue(envio.call_args_list)
            self.assertTrue(all(x.args[0] == backend.definir_luz for x in envio.call_args_list))
            self.assertEqual(ed.luzes["principal"][0], "#ff0000")
            self.assertEqual(ed.luzes["roda"][0], self.e.cor_estagio)
            envio.reset_mock()
            pg.zonas.botoes["indicador"].click()
            self.assertEqual((ed.zona, ed.cor), ("roda", self.e.cor_estagio))
            envio.assert_not_called()
            ed.enviar()
            envio.assert_not_called()  # Sem mudança não há o que gravar.
            ed.usar("#0000ff")
            ed.enviar()
            envio.assert_called_with(backend.definir_cor, "#0000ff", self.e.estagio_ativo)
            self.assertEqual(ed.luzes["principal"][0], self.e.cor)
            envio.reset_mock()
            ed.usar(self.e.cor_estagio)
            ed.seletor.botoes["Off"].click()
            ed.enviar()
            envio.assert_called_with(backend.definir_indicador, "Off")
            self.assertFalse(any(x.args[0] == backend.definir_luz for x in envio.call_args_list))

    def test_zonas_da_biblioteca_guardam_a_cor_de_cada_uma_sem_gravar(self):
        self.e.capacidades.clear()
        self.e.luz, self.e.indicador = {}, {}
        luz = {"zonas": [{"zona": "logo", "leds": 1}, {"zona": "roda", "leds": 1}, {"zona": "faixa", "leds": 9}], "fonte": "openrgb"}
        ficha = SimpleNamespace(modelo="X", revisao=8, modelo3d=None, foto=None, especificacoes={"iluminacao": luz})
        pg, ed = self.pg, self.pg.editor_luz
        with patch.dict(fotos().perfis, {M719: ficha}), patch.object(pg, "_ajustar") as envio:
            pg.atualizar(self.e)
            self.assertEqual([b.text() for b in pg.zonas_modelo.botoes.values()], ["Logo", "Roda", "Faixa"])
            self.assertTrue(pg.zonas.isHidden())
            self.assertIn("Faixa (9 LEDs)", pg.sub_luz.text())
            ed.usar("#ff0000")
            pg.zonas_modelo.botoes["faixa"].click()
            self.assertEqual(ed.cor, "#ffffff")  # Outra zona no mesmo lugar da prévia não herda a cor.
            pg.zonas_modelo.botoes["roda"].click()
            ed.usar("#00ff00")
            pg.atualizar(self.e)  # A leitura periódica não apaga a escolha.
            self.assertEqual(ed.cor, "#00ff00")
            self.assertEqual(ed.luzes["roda"][0], "#00ff00")
            self.assertEqual(ed.luzes["principal"][0], "#ff0000")
            pg.zonas_modelo.botoes["logo"].click()
            self.assertEqual((ed.cor, ed.luzes["roda"][0]), ("#ff0000", "#00ff00"))
            ed.enviar()
            envio.assert_not_called()
        with patch.dict(fotos().perfis, {M719: SimpleNamespace(modelo="X", revisao=8, modelo3d=None, foto=None, especificacoes={})}):
            pg.atualizar(self.e)
            self.assertIsNone(pg.zonas_modelo)


if __name__ == "__main__":
    unittest.main()
