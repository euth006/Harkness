"""Gera e testa uma distribuição local. Não acessa Git, rede ou hardware."""
from collections import defaultdict
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import sys
from tempfile import TemporaryDirectory
import unicodedata
from urllib.parse import quote
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "interface"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtWidgets import QApplication
from periferic import base, compatibilidade as c, funcoes, ligacao, transportes, zonas_luz
from periferic.dispositivos import propria
from periferic.drivers.headsets import MODELOS
from periferic.indice import CATEGORIAS
from periferic.informacoes import medida
from ui.imagens import ilustracao

CONEXAO = {"usb": "com_fio", "2.4ghz": "sem_fio", "bluetooth": "bluetooth"}
ESPECIAIS = {
    "373b:11cb": (0xff02, 2, "ATK N9 PRO Dongle"),
    "373b:11ca": (0xc, 1, "ATK N9 PRO"),
    # Outros receptores Compx usam o mesmo nome, mas não têm este canal.
    "25a7:fa7e": (0xff04, 2, "2.4G Wireless Receiver"),
    "3151:502d": (1, 6, "ATTACK SHARK X68 HE"),
}
# Aumente a cada publicação, pois o app só aceita um índice com revisão maior.
# Antes do commit na HarknessHIDLib, conte a mudança na linha do tempo: python -m studio.versoes --registrar "título" <clone>, no Harkness Studio.
REVISAO = 10
# Somente leituras conferidas em um aparelho real.
LEITURAS = {
    "25a7:fa7e": {"bateria": {
        "protocolo": "compx-receptor",
        "ligado": {"consulta": 3, "posicao": 0},
        "consulta": 4,
        "nivel": {"posicao": 0, "mascara": 127, "fator": 10},
        "carregando": [{"posicao": 0, "mascara": 128}, {"posicao": 1, "mascara": 255}],
    }},
}
PERMITIDO = re.compile(r"(?:index|especificacoes)\.json|profiles/[^/\\]{1,100}/(?:[a-z0-9-]{1,64}\.json|README\.md)|images/[a-f0-9]{64}\.png")


ESPECIFICACOES = RAIZ / "tools/especificacoes.json"  # Gerado por gerar_especificacoes.py e gerar_iluminacao.py.
RESUMOS = {"iluminacao": zonas_luz.resumo, "efeitos_luz": zonas_luz.resumo_efeitos,
           "funcoes": funcoes.resumo, "audio": funcoes.resumo_audio}
DO_TIPO = {"mouse": {"dpi", "botoes", "taxa_hz"}, "headset": {"funcoes"}, "controle": {"funcoes"}, "microfone": {"audio"}}


