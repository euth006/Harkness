import unittest
from types import SimpleNamespace
from PySide6.QtWidgets import QApplication, QLabel
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from periferic.indice import Indice
from periferic import base
from contrato import InfoDispositivo, EstadoDispositivo
from ui.biblioteca import Biblioteca


class Busca(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.indice = Indice(base.validar(base.EMBUTIDA.read_bytes()))

    def test_normalizacao(self):
        for termo in ("aTTack-SHARK x68he","X 68 HE","3151:502d","VID_3151&PID_502D",
                      "0x3151 0x502d","teclado hid x68"):
            self.assertIn("3151:502d",[g[0].pid for g in self.indice.consultar("ids",termo)])
        for termo in ("logitech_g203","G203","g-203"):
            self.assertEqual(3,len(self.indice.consultar("ids",termo)))
        self.assertTrue(self.indice.consultar("modelos","bluetooth"))
        self.assertTrue(self.indice.consultar("modelos","VIA",tipo="teclado"))
        self.assertFalse(self.indice.consultar("modelos","VIA",tipo="microfone"))

    def test_resumo_e_filtros(self):
        i = self.indice
        self.assertEqual(len(i.consultar("marcas")),i.resumo[0])
        self.assertEqual(len(i.consultar("modelos")),i.resumo[1])
        self.assertEqual(len(i.consultar("ids")),len(i.linhas))
        self.assertEqual(1,len(i.consultar("modelos","M719",link="multi")))
        self.assertTrue(i.consultar("modelos",link="24ghz",nivel="experimental"))
        for tipo in ("fone","receptor"):
            self.assertTrue(i.consultar("modelos",tipo=tipo))
        for ordem in ("tipo","marca","nivel","arte",""):
            self.assertEqual(i.resumo[1],len(i.consultar("modelos",ordem=ordem)))


class Painel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.w = Biblioteca(SimpleNamespace(infos=[],estados={}))
        self.w.resize(820,700)
        self.w.show()
        self.app.processEvents()
        self.addCleanup(self.w.close)

    def test_marcas(self):
        w = self.w
        w.modo.setCurrentIndex(1)
        w.busca.setText("Logitech")
        v = w.vitrine
        self.app.processEvents()
        QTest.mouseClick(v.viewport(),Qt.LeftButton,pos=v.visualRect(v.modelo.index(0)).center())
        self.assertEqual("Logitech",w.marca)
        self.assertTrue(all(g[0].marca==w.marca for g in v.modelo.grupos))
        w.lista.click()
        self.assertTrue(v.lista)
        v.setCurrentIndex(v.modelo.index(0))
        QTest.keyClick(v,Qt.Key_Return)
        self.assertTrue(w.ficha.isVisible())
        w.fechar()
        w.voltar.click()
        self.assertTrue(v.marcas)

    def test_variantes(self):
        w = self.w
        w.busca.setText("G203")
        self.assertGreater(w.sugestoes.rowCount(),0)
        w.abrir(w.vitrine.modelo.index(0))
        self.assertEqual(w.variantes.count(),3)
        w.variantes.setCurrentIndex(1)
        self.assertEqual(w.anterior[0],w.atual[1].pid)
        w.fechar()
        w.modo.setCurrentIndex(2)
        self.assertEqual(len(w.vitrine.modelo.grupos),3)
        w.busca.setText("xxxxyzabczzzz")
        self.assertTrue(w.vitrine.isHidden())
        w.limpar()
        self.assertFalse(w.vitrine.isHidden())
        w.modo.setCurrentIndex(3)
        w.abrir(w.vitrine.modelo.index(0))
        self.assertTrue(w.ficha.isVisible())

    def test_leitura_atual(self):
        w = self.w
        w.busca.setText("HT6")
        w.abrir(w.vitrine.modelo.index(0))
        uid = "3142:00c3"
        w.janela.infos = [InfoDispositivo(uid,"FIFINE","HT6","headset",0x3142,0xc3,True)]
        e = EstadoDispositivo(uid,bateria_percent=0,capacidades={"bateria"})
        w.janela.estados[uid] = e
        w.sincronizar()
        def visivel():
            self.app.processEvents()
            return any("0%" in x.text() and not x.isHidden() and x.isVisibleTo(w)
                       for x in w.ficha.findChildren(QLabel))
        self.assertTrue(visivel())
        e.online=False
        w.sincronizar()
        self.assertFalse(visivel())
