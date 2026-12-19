import os
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from PySide6.QtWidgets import QApplication
from periferic import audio
from periferic.inventario import generico
from ui.som import Som
from ui.icones import TRACOS, icone


class TestSom(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_simulacao_isolada(self):
        with patch.object(audio,"volume") as alterar:
            som = Som(True)
            som.slider.setValue(19)
            som.silenciar.click()
            self.assertEqual(som.niveis["demo"],(19,True))
            alterar.assert_not_called()

    def test_troca_sem_escrita(self):
        saidas = [audio.Saida("a","Saída A",False,True),audio.Saida("b","Headset",True,False)]
        ajustes = []
        def volume(uid,nivel=None,mudo=None):
            if nivel is not None or mudo is not None:
                ajustes.append((uid,nivel,mudo))
            return 12 if nivel is None else nivel, bool(mudo)
        with patch.object(audio,"listar",return_value=saidas), patch.object(audio,"volume",volume):
            som = Som(False)
            som.selecionar("b")
            self.assertFalse(ajustes)
            som.slider.setValue(71)
            som.silenciar.click()
            self.assertEqual(ajustes,[("b",71,None),("b",None,True)])
            with patch.object(audio,"listar",return_value=[]):
                som.atualizar()
            self.assertFalse(som.slider.isEnabled())

    def test_categorias(self):
        for uso,tipo in [(2,"mouse"),(6,"teclado"),(0,"outro")]:
            info = generico("abcd:1234",[dict(usage_page=1,usage=uso)])
            self.assertEqual(info.tipo,tipo)
            self.assertFalse(info.suportado)

    def test_icones(self):
        for chave in [*TRACOS,"marca"]:
            self.assertFalse(icone(chave).pixmap(17,17).isNull())
