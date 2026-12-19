import json
import unittest
from io import BytesIO
from unittest.mock import patch
from periferic import atualizacao as a


class Atualizacoes(unittest.TestCase):
    def consultar(self, **campos):
        dados = dict(tag_name="v1.0.10", assets=[dict(state="uploaded",
            browser_download_url="https://github.com/teste/OpenPeriferic/releases/download/v1.0.10/OpenPeriferic-Setup.exe")])
        dados.update(campos)
        with patch.object(a, "urlopen", return_value=BytesIO(json.dumps(dados).encode())):
            return a.consultar("teste/OpenPeriferic", "1.0.9")

    def test_nova(self):
        self.assertEqual(self.consultar()[0],"1.0.10")

    def test_ignorar(self):
        for tag in ("v1.0.9", "v1.0.1"):
            self.assertIsNone(self.consultar(tag_name=tag))
        self.assertIsNone(self.consultar(prerelease=True))
        self.assertIsNone(self.consultar(draft=True))

    def test_origem(self):
        with self.assertRaises(ValueError):
            self.consultar(assets=[dict(state="uploaded",browser_download_url="https://example.org/x.exe")])

    def test_offline(self):
        with patch.object(a, "origem", return_value=("teste/OpenPeriferic","1.0.1")), patch.object(a, "urlopen",side_effect=TimeoutError):
            self.assertIsNone(a.verificar()[0])
