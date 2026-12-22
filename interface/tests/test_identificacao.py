import os
import unittest
from itertools import permutations
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication

from periferic import audio, layouts
from periferic.backend import BackendHid
from periferic.inventario import generico
from ui.som import Som
from ui.produto import Produto
from ui.silhuetas import quadro, silhueta


class Identificacao(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_x68_composto(self):
        hid = Mock()
        backend = BackendHid(hid)
        for nome in ["ATTACK SHARK X68 HE", "X68HE", "X68-HE"]:
            itens = [dict(vendor_id=111, product_id=22, usage_page=1, usage=u,
                          interface_number=i, product_string=n, container_id=c)
                     for i, (u,n,c) in enumerate([(2,"HID Mouse","{ABC}"),(6,nome,"abc"),(5,"Gamepad","ABC")])]
            for ordem in permutations(itens):
                hid.enumerate.return_value = ordem
                info, = backend.listar()
                self.assertEqual((info.tipo, info.marca, info.nome), ("teclado","Attack Shark","X68 HE"))
                self.assertEqual(layouts.detectar(info), "65%")
        hid.enumerate.return_value = itens + [dict(d, container_id="def") for d in itens]
        self.assertEqual(len({i.id for i in backend.listar()}), 2)

    def test_nome_do_pai_usb(self):
        hid = Mock()
        hid.enumerate.return_value = [dict(vendor_id=1, product_id=2, usage_page=1,
                                           usage=2, interface_number=0, product_string="Gaming Mouse")]
        raw = dict(vendor_id=1, product_id=2, usage_page=1, usage=6, raw_path="kbd")
        backend = BackendHid(hid)
        backend.inventario_windows = True
        with patch("periferic.backend.raw_input", return_value=[raw]), \
             patch("periferic.inventario.produto_windows", return_value="Attack Shark X68HE"):
            info, = backend.listar(rapido=True)
            self.assertEqual(info.tipo, "teclado")

    def test_receptor_compartilhado(self):
        hid = Mock()
        hid.enumerate.return_value = [dict(vendor_id=0x25a7, product_id=0xfa70, usage_page=1, usage=2)]
        info, = BackendHid(hid).listar()
        self.assertEqual(info.tipo, "mouse")

    def test_categorias(self):
        for nome, uso, tipo in [("USB Keyboard",6,"teclado"), ("BT Headphones",2,"headset"),
                                ("Trackball",6,"mouse"), ("USB Mouse",2,"mouse"),
                                ("X68 HERO",2,"mouse"), ("Gamepad",2,"controle")]:
            item = dict(product_string=nome, usage_page=1, usage=uso)
            self.assertEqual(generico("0001:0002",[item]).tipo, tipo)

    def test_arte(self):
        produto = Produto("25a7:fa7e", tipo="teclado", nome="Attack Shark X68 HE")
        self.assertTrue(produto.foto.isNull())
        self.assertTrue(produto.svg.isValid())
        self.assertEqual(produto.svg.defaultSize().width(), 330)
        outro = Produto("0001:0002", tipo="teclado", nome="Modelo desconhecido")
        self.assertTrue(outro.svg.isValid())
        self.assertNotEqual(produto.svg.defaultSize(), outro.svg.defaultSize())
        self.assertFalse(produto.silhueta)
        self.assertFalse(Produto("").silhueta)

    def test_silhueta_por_tipo(self):
        """Sem foto do modelo, cada tipo lido do Windows ganha a própria silhueta com "?"."""
        desenhos = set()
        for tipo in ("mouse","teclado","microfone","headset","controle","outro"):
            for mini in (False,True):
                p = Produto("0001:0002", mini, tipo, "Modelo desconhecido")
                self.assertTrue(p.silhueta and p.foto.isNull() and p.svg.isValid(), tipo)
            desenhos.add(silhueta(tipo))
            self.assertFalse(quadro(tipo,120).isNull())
            self.assertEqual(max(quadro(tipo,120).size().toTuple()),120)
        self.assertEqual(len(desenhos),6)
        self.assertEqual(silhueta("fone"),silhueta("headset"))
        self.assertEqual(silhueta("tipo novo"),silhueta("outro"))
        info = generico("0001:0002",[dict(product_string="",usage_page=1,usage=2)])
        self.assertEqual(Produto(info.id,tipo=info.tipo).svg.defaultSize(),
                         Produto("0001:0003",tipo="mouse").svg.defaultSize())

    def test_associacao(self):
        info = generico("0001:0002",[dict(product_string="Headset Z")])
        a = audio.Saida("a","Headset Z",True,False,"abc")
        b = audio.Saida("b","Headset Z",True,True,"def")
        self.assertIsNone(audio.associar(info,[info],[a,b]))
        info.container_id = "{ABC}"
        self.assertEqual(audio.associar(info,[info],[b,a]),"a")
        self.assertIsNone(audio.associar(info,[info],[b]))

    def test_desconectar_sem_redirecionar(self):
        a = audio.Saida("a","USB",False,True)
        b = audio.Saida("b","Bluetooth",True,False)
        with patch.object(audio,"listar",side_effect=[[a,b],[a],[b,a]]), \
             patch.object(audio,"volume",return_value=(40,False)) as volume:
            som = Som(False)
            som.selecionar("b")
            som.atualizar()
            self.assertIsNone(som.combo.currentData())
            self.assertFalse(som.slider.isEnabled())
            volume.reset_mock()
            som.aplicar(nivel=13)
            volume.assert_not_called()
            som.atualizar()
            self.assertEqual(som.combo.currentData(),"b")
            self.assertTrue(som.slider.isEnabled())
            som.selecionar(None)
            self.assertFalse(som.silenciar.isEnabled())
            som.deleteLater()
