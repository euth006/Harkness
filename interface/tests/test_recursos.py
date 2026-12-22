import unittest
from types import SimpleNamespace
from unittest.mock import patch
from PySide6.QtWidgets import QApplication, QDialog
from contrato import BackendSimulado
from ui.janela import Janela
from ui.recursos import AUSENTE, INDISPONIVEL, INCERTO, SO_LEITURA, motivo


class Recursos(unittest.TestCase):
    def test_motivos(self):
        info = SimpleNamespace(conflitos=(), funcoes=())
        e = SimpleNamespace(online=True, capacidades=set(), detectados=set())
        self.assertEqual(motivo(info, e, "iluminacao", None), INCERTO)
        for valor, esperado in [("ausente", AUSENTE), ("suportada", INDISPONIVEL),
                               ("desconhecida", INCERTO)]:
            f = SimpleNamespace(adaptador="x", recursos=(("iluminacao",valor),))
            self.assertEqual(motivo(info,e,"iluminacao",f), esperado)
        e.detectados.add("iluminacao")
        self.assertEqual(motivo(info, e, "iluminacao", None), SO_LEITURA)

    def test_aviso_sem_hid(self):
        app = QApplication.instance() or QApplication([])
        b = BackendSimulado()
        w = Janela(b, True)
        try:
            w.pool.waitForDone()
            app.processEvents()
            uid = "25a7:fa7e"
            w.mostrar_dispositivo(uid)
            pg = w.pagina_disp
            w.estados[uid].firmware = None
            pg.atualizar(w.estados[uid])
            self.assertIn("indisponível", pg.l_fw.text())
            with patch.object(w,"executar") as executar, patch.object(w.monitor,"ajustar") as gravar:
                pg.atalho("dpi","DPI","desempenho")
                self.assertEqual(pg.pilha.currentIndex(),1)
                w.estados[uid].capacidades.clear()
                pg.atalho("iluminacao","RGB","luz")
                aviso = next(d for d in pg.findChildren(QDialog) if d.windowTitle()=="Harkness")
                self.assertIsNotNone(w.centralWidget().graphicsEffect())
                aviso.reject()
                self.assertIsNone(w.centralWidget().graphicsEffect())
                executar.assert_not_called()
                gravar.assert_not_called()
        finally:
            w.timer.stop()
            w.bandeja.hide()
            b.fechar()
            w.deleteLater()

    def test_somente_leitura_mostra_valores_sem_editar(self):
        app = QApplication.instance() or QApplication([])
        b = BackendSimulado()
        w = Janela(b, True)
        try:
            w.pool.waitForDone()
            app.processEvents()
            uid = "25a7:fa7e"
            w.mostrar_dispositivo(uid)
            e = w.estados[uid]
            e.capacidades = {"bateria"}
            e.detectados = {"dpi", "polling", "iluminacao"}
            e.dpi, e.dpi_opcoes, e.dpi_estagios, e.polling_hz, e.botoes, e.luz = 1600, [800, 1600], [], 1000, {}, {}
            e.indicador = {}
            pg = w.pagina_disp
            pg.atualizar(e)
            self.assertTrue(pg.p_dpi.isHidden() and pg.p_hz.isHidden() and pg.rapido.isHidden())
            self.assertTrue(pg.perfis.isHidden())
            self.assertIn("ainda não altera", pg.l_sem_ajuste.text())
            self.assertIn("ainda não altera", pg.sub_luz.text())
            self.assertIn("dpi", pg.diagnostico.text())
        finally:
            w.timer.stop()
            w.bandeja.hide()
            b.fechar()
            w.deleteLater()

    def test_bandeja_sem_duplicar(self):
        from ui.notificacoes import popup_harkness, exibir_carga
        from contrato import EstadoDispositivo
        from PySide6.QtWidgets import QWidget
        from PySide6.QtCore import QCoreApplication, QEvent
        app = QApplication.instance() or QApplication([])
        w = QWidget()
        w.popups_carga = []
        exibir_carga(w, "Carregando", "Teste", EstadoDispositivo("mouse"))
        self.assertFalse(w.popups_carga)
        for _ in range(2):
            popup_harkness(w, "mouse", "Conectado", "Teste")
        self.assertEqual(len(w.popups_carga),1)
        self.assertFalse(w.isVisible())
        w.popups_carga[0].close()
        QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete)
        self.assertFalse(w.popups_carga)

    def test_atk_conexoes_e_unidades_iguais(self):
        from periferic.backend import BackendHid
        from contrato import Conexao
        from test_hid import HidFalso
        hid = HidFalso()
        hid.enumerate = lambda: [
            dict(vendor_id=0x373b, product_id=pid, usage_page=0xff02, usage=2,
                 path=unidade.encode(), container_id=unidade, product_string="ATK N9 PRO")
            for pid,unidade in [(0x11ca,"cabo"),(0x11cb,"radio-a"),(0x11cb,"radio-b")]]
        backend = BackendHid(hid)
        infos = backend.listar()
        self.assertEqual(len({i.id for i in infos}),3)
        self.assertEqual({i.container_id:(i.tipo,i.conexao) for i in infos},
                         {"cabo":("headset",Conexao.COM_FIO),
                          "radio-a":("headset",Conexao.SEM_FIO),
                          "radio-b":("headset",Conexao.SEM_FIO)})
        self.assertFalse(hid.envios)

    def test_x68_em_conflito_nao_grava(self):
        from periferic.drivers import x68
        from periferic.backend import BackendHid
        from contrato import ErroDispositivo
        from test_hid import HidFalso
        b = BackendHid(HidFalso())
        b._rotas[x68.PID] = (x68.PID, [])
        b._conflitos.add(x68.PID)
        with patch.object(x68,"configurar") as gravar:
            with self.assertRaises(ErroDispositivo):
                b.definir_luz(x68.PID,{})
            gravar.assert_not_called()

    def test_notificacoes_mudanca_de_modo(self):
        from ui.notificacoes import Notificacoes
        from contrato import Conexao
        from unittest.mock import Mock
        n = SimpleNamespace(anteriores={"m":("Mouse",Conexao.COM_FIO)},
                            atuais={"m":("Mouse",Conexao.SEM_FIO)},j=Mock(),
                            opcoes={"conectar":Mock()},permitido=lambda uid:True)
        with patch("ui.notificacoes.popup_harkness") as popup:
            Notificacoes.conexoes(n)
            Notificacoes.conexoes(n)
            popup.assert_called_once()
            n.permitido=lambda uid:False
            n.atuais={"m":("Mouse",Conexao.COM_FIO)}
            Notificacoes.conexoes(n)
            popup.assert_called_once()
