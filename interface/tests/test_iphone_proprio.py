"""A tela Espelhamento com o receptor próprio, sem o iPhoneMirror instalado."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QProcess, QSettings
from PySide6.QtWidgets import QApplication
from periferic import iphone
from ui.espelhamento import Espelhamento

EXE = Path("C:/Harkness/runtime/espelho/Harkness.Espelho.exe")


class Proprio(unittest.TestCase):
    def setUp(self):
        self.app = QApplication.instance() or QApplication([])
        for alvo, valor in (("disponivel", False), ("proprio", EXE)):
            p = patch(f"periferic.iphone.{alvo}", return_value=valor)
            p.start()
            self.addCleanup(p.stop)
        j = Mock(modo_simulado=False, _cfg=None)
        j.executar.side_effect = lambda f, ok=None, erro=None: ok(f()) if ok else f()
        self.w = Espelhamento(j)
        self.w.ux = None
        self.w.proc = Mock()
        self.enviados = []
        self.w.enviar = self.enviados.append
        self.w.origem.setCurrentIndex(1)
        self.addCleanup(self.w.deleteLater)

    def iniciar(self):
        self.w.alternar()
        exe, args = self.w.proc.start.call_args.args
        return exe, args

    def test_funciona_sem_o_iphonemirror(self):
        self.assertEqual(self.w.motor, "harkness")
        self.assertTrue(self.w.acao.isEnabled())
        exe, args = self.iniciar()
        self.assertEqual(Path(exe), EXE)
        self.assertEqual(args[0], "airplay")

    def test_pede_120_fps_e_a_resolucao_escolhida(self):
        self.assertEqual([self.w.limite_ios.itemText(i) for i in range(self.w.limite_ios.count())], ["30", "60", "120"])
        self.assertFalse(self.w.limite_ios.isHidden())
        self.w.limite_ios.setCurrentText("120")
        self.w.res_airplay.setCurrentIndex(self.w.res_airplay.findData(1920))
        _, args = self.iniciar()
        self.assertEqual((args[2], args[5], args[7]), ("120", "1920", "1920"))

    def test_em_pe_o_lado_maior_chega_a_1920(self):
        """O iPhone encaixa a tela em pé na altura pedida: com 1080 de altura, a imagem teria só 498 × 1080."""
        for largura, altura, _ in iphone.RESOLUCOES_ESPELHO[:3]:
            self.assertEqual(altura, largura)

    def test_voltar_ao_cabo_devolve_as_taxas_do_cabo(self):
        self.w.origem.setCurrentIndex(2)
        self.assertEqual(self.w.limite_ios.count(), 5)

    def test_modelo_diz_se_aceita_120(self):
        self.assertEqual(iphone.modelo("iPhone16,1"), ("iPhone 15 Pro", True))
        self.assertEqual(iphone.modelo("iPhone15,4"), ("iPhone", False))
        self.assertEqual(iphone.modelo("iPhone99,1"), ("iPhone", None))
        self.assertEqual(iphone.modelo("lixo"), ("iPhone", None))

    def test_mostra_modelo_e_taxa_de_bits_recebida(self):
        self.iniciar()
        for linha in ("PORTAS|5001|7001", "READY|pronto", "APARELHO|iPhone16,1|27.0", "PANEL", "VIDEO|placa",
                      "STATS|1332|2880|119.8|1.9|44100|2|24.6"):
            self.w.mensagem(linha)
        self.assertIn("iPhone 15 Pro", self.w.status.text())
        self.assertIn("24.6 Mbps", self.w.metricas.text())
        self.assertIn("119.8 FPS", self.w.metricas.text())

    def test_avisa_quando_o_modelo_nao_chega_a_120(self):
        self.w.limite_ios.setCurrentText("120")
        self.iniciar()
        for linha in ("APARELHO|iPhone15,4|27.0", "PANEL", "STATS|1332|2880|59.9|1.9|0|0|24.6"):
            self.w.mensagem(linha)
        self.assertIn("até 60 FPS", self.w.status.text())

    def test_taxa_de_bits_vai_para_o_receptor(self):
        self.assertFalse(self.w.bitrate.isHidden())
        self.w.bitrate.setCurrentIndex(self.w.bitrate.findData(20))
        self.iniciar()
        self.w.mensagem("STATS|1332|2880|60|1.9|0|0|24.6")
        self.assertIn("bitrate 20", self.enviados)
        self.w.origem.setCurrentIndex(2)
        self.assertTrue(self.w.bitrate.isHidden())

    def test_iphone_saiu_e_voltou(self):
        self.iniciar()
        self.w.mensagem("PANEL")
        self.w.mensagem("STATS|1332|2880|60|1.9|0|0|24.6")
        self.w.mensagem("ESPERA|O iPhone desconectou.")
        self.assertEqual(self.w.palco.currentIndex(), 0)
        self.assertFalse(self.w.ferramentas.isEnabled())
        self.assertEqual(self.w.status.text(), "O iPhone desconectou.")
        self.w.mensagem("PANEL")
        self.w.mensagem("STATS|1332|2880|60|1.9|0|0|24.6")
        self.assertTrue(self.w.ferramentas.isEnabled())

    def test_mostra_atraso_total_desde_o_iphone(self):
        self.iniciar()
        self.w.mensagem("STATS|1332|2880|60|1.9|0|0|24.6|74")
        self.assertIn("Atraso total ~74 ms", self.w.metricas.text())
        self.w.mensagem("STATS|1332|2880|60|1.9|0|0|24.6|-1")
        self.assertIn("Latência local 1.9 ms", self.w.metricas.text())

    def test_avisa_quando_o_video_chega_pelo_wifi_com_cabo_ligado(self):
        self.iniciar()
        self.w.mensagem("REDE|wifi|1")
        self.w.mensagem("STATS|1332|2880|60|1.9|0|0|24.6|74")
        self.assertIn("Desligue o Wi-Fi do Windows", self.w.status.text())

    def test_sem_bordas_vale_para_o_receptor_proprio(self):
        self.w.sem_bordas_ios.setChecked(True)
        self.assertEqual(self.w.painel_video.lay.contentsMargins().left(), 0)

    def test_avisa_que_o_driver_do_iphone_foi_trocado(self):
        with patch("periferic.iphone.driver_trocado", return_value=True):
            self.w.origem.setCurrentIndex(2)
        self.assertIn("Zadig", self.w.info.text())

    def test_cabo_sem_imagem_explica_o_que_fazer(self):
        """-2105: a conexão abriu, mas o iPhone não mandou nenhum quadro em 12 segundos."""
        self.w.alvo = "ios-usb"
        self.w.mensagem("Captura interrompida. Etapa 6, erro -2105.")
        self.assertIn("Desbloqueie o iPhone", self.w.status.text())
        self.assertIn("tela acesa", self.w.status.text())
        for codigo in (-2104, -116):
            self.w.mensagem(f"Captura interrompida. Etapa 6, erro {codigo}.")
            self.assertIn("Reinicie o iPhone", self.w.status.text())
        self.w.mensagem("Captura interrompida. Etapa 4, erro -7.")
        self.assertIn("erro -7", self.w.status.text())

    def test_driver_trocado_nao_abre_uma_tela_preta(self):
        with patch("periferic.iphone.driver_trocado", return_value=True), patch("periferic.iphone.disponivel", return_value=True):
            self.w.origem.setCurrentIndex(2)
            self.w.alternar()
        self.w.proc.start.assert_not_called()
        self.assertIsNone(self.w.alvo)
        self.assertIn("driver da Apple", self.w.status.text())


class Reconectar(unittest.TestCase):
    setUp = Proprio.setUp

    def ao_vivo(self, alvo="ios-usb"):
        self.w.alvo = alvo
        self.w.comando = ("AppleCapture.exe", ["usb", "50", "60"])
        self.w.proc.state.return_value = QProcess.NotRunning
        self.w.proc.readAllStandardOutput.return_value = b""
        self.w.mensagem("STATS|1170|2532|60|3|0|0")

    def cair(self, codigo=1):
        self.w.fim(codigo)
        return self.w.religar.isActive()

    def test_queda_reinicia_a_mesma_captura_com_o_volume_atual(self):
        self.ao_vivo()
        self.w.vol.setValue(20)
        self.assertTrue(self.cair())
        self.assertIn("tentativa 1 de 3", self.w.status.text())
        self.assertEqual(self.w.alvo, "ios-usb")
        self.w.religar.stop()
        self.w.reconectar()
        self.w.proc.start.assert_called_once_with("AppleCapture.exe", ["usb", "20", "60"])

    def test_desiste_depois_de_tres_quedas_seguidas(self):
        self.ao_vivo()
        self.assertEqual([self.cair() for _ in range(3)], [True]*3)
        self.w.religar.stop()
        self.assertFalse(self.cair())
        self.assertIsNone(self.w.alvo)

    def test_video_estavel_zera_a_contagem(self):
        self.ao_vivo()
        self.cair()
        self.cair()
        self.w.mensagem("STATS|1170|2532|60|3|0|0")
        self.w.inicio_video -= 61
        self.assertTrue(self.cair())
        self.assertIn("tentativa 1 de 3", self.w.status.text())

    def test_nao_insiste_quando_nao_deve(self):
        def sem_video():
            self.w.proc.readAllStandardOutput.return_value = b""
            self.w.alvo = "ios-usb"
        def desligada(): self.ao_vivo(); self.w.auto.setChecked(False)
        def travado(): self.ao_vivo(); self.w.mensagem("Captura interrompida. Etapa 6, erro -116.")
        def parado(): self.ao_vivo(); self.w.parando = True
        for preparo in (sem_video, desligada, travado, parado):
            with self.subTest(preparo.__name__):
                preparo()
                self.assertFalse(self.cair())
                self.assertIsNone(self.w.alvo)
                self.w.auto.setChecked(True)
        self.ao_vivo()
        self.assertFalse(self.cair(0), "o próprio iPhone encerrou")

    def test_parar_cancela_a_espera(self):
        self.ao_vivo()
        self.cair()
        self.w.parar()
        self.assertFalse(self.w.religar.isActive())
        self.assertIsNone(self.w.alvo)

    def test_receptor_airplay_tambem_volta(self):
        self.ao_vivo("ios-airplay")
        self.assertTrue(self.cair())


class PastaDoCabo(unittest.TestCase):
    def preparar(self, com_auxiliar=True):
        raiz = tempfile.TemporaryDirectory()
        self.addCleanup(raiz.cleanup)
        pasta = Path(raiz.name)
        for nome in (iphone.AUXILIAR.name, "libusb0.dll", "libusb-1.0.dll"):
            (pasta/nome).write_bytes(b"x")
        if com_auxiliar:
            (pasta/"tools"/"_internal").mkdir(parents=True)
            (pasta/"tools"/"iUsbBridge.exe").write_bytes(b"ponte")
            (pasta/"tools"/"_internal"/"base.zip").write_bytes(b"base")
        with patch("periferic.iphone.PASTA", pasta), patch("periferic.iphone.disponivel", return_value=True), \
                patch("periferic.iphone.subprocess.run", return_value=Mock(returncode=0)):
            return pasta, *iphone.preparar(True)

    def test_a_captura_encontra_o_auxiliar_de_orientacao(self):
        """A biblioteca procura tools/iUsbBridge.exe ao lado do adaptador; sem ele, falha a cada 2 segundos."""
        pasta, temp, exe = self.preparar()
        self.assertEqual((exe.parent/"tools"/"iUsbBridge.exe").read_bytes(), b"ponte")
        temp.cleanup()
        self.assertFalse(exe.parent.exists())
        self.assertEqual((pasta/"tools"/"iUsbBridge.exe").read_bytes(), b"ponte")
        self.assertEqual((pasta/"tools"/"_internal"/"base.zip").read_bytes(), b"base")

    def test_sem_o_auxiliar_a_captura_ainda_prepara(self):
        _, temp, exe = self.preparar(com_auxiliar=False)
        self.assertFalse((exe.parent/"tools").exists())
        temp.cleanup()


class Lembrar(unittest.TestCase):
    """Cada mudança é gravada na hora e volta quando o app abre de novo."""
    def setUp(self):
        self.app = QApplication.instance() or QApplication([])
        self.pasta = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.pasta.cleanup)
        for alvo, valor in (("disponivel", True), ("proprio", EXE), ("driver_trocado", False)):
            p = patch(f"periferic.iphone.{alvo}", return_value=valor)
            p.start()
            self.addCleanup(p.stop)

    def abrir(self):
        w = Espelhamento(Mock(modo_simulado=False, _cfg=QSettings(self.pasta.name+"/c.ini", QSettings.IniFormat)))
        self.addCleanup(w.deleteLater)
        return w

    def test_volta_como_estava(self):
        w = self.abrir()
        w.origem.setCurrentIndex(1)
        w.limite_ios.setCurrentText("120")
        w.res_airplay.setCurrentIndex(w.res_airplay.findData(1920))
        w.bitrate.setCurrentIndex(w.bitrate.findData(20))
        w.receptor.setText("Sala")
        w.decoder.setCurrentIndex(1)
        w.separada.setChecked(False)
        w.cheia_ios.setChecked(True)
        w.vol.setValue(35)
        w.cores[1].setValue(120)
        w = self.abrir()
        self.assertEqual(w.origem.currentIndex(), 1)
        self.assertEqual((w.limite_ios.currentText(), w.res_airplay.currentData(), w.bitrate.currentData()), ("120", 1920, 20))
        self.assertEqual((w.receptor.text(), w.decoder.currentIndex(), w.vol.value()), ("Sala", 1, 35))
        self.assertEqual((w.separada.isChecked(), w.cheia_ios.isChecked()), (False, True))
        self.assertEqual([c.value() for c in w.cores], [0, 120, 100, 100])

    def test_cabo_e_airplay_guardam_fps_separados(self):
        w = self.abrir()
        w.origem.setCurrentIndex(1)
        w.limite_ios.setCurrentText("30")
        w.origem.setCurrentIndex(2)
        w.limite_ios.setCurrentText("90")
        w.origem.setCurrentIndex(1)
        self.assertEqual(w.limite_ios.currentText(), "30")
        w = self.abrir()
        self.assertEqual(w.limite_ios.currentText(), "30")
        w.origem.setCurrentIndex(2)
        self.assertEqual(w.limite_ios.currentText(), "90")

    def test_ajuste_do_android_nao_e_desfeito_pelo_modo(self):
        w = self.abrir()
        w.modo.setCurrentText("Qualidade")
        w.taxa.setValue(77)
        w.opcoes["always-on-top"].setChecked(True)
        w = self.abrir()
        self.assertEqual((w.modo.currentText(), w.taxa.value(), w.opcoes["always-on-top"].isChecked()), ("Qualidade", 77, True))

    def test_restaurar_cores_tambem_e_gravado(self):
        w = self.abrir()
        w.cores[2].setValue(150)
        w.restaurar_cores()
        self.assertEqual([c.value() for c in self.abrir().cores], [0, 100, 100, 100])

    def test_valor_estragado_nao_impede_abrir(self):
        w = self.abrir()
        w.j._cfg.setValue("espelhamento/vol", "abc")
        w.j._cfg.setValue("espelhamento/origem", "9")
        w.j._cfg.sync()
        w = self.abrir()
        self.assertEqual((w.vol.value(), w.origem.currentIndex()), (100, 0))


if __name__ == "__main__":
    unittest.main()
