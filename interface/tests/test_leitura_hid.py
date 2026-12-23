"""A leitura periódica não pode mexer na rolagem de quem está lendo os dados HID."""
import os
import unittest
os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PySide6.QtWidgets import QApplication

app = QApplication.instance() or QApplication([])
from contrato import BackendSimulado
from ui import diagnostico
from ui.janela import Janela
from PySide6.QtWidgets import QPlainTextEdit


class Escrever(unittest.TestCase):
    def setUp(self):
        self.campo = QPlainTextEdit()
        self.campo.setFixedSize(300, 120)
        self.campo.show()
        self.texto = "\n".join(map(str, range(100)))
        diagnostico.escrever(self.campo, self.texto)
        app.processEvents()
        self.barra = self.campo.verticalScrollBar()

    def tearDown(self):
        self.campo.close()

    def test_mantem_a_linha(self):
        self.barra.setValue(40)
        diagnostico.escrever(self.campo, self.texto+"\nnova")
        app.processEvents()
        self.assertEqual(self.barra.value(), 40)
        self.assertTrue(self.campo.toPlainText().endswith("nova"))

    def test_segue_o_fim_so_de_quem_esta_no_fim(self):
        self.barra.setValue(40)
        diagnostico.escrever(self.campo, self.texto+"\na", seguir=True)
        self.assertEqual(self.barra.value(), 40)
        self.barra.setValue(self.barra.maximum())
        diagnostico.escrever(self.campo, self.texto+"\na\nb", seguir=True)
        self.assertEqual(self.barra.value(), self.barra.maximum())

    def test_nao_desfaz_a_selecao(self):
        self.campo.selectAll()
        diagnostico.escrever(self.campo, "outro")
        self.assertEqual(self.campo.toPlainText(), self.texto)


class Painel(unittest.TestCase):
    def test_leitura_nova_nao_sobe(self):
        j = Janela(BackendSimulado(), True)
        try:
            j.resize(1200, 760)
            j.show()
            j.pool.waitForDone()
            app.processEvents()
            j.mostrar_dispositivo("25a7:fa7e", "avancado")
            t = j.pagina_disp.tecnico
            t.bruto.show()
            t.registros()
            app.processEvents()
            barra = t.bruto.verticalScrollBar()
            self.assertGreater(barra.maximum(), 20)
            barra.setValue(15)
            j.estados["25a7:fa7e"].bateria_percent -= 1
            t.registros()
            app.processEvents()
            self.assertEqual(barra.value(), 15)
        finally:
            j.backend.fechar()
            j.bandeja.hide()
            j.hide()

    def test_resposta_depois_de_fechar_a_pagina(self):
        import shiboken6
        j = Janela(BackendSimulado(), True)
        try:
            j.pool.waitForDone()
            app.processEvents()
            j.mostrar_dispositivo("25a7:fa7e")
            painel, respostas = j.pagina_disp.informacoes, []
            j.executar = lambda fn, ok, falha: respostas.append(ok)
            painel.ler()
            shiboken6.delete(painel)
            respostas[0]((None, []))
        finally:
            del j.executar
            j.backend.fechar()
            j.bandeja.hide()


if __name__ == "__main__":
    unittest.main()
