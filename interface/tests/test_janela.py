import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtWidgets import QApplication
from contrato import BackendSimulado
from ui.janela import Janela


class Interface(unittest.TestCase):
    def test_reconectar(self):
        app = QApplication.instance() or QApplication([])
        b = BackendSimulado()
        w = Janela(b, True)
        try:
            w.pool.waitForDone()
            app.processEvents()
            infos = b.listar()
            estados = {i.id:b.estado(i.id) for i in infos if i.suportado}
            for _ in range(2):
                w._aplicar(([], {}))
                self.assertIs(w.pilha.currentWidget(),w.home)
                QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete)
                w._aplicar((infos,estados))
                QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete)
                for id in estados:
                    w.mostrar_dispositivo(id)
                    self.assertIs(w.pilha.currentWidget(),w.pagina_disp)
        finally:
            w.timer.stop()
            w.bandeja.hide()
            w.deleteLater()
            QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete)
            b.fechar()
