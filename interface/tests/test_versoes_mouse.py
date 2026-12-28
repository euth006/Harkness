import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PySide6.QtCore import QEvent, QObject
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication, QWidget

from contrato import BackendSimulado, Conexao, EstadoDispositivo, InfoDispositivo
from periferic import base
from ui.ajustes_mouse import Luz
from ui.imagens import MARGEM_REALISTA, PASTA, fotos, realista
from ui.janela import Janela
from ui.produto import Produto
from ui import mouse3d

sys.path.insert(0, str(Path(__file__).parents[2]/"tools"))
import desenhos

MOUSES = {"25a7:fa7e": ("Redragon", "M719RGB-PRO"), "1532:0084": ("Razer", "DeathAdder V2"),
          "046d:c08b": ("Logitech", "G502 HERO"), "1234:5678": ("Marca", "Mouse sem desenho")}


class Realistas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_cada_realista_e_de_um_desenho_proprio(self):
        arquivos = sorted((PASTA/"realistas").iterdir())
        self.assertEqual(len(arquivos), 30)  # O M719 usa a imagem que já tinha.
        nomes = set(desenhos.MODELOS.values())
        for a in arquivos:
            with self.subTest(arquivo=a.name):
                self.assertEqual(a.suffix, ".webp")
                self.assertIn(a.stem, nomes)
                img = QImage(str(a))
                # Sem fundo, e com a folga que o app desconta para apontar as leituras.
                for x, y in ((1, 1), (img.width()-2, 1), (1, img.height()-2), (img.width()-2, img.height()-2)):
                    self.assertLess(img.pixelColor(x, y).alpha(), 40)
                self.assertEqual(img.pixelColor(img.width()//2, img.height()//2).alpha(), 255)
                m = MARGEM_REALISTA
                for x in (m+3, img.width()-m-4):
                    self.assertTrue(any(img.pixelColor(x, y).alpha() > 240 for y in range(m, img.height()-m, 3)))

    def test_sem_realista_devolve_vazio(self):
        self.assertTrue(realista("G502.svg").isNull())


class Seletor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.antes, base.ATIVA = base.ATIVA, base.validar(base.EMBUTIDA.read_bytes())
        cls.addClassCleanup(lambda: setattr(base, "ATIVA", cls.antes))

        b = BackendSimulado()
        for id, (marca, nome) in MOUSES.items():
            if id not in b._est:
                vid, pid = (int(x, 16) for x in id.split(":"))
                b._info.append(InfoDispositivo(id, marca, nome, "mouse", vid, pid, True, conexao=Conexao.COM_FIO))
                b._est[id] = EstadoDispositivo(id, conexao=Conexao.COM_FIO)
        # Uma janela para todos os testes: cada janela a mais deixa os seguintes mais lentos.
        cls.w = Janela(b, True)
        cls.w.timer.stop()
        cls.addClassCleanup(cls.w.deleteLater)
        cls.addClassCleanup(cls.w.bandeja.hide)
        cls.w.show()
        cls.w.pool.waitForDone()
        cls.app.processEvents()

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for alvo in (patch.object(fotos(), "personalizadas", Path(tmp.name)), patch.object(fotos(), "perfis", {})):
            alvo.start()
            self.addCleanup(alvo.stop)
        self.w.mostrar_dispositivo("373b:11cb")
        for id in list(self.w.paginas_disp)[:-1]:  # Cada teste abre a página do mouse do zero.
            self.w._descartar_pagina(self.w.paginas_disp.pop(id))

    def abrir(self, id):
        self.w.mostrar_dispositivo(id)
        self.app.processEvents()
        return self.w.pagina_disp

    def com_tela(self):
        """Estes testes rodam sem tela, onde o app não oferece o 3D: aqui ele é oferecido, sem chegar a desenhar."""
        for alvo in (patch.dict(os.environ, QT_QPA_PLATFORM="windows"), patch.object(mouse3d, "_falhas", set()),
                     patch.object(mouse3d.Mouse3D, "abrir_3d", lambda _: None)):
            alvo.start()
            self.addCleanup(alvo.stop)

    def test_uma_imagem_so_sem_seletor(self):
        for id, esperado in (("1532:0084", "realista"), ("046d:c08b", "ilustrado"), ("1234:5678", None), ("25a7:fa7e", "realista")):
            with self.subTest(id=id):
                p = self.abrir(id)
                self.assertEqual(p.versoes.atual, esperado)
                self.assertEqual(p.produto.realista, id == "1532:0084")
                self.assertTrue(p.versoes.isHidden() and p.produto.isVisible())
                self.assertFalse(p.cena.em_faixa)
                p.grab()

    def test_m719_fica_com_a_imagem_de_sempre(self):
        p = self.abrir("25a7:fa7e")
        antes = Produto("25a7:fa7e", nome=p.nome)
        self.addCleanup(antes.deleteLater)
        self.assertTrue(p.produto.recorte and not p.produto.realista)
        self.assertEqual(p.produto.foto.toImage(), antes.foto.toImage())
        self.assertEqual(p.produto._origem(), antes._origem())

    def test_quem_tem_3d_nao_mostra_o_2d(self):
        self.com_tela()
        p = self.abrir("25a7:fa7e")
        self.assertEqual(p.versoes.atual, "3d")
        self.assertTrue(p.versoes.painel.isVisible() and p.cena.em_faixa and p.produto.isHidden())
        self.assertTrue(p.versoes.painel.area.isHidden() and p.versoes.painel.espera.isVisible())
        self.assertTrue(p.leituras["bateria"].isVisible())
        p.abrir("luz")
        self.app.processEvents()
        luz = p.findChild(Luz)
        self.assertTrue(luz.modelo.isHidden() and not luz.modelo3d.isHidden())
        # A placa de vídeo falhou: as duas páginas voltam ao 2D sem reabrir.
        p.versoes.painel.falha_grafica()
        self.assertEqual(p.versoes.atual, "realista")
        self.assertTrue(p.versoes.isHidden() and not p.produto.isHidden() and not p.cena.em_faixa)
        self.assertTrue(luz.modelo3d.isHidden() and not luz.modelo.isHidden())

    def test_quem_nao_tem_3d_nao_ganha_um_generico(self):
        self.com_tela()
        p = self.abrir("1532:0084")
        self.assertEqual(p.versoes.atual, "realista")
        self.assertIsNone(p.versoes.painel)
        self.assertTrue(p.findChild(Luz).modelo3d.isHidden())

    def test_arquivo_ruim_so_tira_o_3d_dele(self):
        self.com_tela()
        p = self.abrir("25a7:fa7e")
        p.versoes.painel.falha(p.versoes.painel.modelo_atual)
        self.assertEqual(p.versoes.atual, "realista")
        self.assertIsNone(mouse3d.tem_3d("25a7:fa7e"))
        self.assertNotIn(None, mouse3d._falhas)

    def test_abre_no_3d_sem_janela_solta(self):
        self.com_tela()
        soltas = []
        class Espiao(QObject):
            def eventFilter(s, alvo, e):
                if e.type() == QEvent.Show and isinstance(alvo, QWidget) and alvo.isWindow():
                    soltas.append(type(alvo).__name__)
                return False
        espiao = Espiao()
        self.app.installEventFilter(espiao)
        try:
            self.abrir("25a7:fa7e")
        finally:
            self.app.removeEventFilter(espiao)
        self.assertEqual(soltas, [])

    def test_foto_da_pessoa_vale_mais(self):
        p = self.abrir("1532:0084")
        arquivo = fotos().pessoal("1532:0084", p.nome)
        arquivo.write_bytes((PASTA/"n9.png").read_bytes())
        fotos().mudou.emit("1532:0084")
        self.assertIsNone(p.versoes.atual)
        self.assertFalse(p.produto.realista)

    def test_receptor_de_outro_modelo_nao_usa_o_m719(self):
        with patch.object(fotos(), "perfis", {"25a7:fa7e": SimpleNamespace(modelo="Outra Marca K1", modelo3d=None, especificacoes={})}):
            self.assertTrue(fotos().versao("25a7:fa7e", "Outra Marca K1", "realista").isNull())


if __name__ == "__main__":
    unittest.main()
