import os
import time
import unittest
from unittest.mock import patch
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QPointF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget

from ui import movimento, tema
from ui.carregamento import Carregamento
from ui.regua import COMPAT, DE_NIVEL, Regua, compatibilidade
from ui.widgets import Chave, GraficoBateria, Segmentado
from periferic.indice import NIVEIS


def luminancia(h):
    c = [int(h[i:i+2], 16)/255 for i in (1, 3, 5)]
    c = [v/12.92 if v <= .03928 else ((v+.055)/1.055)**2.4 for v in c]
    return .2126*c[0]+.7152*c[1]+.0722*c[2]


def contraste(a, b):
    a, b = sorted((luminancia(a), luminancia(b)), reverse=True)
    return (a+.05)/(b+.05)


class Pecas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def regua(self, **k):
        r = Regua(range(200, 10001, 200), 1600, **k)
        r.resize(700, r.height())
        r.show()
        self.addCleanup(r.close)
        return r

    def test_valor_exato_e_teclado(self):
        r = self.regua()
        lidos = []
        r.escolhido.connect(lidos.append)
        self.assertEqual((r.valor, r.tracos()), (1600, 50))
        r.setFocus()
        QTest.keyClick(r, Qt.Key_Right)
        QTest.keyClick(r, Qt.Key_PageUp)
        QTest.keyClick(r, Qt.Key_Home)
        self.assertEqual(lidos, [1800, 2800, 200])
        r.definir(3199)
        self.assertEqual((r.valor, len(lidos)), (3200, 3))

    def test_arrastar_e_rolar(self):
        r = self.regua()
        QTest.mousePress(r, Qt.LeftButton, pos=QPointF(r.width()-2, 70).toPoint())
        self.assertEqual(r.valor, 10000)
        QTest.mouseMove(r, QPointF(2, 70).toPoint())
        QTest.mouseRelease(r, Qt.LeftButton, pos=QPointF(2, 70).toPoint())
        self.assertEqual(r.valor, 200)

    def test_valores_irregulares(self):
        r = Regua([800, 400, 1200, 12000], 1200)
        self.assertEqual(r.valores, [400, 800, 1200, 12000])
        self.assertEqual(r.valores[r.indice(5000)], 1200)

    def test_marcos_vizinhos_nao_se_cobrem(self):
        r = self.regua()
        r.definir_marcos([(n+1, v, n == 0, f"Estágio {n+1}") for n, v in enumerate((800, 800, 1000, 9800, 10000))])
        pos = sorted(b.geometry().left() for b in r.botoes)
        self.assertTrue(all(b-a >= 26 for a, b in zip(pos, pos[1:])))
        self.assertGreaterEqual(pos[0], 0)
        self.assertLessEqual(pos[-1]+26, r.width())
        lidos = []
        r.estagio.connect(lidos.append)
        r.botoes[3].click()
        self.assertEqual((lidos, r.valor), ([4], 1600))

    def test_quatro_selos(self):
        self.assertEqual({c[2] for c in COMPAT.values()},
                         {"Compatível", "Parcialmente compatível", "Incompatível", "Em verificação"})
        self.assertEqual(set(DE_NIVEL), set(NIVEIS))
        self.assertEqual(compatibilidade("generica")[2], "Parcialmente compatível")
        self.assertEqual(compatibilidade("qualquer")[2], "Em verificação")

    def test_contraste(self):
        for fundo in (tema.INK1, tema.SOLID1, tema.PAINEL, tema.POCO):
            for texto in (tema.TEXT1, tema.TEXT2, tema.TEXT3, tema.OK, tema.WARN, tema.BAD, tema.INFO):
                self.assertGreaterEqual(contraste(texto, fundo), 4.5, (texto, fundo))
        self.assertGreaterEqual(contraste(tema.SOBRE_CLARO, tema.CLARO), 4.5)

    def test_grafico(self):
        g = GraficoBateria()
        g.resize(600, 300)
        agora = time.time()
        g.definir([])
        self.assertTrue(g.vazio)
        g.grab()
        g.definir([(agora-3*86400, 90), (agora-3*86400+300, 89), (agora-7200, 60), (agora-6900, 59), (agora-300, 40), (agora, 39)])
        self.assertEqual(len(g.visiveis), 4)
        self.assertEqual([len(t) for t in g.trechos()], [2, 2])
        g.periodos.botoes["168"].click()
        self.assertEqual(len(g.visiveis), 6)
        g.situacoes = {str(agora): "Descarregando"}
        QTest.keyClick(g, Qt.Key_Right)
        self.assertEqual(g.alvo, 5)
        self.assertIn("39%", g.texto(g.alvo))
        self.assertIn("descarregando", g.texto(g.alvo))
        g.grab()

    def test_carregamento_so_no_lento(self):
        alvo = QWidget()
        alvo.resize(500, 400)
        alvo.show()
        c = Carregamento(alvo)
        c.iniciar("Lendo")
        c.terminar()
        QTest.qWait(560)
        self.assertTrue(c.isHidden())
        c.iniciar("Lendo", 1, 2)
        QTest.qWait(560)
        self.assertTrue(c.isVisible())
        c.grab()
        with patch.object(movimento, "_windows", False):
            c.terminar()
        self.assertTrue(c.isHidden())
        self.assertFalse(c.quadro.isActive())
        alvo.close()

    def test_menos_movimento(self):
        s = Segmentado([("a", "A"), ("b", "B")], "a")
        s.show()
        with patch.object(movimento, "_windows", False):
            s.botoes["b"].click()
            self.assertEqual(s.movimento.valor, 1)
            c = Chave()
            c.show()
            c.alternar()
            self.assertEqual(c.posicao, c.FIM)
            c.close()
        s.close()

    def test_chave_no_teclado(self):
        c = Chave()
        lidos = []
        c.mudou.connect(lidos.append)
        QTest.keyClick(c, Qt.Key_Space)
        self.assertEqual(lidos, [True])


if __name__ == "__main__":
    unittest.main()
