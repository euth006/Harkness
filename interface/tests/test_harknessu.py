import unittest
from unittest.mock import Mock, patch

from contrato import Conexao, EstadoBateria, EstadoDispositivo, InfoDispositivo
from periferic.backend import BackendHid
from periferic.cli import baterias
from periferic.drivers import harknessu, teclado


class Multimarcas(unittest.TestCase):
    def test_identificacao_e_leitura(self):
        casos = [(0x1532, "BlackWidow V4", "teclado"), (0x1038, "Arctis Nova 7", "headset"),
                 (0x1b1c, "K70 RGB", "teclado"), (0x046d, "MX Master 3", "mouse"),
                 (0x3434, "Keychron K2 Pro", "teclado"), (0x045e, "Microsoft Mouse", "mouse")]
        hid = Mock()
        hid.enumerate.return_value = [
            dict(vendor_id=vid, product_id=1, usage_page=1, usage=uso, path=f"{vid}-{uso}".encode(),
                 bus_type=1, product_string=nome, interface_number=int(uso == 6))
            for vid, nome, _ in casos for uso in (2,6)]
        backend = BackendHid(hid)
        backend.inventario_windows = True
        eventos = []
        backend.assinar_eventos(eventos.append)
        with patch("periferic.backend.raw_input", return_value=[]), \
                patch.object(teclado, "interfaces_hid", return_value=[]), \
                patch.object(teclado.bateria_windows, "propriedade", return_value=0):
            dados = baterias(backend)
            baterias(backend)
        self.assertEqual({(i["nome"],i["tipo"]) for i in dados}, {(n,t) for _,n,t in casos})
        self.assertTrue(all(i["bateria_percent"] == 0 for i in dados))
        self.assertEqual(len(eventos),len(casos))
        hid.device.assert_not_called()

    def test_gatt_headset_mouse(self):
        for tipo in ("mouse", "headset"):
            info = InfoDispositivo("1038:0001","SteelSeries","Teste",tipo,0x1038,1,True)
            e = EstadoDispositivo(info.id, conexao=Conexao.BLUETOOTH)
            with patch.object(teclado,"bluetooth",return_value=85):
                harknessu.consultar(Mock(), info, [], e)
            self.assertEqual(e.bateria_percent,85)
            self.assertIn("GATT", e.fonte_bateria)

    def simular(self, respostas, vid=0x046d, nome="MX Keys"):
        hid = Mock()
        dev = hid.device.return_value
        dev.write.return_value = 20
        def ler(*args):
            cab = dev.write.call_args.args[0][:4]
            return (bytes([17,0])+cab[2:]+respostas.pop(0)).ljust(20,bytes(1)) if respostas else []
        dev.read.side_effect = ler
        info = InfoDispositivo("teste","",nome,"teclado",vid,1,True,Conexao.BLUETOOTH)
        estado = EstadoDispositivo(info.id,conexao=info.conexao)
        itens = [dict(path=b"canal",usage_page=0xff43,usage=0x0202)]
        with patch.object(teclado,"consultar_padrao",side_effect=lambda *a: estado.avisos.append("Sem leitura")):
            harknessu.consultar(hid,info,itens,estado)
        return estado, dev

    def test_hidpp(self):
        e, dev = self.simular([bytes([8]),bytes([0,2]),bytes([76,0,1])])
        self.assertEqual((e.bateria_percent,e.bateria_estado),(76,EstadoBateria.CARREGANDO))
        self.assertFalse(e.avisos)
        self.assertEqual([c.args[0][2] for c in dev.write.call_args_list][:3],[0,8,8])
        dev.close.assert_called_once()
        e,_ = self.simular([bytes([0]),bytes([7]),bytes([39,0,0])])
        self.assertEqual(e.bateria_percent,39)
        self.assertIn("1000",e.fonte_bateria)

    def test_sem_porcentagem_ou_timeout(self):
        for respostas in ([],[bytes([8]),bytes([0,0]),bytes([0])],
                          [bytes([0]),bytes([7]),bytes([255,0,0])]):
            e,dev = self.simular(respostas)
            self.assertIsNone(e.bateria_percent)
            self.assertNotIn("bateria",e.capacidades)
            dev.close.assert_called_once()

    def test_nao_sonda_outras_marcas_ou_receptores(self):
        for vid,nome in [(0x1532,"MX Keys"),(0x046d,"Unifying Receiver")]:
            e,dev = self.simular([],vid,nome)
            dev.open_path.assert_not_called()
            self.assertIsNone(e.bateria_percent)
