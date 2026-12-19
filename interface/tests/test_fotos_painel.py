import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
from PySide6.QtWidgets import QApplication
from PySide6.QtNetwork import QNetworkReply

from ui.imagens import Fotos, PASTA, candidatos, salvar
from ui.ajustes_mouse import CampoDpi
from periferic.controle import confirmar


class FotosPainel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.f = Fotos()
        self.f.personalizadas = Path(tmp.name)/"personalizadas"
        self.f.cache = Path(tmp.name)/"cache"
        self.f.rede = Mock()
        self.addCleanup(self.f.deleteLater)

    def test_locais_e_generico(self):
        for id in ("25a7:fa7e","373b:11cb"):
            self.assertFalse(self.f.carregar(id,"")[0].isNull())
        self.assertTrue(self.f.carregar("0000:1111","USB Mouse")[0].isNull())
        self.f.rede.get.assert_not_called()

    def test_manual(self):
        id = "1234:5678"
        salvar(self.f.pessoal(id," Mouse"),(PASTA/"n9.png").read_bytes())
        self.assertFalse(self.f.carregar(id,"Mouse")[0].isNull())
        self.f.restaurar(id,"Mouse")
        self.assertTrue(self.f.carregar(id,"Mouse")[0].isNull())

    def test_catalogo_cache_e_receptor_compartilhado(self):
        self.assertEqual(candidatos("Logitech G502 X Plus"),["logitech-g502-x-plus.png"])
        id = "1234:5678"
        self.f.identificar({"encontrados":{id:["G502","G703"]}})
        self.f.carregar(id,"Mouse")
        self.f.rede.get.assert_not_called()
        self.f.identificar({"encontrados":{id:["Logitech G502"]}})
        resposta = self.f.rede.get.return_value
        resposta.error.return_value = QNetworkReply.NetworkError.NoError
        resposta.readAll.return_value = (PASTA/"n9.png").read_bytes()
        self.f.carregar(id,"Mouse")
        self.f.carregar(id,"Mouse")
        resposta.finished.connect.call_args.args[0]()
        self.assertFalse(self.f.carregar(id,"Mouse")[0].isNull())
        self.f.rede.get.assert_called_once()

    def test_falha_de_rede(self):
        self.f.carregar("1234:5678","G502")
        resposta = self.f.rede.get.return_value
        resposta.error.return_value = QNetworkReply.NetworkError.TimeoutError
        resposta.finished.connect.call_args.args[0]()
        self.assertTrue(self.f.carregar("1234:5678","G502")[0].isNull())
        self.f.rede.get.assert_called_once()

    def test_passos_dpi(self):
        campo = CampoDpi([500,1000,2000])
        campo.setValue(750)
        campo.stepUp()
        self.assertEqual(campo.value(),1000)
        campo.stepDown()
        self.assertEqual(campo.value(),500)

    def test_confirmacao_luz(self):
        pedido = dict(mode="Static",brightness=30,color="#aabbcc")
        leitura = dict(lighting=dict(mode="Static",brightness=30),color="#AABBCC")
        self.assertTrue(confirmar(leitura,"lighting",pedido,None))
        leitura["lighting"]["brightness"] = 10
        self.assertFalse(confirmar(leitura,"lighting",pedido,None))
