import unittest
from concurrent.futures import ThreadPoolExecutor
from time import sleep
from unittest.mock import patch
from types import SimpleNamespace
from test_hid import HidFalso
from contrato import EstadoBateria, EstadoDispositivo, ErroDispositivo
from periferic.backend import BackendHid
from periferic.hid_io import Canal

MOUSE = "25a7:fa7e"
ATK = "373b:11cb"


def resposta(cmd, *dados, rid=9):
    b = bytes([rid, cmd, 0, 0, 0, len(dados), *dados]).ljust(16, b"\0")
    return b + bytes([(85 - sum(b)) % 256])


INICIO = [resposta(3, 1), resposta(1, 70, 145, 7, 87)]
BATERIA = bytes.fromhex("09 04 00 00 00 02 07 01 00 00 00 00 00 00 00 00 3e")


class TestesBackend(unittest.TestCase):
    def test_catalogo(self):
        b = BackendHid(HidFalso())
        self.assertEqual([(i.id, i.suportado) for i in b.listar()],
                         [(MOUSE, True), (ATK, True), ("25a7:fa70", False)])
        with self.assertRaises(ErroDispositivo):
            b.estado("25a7:fa70")

    def test_redragon(self):
        h = HidFalso(INICIO + [BATERIA])
        e = BackendHid(h).estado(MOUSE)
        self.assertEqual((e.bateria_percent, e.bateria_estado), (70, EstadoBateria.CARREGANDO))
        self.assertEqual([b[1] for _,_,b in h.envios], [3,1,2,4])
        self.assertTrue(all((tipo, path) == ("feature",0xff02) for tipo,path,_ in h.envios))
        self.assertFalse(h.abertos)

    def test_capturas(self):
        for n, fim in [(5,"04 e2 00 00 00 00 00 00 00 51"),(4,"03 e2 00 00 00 00 00 00 00 52")]:
            captura = bytes.fromhex("09 0a 00 00 00 0a 01 " + fim)
            b = BackendHid(HidFalso(INICIO + [captura, BATERIA]))
            eventos = []
            b.assinar_eventos(eventos.append)
            self.assertEqual(b.estado(MOUSE).estagio_ativo, n)
            self.assertEqual(eventos[0].dados, {"estagio": n})

    def test_dormindo(self):
        h = HidFalso([resposta(3,0)])
        e = BackendHid(h).estado(MOUSE)
        self.assertFalse(e.online)
        self.assertEqual(len(h.envios),1)
        self.assertIsNone(e.bateria_percent)

    def test_sem_resposta(self):
        h = HidFalso()
        e = BackendHid(h).estado(MOUSE)
        self.assertFalse(e.online)
        self.assertEqual(e.bateria_estado, EstadoBateria.DESCONHECIDO)
        self.assertFalse(h.abertos)

    def test_handshake_divergente(self):
        h = HidFalso([resposta(3,1),resposta(1,1,2,3,4),BATERIA])
        BackendHid(h).estado(MOUSE)
        self.assertEqual([b[1] for _,_,b in h.envios], [3,1,4])

    def test_atk(self):
        h = HidFalso([resposta(4,42,1,15,53,rid=8)])
        e = BackendHid(h).estado(ATK)
        self.assertEqual((e.bateria_percent,e.bateria_mv,e.dpi),(42,3893,None))
        self.assertEqual(h.envios[0][:2],("output",0xff02))
        self.assertEqual(len(h.envios),1)

    def test_atk_invalido(self):
        for p in [resposta(4,1,0,rid=8), resposta(4,101,0,0,0,rid=8), BATERIA]:
            self.assertIsNone(BackendHid(HidFalso([p])).estado(ATK).bateria_percent)

    def test_bloqueia_escrita(self):
        h = HidFalso()
        b = BackendHid(h)
        for fn in [b.definir_dpi,b.definir_estagio_ativo,b.definir_polling]:
            with self.assertRaises(ErroDispositivo):
                fn(MOUSE,1)
        self.assertFalse(h.envios)

    def test_serializacao(self):
        h = HidFalso([resposta(4,20,0,15,10,rid=8)]*4)
        b = BackendHid(h)
        original = Canal.trocar
        def trocar(canal,*args):
            sleep(.01)
            self.assertEqual(len(h.abertos),1)
            return original(canal,*args)
        with patch.object(Canal,"trocar",trocar), ThreadPoolExecutor(4) as pool:
            self.assertTrue(all(e.online for e in pool.map(b.estado,[ATK]*4)))
        b.fechar()
        with self.assertRaises(ErroDispositivo):
            b.listar()

    def test_alertas(self):
        from ui.janela import Janela
        e = EstadoDispositivo(MOUSE, bateria_percent=15)
        mensagens = []
        from unittest.mock import patch
        self.enterContext(patch("ui.notificacoes.popup_harkness", side_effect=lambda *a: mensagens.append(a)))
        tela = SimpleNamespace(avisos_ligados=True, limite=20, _avisados=set(),
                               infos=BackendHid(HidFalso()).listar(), estados={MOUSE:e},
                               bandeja=SimpleNamespace(showMessage=lambda *args: mensagens.append(args)),
                               aviso=lambda *args,**kwargs: None)
        for estado, total in [(EstadoBateria.DESCONHECIDO,0),(EstadoBateria.CARREGANDO,0),
                              (EstadoBateria.DESCARREGANDO,1),(EstadoBateria.DESCARREGANDO,1),
                              (EstadoBateria.CARREGANDO,1),(EstadoBateria.DESCARREGANDO,2)]:
            e.bateria_estado = estado
            Janela._alertas(tela)
            self.assertEqual(len(mensagens),total)
