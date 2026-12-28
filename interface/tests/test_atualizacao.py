import json
import unittest
from io import BytesIO
from unittest.mock import patch
from periferic import atualizacao as a


class Atualizacoes(unittest.TestCase):
    def consultar(self, **campos):
        dados = dict(tag_name="v1.0.10-beta", prerelease=True, assets=[dict(state="uploaded",
            browser_download_url="https://github.com/teste/OpenPeriferic/releases/download/v1.0.10-beta/OpenPeriferic-Setup.exe")])
        dados.update(campos)
        with patch.object(a, "urlopen", return_value=BytesIO(json.dumps([dados]).encode())):
            return a.consultar("teste/OpenPeriferic", "1.0.9")

    def test_nova(self):
        self.assertEqual(self.consultar()[0],"1.0.10")

    def test_ignorar(self):
        for tag in ("v1.0.9-beta", "v1.0.1-beta", "v1.0.11"):
            self.assertIsNone(self.consultar(tag_name=tag))
        self.assertIsNone(self.consultar(prerelease=False))
        self.assertIsNone(self.consultar(draft=True))

    def test_origem(self):
        with self.assertRaises(ValueError):
            self.consultar(assets=[dict(state="uploaded",browser_download_url="https://example.org/x.exe")])

    def test_nome_antigo_do_repositorio(self):
        # O repositório mudou de nome, e o GitHub passa a informar os arquivos no endereço novo.
        with a.tempfile.TemporaryDirectory() as pasta, patch.object(a, "__file__", str(a.Path(pasta)/"atualizacao.py")):
            for gravado in "euth006/OpenPeriferic", "euth006/Harkness":
                (a.Path(pasta)/"versao.json").write_text(json.dumps(dict(versao="1.0.9", repositorio=gravado)))
                self.assertEqual(a.origem(), ("euth006/Harkness", "1.0.9"))
            (a.Path(pasta)/"versao.json").unlink()
            self.assertEqual(a.origem()[0], "euth006/Harkness")

    def test_offline(self):
        with patch.object(a, "origem", return_value=("teste/OpenPeriferic","1.0.1")), patch.object(a, "urlopen",side_effect=TimeoutError):
            self.assertIsNone(a.verificar()[0])

class Instalacao(unittest.TestCase):
    def setUp(self):
        import hashlib
        self.arquivo = b"teste"
        self.pacote = a.Pacote("1.0.2","https://github.com/teste",5,
                               "sha256:"+hashlib.sha256(self.arquivo).hexdigest())

    def test_rejeitar_adulterado(self):
        for dados in (b"test", b"abcde", b"testes"):
            with patch.object(a, "destino", return_value=a.Path("teste")), patch.object(
                    a,"urlopen",return_value=BytesIO(dados)), patch.object(a.subprocess,"Popen") as executar:
                with self.assertRaises(ValueError):
                    a.instalar(self.pacote,lambda *_:None)
                executar.assert_not_called()

    def test_conclusao(self):
        with a.tempfile.TemporaryDirectory() as raiz, patch.object(a,"destino",return_value=a.Path(raiz)), patch.object(
                a,"urlopen",return_value=BytesIO(self.arquivo)), patch.object(a.subprocess,"Popen") as executar:
            executar.return_value.__enter__.return_value.wait.return_value = 0
            pasta = a.Path(raiz)/"versoes"/"1.0.2"
            meta = pasta/"_internal"/"periferic"/"versao.json"
            meta.parent.mkdir(parents=True)
            meta.write_text(json.dumps(dict(versao="1.0.2",repositorio="euth006/OpenPeriferic")))
            exe = pasta/"OpenPeriferic.exe"
            exe.touch()
            fases = []
            self.assertEqual(a.instalar(self.pacote,lambda *x:fases.append(x)),exe)
            self.assertIn("/NORESTART",executar.call_args.args[0])
            self.assertIn("/VERYSILENT",executar.call_args.args[0])
            self.assertEqual(fases[0][1],100)
            # Com o iniciador na raiz, é ele que abre a versão nova e volta se ela falhar.
            (a.Path(raiz)/"Harkness.exe").touch()
            with patch.object(a,"urlopen",return_value=BytesIO(self.arquivo)):
                self.assertEqual(a.instalar(self.pacote,lambda *_:None),a.Path(raiz)/"Harkness.exe")

    def test_painel_manual(self):
        import os
        os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
        from PySide6.QtWidgets import QApplication, QWidget, QPushButton
        from unittest.mock import Mock
        from ui.atualizacao import Atualizacao
        app = QApplication.instance() or QApplication([])
        j = QWidget()
        j.atualizacoes = QPushButton()
        j.executar = Mock()
        j.sair = Mock()
        painel = Atualizacao(j)
        app.processEvents()
        j.executar.assert_not_called()
        painel.consultar()
        painel.resultado((self.pacote,"Disponível"))
        painel.acao.click()
        self.assertTrue(painel.instalando)
        painel.concluida((a.Path("OpenPeriferic.exe"),""))
        self.assertEqual(painel.barra.value(),100)
        painel.fechar.click()
        j.sair.assert_not_called()
        painel.consultar()
        with patch("ui.atualizacao.subprocess.Popen") as iniciar:
            painel.acao.click()
            iniciar.assert_called_once()
            self.assertIn("--aguardar-reinicio", iniciar.call_args.args[0])
            j.sair.assert_called_once()
        j.deleteLater()

    def test_versao_recusada_nao_e_oferecida_sozinha(self):
        import os
        os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
        from PySide6.QtWidgets import QApplication, QWidget
        from unittest.mock import Mock
        from ui.atualizacao import Atualizacao
        app = QApplication.instance() or QApplication([])
        j = QWidget()
        j.executar = Mock()
        with patch("ui.atualizacao.edicao",return_value="Beta 1.0.1"):
            painel = Atualizacao(j)
        with patch("ui.atualizacao.recusada",return_value=self.pacote.versao):
            painel.periodica.timeout.emit()
            painel.resultado((self.pacote,"Disponível"))
            self.assertIsNone(painel.pacote)
            painel.consultar()  # Quem procura por conta própria ainda pode tentar de novo.
            painel.resultado((self.pacote,"Disponível"))
            self.assertIs(painel.pacote,self.pacote)
        painel.parar()
        j.deleteLater()

    def test_beta_periodica(self):
        import os
        os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
        from PySide6.QtWidgets import QApplication, QWidget
        from unittest.mock import Mock
        from ui.atualizacao import Atualizacao
        app = QApplication.instance() or QApplication([])
        j = QWidget()
        j.executar = Mock()
        with patch("ui.atualizacao.edicao",return_value="Beta 1.0.1"):
            painel = Atualizacao(j)
        self.assertTrue(painel.inicio.isActive())
        self.assertEqual(painel.periodica.interval(),1800000)
        painel.inicio.timeout.emit()
        painel.periodica.timeout.emit()
        j.executar.assert_called_once()
        painel.resultado((None,"Sem conexão"))
        self.assertFalse(painel.caixa.isVisible())
        for versao, visivel in [("1.0.2", True), ("1.0.2", False), ("1.0.3", True)]:
            painel.periodica.timeout.emit()
            painel.resultado((self.pacote._replace(versao=versao),"Atualização disponível"))
            self.assertEqual(painel.caixa.isVisible(),visivel)
            painel.fechar.click()
        painel.parar()
        self.assertFalse(painel.periodica.isActive())
        j.deleteLater()
