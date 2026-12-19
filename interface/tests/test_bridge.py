"""Verificação local sem instalar o Bridge."""
import unittest
from unittest.mock import patch
from contrato import ErroDispositivo, EstadoBridge
from periferic.bridge import consultar


class ConsultaBridge(unittest.TestCase):
    @patch("periferic.bridge.HTTPConnection")
    def test_consulta_local(self, http):
        conexao = http.return_value
        resposta = conexao.getresponse.return_value
        resposta.status = 200
        resposta.read.return_value = b'{"version":"1.2.3","batteryThresholdPercent":15}'
        self.assertEqual(consultar(),EstadoBridge("1.2.3",15))
        http.assert_called_once_with("127.0.0.1",17846,timeout=1)
        conexao.request.assert_called_once_with("GET","/v1/status",headers={"Accept":"application/json"})
        conexao.close.assert_called_once()

    @patch("periferic.bridge.HTTPConnection")
    def test_status_invalido(self, http):
        resposta = http.return_value.getresponse.return_value
        for status, dados in [(302,b"{}"),(200,b"not json"),(200,b'{"version":"1","batteryThresholdPercent":101}')]:
            resposta.status = status
            resposta.read.return_value = dados
            with self.assertRaises(ErroDispositivo):
                consultar()

    @patch("periferic.bridge.HTTPConnection")
    def test_ausente(self, http):
        http.return_value.request.side_effect = TimeoutError
        with self.assertRaises(ErroDispositivo):
            consultar()
        http.return_value.close.assert_called_once()
