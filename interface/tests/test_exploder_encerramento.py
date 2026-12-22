"""O Exploder nunca pode sobreviver ao Harkness, nem quando o Harkness é encerrado à força."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import psutil

from ui.exploder import MOTOR

# Abre só o painel, em modo simulado e fora da tela, e termina do jeito pedido.
JANELA = """
import os,sys
from PySide6.QtWidgets import QApplication,QWidget,QVBoxLayout
from PySide6.QtCore import QTimer,Qt
from ui.exploder import Exploder
app=QApplication([])
w=QWidget(None,Qt.Tool)
w.setAttribute(Qt.WA_ShowWithoutActivating)
w.setGeometry(-4000,-4000,900,600)
x=Exploder(True)
QVBoxLayout(w).addWidget(x)
x.motor.started.connect(lambda:print(x.motor.processId(),flush=True))
def agir():
    if sys.argv[1]=="normal":
        x.terminou.connect(app.quit)
        x.encerrar()
    else:
        os._exit(9)
x.pronto.connect(lambda:QTimer.singleShot(2000,agir))
QTimer.singleShot(30000,lambda:os._exit(3))
w.show()
x.iniciar()
app.exec()
"""


@unittest.skipUnless(sys.platform == "win32" and MOTOR.is_file(), "Componente Exploder não compilado")
class Encerramento(unittest.TestCase):
    def conferir(self, modo, codigo):
        # Em arquivo: um Exploder órfão herdaria o pipe e travaria a leitura.
        with tempfile.TemporaryFile("w+") as saida:
            p = subprocess.run([sys.executable, "-c", JANELA, modo], stdout=saida, timeout=45,
                               cwd=Path(__file__).resolve().parents[1],
                               env=dict(os.environ, QT_QPA_PLATFORM="windows"))
            saida.seek(0)
            pid = int(saida.read().split()[0])
        self.assertEqual(p.returncode, codigo)
        try:
            motor = psutil.Process(pid)
        except psutil.NoSuchProcess:
            return
        try:
            motor.wait(8)
        except psutil.TimeoutExpired:
            motor.kill()
            self.fail("O Exploder continuou aberto depois de o Harkness fechar")

    def test_fecha_junto_na_saida_normal(self):
        self.conferir("normal", 0)

    def test_fecha_quando_o_harkness_e_encerrado_a_forca(self):
        self.conferir("morte", 9)


if __name__ == "__main__":
    unittest.main()
