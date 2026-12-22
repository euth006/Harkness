"""Liga identificação, biblioteca e drivers sobre a base inteira, sem hardware."""
from collections import Counter
from dataclasses import replace
import unittest
from unittest.mock import Mock, patch

from contrato import Conexao, EstadoDispositivo, InfoDispositivo
from periferic import base, compatibilidade as c, dispositivos, ligacao
from periferic.backend import BackendHid
from periferic.drivers import familias, harknessu, headsets
from test_preparar_hidlib import p as gerador

NOME = "Aparelho sem nome no cadastro"
USOS = {"mouse": (2, 6), "teclado": (6, 2), "controle": (5,)}


def colecoes(pid, d, nome=NOME):
    """Descritores comuns da categoria, com a interface auxiliar que mouses e teclados costumam ter."""
    vid, prod = (int(x, 16) for x in pid.split(":"))
    pares = [(1, u) for u in USOS.get(d["tipo"], ())] or [(0x0c, 1)]
    if d["protocolo"] == "VIA":
        pares.append(ligacao.VIA)
    return [dict(vendor_id=vid, product_id=prod, usage_page=pg, usage=u, interface_number=n, bus_type=1,
                 path=f"{pid}-{n}".encode(), product_string=nome) for n, (pg, u) in enumerate(pares)]


def listar(itens):
    hid = Mock()
    hid.enumerate.return_value = itens
    backend = BackendHid(hid)
    return backend, backend.listar()


