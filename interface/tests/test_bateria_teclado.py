import unittest
from unittest.mock import patch, Mock
from contrato import Conexao, EstadoDispositivo, EstadoBateria
from periferic.backend import BackendHid
from periferic.cli import teclados, diagnosticar_usb
from periferic.inventario import generico, VID_PID_BT
from periferic.drivers import teclado
from periferic.diagnostico_dongle import observar
from test_hid import HidFalso


class Teclados(unittest.TestCase):
    def test_observacao_dongle(self):
        hid = Mock()
        alvo = dict(path=b"HID#VID_25A7&PID_FA70&MI_01&Col02#abc",usage_page=0xff01,usage=0)
        hid.enumerate.return_value = [dict(alvo,usage_page=1,usage=6)]
        self.assertIn("erro", observar(hid))
        hid.device.assert_not_called()
        hid.enumerate.return_value.append(alvo)
        canal = hid.device.return_value
        canal.read.side_effect = [[], [], [1]*8]
        with patch("periferic.diagnostico_dongle.monotonic",
                   side_effect=[0,0,5,5,5,10,10,10,11,20]), patch("builtins.print"):
            r = observar(hid)
        self.assertEqual(r["total"], 1)
        self.assertEqual(r["fases"][2]["amostras"], [[1,"0101010101010101"]])
        canal.close.assert_called_once()
        canal.write.assert_not_called()
        canal.send_feature_report.assert_not_called()

    def test_relatorio_curto_somente_id_declarado(self):
        api = Mock()
        def listar(tipo, campos, n, dados):
            campos[0].relatorio = 6
            return 0x110000
        def obter(h, buf, tamanho):
            self.assertEqual((buf[0], tamanho), (6, 8))
            buf[1] = 100
            return True
        api.HidP_GetValueCaps.side_effect = listar
        api.HidD_GetFeature.side_effect = obter
        caps = [2,0xff02,0,0,8] + [0]*27
        caps[30] = 1
        ler = teclado.bateria_windows.relatorio_curto
        self.assertIsNone(ler(api,1,None,caps,"1234:5678"))
        self.assertEqual(ler(api,1,None,caps,"25a7:fa70"),
                         {"id":6, "dados_hex":"0664000000000000"})
        caps[4] = 505
        self.assertIsNone(ler(api,1,None,caps,"25a7:fa70"))
        api.HidD_GetFeature.assert_called_once()
        api.HidD_SetFeature.assert_not_called()

    def test_diagnostico_sem_serial(self):
        itens = [{"path":br"\\?\HID#VID_1111&PID_2222&MI_01&Col08#SEGREDO#abc"}]
        with patch.object(teclado,"interfaces_hid",return_value=[]), \
                patch.object(teclado.bateria_windows,"padrao",side_effect=PermissionError(13,"SEGREDO")):
            self.assertEqual(diagnosticar_usb("1111:2222",itens),
                             [{"interface":"mi_01/col08","erro":"Windows 13"}])

    def test_diagnostico_falha_de_leitura(self):
        api = Mock()
        def caps(tipo, pag, link, uso, item, n, dados):
            item._obj.maximo = 100
            return 0x110000 if pag == 6 else 0xc0110004
        api.HidP_GetSpecificValueCaps.side_effect = caps
        api.HidD_GetFeature.return_value = False
        info = dict(campos_bateria=[],consultas={})
        self.assertIsNone(teclado.bateria_windows.ler_nivel(api,1,None,[0,0,0,0,8],info))
        self.assertEqual(info["campos_bateria"][0]["resultado"],"falha ao obter relatorio")
        self.assertEqual(info["consultas"],{"2/0085:0066":"c0110004"})

    def test_interfaces_do_mesmo_dispositivo(self):
        base = r"\\?\hid#vid_1111&pid_2222&mi_01&col"
        itens = [dict(raw_path=base+"01",container_id="a")]
        with patch.object(teclado,"interfaces_hid",return_value=[base+"01",base+"02",base+"03"]), \
                patch.object(teclado.conexoes,"recipiente",side_effect=lambda p:"a" if p.endswith("02") else "b"):
            self.assertEqual(teclado.colecoes_usb("1111:2222",itens),
                             [*itens, {"raw_path":base+"02"}])
            itens.append(dict(raw_path=base+"04",container_id="b"))
            self.assertEqual(teclado.colecoes_usb("1111:2222",itens),itens)

    def test_relatorios_bateria(self):
        for pagina, uso, valor, esperado in [(0x85,0x66,76,76),(0x85,0x66,255,None),
                                              (6,0x20,128,50),(6,0x20,0,0),(0xff02,2,77,None)]:
            api = Mock()
            def caps(tipo, pag, link, campo, item, n, dados):
                if (pag,campo) != (pagina,uso):
                    return 0
                item._obj.maximo = 255
                item._obj.relatorio = 5
                return 0x110000
            def ler(tipo, pag, link, campo, saida, dados, buf, tam):
                self.assertEqual(buf[0],5)
                saida._obj.value = valor
                return 0x110000
            api.HidP_GetSpecificValueCaps.side_effect = caps
            api.HidP_GetUsageValue.side_effect = ler
            for tam in ([0,0,8,0,0],[0,0,0,0,8]):
                self.assertEqual(teclado.bateria_windows.ler_nivel(api,1,None,tam),esperado)
            if pagina == 0xff02:
                api.HidD_GetFeature.assert_not_called()
                api.HidD_GetInputReport.assert_not_called()

    def test_identificadores_bluetooth(self):
        for prefixo in ("02", "0002"):
            match = VID_PID_BT.search(f"Dev_VID&{prefixo}000e_PID&3412_REV&6701")
            self.assertEqual(match.groups(), ("000e", "3412"))
        self.assertIsNone(VID_PID_BT.search("VID&02000_PID&3412"))

    def test_teclado_ble_raw_input(self):
        h = HidFalso()
        h.enumerate = lambda: []
        b = BackendHid(h)
        b.inventario_windows = True
        raw = dict(vendor_id=14, product_id=0x3412, usage_page=1, usage=6,
                   bus_type=2, raw_path="abc")
        with patch("periferic.backend.raw_input", return_value=[raw]), \
                patch("periferic.inventario.produto_windows", return_value="Modelo BLE"), \
                patch.object(teclado, "bluetooth", return_value=None), \
                patch.object(teclado.bateria_windows, "propriedade", return_value=73):
            item, = teclados(b)
        self.assertEqual(item["nome"], "Modelo BLE")
        self.assertEqual(item["conexao"], Conexao.BLUETOOTH)
        self.assertEqual(item["bateria_percent"], 73)
        self.assertEqual(item["fonte_bateria"], "Windows")
        self.assertFalse(h.envios)

    def test_nome_usb_sem_hidapi(self):
        h = HidFalso()
        h.enumerate = lambda: []
        b = BackendHid(h)
        b.inventario_windows = True
        for nome, conexao in [("Modelo 68", Conexao.COM_FIO),
                              ("2.4G Receiver", Conexao.SEM_FIO)]:
            raw = dict(vendor_id=1, product_id=2, usage_page=1, usage=6, raw_path="abc")
            with patch("periferic.backend.raw_input", return_value=[raw]), \
                    patch("periferic.inventario.produto_windows", return_value=nome):
                info, = b.listar(rapido=True)
            self.assertEqual((info.nome, info.tipo, info.conexao), (nome, "teclado", conexao))
        self.assertFalse(h.envios)

    def test_composto(self):
        for principal, auxiliar, tipo in [(6, 2, "teclado"), (2, 6, "mouse")]:
            itens = [dict(usage_page=1, usage=principal, raw_path="HID#VID_1234&MI_00#abc"),
                     dict(usage_page=1, usage=auxiliar, path=b"hid#vid_1234&mi_01&col08#abc")]
            self.assertEqual(generico("1234:1234", itens).tipo, tipo)
            itens[0]["product_string"] = "Gaming Mouse"
            self.assertEqual(generico("1234:1234", itens).tipo, "mouse")

    def test_exportar_teclados(self):
        h = HidFalso()
        h.enumerate = lambda: [dict(vendor_id=17, product_id=pid, usage_page=1,
                                    usage=uso, path=str(pid).encode(), interface_number=mi)
                               for pid, uso, mi in [(11,6,0),(11,2,1),(12,6,0),(13,2,0)]]
        b = BackendHid(h)
        b.inventario_windows = True
        with patch("periferic.backend.raw_input", return_value=[]), \
                patch.object(teclado.bateria_windows, "propriedade", return_value=None), \
                patch.object(teclado.bateria_windows, "padrao", side_effect=lambda p: 0 if p=="11" else None):
            dados = teclados(b)
        self.assertEqual({d["id"]:d["bateria_percent"] for d in dados},
                         {"0011:000b":0, "0011:000c":None})
        self.assertFalse(h.envios)

    def test_generico(self):
        h = HidFalso()
        h.enumerate = lambda: [dict(vendor_id=17,product_id=33,usage_page=1,usage=6,
                                    path=b"abc",bus_type=1)]
        b = BackendHid(h)
        b.inventario_windows = True
        with patch("periferic.backend.raw_input",return_value=[]):
            info, = b.listar(rapido=True)
        self.assertTrue(info.suportado)
        with patch.object(teclado.bateria_windows,"propriedade",return_value=None), \
                patch.object(teclado.bateria_windows,"padrao",return_value=0):
            e = b.estado(info.id)
        self.assertEqual(e.bateria_percent,0)
        self.assertEqual(e.bateria_estado,EstadoBateria.DESCONHECIDO)
        self.assertIn("HID",e.fonte_bateria)
        self.assertFalse(h.envios)

    def test_gatt(self):
        servico = teclado.Servico()
        campo = teclado.Caracteristica()
        servico.uuid.curto = campo.uuid.curto = campo.flags[1] = 1
        servico.uuid.valor[0] = 0x180f
        campo.uuid.valor[0] = 0x2a19
        api = Mock()
        def ler(h, c, tamanho, buf, n, flags):
            buf[0], buf[1] = 1, nivel
            n._obj.value = 5
            return 0
        api.BluetoothGATTGetCharacteristicValue.side_effect = ler
        for nivel in (0,72,100,255):
            with patch.object(teclado,"listar",side_effect=[[servico],[campo]]):
                self.assertEqual(teclado.ler_gatt(api,1), nivel if nivel <= 100 else None)

    def test_bluetooth(self):
        e = EstadoDispositivo("bt",conexao=Conexao.BLUETOOTH)
        with patch.object(teclado,"bluetooth",return_value=78), \
                patch.object(teclado.bateria_windows,"consultar") as fallback:
            teclado.consultar("bt",[],e)
            fallback.assert_not_called()
        self.assertEqual(e.bateria_percent,78)

    def test_gb68_sem_leitura(self):
        e = EstadoDispositivo("25a7:fa70",conexao=Conexao.SEM_FIO)
        with patch.object(teclado,"bluetooth") as bt:
            teclado.consultar(e.id,[],e)
            bt.assert_not_called()
        self.assertIsNone(e.bateria_percent)
        self.assertIn("Compx",e.avisos[-1])
