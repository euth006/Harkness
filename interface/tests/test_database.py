import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from contrato import EstadoDispositivo, InfoDispositivo
from periferic import base, conexoes, diagnostico
from periferic.drivers import headsets


class Biblioteca(unittest.TestCase):
    def setUp(self):
        pasta = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(base, "PASTA", Path(pasta)))
        self.enterContext(patch.object(base, "ATIVA", None))
        self.original = base.obter()
        self.v = self.original["versao"] + 1
        self.dados = json.dumps(dict(self.original, versao=self.v)).encode()
        self.digest = "sha256:" + hashlib.sha256(self.dados).hexdigest()

    def test_atualizar_e_reverter(self):
        tag = f"db-v{self.v}"
        url = f"https://github.com/a/b/releases/download/{tag}/dispositivos_db.json"
        asset = dict(browser_download_url=url, digest=self.digest,
                     size=len(self.dados), state="uploaded")
        lista = json.dumps([dict(tag_name=tag, assets=[asset])])
        with patch.object(base,"origem",return_value=("a/b",)), patch.object(
                base,"baixar",side_effect=[lista,self.dados]):
            base.atualizar()
        base.ATIVA = None
        self.assertEqual(base.obter()["versao"], self.v)
        base.reverter()
        self.assertEqual(base.obter(), self.original)

    def test_corrupcao(self):
        with self.assertRaises(ValueError):
            base.instalar(self.dados, "sha256:0", self.v)
        with self.assertRaises(ValueError):
            base.validar(json.dumps(dict(self.original, schema=999)))
        base.instalar(self.dados, self.digest, self.v)
        (base.PASTA/"ativa").write_bytes(b"erro")
        base.ATIVA = None
        self.assertEqual(base.obter(),self.original)

    def test_ilustracoes(self):
        from PySide6.QtWidgets import QApplication
        from ui.imagens import ilustracao
        app = QApplication.instance() or QApplication([])
        for chave, item in self.original["dispositivos"].items():
            if item["imagem"]:
                self.assertFalse(ilustracao(chave, self.original["versao"]).isNull(), chave)
        ilustracao.cache_clear()

    def test_headsets_que_o_libratbag_chama_de_mouse(self):
        from periferic import ligacao
        from periferic.backend import BackendHid
        d = self.original["dispositivos"]
        self.assertFalse([p for p, x in d.items() if "headset" in x["modelo"].casefold() and x["tipo"] != "headset"])
        for pid, nome in (("046d:0a89", "G635 Gaming Headset"), ("046d:0ab5", "G733 Gaming Headset"),
                          ("046d:0afe", "G733 Gaming Headset"), ("046d:0a89", "")):
            with self.subTest(pid=pid, nome=nome):
                self.assertEqual(d[pid]["tipo"], "headset")
                # O driver Logitech só conversa com mouses e teclados.
                self.assertIsNone(ligacao.driver_do_cadastro(pid, d[pid]))
                hid = Mock()
                hid.enumerate.return_value = [dict(vendor_id=0x046d, product_id=int(pid[5:], 16), bus_type=1,
                    path=b"teste", usage_page=0xff43, usage=0x202, product_string=nome)]
                info = BackendHid(hid).listar()[0]
                self.assertEqual((info.tipo, info.conflitos), ("headset", ()))

    def test_perfis(self):
        a, b = [InfoDispositivo(str(n),"A","Modelo","mouse",1,n,False) for n in (1,2)]
        rotas = {i.id: ("", [{"serial_number":"AB92736"}]) for i in (a,b)}
        memoria = {}
        conexoes.perfis([a],rotas,memoria)
        conexoes.perfis([b],rotas,memoria)
        self.assertEqual(a.perfil_id,b.perfil_id)
        conexoes.perfis([a,b],rotas,memoria)
        self.assertNotEqual(a.perfil_id,b.perfil_id)

    def test_bluetooth_nao_aciona_driver_usb(self):
        from periferic.backend import BackendHid
        hid = Mock()
        hid.enumerate.return_value = [dict(vendor_id=0x046d, product_id=0xc084,
            bus_type=2, path=b"teste", usage_page=1, usage=2, product_string="G203")]
        info = BackendHid(hid).listar()[0]
        self.assertTrue(info.conflitos)
        self.assertEqual(info.conexao.value, "bluetooth")
        self.assertEqual(info.driver, "HarknessU")
        hid.device.assert_not_called()

    def test_diagnostico(self):
        info = InfoDispositivo("046d:c084","Logitech","G203","teclado",0x46d,0xc084,False)
        r = diagnostico.analisar(info,itens=[{"path":b"privado"}]*2,simulado=True)
        self.assertEqual(r["interfaces_repetidas"],1)
        self.assertNotIn("privado",str(r))
        self.assertTrue(r["achados"])


class Headset(unittest.TestCase):
    def consultar(self, pid, *respostas, confirma=len):
        hid = Mock()
        dev = hid.device.return_value
        dev.write.side_effect = confirma
        dev.read.side_effect = respostas
        estado = EstadoDispositivo(pid)
        try:
            with patch.object(headsets,"sleep"):
                headsets.consultar(hid,pid,b"teste",estado)
        finally:
            dev.close.assert_called_once()
        return estado

    def test_rota(self):
        i = dict(path=b"a",usage_page=0xff43,usage=0x202,
                 product_string="Arctis 7",interface_number=5)
        self.assertEqual(headsets.canal("1038:1260",[i]),b"a")
        for outro in (dict(i,usage=1),dict(i,product_string="Arctis 7P"),dict(i,bus_type=2)):
            self.assertIsNone(headsets.canal("1038:1260",[outro]))
        self.assertIsNone(headsets.canal("1038:1260",[i,dict(i,path=b"b")]))
        self.assertIsNone(headsets.canal("1038:0000",[i]))

    def test_arctis(self):
        self.assertEqual(self.consultar("1038:1260",[6,24,75]+[0]*5).bateria_percent,75)
        for r in ([6,24],[6,24,255]+[0]*5):
            with self.assertRaises(OSError):
                self.consultar("1038:1260",r)

    def test_windows_confirma_o_tamanho_do_canal(self):
        """Medido no Windows 11: um pacote de 2 bytes em um canal de 32 é confirmado como 32."""
        r = [6,24,75]+[0]*5
        self.assertEqual(self.consultar("1038:1260",r,confirma=lambda p: 32).bateria_percent,75)
        self.assertEqual(self.consultar("3142:00c3",[85,101,40,1],confirma=lambda p: 65).bateria_percent,40)
        for recusado in (-1,0,1):
            with self.assertRaises(OSError):
                self.consultar("1038:1260",r,confirma=lambda p: recusado)

    def test_cloud(self):
        nivel = [6,255,187,2,0,14,16,58]+[0]*12
        carga = [6,255,187,3,1]+[0]*15
        e = self.consultar("03f0:0696",nivel,carga)
        self.assertEqual((e.bateria_percent,e.bateria_mv),(58,3600))
        with self.assertRaises(OSError):
            self.consultar("03f0:0696",carga)

    def test_ht6(self):
        self.assertFalse(self.consultar("3142:00c3",[85,10,0,0]).online)
        self.assertEqual(self.consultar("3142:00c3",[85,101,0,1]).bateria_percent,0)
