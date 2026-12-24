import json
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import tempfile
import unittest
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace

from PySide6.QtWidgets import QApplication
from contrato import InfoDispositivo
from periferic import base, cobertura, compatibilidade as c, ligacao
from ui.biblioteca import Biblioteca


def registro(**k):
    return dict(marca="Marca", modelo="Modelo", tipo="mouse", driver="HarknessU", protocolo="HID",
                origem="usbids:usb.ids", nivel="generica", **k)


def tabela(*pids, nome="Nome exato"):
    return {pid: [({"id": pid}, {"pid": pid, "nome": nome, "pagina": 1, "uso": 2})] for pid in pids}


class Cobertura(unittest.TestCase):
    def test_modelo_conta_so_com_driver_e_ficha_em_todos_os_ids(self):
        d = {"0001:0001": registro() | dict(protocolo="hidpp20", modelo="Pronto"),
             "0001:0002": registro() | dict(protocolo="hidpp20", modelo="Pronto"),
             "0001:0003": registro() | dict(protocolo="hidpp20", modelo="Sem ficha"),
             "0001:0004": registro() | dict(modelo="Sem driver"),
             "0001:0005": registro() | dict(protocolo="hidpp20", modelo="Só consulta")}
        fichas = tabela("0001:0001", "0001:0002", "0001:0004")
        fichas["0001:0005"] = [({}, {"pid": "0001:0005", "nome": None, "pagina": None, "uso": None})]
        r = cobertura.calcular(d, fichas)
        self.assertEqual((r.total, r.prontos, r.com_driver, r.com_ficha, r.validados), (4, 1, 3, 2, 0))
        self.assertEqual(r.porcentagem, 25)
        del fichas["0001:0002"]
        self.assertEqual(cobertura.calcular(d, fichas).prontos, 0)

    def test_sem_biblioteca_nao_inventa_porcentagem(self):
        self.assertIsNone(cobertura.calcular({"0001:0001": registro()}, None).porcentagem)
        self.assertIsNone(cobertura.calcular({"0001:0001": registro()}, {}).porcentagem)

    def test_driver_segue_a_familia(self):
        db = base.validar(base.EMBUTIDA.read_bytes())["dispositivos"]
        for pid, esperado in {"25a7:fa7e": "redragon_m719", "046d:4082": "logitech", "046d:c06b": "logitech", "046d:c068": "logitech", "046d:c246": None,
                              "3151:502d": "x68", "1532:0084": "razer", "1532:0013": None, "1b1c:1b5a": "corsair", "1b1c:1b02": None,
                              "0b05:1845": "asus", "1038:1384": "steelseries", "1038:1726": None, "3434:0280": "via",
                              "3554:f58a": "familias", "1038:12ad": "headsets"}.items():
            with self.subTest(pid=pid):
                self.assertEqual(ligacao.driver_do_cadastro(pid, db[pid]), esperado)


def indice(revisao, *pids):
    modelos = [dict(schema=2, id=f"m{i}", tipo="mouse", pasta=f"M {i}", sha256="0"*64, variantes=[
        dict(pid=pid, conexao="com_fio", pagina=1, uso=2, nome="Nome", nivel="generica")]) for i, pid in enumerate(pids)]
    return json.dumps(dict(schema=2, revisao=revisao, modelos=modelos)).encode()


class TempoReal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_circulo_acompanha_a_biblioteca_publicada(self):
        dados = {"index": indice(1, "046d:4082")}
        with tempfile.TemporaryDirectory() as tmp:
            cat = c.Catalogo(Path(tmp), lambda caminho, limite: dados["index"], "1.0.0")
            relogio = [1000.]
            antes, c.monotonic = c.monotonic, lambda: relogio[0]
            self.addCleanup(setattr, c, "monotonic", antes)
            janela = SimpleNamespace(infos=[], estados={}, catalogo_perfis=cat,
                                     executar=lambda fn, ok=None, ao_falhar=None: ok(fn()))
            w = Biblioteca(janela)
            self.addCleanup(w.close)
            w.show()
            self.app.processEvents()
            um = w.cobertura.resultado
            self.assertEqual(um.com_ficha, 1 if len([d for d in w.indice.linhas if d.nome == "MX Master 3"]) == 1 else 0)
            self.assertIn("%", w.cobertura.numero.text())
            todos = [l.pid for l in w.indice.linhas if l.nome == "MX Master 3"]
            dados["index"] = indice(2, *todos)
            relogio[0] += 301
            w.consulta = 0
            w.sincronizar()
            self.assertEqual(w.cobertura.resultado.prontos, 1)
            self.assertIn("1 de", w.cobertura.texto.text())

    def test_sem_catalogo_mostra_traco(self):
        w = Biblioteca(SimpleNamespace(infos=[], estados={}))
        self.addCleanup(w.close)
        w.show()
        self.app.processEvents()
        self.assertEqual(w.cobertura.numero.text(), "—")

    def test_detalhe_descreve_a_conexao_do_modelo(self):
        from PySide6.QtWidgets import QLabel
        w = Biblioteca(SimpleNamespace(infos=[], estados={}))
        self.addCleanup(w.close)
        w.show()
        w.busca.setText("M719")
        self.app.processEvents()
        w.abrir(w.vitrine.modelo.index(0))
        textos = [x.text() for x in w.ficha.findChildren(QLabel)]
        self.assertIn("Híbrido: USB e sem fio", textos)


class Ficha(unittest.TestCase):
    def ficha(self, **extra):
        v = dict(pid="046d:4082", conexao="sem_fio", pagina=None, uso=None, nome=None, nivel="generica")
        p = dict(schema=2, revisao=1, id="m", marca="Logitech", modelo="MX", minimo="0.0.0", imagem=None,
                 variantes=[dict(identificacao=v, adaptador=None, recursos={}, imagem=None)], **extra)
        bruto = json.dumps(p).encode()
        return bruto, dict(schema=2, id="m", tipo="mouse", sha256=sha256(bruto).hexdigest(), variantes=[v])

    def test_conexoes_e_autor_sao_opcionais_e_conferidos(self):
        foto = dict(sha256="0"*64, licenca="CC-BY-SA-3.0", origem="https://commons.wikimedia.org/wiki/File:A.jpg")
        for extra in ({}, dict(conexoes=["usb", "sem_fio"])):
            c.perfil(*self.ficha(**extra), 1, (1, 0, 0))
        for conexoes in ([], ["usb", "usb"], ["serial"], "usb", None):
            with self.subTest(conexoes=conexoes), self.assertRaises(ValueError):
                c.perfil(*self.ficha(conexoes=conexoes), 1, (1, 0, 0))
        bruto, m = self.ficha()
        for autor, vale in (("Fulana", True), ("<b>", False), (None, None)):
            p = json.loads(bruto) | dict(imagem=dict(foto, **({"autor": autor} if autor else {})))
            novo = json.dumps(p).encode()
            m["sha256"] = sha256(novo).hexdigest()
            if vale:
                c.perfil(novo, m, 1, (1, 0, 0))
            else:
                with self.assertRaises(ValueError):
                    c.perfil(novo, m, 1, (1, 0, 0))


if __name__ == "__main__":
    unittest.main()
