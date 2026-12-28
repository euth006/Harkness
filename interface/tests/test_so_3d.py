"""Quem tem modelo 3D mostra só o 3D, até nos ícones. Se o 3D não abrir, a pessoa escolhe o que fica no lugar."""
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as Ficha
from unittest.mock import patch
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QCoreApplication, QEvent, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from contrato import BackendSimulado, Conexao, EstadoDispositivo, InfoDispositivo
from periferic import base
from ui import mouse3d, sem_3d
from ui.ajustes_mouse import Botoes, Luz
from ui.imagens import fotos
from ui.janela import Janela
from ui.produto import Produto

M719, VIPER, SEM = "25a7:fa7e", "1532:0078", "1532:0084"
NOME = {M719: "Redragon M719RGB-PRO", VIPER: "Razer Viper", SEM: "Marca Sem Modelo"}


class So3D(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        antes, base.ATIVA = base.ATIVA, base.validar(base.EMBUTIDA.read_bytes())
        cls.addClassCleanup(lambda: setattr(base, "ATIVA", antes))
        b = BackendSimulado()
        for id in (VIPER, SEM):
            vid, pid = (int(x, 16) for x in id.split(":"))
            marca, _, nome = NOME[id].partition(" ")
            b._info.append(InfoDispositivo(id, marca, nome, "mouse", vid, pid, True, conexao=Conexao.COM_FIO))
            b._est[id] = EstadoDispositivo(id, conexao=Conexao.COM_FIO)
        cls.w = Janela(b, True)
        cls.w.timer.stop()
        cls.w.show()
        cls.w.pool.waitForDone()
        cls.app.processEvents()

    @classmethod
    def tearDownClass(cls):
        cls.w.bandeja.hide()
        cls.w.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)

    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        fichas = {id: Ficha(modelo=NOME[id], modelo3d=None, foto=None, especificacoes={}) for id in (VIPER, SEM)}
        for alvo in (patch.object(fotos(), "personalizadas", Path(tmp.name)), patch.object(fotos(), "perfis", fichas),
                     patch.dict(os.environ, QT_QPA_PLATFORM="windows"), patch.object(mouse3d, "_falhas", set()),
                     patch.object(mouse3d, "no_lugar", ""), patch.object(sem_3d, "perguntou", False),
                     patch.object(mouse3d.Mouse3D, "abrir_3d", lambda _: None)):
            alvo.start()
            self.addCleanup(alvo.stop)
        self.w.preferencias.sem_3d.setCurrentIndex(0)
        self.addCleanup(lambda: self.pergunta() and self.pergunta().reject())
        self.w.mostrar_dispositivo("373b:11cb")

    def abrir(self, id):
        self.w.mostrar_dispositivo(id)
        self.app.processEvents()
        return self.w.pagina_disp

    def pergunta(self):
        return next((c for c in self.w.findChildren(sem_3d.Pergunta) if c.isVisible()), None)

    def falhar(self, pagina, arquivo=None):
        pagina.versoes.painel.falha(arquivo)
        self.app.processEvents()
        return self.pergunta()

    def icone(self, id):
        p = Produto(id, mini=True, nome=NOME[id])
        self.addCleanup(p.deleteLater)
        return p.foto.toImage()

    def test_cada_modelo_do_app_tem_imagem_parada(self):
        for glb in mouse3d.MODELOS.glob("*.glb"):
            self.assertTrue(glb.with_suffix(".webp").is_file(), f"Rode tools/paradas_3d.py {glb.stem}")

    def test_cada_arquivo_e_lido_uma_vez_so(self):
        mouse3d._indice.cache_clear()
        mouse3d._pecas.cache_clear()
        with patch.object(mouse3d.json, "loads", wraps=mouse3d.json.loads) as ler:
            for _ in range(5):
                self.assertTrue(mouse3d.modelo_pronto(VIPER))
                self.assertTrue(mouse3d.pecas_do(VIPER))
                self.assertTrue(mouse3d.imagem_parada(VIPER))
        self.assertLessEqual(ler.call_count, len(list(mouse3d.MODELOS.glob("*.parts.json")))+1)

    def test_manifesto_trocado_e_lido_de_novo(self):
        with TemporaryDirectory() as d:
            a = Path(d)/"x.parts.json"
            a.write_text('{"pecas":[{"node":"a"}]}', "utf8")
            self.assertEqual(mouse3d.manifesto(a.with_name("x.glb")), [{"node": "a"}])
            a.write_text('{"pecas":[{"node":"bcd"}]}', "utf8")
            self.assertEqual(mouse3d.manifesto(a.with_name("x.glb")), [{"node": "bcd"}])

    def test_icone_usa_o_3d_e_o_m719_fica_como_estava(self):
        parada = mouse3d.imagem_parada(VIPER)
        self.assertEqual(parada.name, "razer-viper-f503018090.webp")
        p = Produto(VIPER, mini=True, nome=NOME[VIPER])
        self.addCleanup(p.deleteLater)
        self.assertEqual(p.foto.width(), 463)
        self.assertTrue(p.realista)
        self.assertIsNone(mouse3d.imagem_parada(SEM))
        m = Produto(M719, mini=True, nome=NOME[M719])
        self.addCleanup(m.deleteLater)
        self.assertTrue(m.recorte and not m.realista)

    def test_foto_da_pessoa_vale_mais_que_o_3d(self):
        antes = self.icone(VIPER)
        fotos().pessoal(VIPER, NOME[VIPER]).write_bytes((Path(sem_3d.__file__).with_name("fotos")/"n9.png").read_bytes())
        self.assertNotEqual(self.icone(VIPER), antes)

    def test_aba_botoes_usa_o_3d(self):
        p = self.abrir(M719)
        p.abrir("botoes")
        self.app.processEvents()
        b = p.findChild(Botoes)
        self.assertTrue(b.mapa.isHidden() and not b.guia.isHidden())
        b.guia.apontou.emit(4)
        self.assertTrue(b.itens[4].aceso)
        b.guia.apontou.emit(0)
        self.assertFalse(b.itens[4].aceso)
        self.falhar(p)
        self.assertTrue(b.guia.isHidden() and not b.mapa.isHidden())

    def test_falhou_avisa_e_pergunta_uma_vez(self):
        p = self.abrir(VIPER)
        caixa = self.falhar(p)
        self.assertEqual(list(caixa.opcoes), ["parada", "2d"])
        QTest.keyClick(caixa, Qt.Key_Escape)
        self.assertFalse(p.cena.em_faixa)
        self.assertIsNone(self.falhar(p))

    def test_escolher_a_imagem_parada(self):
        p = self.abrir(VIPER)
        self.falhar(p).opcoes["parada"].click()
        self.assertEqual(p.versoes.atual, "parada")
        self.assertEqual(p.produto.foto.width(), 463)
        self.assertEqual(self.w.preferencias.sem_3d.currentData(), "perguntar")
        m = Produto(M719, mini=True, nome=NOME[M719])
        self.addCleanup(m.deleteLater)
        self.assertTrue(m.recorte and not m.realista)  # O ícone do M719 não muda nem assim.
        m.mostrar("parada")
        self.assertTrue(m.realista)

    def test_escolher_o_2d_e_lembrar(self):
        p = self.abrir(VIPER)
        parada = self.icone(VIPER)
        caixa = self.falhar(p)
        caixa.lembrar.setChecked(True)
        caixa.opcoes["2d"].click()
        self.assertNotEqual(p.versoes.atual, "parada")
        self.assertNotEqual(self.icone(VIPER), parada)
        self.assertEqual(self.w.preferencias.sem_3d.currentData(), "2d")

    def test_escolha_lembrada_so_avisa(self):
        self.w.preferencias.sem_3d.setCurrentIndex(self.w.preferencias.sem_3d.findData("parada"))
        p = self.abrir(VIPER)
        with patch.object(self.w, "aviso") as aviso:
            self.assertIsNone(self.falhar(p))
        aviso.assert_called_once()
        self.assertEqual(p.versoes.atual, "parada")

    def test_arquivo_ruim_so_muda_o_dele(self):
        p = self.abrir(VIPER)
        self.falhar(p, p.versoes.painel.modelo_atual).opcoes["2d"].click()
        self.assertIsNone(mouse3d.tem_3d(VIPER))
        self.assertTrue(mouse3d.tem_3d(M719))


if __name__ == "__main__":
    unittest.main()