class BaseInteira(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = base.validar(base.EMBUTIDA.read_bytes())
        with patch.object(base, "ATIVA", cls.db), patch.object(gerador, "exportar_png", return_value=None):
            cls.arquivos = gerador.gerar(cls.db)
            cls.tabela = c.indice(cls.arquivos["index.json"])[1]
            cls.infos, cls.alvos = {}, {}
            for pid, d in cls.db["dispositivos"].items():
                backend, infos = listar(colecoes(pid, d))
                cls.infos[pid], = infos
                cls.alvos.update({pid: a for a in c.detectar(infos, backend._rotas).values()})

    def por_id(self):
        return ((pid, d, self.infos[pid]) for pid, d in self.db["dispositivos"].items())

    def test_marca_ou_canal_bastam_sem_o_nome_exato(self):
        falhas = [pid for pid, d, i in self.por_id()
                  if (dispositivos.propria(pid) or d["protocolo"] == "VIA") and (i.tipo != d["tipo"] or i.conflitos)]
        self.assertEqual(falhas, [])

    def test_app_e_biblioteca_dao_a_mesma_resposta(self):
        diferentes = []
        for pid, d, i in self.por_id():
            par = c.escolher(self.tabela, self.alvos[pid]) if pid in self.alvos else None
            if bool(par) != (dispositivos.confirmado(pid, d, colecoes(pid, d))):
                diferentes.append(pid)
        self.assertEqual(diferentes, [])

    def test_quase_toda_a_base_e_reconhecida_pela_biblioteca(self):
        fora = [pid for pid in self.db["dispositivos"] if not c.escolher(self.tabela, self.alvos[pid])]
        self.assertLessEqual(len(fora), 45)
        self.assertFalse([pid for pid in fora if dispositivos.propria(pid)])

    def test_id_compartilhado_nao_recebe_nome_do_cadastro(self):
        for pid, _, info in self.por_id():
            if not dispositivos.propria(pid) and info.driver == "HarknessU" and info.familia != "via":
                self.assertEqual(info.nome, NOME, pid)
        for pid in ("25a7:fab0", "3554:f58a", "373b:1155"):
            self.assertIsNone(c.escolher(self.tabela, self.alvos[pid]), pid)

    def test_toda_ficha_informa_a_familia_do_cadastro(self):
        contagem = Counter()
        for _, entradas in self.tabela.items():
            for m, v in entradas:
                ficha = c.perfil(self.arquivos[c.caminho_perfil(m)], m, gerador.REVISAO, (0, 0, 0))
                variante = next(x for x in ficha["variantes"] if x["identificacao"] == v)
                esperado = ligacao.familia_do_cadastro(v["pid"], self.db["dispositivos"][v["pid"]])
                self.assertEqual(variante["familia"], esperado, v["pid"])
                contagem[esperado] += 1
        self.assertEqual({k: contagem[k] for k in ("razer", "corsair", "via")}, dict(razer=236, corsair=82, via=167))

    def test_todo_aparelho_tem_driver_e_familia(self):
        for pid, d, i in self.por_id():
            self.assertEqual(i.familia, ligacao.familia_do_cadastro(pid, d), pid)
            self.assertTrue(i.driver, pid)
        usados = Counter(i.driver for i in self.infos.values())
        self.assertGreater(usados["HarknessU"], 530)
        self.assertEqual([usados[m] for m in ("corsair", "asus", "steelseries")], [77, 28, 22])
        self.assertEqual(usados["razer"], 233)
        self.assertEqual(usados["via"], 167)
        self.assertEqual(usados["familias"], 22)


class Regra(unittest.TestCase):
    def test_vid_de_revenda_nao_e_marca_propria(self):
        for pid in ("25a7:fa7e", "3554:f58a", "373b:1155", "258a:0036", "04d9:a0ff", "3151:502d", "248a:ff30"):
            self.assertFalse(dispositivos.propria(pid), pid)
        for pid in ("1532:0084", "046d:c08b", "1b1c:1b3d", "413c:301a", "3434:0110"):
            self.assertTrue(dispositivos.propria(pid), pid)

    def test_nome_do_aparelho_e_mantido(self):
        d = dict(tipo="mouse", protocolo="HID")
        _, (info,) = listar(colecoes("1532:0084", d, "Razer DeathAdder V2"))
        self.assertEqual(f"{info.marca} {info.nome}".strip(), "Razer DeathAdder V2")
        self.assertEqual(info.criterio, "VID/PID e nome exato")
        _, (info,) = listar(colecoes("1532:0084", d, "Meu mouse"))
        self.assertEqual((info.marca, info.nome, info.criterio), ("Razer", "Meu mouse", "VID/PID da própria marca"))

    def test_mouse_cadastrado_sem_uso_de_mouse_continua_em_conflito(self):
        itens = colecoes("1532:0084", dict(tipo="controle", protocolo="HID"))
        _, (info,) = listar(itens)
        self.assertTrue(info.conflitos)


class FamiliaDaFicha(unittest.TestCase):
    """Um modelo novo na biblioteca usa um driver que já existe no aplicativo, sem atualizar o aplicativo."""
    NOVO = "3554:abcd"

    def ficha(self, familia, pid=NOVO):
        return c.Ficha("Marca Modelo", 1, None, (), None, "", pid, None, familia)

    def montar(self, tipo="mouse"):
        d = dict(tipo=tipo, protocolo="HID")
        itens = colecoes(self.NOVO, d)
        itens.append(dict(itens[0], usage_page=0xff02, usage=2, path=b"canal", interface_number=2))
        backend, (info,) = listar(itens)
        return backend, info, itens

    def test_ficha_escolhe_o_driver(self):
        backend, info, _ = self.montar()
        self.assertEqual((info.driver, info.familia), ("HarknessU", None))
        backend.definir_fichas({info.id: self.ficha("compx")})
        self.assertEqual((info.driver, info.familia), ("familias", "compx"))
        self.assertEqual([(i.driver, i.familia) for i in backend.listar()], [("familias", "compx")])

    def test_familia_sem_driver_continua_no_harknessu(self):
        for familia in ("razer", "familia-do-futuro", None):
            backend, info, _ = self.montar()
            backend.definir_fichas({info.id: self.ficha(familia)})
            self.assertEqual((info.driver, info.familia), ("HarknessU", familia))

    def test_ficha_de_outro_aparelho_ou_em_conflito_e_ignorada(self):
        backend, info, _ = self.montar()
        backend.definir_fichas({info.id: self.ficha("compx", "3554:0001")})
        self.assertEqual(info.driver, "HarknessU")
        info.conflitos = ("categoria",)
        backend.definir_fichas({info.id: self.ficha("compx")})
        self.assertEqual(info.driver, "HarknessU")

    def test_familia_do_aplicativo_vale_mais_que_a_ficha(self):
        self.assertEqual(ligacao.familia("3554:f58a", self.ficha("aj200p", "3554:f58a")), "compx")

    def test_bateria_pela_familia_da_ficha(self):
        def resposta(cmd, *dados):
            r = bytearray(17)
            r[:2] = 8, cmd
            r[6:6+len(dados)] = dados
            r[16] = (0x55-sum(r[:16])) & 255
            return bytes(r)
        backend, info, itens = self.montar()
        backend.definir_fichas({info.id: self.ficha("compx")})
        hid = Mock()
        dev = hid.device.return_value
        dev.write.side_effect = len
        dev.read.side_effect = [b"", resposta(3, 1), b"", resposta(4, 73)]
        estado = EstadoDispositivo(info.id)
        with patch.object(harknessu.teclado, "consultar_padrao"), patch.object(
                familias, "descritor", return_value=(0xff02, 2, 17, 17, 0)):
            harknessu.consultar(hid, info, itens, estado)
        self.assertEqual(estado.bateria_percent, 73)
        self.assertEqual([x.args[0][1] for x in dev.write.call_args_list], [3, 4])

    def test_sem_familia_nao_envia_nada(self):
        _, info, itens = self.montar()
        hid = Mock()
        with patch.object(harknessu.teclado, "consultar_padrao"):
            harknessu.consultar(hid, info, itens, EstadoDispositivo(info.id))
        hid.device.assert_not_called()

    def test_headset_novo_da_mesma_familia(self):
        item = dict(path=b"a", usage_page=0xff43, usage=0x202, product_string="Arctis 7", interface_number=5)
        self.assertIsNone(headsets.canal("1038:abcd", [item]))
        self.assertEqual(headsets.canal("1038:abcd", [item], "arctis7"), b"a")


class HarknessU(unittest.TestCase):
    def test_informa_o_que_funciona_em_cada_categoria(self):
        self.assertIn("remapeamento", harknessu.funcoes("mouse"))
        self.assertIn("ponteiro", harknessu.funcoes("mouse"))
        self.assertEqual(harknessu.funcoes("teclado"), ("remapeamento",))
        self.assertEqual(harknessu.funcoes("headset"), ("volume", "microfone"))
        self.assertEqual(harknessu.funcoes("outro"), ())

    def test_aparelho_listado_traz_as_funcoes(self):
        for tipo in ("mouse", "teclado"):
            _, (info,) = listar(colecoes("1532:0084" if tipo == "mouse" else "1532:0221",
                                         dict(tipo=tipo, protocolo="HID")))
            self.assertEqual(info.funcoes, harknessu.funcoes(tipo))

    def test_funcao_do_windows_nunca_aparece_como_indisponivel(self):
        from ui.recursos import motivo
        info = InfoDispositivo("1532:0084", "Razer", "Mouse", "mouse", 0x1532, 0x84, True, Conexao.COM_FIO,
                               funcoes=harknessu.funcoes("mouse"))
        estado = EstadoDispositivo(info.id)
        self.assertIsNone(motivo(info, estado, "remapeamento", None))
        self.assertTrue(motivo(info, estado, "iluminacao", None))
        self.assertTrue(motivo(replace(info, conflitos=("x",)), estado, "remapeamento", None))


class Telas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def razer(self):
        _, (info,) = listar(colecoes("1532:0084", dict(tipo="mouse", protocolo="HID"), "Meu mouse"))
        return info

    def test_identificacao_mostra_familia_e_harknessu(self):
        from types import SimpleNamespace
        from ui.inicio import ligacoes
        linhas = dict(ligacoes(self.razer()))
        self.assertEqual(linhas["Driver"], "razer")
        self.assertEqual(linhas["Família do protocolo"], "razer")
        self.assertEqual(linhas["HarknessU"], "Remapeamento, Ponteiro do Windows")
        vazio = dict(ligacoes(SimpleNamespace(driver="x68", familia=None, funcoes=())))
        self.assertEqual(vazio["Família do protocolo"], "Não informada")
        self.assertNotIn("HarknessU", vazio)

    def test_biblioteca_reconhece_o_modelo_com_outro_nome(self):
        from types import SimpleNamespace
        from PySide6.QtWidgets import QLabel
        from ui.biblioteca import Biblioteca
        w = Biblioteca(SimpleNamespace(infos=[self.razer()], estados={}))
        self.addCleanup(w.close)
        w.show()
        self.app.processEvents()
        w.busca.setText("1532:0084")
        w.abrir(w.vitrine.modelo.index(0))
        textos = " ".join(x.text() for x in w.findChildren(QLabel))
        self.assertIn("Detectado no Windows", textos)
        self.assertIn("Disponível pelo HarknessU", textos)
        self.assertNotIn("modelo incerto", textos)
