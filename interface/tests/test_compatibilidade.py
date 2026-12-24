import json
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch, Mock

from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtGui import QImage

from contrato import Conexao, InfoDispositivo
from periferic import compatibilidade as c
from ui.janela import Janela


def encode(obj):
    return json.dumps(obj).encode()


class Compatibilidade(unittest.TestCase):
    def setUp(self):
        self.pasta = Path(self.enterContext(TemporaryDirectory()))
        self.info = InfoDispositivo("046d:c08b", "Logitech", "G502 HERO", "mouse", 0x46d,
                                     0xc08b, True, Conexao.COM_FIO, driver="logitech_hidpp")
        self.item = dict(product_string="G502 HERO", usage_page=0xff00, usage=2,
                         serial_number="privado", path=b"local")
        self.rotas = {self.info.id: (self.info.id, [self.item])}
        self.alvos = c.detectar([self.info], self.rotas)
        self.v = dict(pid=self.info.id, conexao="com_fio", pagina=65280, uso=2, nome="G502 HERO")
        img = QImage(4, 4, QImage.Format_RGB32)
        img.fill(0xff123456)
        buffer = QBuffer()
        buffer.open(QIODevice.WriteOnly)
        self.assertTrue(img.save(buffer, "PNG"))
        self.png = bytes(buffer.data())
        self.arquivos = {}
        self.buscas = []
        self.montar()

    def montar(self, rev=1, dados=None, **extra):
        png = self.png if dados is None else dados
        img = dict(sha256=sha256(png).hexdigest(), licenca="CC0-1.0", origem="https://example.org/teste")
        self.p = dict(schema=1, revisao=rev, id="teste", marca="Logitech", modelo="G502 HERO",
                      minimo="0.0.0", imagem=img, variantes=[
                          dict(identificacao=self.v, adaptador="logitech_hidpp", recursos={"dpi":"desconhecida"})])
        self.p.update(extra)
        perfil = encode(self.p)
        self.m = dict(id="teste", tipo="mouse", variantes=[self.v], sha256=sha256(perfil).hexdigest())
        self.idx = dict(schema=1, revisao=rev, modelos=[self.m])
        self.foto = "images/" + img["sha256"] + ".png"
        self.arquivos = {"index.json": encode(self.idx), "profiles/teste.json": perfil, self.foto: png}

    def baixar(self, caminho, limite):
        self.buscas.append(caminho)
        if caminho not in self.arquivos:
            raise OSError("offline")
        return self.arquivos[caminho]

    def catalogo(self):
        return c.Catalogo(self.pasta, self.baixar, "1.0.8")

    def test_cache_sob_demanda_e_falha_de_rede(self):
        cat = self.catalogo()
        self.assertFalse(cat.resolver(self.alvos, False))
        self.assertFalse(self.buscas)
        fichas = cat.resolver(self.alvos)
        self.assertEqual(fichas[self.info.id].foto, self.png)
        self.assertEqual(fichas[self.info.id].adaptador, "logitech_hidpp")
        self.assertEqual(cat.resolver(self.alvos), fichas)
        self.assertEqual(self.buscas, ["index.json", "profiles/teste.json", self.foto, c.RECURSOS_EXTRAS, c.ESPECIFICACOES])
        self.arquivos.clear()
        self.assertEqual(self.catalogo().resolver(self.alvos), fichas)
        self.assertNotIn("privado", repr(self.alvos))

    def publicar_3d(self, cena=None, id="teste", **extra):
        corpo = encode(cena or {"asset": {"version": "2.0"}})
        glb = b"glTF" + (2).to_bytes(4, "little") + (20+len(corpo)).to_bytes(4, "little") + len(corpo).to_bytes(4, "little") + b"JSON" + corpo
        pecas = encode({"pecas": [{"node": "btn_01_left", "botao": 1}]})
        d = {k: dict(sha256=sha256(v).hexdigest()) for k, v in (("glb", glb), ("pecas", pecas))}
        d.update(autor="Harkness", licenca="CC-BY-4.0", **extra)
        self.arquivos["recursos.json"] = encode(dict(schema=1, modelos={id: dict(modelo3d=d, futuro=1)}))
        self.arquivos[f"models/{d['glb']['sha256']}.glb"] = glb
        self.arquivos[f"models/{d['pecas']['sha256']}.json"] = pecas
        return glb, d

    def test_modelo_3d_do_aparelho_e_sem_rede(self):
        glb, _ = self.publicar_3d()
        ficha = self.catalogo().resolver(self.alvos)[self.info.id]
        arquivo, credito = ficha.modelo3d
        self.assertEqual(Path(arquivo).read_bytes(), glb)
        self.assertTrue(Path(arquivo).with_suffix(".parts.json").is_file())
        self.assertEqual(credito, "Harkness · CC-BY-4.0")
        self.arquivos.clear()
        self.assertEqual(self.catalogo().resolver(self.alvos)[self.info.id].modelo3d, ficha.modelo3d)
        Path(arquivo).write_bytes(glb+b"x")
        self.assertIsNone(self.catalogo().resolver(self.alvos)[self.info.id].modelo3d)

    def test_modelo_3d_de_outro_aparelho_nao_e_usado(self):
        self.publicar_3d(id="outro")
        self.assertIsNone(self.catalogo().resolver(self.alvos)[self.info.id].modelo3d)
        self.assertFalse([b for b in self.buscas if b.startswith("models/")])

    def test_modelo_3d_invalido_nao_derruba_a_ficha(self):
        def ler():
            for f in self.pasta.glob("recursos.cache"):
                f.unlink()
            return self.catalogo().resolver(self.alvos)[self.info.id]
        self.publicar_3d({"buffers": [{"uri": "https://example.org/x.bin"}]})
        self.assertIsNone(ler().modelo3d)
        _, d = self.publicar_3d()
        self.arquivos[f"models/{d['glb']['sha256']}.glb"] = b"trocado"
        self.assertEqual((ler().modelo3d, ler().foto), (None, self.png))
        self.publicar_3d(selo="aproximado")
        self.assertTrue(ler().modelo3d)
        self.arquivos["recursos.json"] = b"[]"
        self.assertIsNone(ler().modelo3d)

    def test_atualizacao_incompleta_e_rollback(self):
        anterior = self.catalogo().resolver(self.alvos)
        self.montar(2, b"imagem quebrada")
        self.assertEqual(self.catalogo().resolver(self.alvos), anterior)
        self.assertEqual(self.catalogo().resolver(self.alvos, False), anterior)
        self.montar(3)
        self.assertEqual(self.catalogo().resolver(self.alvos)[self.info.id].revisao, 3)
        self.montar(1)
        self.assertEqual(self.catalogo().resolver(self.alvos)[self.info.id].revisao, 3)

    def test_indice_corrompido_offline(self):
        validas = self.catalogo().resolver(self.alvos)
        (self.pasta / "index.cache").write_bytes(b"corrompido")
        self.buscas.clear()
        self.assertEqual(self.catalogo().resolver(self.alvos, False), validas)
        self.assertFalse(self.buscas)
        (self.pasta / self.foto).write_bytes(b"corrompido")
        self.assertFalse(self.catalogo().resolver(self.alvos, False))

    def test_falha_temporaria_sem_repetir_consulta(self):
        self.arquivos.clear()
        cat = self.catalogo()
        for _ in range(3):
            self.assertFalse(cat.resolver(self.alvos))
        self.assertEqual(self.buscas, ["index.json"])

    def test_ficha_e_foto_sem_mudar_controles(self):
        from PySide6.QtWidgets import QApplication
        from ui.imagens import Fotos
        app = QApplication.instance() or QApplication([])
        fotos = Fotos()
        fotos.definir_perfis(self.catalogo().resolver(self.alvos))
        self.assertFalse(fotos.carregar(self.info.id, self.info.nome)[0].isNull())
        self.assertEqual(fotos.perfis[self.info.id].modelo, "Logitech G502 HERO")
        fotos.definir_perfis({})
        self.assertFalse(fotos.miniaturas)
        fotos.deleteLater()

    def test_rejeita_perfis(self):
        for rev, dados in enumerate([dict(minimo="1.0.9"), dict(comando="write"), dict(schema=True),
                                    dict(imagem={}), dict(variantes=[])], 1):
            self.montar(rev, **dados)
            self.assertFalse(self.catalogo().resolver(self.alvos))
        self.montar(8)
        self.arquivos["profiles/teste.json"] += b" "
        self.assertFalse(self.catalogo().resolver(self.alvos))
        self.assertFalse(any(p.startswith("images/") for p in self.buscas))

    def test_ambiguo_ou_incompativel(self):
        self.idx["modelos"].append(dict(self.m, id="outro"))
        self.arquivos["index.json"] = encode(self.idx)
        self.assertFalse(self.catalogo().resolver(self.alvos))
        self.assertEqual(self.buscas, ["index.json"])
        self.idx["modelos"].pop()
        for mudanca in (dict(pagina=5), dict(conexao="bluetooth"), dict(nome="G502"), dict(nome="G502 HERO+")):
            self.m["variantes"] = [dict(self.v, **mudanca)]
            self.assertIsNone(c.escolher(c.indice(encode(self.idx))[1], self.alvos[self.info.id]))
        self.info.conflitos = ("categoria",)
        self.assertFalse(c.detectar([self.info], self.rotas))

    def test_origem_e_limites(self):
        for id in ("../123", "https://example.org", "a/b", ""):
            self.m["id"] = id
            with self.assertRaises(ValueError):
                c.indice(encode(self.idx))
        with self.assertRaises(ValueError):
            c.indice(b" " * (c.LIMITES[0]+1))
        with self.assertRaises(ValueError):
            c.SemRedirecionar().redirect_request(None)
        with self.assertRaises(ValueError):
            c.imagem(self.png, "0"*64)

    def test_identidades_sem_promover_driver(self):
        self.info.driver = "HarknessU"
        alvos = c.detectar([self.info], self.rotas)
        alvos["outra-unidade"] = alvos[self.info.id]
        fichas = self.catalogo().resolver(alvos)
        self.assertEqual(len(fichas), 2)
        self.assertIsNone(fichas[self.info.id].adaptador)
        self.assertEqual(self.info.driver, "HarknessU")
        self.assertEqual(len(self.buscas), 5)  # Uma vez cada arquivo, mesmo com duas unidades.

    def test_resposta_tardia(self):
        fila = []
        backend = Mock(_rotas=self.rotas)
        w = SimpleNamespace(catalogo_perfis=self.catalogo(), infos=[self.info], geracao_usb=1,
                            backend=backend, _consulta_perfis=None,
                            executar=lambda fn, ok: fila.append((fn, ok)))
        fotos = Mock()
        with patch("ui.imagens.fotos", return_value=fotos):
            Janela._perfis_conectados(w)
            Janela._perfis_conectados(w)
            self.assertEqual(len(fila), 1)
            fn, ok = fila.pop()
            ok(fn())
            fn, ok = fila.pop()
            self.assertEqual(backend.definir_fichas.call_count, 1)
            fotos.reset_mock()
            w.geracao_usb += 1
            ok(fn())
            fotos.definir_perfis.assert_not_called()
            self.assertEqual(backend.definir_fichas.call_count, 1)

    def test_v2_sem_nome_exige_vid_da_marca_ou_canal_de_fabricante(self):
        from dataclasses import replace
        self.idx["schema"] = self.m["schema"] = 2
        self.v.update(nivel="generica", nome=None, pagina=None, uso=None)
        alvo = replace(self.alvos[self.info.id], nomes=frozenset(["outro nome"]))
        def achou(alvo):
            return bool(c.escolher(c.indice(encode(self.idx))[1], alvo))
        self.assertTrue(achou(alvo))
        self.assertFalse(achou(replace(alvo, tipo="teclado")))
        self.v["pid"] = "25a7:fa7e"
        alvo = replace(alvo, pid="25a7:fa7e")
        self.assertFalse(achou(alvo))
        self.v.update(pagina=0xff60, uso=0x61)
        self.assertFalse(achou(alvo))
        self.assertTrue(achou(replace(alvo, interfaces=frozenset([(0xff60, 0x61)]))))
        for pagina, uso in ((1, 2), (1, None), (None, 2), (0xff60, None), (True, 1), (0x10000, 1)):
            self.v.update(pagina=pagina, uso=uso)
            with self.subTest(pagina=pagina, uso=uso), self.assertRaises(ValueError):
                c.indice(encode(self.idx))

    def test_familia_desconhecida_e_aceita_e_formato_invalido_recusado(self):
        for familia, aceita in (("razer", True), ("familia-nova", True), (None, True), ("A B", False), (3, False)):
            self.com_pasta("Logitech G502 HERO")
            self.p["variantes"][0]["familia"] = familia
            perfil = encode(self.p)
            self.m["sha256"] = sha256(perfil).hexdigest()
            self.arquivos.update({"index.json": encode(self.idx), "profiles/Logitech G502 HERO/teste.json": perfil})
            with self.subTest(familia=familia), TemporaryDirectory() as pasta:
                fichas = c.Catalogo(Path(pasta), self.baixar).resolver(self.alvos)
                self.assertEqual(bool(fichas), aceita)
                if aceita:
                    self.assertEqual(fichas[self.info.id].familia, familia)

    def test_v2_imagem_isolada_por_variante(self):
        self.idx["schema"] = self.m["schema"] = self.p["schema"] = 2
        self.v.update(nivel="experimental")
        outro = dict(self.v, pid="046d:abcd")
        self.m["variantes"].append(outro)
        self.p["variantes"][0]["imagem"] = self.p["imagem"]
        self.p["imagem"] = None
        self.p["variantes"].append(dict(identificacao=outro, adaptador=None, recursos={}, imagem=None))
        perfil = encode(self.p)
        self.m["sha256"] = sha256(perfil).hexdigest()
        self.arquivos.update({"profiles/teste.json": perfil, "index.json": encode(self.idx)})
        alvo = next(iter(self.alvos.values()))
        from dataclasses import replace
        alvos = {"a": alvo, "b": replace(alvo, pid=outro["pid"])}
        fichas = c.Catalogo(self.pasta, self.baixar).resolver(alvos)
        self.assertTrue(fichas["a"].credito)
        self.assertFalse(fichas["b"].credito)
        self.assertEqual(c.Catalogo(self.pasta, self.baixar).resolver(alvos, False), fichas)
        self.assertEqual(self.buscas.count("profiles/teste.json"), 1)

    def com_pasta(self, pasta, rev=1):
        self.montar(rev)
        self.idx["schema"] = self.m["schema"] = self.p["schema"] = 2
        self.v.update(nivel="experimental")
        self.p["variantes"][0]["imagem"] = None
        self.m["pasta"] = pasta
        perfil = encode(self.p)
        self.m["sha256"] = sha256(perfil).hexdigest()
        self.arquivos = {"index.json": encode(self.idx), f"profiles/{pasta}/teste.json": perfil,
                         self.foto: self.png}

    def test_perfil_na_pasta_com_nome_do_modelo(self):
        self.com_pasta("Logitech G502 HERO")
        fichas = self.catalogo().resolver(self.alvos)
        self.assertEqual(fichas[self.info.id].foto, self.png)
        self.assertEqual(self.buscas, ["index.json", "profiles/Logitech G502 HERO/teste.json", self.foto, c.RECURSOS_EXTRAS, c.ESPECIFICACOES])
        self.assertEqual(self.catalogo().resolver(self.alvos, False), fichas)

    DPI = {"minimo": 100, "maximo": 25600, "passo": 50, "fonte": "wikipedia"}

    def publicar(self, campos, **extra):
        self.arquivos[c.ESPECIFICACOES] = encode({"schema": 1, "fontes": {}, "modelos": {self.info.id: campos}, **extra})

    def lidas(self, cat=None, online=True):
        return (cat or self.catalogo()).resolver(self.alvos, online)[self.info.id].especificacoes

    def test_especificacoes_do_modelo_e_reserva_sem_rede(self):
        self.publicar({"dpi": self.DPI, "botoes": {"total": 11, "fonte": "wikipedia"}})
        self.assertEqual(self.lidas(), {"dpi": self.DPI, "botoes": {"total": 11, "fonte": "wikipedia"}})
        self.arquivos.clear()
        self.assertEqual(self.lidas()["dpi"], self.DPI)
        self.buscas.clear()
        self.assertEqual(self.lidas(online=False)["dpi"], self.DPI)
        self.assertFalse(self.buscas)

    def test_sem_especificacoes_a_ficha_continua(self):
        for dados in (None, b"{", b"[]", encode({"schema": 2, "modelos": {}}), encode({"schema": 1, "modelos": []})):
            if dados is not None:
                self.arquivos[c.ESPECIFICACOES] = dados
            with self.subTest(dados=dados):
                self.assertEqual(self.lidas(), {})

    def test_arquivo_quebrado_nao_apaga_o_anterior(self):
        self.publicar({"dpi": self.DPI})
        self.lidas()
        self.arquivos[c.ESPECIFICACOES] = b"quebrado"
        self.assertEqual(self.lidas()["dpi"], self.DPI)

    def test_dado_desconhecido_ou_invalido_nao_derruba_os_outros(self):
        """O formato pode crescer: uma versão antiga do app ignora o que não conhece."""
        ruins = ({"maximo": 0}, {"maximo": True}, {"maximo": "800"}, {"minimo": 900, "maximo": 800}, {"valores": []},
                 {"valores": [800, "x"]}, {"passo": 50}, [], None, 3)
        for ruim in ruins:
            if isinstance(ruim, dict):
                ruim = dict(ruim, fonte="libratbag")
            self.publicar({"dpi": ruim, "peso_g": {"valor": 80}, "botoes": {"configuraveis": 6, "fonte": "libratbag", "novo": 1}}, novo=1)
            with self.subTest(ruim=ruim), TemporaryDirectory() as pasta:
                cat = c.Catalogo(Path(pasta), self.baixar, "1.0.8")
                self.assertEqual(self.lidas(cat), {"botoes": {"configuraveis": 6, "fonte": "libratbag"}})
        for fonte in (None, "", "<b>x</b>", 5):
            self.publicar({"dpi": dict(self.DPI, fonte=fonte)})
            with self.subTest(fonte=fonte), TemporaryDirectory() as pasta:
                self.assertEqual(self.lidas(c.Catalogo(Path(pasta), self.baixar, "1.0.8")), {})

    def test_leituras_chegam_ate_a_ficha(self):
        from test_leituras import M719
        for leituras, aceita in ((M719, True), ({"bateria": {"consulta": 7}}, False)):
            self.com_pasta("Logitech G502 HERO")
            self.p["variantes"][0]["leituras"] = leituras
            perfil = encode(self.p)
            self.m["sha256"] = sha256(perfil).hexdigest()
            self.arquivos.update({"index.json": encode(self.idx), "profiles/Logitech G502 HERO/teste.json": perfil})
            with TemporaryDirectory() as pasta:
                fichas = c.Catalogo(Path(pasta), self.baixar).resolver(self.alvos)
            self.assertEqual(bool(fichas), aceita)
            if aceita:
                self.assertEqual((fichas[self.info.id].pid, fichas[self.info.id].leituras), ("046d:c08b", M719))

    def test_troca_do_formato_antigo_para_pastas(self):
        self.catalogo().resolver(self.alvos)
        self.com_pasta("Logitech G502 HERO", 2)
        self.assertEqual(self.catalogo().resolver(self.alvos)[self.info.id].revisao, 2)

    def test_pasta_insegura_recusada(self):
        for pasta in ("Logitech G502 HERO", "KBDfans niu_mini", "A", "Mouse O-O-", "Teclado (ISO) [100%]"):
            self.com_pasta(pasta)
            c.indice(encode(self.idx))
        for pasta in ("..", "a/b", "a\\b", "../x", "", " a", "a ", "a.", "a?b", "a#b", "C:x", None, 1, "a" * 101):
            self.m["pasta"] = pasta
            with self.subTest(pasta=pasta), self.assertRaises(ValueError):
                c.indice(encode(self.idx))

    def test_url_com_espacos_e_sinais(self):
        resposta = Mock(status=200)
        resposta.read.return_value = b"ok"
        with patch.object(c, "build_opener") as abrir:
            contexto = abrir.return_value.open.return_value
            contexto.__enter__ = Mock(return_value=resposta)
            contexto.__exit__ = Mock(return_value=False)
            esperado = c.RAIZ + "profiles/Marca%20A%2BB%20100%25/x.json"
            resposta.geturl.return_value = esperado
            self.assertEqual(c.baixar("profiles/Marca A+B 100%/x.json", 10), b"ok")
            self.assertEqual(abrir.return_value.open.call_args.args[0].full_url, esperado)
