"""Uma biblioteca só: o índice da HarknessHIDLib completa a lista do app, e só o aparelho conectado é baixado."""
import json
import os
import unittest
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch
from urllib.error import HTTPError
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from contrato import Conexao, InfoDispositivo
from periferic import base, compatibilidade as c, dispositivos, ligacao

NOVO, CONHECIDO = "046d:fffe", "046d:c08b"


def perfil(id, revisao, modelo, pid):
    v = dict(pid=pid, conexao=None, pagina=None, uso=None, nome=None, nivel="generica")
    return v, json.dumps(dict(schema=2, revisao=revisao, id=id, marca="Logitech", modelo=modelo, minimo="0.0.0", imagem=None,
                              variantes=[dict(identificacao=v, adaptador=None, recursos={}, imagem=None)])).encode()


class Unica(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(base, "ATIVA", None))
        self.enterContext(patch.object(base, "PASTA", Path("não existe")))
        self.pasta = Path(self.enterContext(TemporaryDirectory()))/"HarknessHIDLib"
        self.buscas, self.linha = [], []
        self.cat = self.abrir()
        self.publicar(1, "Novo Mouse")

    def abrir(self):
        def obter(caminho, _):
            self.buscas.append(caminho)
            if caminho not in self.github:
                raise HTTPError(caminho, 404, "", None, None)
            return self.github[caminho]
        return c.Catalogo(self.pasta, obter, "2.0.3")

    def publicar(self, revisao, nome):
        self.github, modelos = {}, []
        for id, modelo, pid in (("novo", nome, NOVO), ("outro", "Outro Mouse", "046d:fffd")):
            v, dados = perfil(id, revisao, modelo, pid)
            modelos.append(dict(schema=2, id=id, tipo="mouse", pasta="Logitech "+modelo, sha256=sha256(dados).hexdigest(), variantes=[v]))
            self.github[f"profiles/Logitech {modelo}/{id}.json"] = dados
        self.github["index.json"] = json.dumps(dict(schema=2, revisao=revisao, modelos=modelos)).encode()
        self.linha.append(dict(versao=f"{revisao}.0", data=f"2026-12-{10+revisao}T10:00:00-03:00", titulo="Mudança",
                               arquivos={"index.json": sha256(self.github["index.json"]).hexdigest()}))
        self.github["versoes.json"] = json.dumps(dict(schema=1, versoes=self.linha)).encode()

    def conectado(self, tipo="mouse"):
        info = InfoDispositivo(NOVO, "", "USB Device", tipo, 0x46d, 0xfffe, True, Conexao.COM_FIO, driver="HarknessU")
        return info, [dict(product_string="USB Device", usage_page=1, usage=2)]

    def test_aparelho_novo_e_reconhecido_sem_versao_nova_do_app(self):
        info, itens = self.conectado()
        self.assertIsNone(base.registro(NOVO))
        self.cat.atualizar()
        self.assertTrue(c.somar(self.cat))
        self.assertFalse(c.somar(self.cat), "nada mudou")
        dispositivos.classificar(info, itens)
        self.assertEqual((info.tipo, info.nome, info.marca), ("mouse", "Novo Mouse", "Logitech"))

    def test_vindo_do_indice_nao_ganha_driver(self):
        self.cat.atualizar()
        c.somar(self.cat)
        d = base.registro(NOVO)
        self.assertEqual((d["nivel"], d["driver"], d["recursos"]), ("generica", "HarknessU", []))
        self.assertIsNone(ligacao.driver_do_cadastro(NOVO, d))

    def test_lista_do_app_vale_mais(self):
        antes = base.registro(CONHECIDO)
        m = dict(id="x", tipo="teclado", pasta="Logitech Trocado")
        self.assertEqual(c.publicados({CONHECIDO: [(m, {})]}, base.obter()["dispositivos"], "2026-12-28"), {})
        base.completar({CONHECIDO: dict(antes, tipo="teclado")})
        self.assertEqual(base.registro(CONHECIDO), antes)

    def test_dois_modelos_no_mesmo_identificador_ficam_de_fora(self):
        pares = [(dict(id=i, tipo="mouse", pasta="Logitech "+i), {}) for i in ("a", "b")]
        self.assertEqual(c.publicados({NOVO: pares}, {}, "2026-12-28"), {})

    def test_baixa_so_o_aparelho_conectado(self):
        info, itens = self.conectado()
        fichas = self.cat.resolver(c.detectar([info], {info.id: (NOVO, itens)}))
        self.assertEqual(list(fichas), [NOVO])
        self.assertEqual([b for b in self.buscas if "/" in b], ["profiles/Logitech Novo Mouse/novo.json"])
        self.buscas.clear()
        self.cat.comparar()
        self.assertFalse([b for b in self.buscas if "/" in b], "atualizar traz só os índices")

    def test_restaurar_volta_a_ficha_anterior_e_nao_atualiza_sozinha(self):
        info, itens = self.conectado()
        alvos = c.detectar([info], {info.id: (NOVO, itens)})
        with self.assertRaisesRegex(ValueError, "Ainda não há"):
            self.cat.restaurar()
        self.cat.comparar()
        self.cat.resolver(alvos)
        self.publicar(2, "Nome Novo")
        self.cat.comparar()
        self.assertEqual(self.cat.resolver(alvos)[NOVO].modelo, "Logitech Nome Novo")
        self.assertEqual(self.cat.versao_local()[0], "2.0")
        self.assertEqual(self.cat.restaurar(), "1.0")
        for cat in (self.cat, self.abrir()):
            self.assertEqual(cat.resolver(alvos)[NOVO].modelo, "Logitech Novo Mouse")
            self.assertEqual(cat.versao_local()[0], "1.0")
        self.assertEqual(self.cat.comparar()["situacao"], "atrasada")
        self.assertEqual(self.abrir().resolver(alvos)[NOVO].modelo, "Logitech Nome Novo")

    def test_restaurar_quando_so_as_especificacoes_mudam(self):
        """Foi assim da 10.1 para a 10.2: índice igual, especificações e recursos novos."""
        def versao(numero, total):
            self.github["especificacoes.json"] = json.dumps(dict(schema=1, modelos={NOVO: {"botoes": {"total": total, "fonte": "x"}}})).encode()
            self.github["recursos.json"] = json.dumps(dict(schema=1, modelos={}, nota=total)).encode()
            self.linha.append(dict(versao=numero, data=f"2026-12-2{total}T10:00:00-03:00", titulo="Mudança", arquivos={
                n: sha256(self.github[n]).hexdigest() for n in ("index.json", "especificacoes.json", "recursos.json")}))
            self.github["versoes.json"] = json.dumps(dict(schema=1, versoes=self.linha)).encode()
        self.linha.clear()
        versao("10.1", 5)
        self.cat.comparar()
        versao("10.2", 6)
        self.cat.comparar()
        self.cat.comparar()  # Conferir de novo sem mudança não perde a anterior.
        self.assertEqual((self.cat.versao_local()[0], self.cat.especificacoes[NOVO]["botoes"]["total"]), ("10.2", 6))
        self.assertEqual(self.cat.restaurar(), "10.1")
        self.assertEqual(self.abrir()._especificacoes(True)[NOVO]["botoes"]["total"], 5)

    def test_limpar_apaga_tambem_a_anterior(self):
        self.cat.comparar()
        self.publicar(2, "Nome Novo")
        self.cat.comparar()
        self.cat.restaurar()
        self.cat.limpar()
        self.assertFalse([p for p in self.pasta.rglob("*") if p.is_file()])
        self.cat.atualizar()
        self.assertEqual(self.cat.revisao, 2)


