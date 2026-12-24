"""Análise do disco e, principalmente, o que ela nunca pode apagar. Tudo em pastas temporárias."""
import ctypes
import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from periferic import disco, disco_apagar, disco_regras
from periferic.disco_processo import Atendente

MB = 1 << 20


def nascer(caminho, instante):
    """Muda a data de criação, que o os.utime não alcança."""
    k = ctypes.WinDLL("kernel32")
    k.CreateFileW.restype = ctypes.c_void_p
    h = ctypes.c_void_p(k.CreateFileW(str(caminho), 0x100, 7, None, 3, 0, None))
    k.SetFileTime(h, ctypes.byref(ctypes.c_uint64(int((instante+11644473600)*10**7))), None, None)
    k.CloseHandle(h)


def criar(caminho, tam=10, dias=0):
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_bytes(os.urandom(min(tam, 4096)) + bytes(max(0, tam-4096)))
    if dias:
        antes = time.time()-dias*86400
        os.utime(caminho, (antes, antes))
        nascer(caminho, antes)
    return caminho


class Base(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.raiz = Path(os.path.realpath(t.name))
        self.perfil = self.raiz/"Users/ana"
        self.lugares = disco_regras.Lugares(
            raiz=str(self.raiz), perfil=str(self.perfil), local=str(self.perfil/"AppData/Local"),
            roaming=str(self.perfil/"AppData/Roaming"), temp=str(self.perfil/"AppData/Local/Temp"),
            windows=str(self.raiz/"Windows"), dados=str(self.raiz/"ProgramData"),
            programas=[str(self.raiz/"Program Files"), str(self.raiz/"Program Files (x86)")],
            harkness=str(self.raiz/"Harkness/versoes/1.0.17"))
        self.local, self.roaming = Path(self.lugares.local), Path(self.lugares.roaming)
        (self.raiz/"Windows/System32").mkdir(parents=True)
        self.local.mkdir(parents=True)
        self.roaming.mkdir(parents=True)

    def analisar(self):
        a = disco.Analise(str(self.raiz))
        a.varrer()
        return a


class TestLeitura(Base):
    def test_soma_das_pastas_ate_a_raiz(self):
        criar(self.perfil/"Videos/a.mp4", 3*MB)
        criar(self.perfil/"Videos/viagem/b.mp4", 2*MB)
        a = self.analisar()
        v = a.achar(str(self.perfil/"Videos"))
        self.assertEqual(a.total[v], 5*MB)
        self.assertEqual(a.total[0], a.total[a.achar(str(self.raiz/"Users"))])
        self.assertEqual(a.quantos[0], 2)
        self.assertEqual(a.caminho(v), str(self.perfil/"Videos"))
        self.assertEqual([(f["nome"], f["bytes"]) for f in a.filhos_de(v)], [("viagem", 2*MB)])

    def test_grandes_com_tipo_e_dia(self):
        criar(self.perfil/"a.MP4", 3*MB)
        criar(self.perfil/"b.zip", 2*MB)
        criar(self.perfil/"pequeno.txt", 100)
        a = self.analisar()
        self.assertEqual([f["nome"] for f in a.arquivos()], ["a.MP4", "b.zip"])
        self.assertEqual([f["nome"] for f in a.arquivos(tipo="Compactados")], ["b.zip"])
        hoje = time.strftime("%Y-%m-%d")
        self.assertEqual(len(a.arquivos(dia=hoje)), 2)
        self.assertEqual(a.arquivos(dia="2001-01-01"), [])
        self.assertGreaterEqual(dict(a.por_dia(3))[hoje], 5*MB)
        self.assertEqual(len(a.por_dia(3)), 3)
        self.assertEqual(dict((t, b) for t, b, _ in a.por_tipo())["Vídeos"], 3*MB)

    def test_tipos_que_enganam(self):
        for nome, tipo in (("app.ts", "Código"), ("sha256-60e05f", "Modelos de IA"), ("hiberfil.sys", "Memória do Windows"),
                           ("driver.sys", "Programas"), ("sem_extensao", "Outros"), ("v.MKV", "Vídeos")):
            self.assertEqual(disco.tipo_de(nome), tipo, nome)

    def test_atalho_de_pasta_nao_conta_duas_vezes(self):
        criar(self.perfil/"real/a.bin", 2*MB)
        elo = self.perfil/"elo"
        subprocess.run(["cmd", "/c", "mklink", "/J", str(elo), str(self.perfil/"real")], check=True, capture_output=True)
        self.addCleanup(os.rmdir, elo)
        a = self.analisar()
        self.assertEqual(a.total[0], 2*MB)

    def test_mesmo_arquivo_com_dois_nomes_conta_uma_vez(self):
        um = criar(self.perfil/"a.bin", 2*MB)
        os.link(um, self.perfil/"b.bin")
        self.assertEqual(self.analisar().total[0], 2*MB)

    def test_arquivo_com_dois_nomes_fica_sempre_na_mesma_pasta(self):
        for n in range(20):
            um = criar(self.perfil/f"z{n}/dado.bin", 2*MB)
            for pasta in ("a", "m"):
                (self.perfil/f"{pasta}{n}").mkdir()
                os.link(um, self.perfil/f"{pasta}{n}/dado.bin")
        a = self.analisar()
        tem = {f["nome"]: f["bytes"] for f in a.filhos_de(a.achar(str(self.perfil))) if f["bytes"]}
        self.assertEqual(tem, {f"a{n}": 2*MB for n in range(20)})
        self.assertEqual({Path(x["caminho"]).parent.name for x in a.arquivos()}, set(tem))
        self.assertEqual((a.total[0], a.quantos[0]), (40*MB, 20))

    def test_reler_atualiza_pais(self):
        f = criar(self.perfil/"x/y/a.bin", 4*MB)
        criar(self.perfil/"x/b.bin", 1*MB)
        a = self.analisar()
        f.unlink()
        a.reler(str(self.perfil/"x"))
        self.assertEqual(a.total[a.achar(str(self.perfil/"x"))], 1*MB)
        self.assertEqual(a.total[0], 1*MB)
        self.assertEqual([x["nome"] for x in a.arquivos()], ["b.bin"])

    def test_reler_pasta_que_sumiu(self):
        f = criar(self.perfil/"x/a.bin", 4*MB)
        a = self.analisar()
        f.unlink()
        f.parent.rmdir()
        a.reler(str(f.parent))
        self.assertIsNone(a.achar(str(f.parent)))
        self.assertEqual(a.total[0], 0)
        self.assertNotIn("x", [p["nome"] for p in a.filhos_de(a.achar(str(self.perfil)))])

    def test_parar(self):
        criar(self.perfil/"a.bin", MB)
        a = disco.Analise(str(self.raiz))
        a.parar()
        self.assertFalse(a.varrer())


class TestRegras(Base):
    def test_categorias_somam_o_total(self):
        criar(self.raiz/"Windows/System32/a.dll", 2*MB)
        criar(self.raiz/"Program Files/App/a.exe", 3*MB)
        criar(self.perfil/".ollama/models/blobs/m", 4*MB)
        criar(self.perfil/"Videos/v.mp4", 5*MB)
        criar(Path(self.lugares.temp)/"t.tmp", 6*MB)
        criar(self.roaming/".minecraft/assets/x", 7*MB)
        a = self.analisar()
        c = {n: b for n, b in disco_regras.categorias(a, self.lugares)}
        self.assertEqual((c["Windows"], c["Programas"], c["IAs"], c["Arquivos pessoais"], c["Temporários e caches"], c["Jogos"]),
                         (2*MB, 3*MB, 4*MB, 5*MB, 6*MB, 7*MB))
        self.assertEqual(sum(c.values()), a.total[0])

    def test_ias_com_programa_e_modelos(self):
        criar(self.local/"Programs/Ollama/ollama.exe", 1*MB)
        criar(self.perfil/".ollama/models/blobs/m", 4*MB)
        criar(self.local/"hermes/cache/partials/1.part", 3*MB)
        criar(self.perfil/"Downloads/modelo.gguf", 2*MB)
        a = self.analisar()
        ias = {i["nome"]: i for i in disco_regras.ias(a, self.lugares, {"ollama.exe"})}
        self.assertEqual(ias["Ollama"]["bytes"], 5*MB)
        self.assertTrue(ias["Ollama"]["aberta"])
        self.assertEqual(ias["Hermes"]["bytes"], 3*MB)
        self.assertFalse(ias["Hermes"]["aberta"])
        self.assertNotIn("LM Studio", ias)
        self.assertEqual(ias["Modelos avulsos"]["bytes"], 2*MB)

    def test_limpeza_mede_so_o_que_pode_sair(self):
        criar(Path(self.lugares.temp)/"velho.tmp", 2*MB, dias=5)
        criar(Path(self.lugares.temp)/"novo.tmp", 1*MB)
        criar(self.roaming/"discord/Local State")
        criar(self.roaming/"discord/Cache/x", 3*MB)
        criar(self.roaming/"SemSerElectron/Cache/x", 3*MB)
        itens = {i["id"]: i for i in disco_regras.limpeza(self.lugares, self.analisar())}
        self.assertEqual(itens["temp"]["bytes"], 2*MB)
        self.assertEqual(itens["apps"]["bytes"], 3*MB)

    def test_versoes_antigas_do_harkness_guardam_a_aberta_e_a_mais_nova(self):
        base = self.raiz/"Harkness/versoes"
        for v in ("1.0.9", "1.0.16", "1.0.17", "1.0.18"):
            criar(base/v/"OpenPeriferic.exe", MB)
        item = next(i for i in disco_regras.limpeza(self.lugares, self.analisar()) if i["id"] == "harkness")
        self.assertEqual(sorted(Path(p).name for p in item["caminhos"]), ["1.0.16", "1.0.9"])

    def test_versao_antiga_em_execucao_fica(self):
        base = self.raiz/"Harkness/versoes"
        for v in ("1.0.15", "1.0.16", "1.0.17"):
            criar(base/v/"OpenPeriferic.exe", MB)
        with open(base/"1.0.15/OpenPeriferic.exe", "rb"):  # O Windows também não deixa apagar um programa aberto.
            item = next(i for i in disco_regras.limpeza(self.lugares, self.analisar()) if i["id"] == "harkness")
        self.assertEqual([Path(p).name for p in item["caminhos"]], ["1.0.16"])

    def test_confira_downloads_parados_e_instaladores(self):
        criar(self.local/"hermes/cache/partials/1.part", 12*MB, dias=2)
        criar(self.local/"hermes/cache/partials/2.part", 12*MB, dias=.5)
        criar(self.perfil/"Downloads/pausado.crdownload", 12*MB, dias=.1)
        criar(self.perfil/"Downloads/agora.crdownload", 12*MB)
        criar(self.perfil/"Downloads/Setup.exe", 12*MB, dias=60)
        criar(self.perfil/"Downloads/novo.exe", 12*MB)
        c = disco_regras.conferir(self.analisar(), self.lugares, [])
        self.assertEqual(sorted((i["nome"], i["motivo"]) for i in c),
                         [("1.part", "Download incompleto"), ("2.part", "Download incompleto"), ("Setup.exe", "Instalador antigo")])

    def test_sobras_de_apps_removidos(self):
        criar(self.local/"AppSumido/dados.bin", 60*MB, dias=200)
        criar(self.local/"AppVivo/dados.bin", 60*MB, dias=200)
        criar(self.local/"Recente/dados.bin", 60*MB)
        c = disco_regras.conferir(self.analisar(), self.lugares, [{"nome": "App Vivo 2.0", "pasta": "", "editor": ""}])
        self.assertEqual([(i["nome"], i["motivo"]) for i in c], [("AppSumido", "Sem uso e sem programa instalado")])

    def sobras(self, apps=(), em_uso=()):
        return {(Path(i["caminho"]).parent.name, i["nome"]): i["motivo"]
                for i in disco_regras.conferir(self.analisar(), self.lugares, list(apps), em_uso)}

    def test_sobras_fora_do_appdata(self):
        for lugar in ("Program Files", "Program Files (x86)", "ProgramData"):
            criar(self.raiz/lugar/"JogoAntigo/log.dat", 2*MB, dias=200)
        criar(self.perfil/"AppData/LocalLow/JogoAntigo/log.dat", 60*MB, dias=200)
        self.assertEqual(self.sobras(), {(x, "JogoAntigo"): "Sobra de programa removido" for x in (
            "Program Files", "Program Files (x86)", "ProgramData")} | {("LocalLow", "JogoAntigo"): "Sem uso e sem programa instalado"})

    def test_sobra_so_sem_programa_dentro(self):
        criar(self.raiz/"Program Files/Portatil/dados.bin", 2*MB, dias=200)
        criar(self.raiz/"Program Files/Portatil/bin/Portatil.EXE", 10, dias=200)
        criar(self.raiz/"ProgramData/Driver/a.sys", 2*MB, dias=200)
        self.assertEqual(self.sobras(), {})

    def test_sobra_recente_pequena_ou_instalada_fica_fora(self):
        criar(self.raiz/"Program Files/Recente/a.bin", 2*MB)
        criar(self.raiz/"Program Files/Pequena/a.bin", 1000, dias=200)
        criar(self.raiz/"Program Files/Editora/App Vivo/a.bin", 2*MB, dias=200)
        criar(self.raiz/"Program Files/Outra/a.bin", 2*MB, dias=200)
        self.assertEqual(self.sobras([{"nome": "App Vivo", "pasta": str(self.raiz/"Program Files/Editora/App Vivo"), "editor": "Editora Ltda"},
                                      {"nome": "Nome diferente", "pasta": str(self.raiz/"Program Files/Outra/bin"), "editor": ""}]), {})

    def test_pasta_usada_por_servico_fica_fora(self):
        criar(self.raiz/"ProgramData/Agente/a.bin", 2*MB, dias=200)
        self.assertEqual(len(self.sobras()), 1)
        self.assertEqual(self.sobras(em_uso=[str(self.raiz/"ProgramData/Agente/svc")]), {})

    def test_pastas_do_windows_nunca_sao_sobra(self):
        for p in ("Program Files/Common Files", "Program Files/Windows Defender", "Program Files/WindowsApps", "Program Files/dotnet",
                  "Program Files/Microsoft Office", "Program Files (x86)/Reference Assemblies", "Program Files/ModifiableWindowsApps",
                  "ProgramData/Package Cache", "ProgramData/Microsoft", "ProgramData/USOShared", "ProgramData/regid.1991-06.com.microsoft",
                  "ProgramData/NVIDIA Corporation", "ProgramData/ssh"):
            criar(self.raiz/p/"a.bin", 2*MB, dias=400)
        self.assertEqual(self.sobras(), {})


class TestInstalados(unittest.TestCase):
    def test_caminho_do_servico(self):
        for linha, espera in (('"C:\\Program Files\\X\\svc.exe" -k rede', "C:\\Program Files\\X"),
                              ("C:\\ProgramData\\Meu App\\svc.exe /run", "C:\\ProgramData\\Meu App"),
                              ("\\??\\C:\\ProgramData\\Y\\y.sys", "C:\\ProgramData\\Y"),
                              ("system32\\drivers\\a.sys", ""), ("", "")):
            self.assertEqual(disco_regras.pasta_do_servico(linha), espera)

    def test_em_uso_so_le_o_registro(self):
        pastas = disco_regras.em_uso()
        self.assertTrue(pastas)
        self.assertTrue(all(len(p) > 3 and p[1] == ":" for p in pastas))

    def test_pasta_do_programa(self):
        for local, desinstalar, espera in (
                ("F:/Riot Games/VALORANT/live", "", ("F:\\Riot Games\\VALORANT\\live", False)),
                ('"C:\\Program Files\\X\\"', "", ("C:\\Program Files\\X", False)),
                ("", '"C:\\Program Files\\BlueStacks_nxt\\Un.exe" -tmp', ("C:\\Program Files\\BlueStacks_nxt", True)),
                ("", "C:\\Apps\\Y\\un.exe /S", ("C:\\Apps\\Y", True)),
                ("", "MsiExec.exe /X{ABC}", ("", False)),
                ("", '"C:\\ProgramData\\Package Cache\\{1}\\s.exe" /uninstall', ("", False)),
                ("", "C:\\Windows\\System32\\un.exe", ("", False)), ("C:\\", "", ("", False))):
            self.assertEqual(disco_regras.pasta_do_programa(local, desinstalar), espera)


class TestProtecao(Base):
    def nega(self, *partes, apps=()):
        caminho = str(self.raiz.joinpath(*partes))
        self.assertTrue(disco_regras.protegido(caminho, self.lugares, apps), caminho)

    def permite(self, *partes, apps=()):
        p = self.raiz.joinpath(*partes)
        p.parent.mkdir(parents=True, exist_ok=True)
        self.assertEqual(disco_regras.protegido(str(p), self.lugares, apps), "", str(p))

    def test_nunca_apaga_o_essencial(self):
        self.nega()
        for p in ("Windows", "Windows/System32", "Windows/System32/a.dll", "WINDOWS/system32", "Users", "Users/ana",
                  "Users/ana/Documents", "Users/ana/Desktop", "Users/ana/AppData", "Users/ana/AppData/Local",
                  "Users/ana/AppData/Roaming", "Users/ana/NTUSER.DAT", "Users/bia/foto.jpg", "Program Files",
                  "Program Files/WindowsApps/x", "ProgramData", "ProgramData/Microsoft/x", "pagefile.sys", "hiberfil.sys",
                  "System Volume Information/x", "$Recycle.Bin/x", "Harkness", "Harkness/versoes/1.0.17",
                  "Harkness/versoes/1.0.17/OpenPeriferic.exe", "Users/ana/AppData/Local/Microsoft/Windows/UsrClass.dat",
                  "Users/ana/AppData/Roaming/Microsoft"):
            with self.subTest(p):
                self.nega(p)

    def test_caminho_disfarcado(self):
        self.nega("Users/ana/x/../../../Windows/System32")
        self.nega("Windows/System32.")
        self.nega("Windows/System32/a.dll:fluxo")
        self.assertTrue(disco_regras.protegido("relativo.txt", self.lugares))
        self.assertTrue(disco_regras.protegido(r"\\servidor\pasta\x", self.lugares))
        elo = self.perfil/"elo"
        subprocess.run(["cmd", "/c", "mklink", "/J", str(elo), str(self.raiz/"Windows")], check=True, capture_output=True)
        self.addCleanup(os.rmdir, elo)
        self.nega("Users/ana/elo/System32")

    def test_programa_instalado_sai_pelo_windows(self):
        apps = [{"nome": "Jogo", "pasta": str(self.raiz/"Program Files/Jogo"), "editor": ""}]
        self.nega("Program Files/Jogo", apps=apps)
        self.nega("Program Files/Jogo/a.exe", apps=apps)
        self.permite("Program Files/Resto/a.exe", apps=apps)

    def test_o_que_e_da_pessoa_pode(self):
        for p in ("Users/ana/Videos/a.mp4", "Users/ana/AppData/Local/hermes", "Users/ana/AppData/Local/Temp/x",
                  "Users/ana/.ollama", "workspace/x"):
            with self.subTest(p):
                self.permite(p)


class TestApagar(Base):
    def test_apaga_de_vez_e_conta(self):
        criar(self.perfil/"x/a.bin", 2*MB)
        f = criar(self.perfil/"x/b.txt", 100)
        os.chmod(f, 0o444)
        r = disco_apagar.apagar([str(self.perfil/"x")], "vez", self.lugares)
        self.assertFalse((self.perfil/"x").exists())
        self.assertEqual((r["apagados"], r["falhas"]), (1, []))

    def test_atalho_apagado_nao_leva_o_alvo(self):
        alvo = criar(self.perfil/"real/a.bin")
        (self.perfil/"x").mkdir()
        subprocess.run(["cmd", "/c", "mklink", "/J", str(self.perfil/"x/elo"), str(alvo.parent)], check=True, capture_output=True)
        disco_apagar.apagar([str(self.perfil/"x")], "vez", self.lugares)
        self.assertFalse((self.perfil/"x").exists())
        self.assertTrue(alvo.exists())

    def test_protegido_fica_mesmo_se_pedirem(self):
        f = criar(self.raiz/"Windows/System32/a.dll")
        for modo in ("vez", "lixeira"):
            r = disco_apagar.apagar([str(f)], modo, self.lugares)
            self.assertEqual((r["apagados"], len(r["falhas"])), (0, 1))
        self.assertTrue(f.exists())

    def test_em_uso_e_avisado(self):
        f = criar(self.perfil/"x/a.bin")
        criar(self.perfil/"x/b.bin")
        with open(f, "rb"):
            r = disco_apagar.apagar([str(self.perfil/"x")], "vez", self.lugares)
        self.assertEqual(r["apagados"], 0)
        self.assertIn("em uso", r["falhas"][0]["motivo"])
        self.assertTrue(f.exists())
        self.assertFalse((self.perfil/"x/b.bin").exists())

    def test_lixeira_que_nao_cabe_nao_apaga(self):
        f = criar(self.perfil/"a.bin")
        with patch.object(disco_apagar, "_lixeira", return_value=False):
            r = disco_apagar.apagar([str(f)], "lixeira", self.lugares)
        self.assertTrue(f.exists())
        self.assertIn("Lixeira", r["falhas"][0]["motivo"])

    def test_modo_desconhecido(self):
        f = criar(self.perfil/"a.bin")
        with self.assertRaises(ValueError):
            disco_apagar.apagar([str(f)], "talvez", self.lugares)
        self.assertTrue(f.exists())

    def test_limpar_respeita_idade_e_guarda_a_pasta(self):
        temp = Path(self.lugares.temp)
        velho, novo = criar(temp/"v/velho.tmp", MB, dias=5), criar(temp/"n/novo.tmp", MB)
        r = disco_apagar.limpar(["temp"], self.lugares)
        self.assertFalse(velho.exists())
        self.assertTrue(novo.exists())
        self.assertTrue(temp.exists())
        self.assertEqual(r["bytes"], MB)

    def test_limpar_ignora_nome_desconhecido(self):
        with self.assertRaises(ValueError):
            disco_apagar.limpar(["windows"], self.lugares)

    def test_mover_nao_escreve_por_cima(self):
        f = criar(self.perfil/"a.bin", 50)
        destino = self.raiz/"outro"
        existente = criar(destino/"a.bin", 10)
        r = disco_apagar.mover([str(f)], str(destino), self.lugares)
        self.assertEqual((r["apagados"], existente.stat().st_size), (0, 10))
        self.assertTrue(f.exists())
        existente.unlink()
        self.assertEqual(disco_apagar.mover([str(f)], str(destino), self.lugares)["apagados"], 1)
        self.assertEqual(existente.stat().st_size, 50)

    def test_mover_pasta_para_dentro_dela(self):
        criar(self.perfil/"x/a.bin")
        r = disco_apagar.mover([str(self.perfil/"x")], str(self.perfil/"x/y"), self.lugares)
        self.assertEqual(r["apagados"], 0)
        self.assertTrue((self.perfil/"x/a.bin").exists())


class TestAtendente(Base):
    def atender(self, so_leitura=False):
        self.saida = []
        h = tempfile.TemporaryDirectory()
        self.addCleanup(h.cleanup)
        at = Atendente(self.saida.append, lambda raiz: self.lugares, lambda: [], lambda: set(), Path(h.name), so_leitura)
        at.pedir({"cmd": "analisar", "raiz": str(self.raiz)})
        return at

    def ultima(self, chave):
        return next(s[chave] for s in reversed(self.saida) if chave in s)

    def test_resumo_pastas_e_apagar(self):
        f = criar(self.perfil/"Videos/a.mp4", 3*MB)
        at = self.atender()
        r = self.ultima("resumo")
        self.assertEqual(r["arquivos"], 1)
        self.assertEqual(r["mudancas"], None)
        at.pedir({"cmd": "pasta", "caminho": str(self.perfil/"Videos")})
        p = self.ultima("pasta")
        self.assertEqual([(i["nome"], i["pasta"]) for i in p["itens"]], [("a.mp4", False)])
        at.pedir({"cmd": "apagar", "caminhos": [str(f)], "modo": "vez"})
        self.assertFalse(f.exists())
        self.assertEqual(self.ultima("feito")["apagados"], 1)
        at.pedir({"cmd": "arquivos"})
        self.assertEqual(self.ultima("arquivos")["itens"], [])

    def test_segunda_analise_conta_o_que_cresceu(self):
        criar(self.perfil/"Videos/a.mp4", 3*MB)
        with patch("periferic.disco_processo.MUDOU", MB):
            at = self.atender()
            criar(self.perfil/"Videos/b.mp4", 5*MB)
            at.pedir({"cmd": "analisar", "raiz": str(self.raiz)})
        m = self.ultima("resumo")["mudancas"]
        self.assertEqual([(Path(i["caminho"]).name, i["bytes"]) for i in m["itens"]], [("Videos", 5*MB)])

    def test_so_leitura_nao_apaga(self):
        f = criar(self.perfil/"Videos/a.mp4", 3*MB)
        at = self.atender(so_leitura=True)
        at.pedir({"cmd": "apagar", "caminhos": [str(f)], "modo": "vez"})
        self.assertTrue(f.exists())
        self.assertIn("erro", self.saida[-1])

    def test_apagar_fora_dos_temporarios_nao_mede_tudo_de_novo(self):
        f = criar(self.perfil/"Videos/a.mp4", 3*MB)
        velho = criar(Path(self.lugares.temp)/"velho.tmp", 2*MB, dias=5)
        at = self.atender()
        with patch.object(disco_regras, "medir", wraps=disco_regras.medir) as medir:
            at.pedir({"cmd": "apagar", "caminhos": [str(f)], "modo": "vez"})
            medir.assert_not_called()
            self.assertEqual([i["bytes"] for i in self.ultima("resumo")["limpeza"] if i["id"] == "temp"], [2*MB])
            at.pedir({"cmd": "limpar", "itens": ["temp"]})
        self.assertFalse(velho.exists())
        self.assertEqual([i for i in self.ultima("resumo")["limpeza"] if i["id"] == "temp"], [])

    def test_programas_de_outro_disco_ficam_fora(self):
        self.apps = [{"nome": n, "pasta": p, "editor": "", "bytes": 5, "palpite": False} for n, p in (("Fora", "Q:\\Jogo"), ("Sem pasta", ""))]
        saida = []
        with tempfile.TemporaryDirectory() as h:
            Atendente(saida.append, lambda raiz: self.lugares, lambda: self.apps, set, Path(h)).pedir({"cmd": "analisar", "raiz": str(self.raiz)})
        self.assertEqual([a["nome"] for a in saida[-1]["resumo"]["apps"]], ["Sem pasta"])

    def test_erro_vira_aviso(self):
        at = self.atender()
        at.pedir({"cmd": "pasta", "caminho": "Z:\\nada"})
        self.assertIn("erro", self.saida[-1])


if __name__ == "__main__":
    unittest.main()