def codificar(obj):
    return (json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()


def nome_pasta(marca, modelo):
    return f"{marca} {modelo}".replace("/", "-")


def seletor(pid, d):
    links = d["conexoes"]
    link = CONEXAO[links[0]] if len(links) == 1 else None
    nome = pagina = uso = None
    if pid[:4] == "046d" and 0x1000 <= int(pid[5:], 16) < 0x5000:
        link = "sem_fio"  # Número interno do receptor, que o Windows não mostra como PID.
    # O VID da própria marca dispensa o nome, e o canal VIA confirma o teclado.
    if propria(pid):
        pass
    elif d["protocolo"] == "VIA":
        pagina, uso = ligacao.VIA
    # Nos demais, um filtro de igualdade, sem inferir que o produto anuncia esse nome.
    elif link and not re.search(r"compartilhado|receptor|receiver|combo|/", d["modelo"], re.I):
        if pid in ESPECIAIS:
            pagina, uso, nome = ESPECIAIS[pid]
        elif d["tipo"] in ("mouse", "teclado"):
            pagina, uso, nome = 1, (2 if d["tipo"] == "mouse" else 6), d["modelo"]
        elif pid in MODELOS:
            pagina, uso = MODELOS[pid][:2]
            nome = d["modelo"]
    return dict(pid=pid, conexao=link, pagina=pagina, uso=uso, nome=nome, nivel=d["nivel"])


def exportar_png(pid, db, arquivos):
    meta = db["dispositivos"][pid]["imagem"]
    if not meta:
        return None
    pix = ilustracao(pid, db["versao"])
    buf = QBuffer()
    c.exigir(buf.open(QIODevice.WriteOnly) and pix.save(buf, "PNG"))
    dados = bytes(buf.data())
    digest = sha256(dados).hexdigest()
    arquivos[f"images/{digest}.png"] = c.imagem(dados, digest)
    fonte, caminho = meta["origem"].split(":", 1)
    url = db["fontes"][fonte].replace("/tree/", "/blob/") + quote(caminho)
    autor = {"autor": meta["autor"]} if "autor" in meta else {}
    return dict(sha256=digest, licenca=meta["licenca"], origem=url, **autor)


def especificacoes():
    return json.loads(ESPECIFICACOES.read_text("utf-8"))


def validar_especificacoes(dados, dispositivos):
    """Fica fora das fichas porque o app recusa uma ficha com campos que não conhece."""
    inteiros = lambda v: all(type(x) is int and x > 0 for x in v)
    c.exigir(dados.keys() == {"schema", "fontes", "modelos"} and dados["schema"] == 1)
    for f in dados["fontes"].values():
        c.exigir(f.keys() == {"licenca", "url"} and f["url"].startswith("https://"))
    for pid, campos in dados["modelos"].items():
        c.exigir(campos and campos.keys() <= {"iluminacao", "efeitos_luz"} | DO_TIPO.get(dispositivos[pid]["tipo"], set()))
        for campo, d in campos.items():
            c.exigir(d.get("fonte") in dados["fontes"])
            c.exigir(re.fullmatch(r"[\w@-][\w@./-]*", d.get("arquivo", "a")) and ".." not in d.get("arquivo", ""))
            v = {k: x for k, x in d.items() if k not in ("fonte", "arquivo")}
            if campo == "iluminacao":
                c.exigir(v == {"zonas_do_aparelho": True} or v.keys() == {"zonas"} and 0 < len(v["zonas"]) <= 16)
                zonas = [z.get("zona") for z in v.get("zonas", ())]
                c.exigir(len(set(zonas)) == len(zonas) and set(zonas) <= zonas_luz.NOMES.keys())
                for z in v.get("zonas", ()):
                    c.exigir(z.keys() <= {"zona", "leds", "linhas", "colunas", "cor"} and z.get("cor", "unica") == "unica")
                    c.exigir(("linhas" in z) == ("colunas" in z) and inteiros(x for k, x in z.items() if k not in ("zona", "cor")))
            elif campo == "efeitos_luz":
                mapa = {z["zona"] for z in campos.get("iluminacao", {}).get("zonas", ())}
                c.exigir(v.keys() == {"zonas"} and v["zonas"] and v["zonas"].keys() <= mapa)
                c.exigir(all(e and set(e) <= zonas_luz.EFEITOS.keys() for e in v["zonas"].values()))
            elif campo == "funcoes":
                c.exigir(v.keys() == {"lista"} and v["lista"] and len(set(v["lista"])) == len(v["lista"]))
                c.exigir(set(v["lista"]) <= funcoes.FUNCOES.keys())
            elif campo == "audio":
                c.exigir(v and v.keys() <= {"taxa_max_hz", "bits_max", "padroes"} and set(v.get("padroes", ())) <= funcoes.PADROES.keys())
                c.exigir(inteiros(x for k, x in v.items() if k != "padroes") and v.get("padroes", True))
            elif campo == "botoes":
                c.exigir(len(v) == 1 and v.keys() <= {"total", "configuraveis"} and inteiros(v.values()))
            elif "valores" in v or campo == "taxa_hz":
                c.exigir(v.keys() == {"valores"} and v["valores"] and inteiros(v["valores"]))
                c.exigir(v["valores"] == sorted(set(v["valores"])))
            else:
                c.exigir("maximo" in v and v.keys() <= {"minimo", "maximo", "passo"} and inteiros(v.values()))
                c.exigir(v.get("minimo", 1) <= v["maximo"])


def linhas_especificacoes(dados, pids):
    saida = []
    for campo, titulo, unidade in (("dpi", "DPI", ""), ("botoes", "Botões", ""), ("taxa_hz", "Taxa de resposta", " Hz"),
                                   ("iluminacao", "Zonas de luz", ""), ("efeitos_luz", "Efeitos de luz", ""),
                                   ("funcoes", "Funções do aparelho", ""), ("audio", "Áudio", "")):
        grupos = defaultdict(list)
        for pid in pids:
            d = dados["modelos"].get(pid, {}).get(campo)
            if d:
                grupos[titulo + (" configuráveis" if "configuraveis" in d else ""), RESUMOS.get(campo, medida)(d) + unidade].append(pid)
        for (nome, valor), quais in grupos.items():
            onde = "" if len(quais) == len(pids) else " (" + ", ".join(f"`{p.upper()}`" for p in quais) + ")"
            saida.append(f"**{nome}:** {valor}{onde}  ")
    return saida


def origem_especificacoes(dados, pids):
    links = {}
    for pid in pids:
        for d in dados["modelos"].get(pid, {}).values():
            links[dados["fontes"][d["fonte"]]["url"] + d.get("arquivo", "")] = d["fonte"]
    return "Especificações: " + " · ".join(f"[{nome}]({url})" for url, nome in links.items()) if links else None


def paginas(arquivos):
    """Página com imagem, conexão e identificadores, que o GitHub mostra ao abrir a pasta do modelo."""
    partes = defaultdict(list)
    dados = especificacoes()
    for m in json.loads(arquivos["index.json"])["modelos"]:
        p = json.loads(arquivos[c.caminho_perfil(m)])
        imagens = {}
        for v in p["variantes"]:
            img = v["imagem"] or p["imagem"]
            if img:
                imagens[img["sha256"]] = img
        nome = f"{p['marca']} {p['modelo']}"
        pids = [v["identificacao"]["pid"] for v in p["variantes"]]
        texto = [f"# {nome}", ""]
        for digest in imagens:
            texto += [f'<img src="../../images/{digest}.png" alt="{nome}" width="360">', ""]
        texto += [f"**Categoria:** {CATEGORIAS[m['tipo']]}  ",
                  f"**Conexão:** {transportes.descrever(p.get('conexoes', ()))}  ",
                  *linhas_especificacoes(dados, pids),
                  "**VID:PID:** " + ", ".join(f"`{pid.upper()}`" for pid in pids), ""]
        if origem := origem_especificacoes(dados, pids):
            texto += [origem, ""]
        for img in imagens.values():
            texto.append("Imagem: " + " · ".join([*([img["autor"]] if "autor" in img else []),
                                                  img["licenca"], f"[origem]({img['origem']})"]))
        if not imagens:
            texto.append("Este modelo ainda não tem imagem com licença que permita publicar.")
        partes["profiles/" + m["pasta"] + "/README.md"].append("\n".join(texto) + "\n")
    return {k: "\n".join(v).encode() for k, v in partes.items()}


def gerar(db):
    tipos = transportes.todos(db["dispositivos"])
    grupos = defaultdict(list)
    for pid, d in sorted(db["dispositivos"].items()):
        grupos[d["marca"], d["modelo"]].append((pid, d))
    arquivos, modelos, pastas = {}, [], {}
    for (marca, produto), itens in sorted(grupos.items()):
        tipo = itens[0][1]["tipo"]
        nome = produto[len(marca)+1:] if produto.lower().startswith(marca.lower()+" ") else produto
        slug = unicodedata.normalize("NFKD", (marca+" "+nome).lower())
        slug = re.sub("[^a-z0-9]+", "-", slug).strip("-")[:52] or "hid"
        chave = slug + "-" + sha256(codificar([marca, produto])).hexdigest()[:10]
        variantes = []
        for pid, d in itens:
            c.exigir(d["tipo"] == tipo)
            identificacao = seletor(pid, d)
            driver = "logitech_hidpp" if pid == "046d:c08b" else d["driver"]
            if driver == "HarknessU":
                driver = None
            recursos = ["bateria", "firmware"]
            if tipo in ("mouse", "teclado"):
                recursos.extend(["iluminacao", "remapeamento", "polling"])
            if tipo == "mouse":
                recursos.extend(["dpi", "botoes"])
            variantes.append(dict(identificacao=identificacao, adaptador=driver,
                                  familia=ligacao.familia_do_cadastro(pid, d),
                                  recursos=dict.fromkeys(recursos, "desconhecida"),
                                  imagem=exportar_png(pid, db, arquivos)))
            if pid in LEITURAS:
                variantes[-1]["leituras"] = LEITURAS[pid]
                variantes[-1]["recursos"].update(dict.fromkeys(LEITURAS[pid], "suportada"))
        comum = variantes[0]["imagem"]
        if all(v["imagem"] == comum for v in variantes):
            for v in variantes:
                v["imagem"] = None
        else:
            comum = None
        # As variantes de um modelo têm sempre as mesmas conexões.
        conexoes = {"conexoes": list(tipos[itens[0][0]])} if tipos[itens[0][0]] else {}
        bruto = codificar(dict(schema=2, revisao=REVISAO, id=chave, marca=marca, modelo=nome,
                               minimo="0.0.0", imagem=comum, variantes=variantes, **conexoes))
        # Nomes que só mudam em maiúsculas dividem a pasta, como o Windows exige.
        pasta = nome_pasta(marca, nome)
        pasta = pastas.setdefault(pasta.casefold(), pasta)
        m = dict(schema=2, id=chave, tipo=tipo, pasta=pasta, sha256=sha256(bruto).hexdigest(),
                 variantes=[v["identificacao"] for v in variantes])
        arquivos[c.caminho_perfil(m)] = bruto
        modelos.append(m)
    arquivos["index.json"] = codificar(dict(schema=2, revisao=REVISAO, modelos=modelos))
    return arquivos


def validar(arquivos, db, cache):
    rev, tabela = c.indice(arquivos["index.json"])
    refs, pids, alvos = {"index.json"}, set(), {}
    for m in json.loads(arquivos["index.json"])["modelos"]:
        caminho = c.caminho_perfil(m)
        refs.add(caminho)
        p = c.perfil(arquivos[caminho], m, rev, (0, 0, 0))
        for v in p["variantes"]:
            s = v["identificacao"]
            pid = s["pid"]
            c.exigir(pid not in pids)
            pids.add(pid)
            img = v["imagem"] or p["imagem"]
            if img:
                refs.add(f"images/{img['sha256']}.png")
            alvo = c.Alvo(pid, m["tipo"], s["conexao"], frozenset([(s["pagina"], s["uso"])]),
                          frozenset([c.nome_exato(s["nome"] or "outro nome")]), v["adaptador"] or "HarknessU")
            if not s["nome"] and not s["pagina"] and not propria(pid):
                c.exigir(c.escolher(tabela, alvo) is None)
                continue
            c.exigir(c.escolher(tabela, alvo) == (m, s))
            alvos[pid] = alvo
    c.exigir(pids == db["dispositivos"].keys() and refs == arquivos.keys())
    def obter(path, limite):
        c.exigir(path in arquivos and len(arquivos[path]) <= limite)
        return arquivos[path]
    resultado = c.Catalogo(cache, obter, "0.0.0").resolver(alvos)
    c.exigir(resultado.keys() == alvos.keys())
    c.exigir(c.Catalogo(cache, obter, "0.0.0").resolver(alvos, online=False) == resultado)
    print(len(pids), "IDs,", len(alvos), "seletores testados,", len(pids)-len(alvos), "somente consulta")


def main():
    app = QApplication.instance() or QApplication([])
    db = base.ATIVA = base.validar(base.EMBUTIDA.read_bytes())
    saida = RAIZ / "privado"
    saida.mkdir(exist_ok=True)
    arquivos = gerar(db)
    with TemporaryDirectory(dir=saida) as tmp:
        pasta = Path(tmp)
        validar(arquivos, db, pasta / "cache")
        validar_especificacoes(especificacoes(), db["dispositivos"])
        arquivos |= paginas(arquivos)
        arquivos["especificacoes.json"] = ESPECIFICACOES.read_bytes()
        raiz = pasta / "HarknessHIDLib"
        zipfile = pasta / "HarknessHIDLib.zip"
        lista = pasta / "HarknessHIDLib-arquivos.txt"
        revisao = pasta / "HarknessHIDLib-revisao"
        revisao.mkdir()
        fontes = {k:v for k,v in db["fontes"].items() if v.startswith("https://")}
        (revisao / "fontes.json").write_bytes(codificar(fontes))
        for k in fontes:
            shutil.copyfile(RAIZ / "interface/ui/fotos/database" / (k+".txt"), revisao / (k+".txt"))
        with ZipFile(zipfile, "w") as z:
            for path, dados in sorted(arquivos.items()):
                c.exigir(PERMITIDO.fullmatch(path))
                file = raiz / path
                file.parent.mkdir(exist_ok=True, parents=True)
                file.write_bytes(dados)
                z.writestr(ZipInfo(path), dados, compress_type=ZIP_DEFLATED)
        with ZipFile(zipfile) as z:
            c.exigir(z.namelist() == sorted(arquivos))
            for path, dados in arquivos.items():
                c.exigir(z.read(path) == dados == (raiz/path).read_bytes())
        lista.write_text("".join(f"{sha256(arquivos[k]).hexdigest()}  {k}\n" for k in sorted(arquivos)),
                         encoding="utf8")
        destinos = [raiz, zipfile, lista, revisao]
        for item in destinos:
            if (saida/item.name).exists():
                raise FileExistsError(f"Saída já existente, preserve a revisão anterior em outra pasta: {item.name}")
        for item in destinos:
            item.rename(saida/item.name)
        print(len(arquivos), "arquivos,", sum(k.endswith(".png") for k in arquivos), "PNGs")


if __name__ == "__main__":
    main()