class Botoes(unittest.TestCase):
    def painel(self, catalogo):
        from PySide6.QtWidgets import QApplication, QWidget
        from ui.atualizacao import Atualizacao
        QApplication.instance() or QApplication([])
        a = Mock(base_ocupada=False, instalando=False)
        a.janela = Mock(modo_simulado=False, catalogo_perfis=catalogo)
        a.janela.executar.side_effect = lambda f, ok, erro=None: ok(f())
        return a, lambda **k: Atualizacao.biblioteca(a, **k)

    def test_atualizar_e_restaurar_usam_a_hidlib(self):
        cat = Mock(tabela={}, linha=[])
        cat.comparar.return_value = dict(situacao="igual", local="10.1", github="10.1", revisao=10, revisao_github=10, diferentes=[],
                                         linha=[], conferidos=True)
        cat.restaurar.return_value = "10.0"
        a, clicar = self.painel(cat)
        clicar()
        self.assertIn("HarknessHIDLib", a.base_status.setText.call_args.args[0])
        self.assertIn("10.1", a.base_status.setText.call_args.args[0])
        clicar(voltar=True)
        self.assertIn("10.0", a.base_status.setText.call_args.args[0])
        self.assertEqual(a.janela.reler_perfis.call_count, 2)
        cat.restaurar.side_effect = ValueError("Ainda não há versão anterior guardada.")
        clicar(voltar=True)
        self.assertIn("Ainda não há", a.base_status.setText.call_args.args[0])
        self.assertFalse(a.base_ocupada)


if __name__ == "__main__":
    unittest.main()
