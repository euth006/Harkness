"""O aviso de que uma função depende de algo que não é do Harkness."""
import os
import unittest
from unittest.mock import Mock, patch
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication
from periferic import externos
from ui.espelhamento import Espelhamento


class Aviso(unittest.TestCase):
    def test_diz_o_que_falta_e_onde_obter(self):
        with patch.object(externos, "presente", side_effect=lambda chave: chave != "libusb0"):
            texto = externos.aviso("ios-usb")
        self.assertIn("não são do Harkness", texto)
        self.assertIn("iPhoneMirror</a> (instalado)", texto)
        self.assertIn("libusb0</a> (falta)", texto)

    def test_links_sao_legiveis_no_tema_escuro(self):
        texto = externos.aviso("ios-usb")
        self.assertEqual(texto.count("<a "), texto.count('style="color:#e6e7ee"'))

    def test_opcional_nao_aparece_como_falta(self):
        with patch.object(externos, "presente", side_effect=lambda chave: chave == "usbip"):
            texto = externos.aviso("microfone")
        self.assertIn("opcional", texto)
        self.assertNotIn("(falta)", texto)

    def test_funcao_do_harkness_nao_tem_aviso(self):
        self.assertEqual(externos.aviso("ios-harkness"), "")
        self.assertEqual(externos.aviso("android"), "")

    def test_todo_item_tem_site_oficial_seguro(self):
        for funcao, itens in externos.FUNCOES.items():
            for chave in itens:
                with self.subTest(funcao=funcao, item=chave):
                    self.assertTrue(externos.ITENS[chave].site.startswith("https://"))
                    self.assertIn(externos.presente(chave), (True, False))


class NaTela(unittest.TestCase):
    def test_espelhamento_avisa_so_onde_depende(self):
        app = QApplication.instance() or QApplication([])
        with patch("periferic.iphone.proprio", return_value="x"), patch("periferic.iphone.disponivel", return_value=True):
            w = Espelhamento(Mock(modo_simulado=False, _cfg=None))
            self.addCleanup(w.deleteLater)
            visto = {}
            for origem, motor in ((0, None), (1, "harkness"), (1, "padrao"), (1, "externo"), (2, None)):
                w.origem.setCurrentIndex(origem)
                if motor:
                    w.motor_airplay.setCurrentIndex(w.motor_airplay.findData(motor))
                visto[origem, motor] = "" if w.externo.isHidden() else w.externo.text()
        self.assertEqual([k for k, v in visto.items() if not v], [(0, None), (1, "harkness")])
        self.assertIn("UxPlay", visto[1, "externo"])
        self.assertIn("Apple", visto[2, None])


if __name__ == "__main__":
    unittest.main()
