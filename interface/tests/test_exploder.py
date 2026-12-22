import os
import re
import subprocess
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock,Mock
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from PySide6.QtWidgets import QApplication, QWidget, QStackedWidget
from ui.exploder import Exploder, MOTOR, paleta
from ui.janela import Janela
from contrato import ErroDispositivo

class TestExploder(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def test_retorno(self):
        stack=QStackedWidget()
        original=QWidget()
        stack.addWidget(original)
        painel=QWidget()
        painel.iniciar=Mock()
        stack.addWidget(painel)
        j=SimpleNamespace(preparacao=Mock(),ambientes=stack,exploder=painel,windowTitle=lambda:"Teste",setWindowTitle=Mock())
        j.troca=Mock()
        j.lateral=MagicMock()
        j.carregamento=Mock()
        j._emoldurar=Mock()
        j.estilo_troca=Mock()
        j.troca.isEnabled.return_value=True
        painel.ativo=True
        j.exploder.pagina="PageDash"
        j.exibir_exploder=lambda:Janela.exibir_exploder(j)
        Janela.abrir_exploder(j)
        self.assertIs(stack.currentWidget(),painel)
        painel.iniciar.assert_not_called()
        Janela.voltar_perifericos(j)
        self.assertIs(stack.currentWidget(),original)
        self.assertEqual([c.args[0] for c in j.lateral.definir_area.call_args_list],["exp","per"])
        j.setWindowTitle.assert_called_with("Teste")

    def test_troca_sem_reaplicar_tema(self):
        painel=Exploder()
        painel.ativo=True
        painel.cores=paleta()
        painel.enviar=Mock()
        painel.show()
        painel.hide()
        painel.show()
        self.assertEqual([c.args[0].split()[0] for c in painel.enviar.call_args_list],["luz","show","hide","luz","show"])
        painel.close()

    def test_paleta(self):
        cores=paleta().split(",")
        self.assertEqual(len(cores),12)
        self.assertTrue(all(re.fullmatch("#[a-fA-F0-9]{6}",x) for x in cores))

    def test_conflito(self):
        from periferic.backend import BackendHid
        ativo=SimpleNamespace(rgb_exploder=True)
        for func in (BackendHid.definir_luz,BackendHid.definir_cor):
            with self.assertRaises(ErroDispositivo):
                func(ativo,"mouse",None)

    def test_sem_processo(self):
        painel=Exploder()
        self.assertTrue(painel.encerrar())

    @unittest.skipUnless(MOTOR.exists(),"Compilado e verificado na etapa nativa")
    def test_paginas(self):
        p=subprocess.run([str(MOTOR),"--verify"],capture_output=True,timeout=60)
        self.assertEqual(p.returncode,0,p.stderr)
        paginas={s for s in p.stdout.splitlines() if s.startswith(b"PAGE ")}
        self.assertEqual(len(paginas),21)
        self.assertIn(b"VERIFIED",p.stdout)

