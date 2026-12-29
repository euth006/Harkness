"""Perfis declarativos HarknessHIDLib. Não importa adaptadores nem abre canais HID."""
from dataclasses import dataclass, field
from hashlib import sha256
from http.client import HTTPException
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
from threading import Lock
from time import monotonic
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import HTTPRedirectHandler, Request, build_opener

from . import base
from .atualizacao import origem
from .dispositivos import propria
from .indice import RECURSOS
from .transportes import NOMES as TRANSPORTES

RAIZ = "https://raw.githubusercontent.com/euth006/HarknessHIDLib/main/"
LIMITES = (2_000_000, 48_000, 2_000_000)
LICENCAS = ("Domínio público", "CC0-1.0", "CC-BY-SA-3.0-AT", *(f"CC-BY{sa}-{v}" for sa in ("", "-SA") for v in ("2.0", "2.5", "3.0", "4.0")),
            "MIT", "ISC", "GPL-2.0-only", "GPL-3.0-only", "GPL-2.0", "GPL-3.0")
ESPECIFICACOES = "especificacoes.json"
IDENTIFICADOR = r"[a-z][a-z0-9-]{0,39}"  # Zona de luz ou efeito.
RECURSOS_EXTRAS = "recursos.json"
VERSOES = "versoes.json"
ARQUIVOS = ("index.json", ESPECIFICACOES, RECURSOS_EXTRAS)
LIMITE_3D, LIMITE_PECAS = 5_000_000, 64_000
FALHAS = (OSError, HTTPException, ValueError, RecursionError)
ESTADOS = ("suportada", "ausente", "desconhecida")
# Consultas sem dados que uma ficha pode pedir. Nenhuma altera o dispositivo.
CONSULTAS = {"compx-receptor": (3, 4)}


def exigir(ok):
    if not ok:
        raise ValueError("Dados incompatíveis com o catálogo de perfis.")


def campos(d, nomes):
    exigir(isinstance(d, dict) and d.keys() == set(nomes.split()))


def texto(s, padrao=r"[^<>\x00-\x1f]{1,120}"):
    exigir(isinstance(s, str) and s.strip() and re.fullmatch(padrao, s))


def caminho_perfil(m):
    # Índices anteriores às pastas por modelo não têm "pasta".
    return "/".join(["profiles", *([m["pasta"]] if "pasta" in m else []), m["id"] + ".json"])


def versao(s):
    texto(s, r"[0-9]{1,6}\.[0-9]{1,6}\.[0-9]{1,6}")
    return tuple(map(int, s.split(".")))


def nome_exato(s):
    # "+" e "-" podem distinguir variantes de um mesmo modelo.
    return " ".join(s.casefold().split())


def unico(pares):
    obj = dict(pares)
    exigir(len(obj) == len(pares))
    return obj


def ler(dados, limite):
    exigir(len(dados) <= limite)
    return json.loads(dados.decode("utf8"), object_pairs_hook=unico)


@dataclass(frozen=True)
class Alvo:
    pid: str
    tipo: str
    conexao: str
    interfaces: frozenset
    nomes: frozenset
    driver: str


def detectar(infos, rotas):
    """Instantâneo local sem caminhos, números de série ou identificadores de contêiner."""
    alvos = {}
    for i in infos:
        pid, itens = rotas.get(i.id, (None, ()))
        if i.conflitos or not itens or pid != i.vid_pid:
            continue
        interfaces = frozenset((d.get("usage_page"), d.get("usage")) for d in itens)
        nomes = frozenset(nome_exato(d["product_string"]) for d in itens if d.get("product_string"))
        alvos[i.id] = Alvo(pid, i.tipo, i.conexao.value, interfaces, nomes, i.driver)
    return alvos


def indice(dados):
    obj = ler(dados, LIMITES[0])
    campos(obj, "schema revisao modelos")
    exigir(type(obj["schema"]) is int and obj["schema"] in (1, 2))
    exigir(type(obj["revisao"]) is int and 0 < obj["revisao"] < 2**53)
    modelos = obj["modelos"]
    exigir(isinstance(modelos, list) and 0 < len(modelos) <= 10000)
    ids = set()
    por_pid = {}
    for m in modelos:
        v2 = obj["schema"] == 2
        campos(m, "id tipo sha256 variantes" + (" schema" if v2 else "")
               + (" pasta" if v2 and "pasta" in m else ""))
        if "pasta" in m:
            texto(m["pasta"], r"[A-Za-z0-9](?:[A-Za-z0-9_ %&()+,.\[\]-]{0,98}[A-Za-z0-9_%&()+\[\]-])?")
        if v2:
            exigir(type(m["schema"]) is int and m["schema"] == 2)
        texto(m["id"], r"[a-z0-9][a-z0-9-]{0,63}")
        texto(m["sha256"], r"[a-f0-9]{64}")
        exigir(m["id"] not in ids and isinstance(m["tipo"], str) and m["tipo"] in base.TIPOS)
        ids.add(m["id"])
        variantes = m["variantes"]
        exigir(isinstance(variantes, list) and 1 <= len(variantes) <= 32)
        for v in variantes:
            campos(v, "pid conexao pagina uso nome" + (" nivel" if v2 else ""))
            texto(v["pid"], r"[a-f0-9]{4}:[a-f0-9]{4}")
            if v2:
                exigir(v["nivel"] in ("generica", "experimental"))
                if v["nome"] is None:
                    exigir(v["conexao"] in (None, "com_fio", "sem_fio", "bluetooth"))
                    # Sem nome, só um canal de fabricante serve de confirmação.
                    if v["pagina"] is None:
                        exigir(v["uso"] is None)
                    else:
                        exigir(type(v["pagina"]) is int and 0xff00 <= v["pagina"] <= 65535)
                        exigir(type(v["uso"]) is int and 0 <= v["uso"] <= 65535)
                    por_pid.setdefault(v["pid"], []).append((m, v))
                    continue
            exigir(v["conexao"] in ("com_fio", "sem_fio", "bluetooth"))
            for k in ("pagina", "uso"):
                exigir(type(v[k]) is int and 0 <= v[k] <= 65535)
            texto(v["nome"])
            por_pid.setdefault(v["pid"], []).append((m, v))
    return obj["revisao"], por_pid


def serve(v, alvo):
    """Mesma regra de dispositivos.confirmado. Sem nome nem canal, o VID precisa ser da própria marca."""
    canal = (v["pagina"], v["uso"]) in alvo.interfaces
    if v["nome"] is None:
        return canal if v["pagina"] is not None else propria(alvo.pid)
    return canal and v["conexao"] == alvo.conexao and nome_exato(v["nome"]) in alvo.nomes


def escolher(tabela, alvo):
    pares = [(m, v) for m, v in tabela.get(alvo.pid, ()) if m["tipo"] == alvo.tipo and serve(v, alvo)]
    return pares[0] if len(pares) == 1 else None


def perfil(dados, modelo, revisao, app):
    exigir(sha256(dados).hexdigest() == modelo["sha256"])
    p = ler(dados, LIMITES[1])
    campos(p, "schema revisao id marca modelo minimo imagem variantes"
           + (" conexoes" if "conexoes" in p else ""))
    exigir(type(p["schema"]) is int and p["schema"] == modelo.get("schema", 1)
           and p["schema"] in (1, 2) and p["id"] == modelo["id"])
    exigir(type(p["revisao"]) is int and p["revisao"] == revisao and versao(p["minimo"]) <= app)
    texto(p["marca"])
    texto(p["modelo"])
    def validar_imagem(img):
        campos(img, "sha256 licenca origem" + (" autor" if "autor" in img else ""))
        texto(img["sha256"], r"[a-f0-9]{64}")
        exigir(img["licenca"] in LICENCAS)
        if "autor" in img or img["licenca"].startswith("CC-BY"):
            texto(img.get("autor"))
        texto(img["origem"], r"https://[^\s<>]{1,300}")
    if "conexoes" in p:
        tipos = p["conexoes"]
        exigir(isinstance(tipos, list) and tipos and all(isinstance(t, str) and t in TRANSPORTES for t in tipos))
        exigir(len(set(tipos)) == len(tipos))
    if p["imagem"] is not None:
        validar_imagem(p["imagem"])
    variantes = p["variantes"]
    exigir(isinstance(variantes, list) and len(variantes) == len(modelo["variantes"]))
    for v, esperado in zip(variantes, modelo["variantes"]):
        campos(v, "identificacao adaptador recursos" + (" imagem" if p["schema"] == 2 else "")
               + "".join(" " + k for k in ("familia", "leituras") if p["schema"] == 2 and k in v))
        # Uma família que este aplicativo não conhece é aceita e fica sem driver.
        if v.get("familia") is not None:
            texto(v["familia"], r"[a-z0-9][a-z0-9-]{0,47}")
        if "leituras" in v:
            leituras(v["leituras"])
        exigir(v["identificacao"] == esperado)
        if esperado["nome"] is not None:
            exigir(all(type(v["identificacao"][k]) is int for k in ("pagina", "uso")))
        if v.get("imagem") is not None:
            exigir(p["imagem"] is None)
            validar_imagem(v["imagem"])
        if v["adaptador"] is not None:
            texto(v["adaptador"], r"[a-z0-9_]{1,48}")
        recursos = v["recursos"]
        exigir(isinstance(recursos, dict) and recursos.keys() <= RECURSOS.keys())
        exigir(all(valor in ESTADOS for valor in recursos.values()))
    return p


def leituras(d):
    def inteiro(v, minimo, maximo):
        exigir(type(v) is int and minimo <= v <= maximo)
    campos(d, "bateria")
    b = d["bateria"]
    campos(b, "protocolo ligado consulta nivel carregando")
    exigir(isinstance(b["protocolo"], str) and b["protocolo"] in CONSULTAS)
    campos(b["ligado"], "consulta posicao")
    campos(b["nivel"], "posicao mascara fator")
    inteiro(b["nivel"]["fator"], 1, 100)
    exigir(isinstance(b["carregando"], list) and len(b["carregando"]) <= 4)
    for c in b["carregando"]:
        campos(c, "posicao mascara")
    for consulta in (b["consulta"], b["ligado"]["consulta"]):
        exigir(type(consulta) is int and consulta in CONSULTAS[b["protocolo"]])
    for c in (b["ligado"], b["nivel"], *b["carregando"]):
        inteiro(c["posicao"], 0, 9)
        inteiro(c.get("mascara", 255), 1, 255)


def especificacoes(dados):
    """DPI, botões, taxas, zonas de luz e efeitos por VID:PID. Só informam: nada daqui autoriza comandos.
    O que esta versão não conhece é ignorado, para o arquivo poder crescer sem parar os aplicativos antigos.
    """
    def inteiros(*v):
        exigir(0 < len(v) <= 64 and all(type(x) is int and 0 < x <= 1_000_000 for x in v))

    def medida(campo, d):
        exigir(isinstance(d, dict))
        texto(d.get("fonte"), r"[a-z0-9-]{1,40}")
        if campo == "botoes":
            chaves = ("total",) if "total" in d else ("configuraveis",)
        elif "valores" in d:
            exigir(isinstance(d["valores"], list))
            inteiros(*d["valores"])
            return {"valores": d["valores"], "fonte": d["fonte"]}
        else:
            exigir(campo == "dpi" and "maximo" in d)
            chaves = tuple(k for k in ("minimo", "maximo", "passo") if k in d)
            inteiros(*(d[k] for k in chaves))
            exigir(d.get("minimo", 1) <= d["maximo"])
        inteiros(*(d.get(k) for k in chaves))
        return {k: d[k] for k in (*chaves, "fonte")}

    def iluminacao(d):
        exigir(isinstance(d, dict))
        texto(d.get("fonte"), r"[a-z0-9-]{1,40}")
        if d.get("zonas_do_aparelho") is True:
            return {"zonas_do_aparelho": True, "fonte": d["fonte"]}
        exigir(isinstance(d.get("zonas"), list) and 0 < len(d["zonas"]) <= 16)
        zonas = []
        for z in d["zonas"]:
            exigir(isinstance(z, dict))
            texto(z.get("zona"), IDENTIFICADOR)
            medidas = {k: z[k] for k in ("leds", "linhas", "colunas") if k in z}
            exigir(all(type(x) is int and 0 < x <= 1000 for x in medidas.values()))
            zonas.append({"zona": z["zona"]} | medidas | ({"cor": "unica"} if z.get("cor") == "unica" else {}))
        exigir(len({z["zona"] for z in zonas}) == len(zonas))
        return {"zonas": zonas, "fonte": d["fonte"]}

    def efeitos(d):
        exigir(isinstance(d, dict) and isinstance(d.get("zonas"), dict) and 0 < len(d["zonas"]) <= 16)
        texto(d.get("fonte"), r"[a-z0-9-]{1,40}")
        for zona, lista in d["zonas"].items():
            texto(zona, IDENTIFICADOR)
            exigir(isinstance(lista, list) and 0 < len(lista) <= 64)
            for e in lista:
                texto(e, IDENTIFICADOR)
        return {"zonas": d["zonas"], "fonte": d["fonte"]}

    def funcoes(d):
        exigir(isinstance(d, dict) and isinstance(d.get("lista"), list) and 0 < len(d["lista"]) <= 32)
        texto(d.get("fonte"), r"[a-z0-9-]{1,40}")
        for x in d["lista"]:
            texto(x, r"[a-z0-9_]{1,40}")
        return {"lista": d["lista"], "fonte": d["fonte"]}

    def audio(d):
        exigir(isinstance(d, dict))
        texto(d.get("fonte"), r"[a-z0-9-]{1,40}")
        lidos = {k: d[k] for k in ("taxa_max_hz", "bits_max", "padroes") if k in d}
        exigir(lidos)
        for k, v in lidos.items():
            if k == "padroes":
                exigir(isinstance(v, list) and 0 < len(v) <= 16)
                for x in v:
                    texto(x, r"[a-z0-9_]{1,40}")
            else:
                inteiros(v)
        return lidos | {"fonte": d["fonte"]}

    leitores = {"iluminacao": iluminacao, "efeitos_luz": efeitos, "funcoes": funcoes, "audio": audio}
    obj = ler(dados, LIMITES[0])
    exigir(isinstance(obj, dict) and type(obj.get("schema")) is int and obj["schema"] == 1)
    modelos = obj.get("modelos")
    exigir(isinstance(modelos, dict) and len(modelos) <= 10000)
    resultado = {}
    for pid, campos_modelo in modelos.items():
        lidos = {}
        for campo in ("dpi", "botoes", "taxa_hz", *leitores):
            if isinstance(campos_modelo, dict) and campo in campos_modelo:
                try:
                    lidos[campo] = (leitores[campo](campos_modelo[campo]) if campo in leitores else
                                    medida(campo, campos_modelo[campo]))
                except ValueError:
                    continue
        if lidos:
            resultado[pid] = lidos
    return resultado


def imagem(dados, digest):
    from PySide6.QtCore import QBuffer, QIODevice
    from PySide6.QtGui import QImageReader
    exigir(len(dados) <= LIMITES[2] and sha256(dados).hexdigest() == digest)
    exigir(dados.startswith(b"\x89PNG\r\n\x1a\n") and dados.endswith(b"\0\0\0\0IEND\xaeB\x60\x82"))
    buffer = QBuffer()
    buffer.setData(dados)
    buffer.open(QIODevice.ReadOnly)
    leitor = QImageReader(buffer, b"png")
    leitor.setAutoDetectImageFormat(False)
    size = leitor.size()
    exigir(0 < size.width() <= 2048 and 0 < size.height() <= 2048 and not leitor.supportsAnimation())
    exigir(not leitor.read().isNull())
    return dados


def recursos(dados):
    """Modelos 3D por id de perfil. O que esta versão não conhece é ignorado, como em especificacoes()."""
    obj = ler(dados, LIMITES[0])
    exigir(isinstance(obj, dict) and type(obj.get("schema")) is int and obj["schema"] == 1)
    modelos = obj.get("modelos")
    exigir(isinstance(modelos, dict) and len(modelos) <= 10000)
    resultado = {}
    for id, m in modelos.items():
        d = m.get("modelo3d") if isinstance(m, dict) else None
        if d is None:
            continue
        try:
            exigir(isinstance(d, dict) and d.get("licenca") in LICENCAS)
            texto(d.get("autor"))
            lido = {"credito": f"{d['autor']} · {d['licenca']}"}
            for k in ("glb", "pecas"):
                exigir(isinstance(d.get(k), dict))
                texto(d[k].get("sha256"), r"[a-f0-9]{64}")
                lido[k] = d[k]["sha256"]
            resultado[id] = lido
        except ValueError:
            continue
    return resultado


def modelo_glb(dados, digest):
    """Só GLB fechado em si: um endereço dentro do arquivo faria o Qt abrir outro."""
    exigir(sha256(dados).hexdigest() == digest and len(dados) >= 20)
    exigir(dados[:4] == b"glTF" and int.from_bytes(dados[8:12], "little") == len(dados) and dados[16:20] == b"JSON")
    cena = json.loads(dados[20:20 + int.from_bytes(dados[12:16], "little")].decode("utf8"))
    exigir(isinstance(cena, dict))
    for grupo in ("buffers", "images"):
        itens = cena.get(grupo, [])
        exigir(isinstance(itens, list) and not any("uri" in i for i in itens))
    return dados


def versoes(dados):
    """Linha do tempo da biblioteca, da versão mais antiga para a atual. Cada uma traz o SHA-256 dos arquivos daquele momento."""
    obj = ler(dados, LIMITES[0])
    exigir(isinstance(obj, dict) and type(obj.get("schema")) is int and obj["schema"] == 1)
    exigir(isinstance(obj.get("versoes"), list) and 0 < len(obj["versoes"]) <= 5000)
    lista, anterior = [], (0, -1)
    for v in obj["versoes"]:
        exigir(isinstance(v, dict) and isinstance(v.get("arquivos"), dict))
        texto(v.get("versao"), r"[0-9]{1,6}\.[0-9]{1,6}")
        texto(v.get("data"), r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9:]{8}[+-][0-9]{2}:[0-9]{2}")
        numero = tuple(map(int, v["versao"].split(".")))
        exigir(numero > anterior)
        anterior = numero
        arquivos = {n: d for n, d in v["arquivos"].items() if n in ARQUIVOS}
        for digest in arquivos.values():
            texto(digest, r"[a-f0-9]{64}")
        titulo = v.get("titulo")
        lista.append(dict(versao=v["versao"], data=v["data"], arquivos=arquivos,
                          titulo=" ".join(re.sub(r"[<>\x00-\x1f]", " ", titulo).split())[:120] if isinstance(titulo, str) else ""))
    return lista


def situar(arquivos, linha):
    """Versão da linha do tempo com exatamente estes arquivos, ou None."""
    return next((v for v in reversed(linha) if v["arquivos"] == arquivos), None)


def publicados(tabela, lista, data):
    """Cadastro genérico, só com nome e tipo, dos aparelhos do índice que a lista do app não tem."""
    marcas = sorted({d["marca"] for d in lista.values()}, key=len, reverse=True)
    saida = {}
    for pid, pares in tabela.items():
        modelos = {m["id"]: m for m, _ in pares}
        nome = next(iter(modelos.values())).get("pasta")
        if len(modelos) != 1 or not nome or lista.get(pid, {}).get("origem", base.PUBLICADA) != base.PUBLICADA:
            continue
        marca = next((x for x in marcas if nome.casefold().startswith(x.casefold()+" ")), nome.split()[0])
        saida[pid] = dict(marca=marca, modelo=nome[len(marca):].strip() or nome, tipo=pares[0][0]["tipo"], origem=base.PUBLICADA,
                          protocolo="HID", layout="", matriz=None, imagem=None, conexoes=[], hardware=[], firmware=[],
                          driver="HarknessU", nivel="generica", recursos=[], bateria=["Windows", "HID", "BLE"], atualizado=data)
    return saida


def somar(catalogo):
    """Leva os aparelhos do índice já baixado para a lista do app. Devolve se algo mudou."""
    if not catalogo.tabela:
        return False
    data = catalogo.linha[-1]["data"][:10] if catalogo.linha else "2026-12-28"
    return base.completar(publicados(catalogo.tabela, base.obter()["dispositivos"], data))


def pecas_3d(dados, digest):
    exigir(sha256(dados).hexdigest() == digest)
    obj = ler(dados, LIMITE_PECAS)
    exigir(isinstance(obj, dict) and isinstance(obj.get("pecas"), list))
    return dados


class SemRedirecionar(HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise ValueError("Redirecionamento de catálogo recusado.")


def baixar(caminho, limite):
    url = RAIZ + quote(caminho)
    req = Request(url, headers={"User-Agent": "HarknessHIDLib/1"})
    with build_opener(SemRedirecionar()).open(req, timeout=4) as r:
        exigir(r.geturl() == url and r.status == 200)
        dados = r.read(limite + 1)
        exigir(len(dados) <= limite)
        return dados


def salvar(destino, dados):
    destino.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=destino.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(dados)
            f.flush()
            os.fsync(f.fileno())
        except OSError:
            f.close()
            tmp.unlink(missing_ok=True)
            raise
    try:
        os.replace(tmp, destino)
    finally:
        tmp.unlink(missing_ok=True)


def local(arquivo, limite):
    with arquivo.open("rb") as f:
        dados = f.read(limite+1)
    exigir(len(dados) <= limite)
    return dados


def pacote(dados):
    return sha256(dados).hexdigest().encode() + b"\n" + dados


def conferir(arquivo, limite):
    bruto = local(arquivo, limite+65)
    exigir(len(bruto) >= 65 and pacote(bruto[65:]) == bruto)
    return bruto[65:]


@dataclass(frozen=True)
class Ficha:
    modelo: str
    revisao: int
    adaptador: str | None
    recursos: tuple
    foto: bytes | None
    credito: str
    pid: str = ""
    leituras: dict | None = None
    familia: str | None = None
    especificacoes: dict = field(default_factory=dict)
    modelo3d: tuple | None = None  # Caminho do GLB já conferido e crédito.


class Catalogo:
    """Uma instância por aplicativo, consultada pelos trabalhadores da janela."""
    def __init__(self, pasta=None, obter=baixar, app=None):
        self.pasta = pasta or base.PASTA.parent / "HarknessHIDLib"
        self.obter = obter
        self.app = versao(app or origem()[1])
        self.trava = Lock()
        self.proxima = {}
        self.encerrado = False
        self.tabela = None
        self.revisao = 0
        self.digest = None
        self.conferido = float("-inf")
        self.especificacoes = None
        self.especificacoes_conferidas = float("-inf")
        self.recursos = None
        self.recursos_conferidos = float("-inf")
        self.linha = None
        self.linha_conferida = float("-inf")
        self.fixa = (self.pasta / "fixa").is_file()  # Depois de restaurar, nada se atualiza sozinho.

    def versao_local(self):
        """Versão e data da cópia deste computador, ou None sem cópia."""
        with self.trava:
            self._indice(False)
            v = situar(self._arquivos_locais(), self._versoes(False))
            return (v["versao"], v["data"]) if v else (f"revisão {self.revisao}", "") if self.revisao else None

    def _guardar_anterior(self):
        """Antes de trocar o índice: ele, os dados e as fichas já baixadas. Imagens e modelos 3D não são apagados nas trocas."""
        destino = self.pasta / "anterior"
        try:
            shutil.rmtree(destino, ignore_errors=True)
            (destino / "profiles").mkdir(parents=True, exist_ok=True)
            for arquivo in (*(self.pasta / n.replace(".json", ".cache") for n in ARQUIVOS), *self.pasta.glob("profiles/*.cache")):
                if arquivo.is_file():
                    shutil.copy2(arquivo, destino / arquivo.relative_to(self.pasta))
        except OSError:
            shutil.rmtree(destino, ignore_errors=True)

    def _trocar(self, arquivo, bruto):
        """Guarda a versão anterior antes da primeira troca. No meio de uma atualização, a cópia não é de versão nenhuma."""
        try:
            igual = conferir(arquivo, LIMITES[0]) == bruto
        except FALHAS:
            igual = False
        if not igual and situar(self._arquivos_locais(), self._versoes(False)):
            self._guardar_anterior()
        salvar(arquivo, pacote(bruto))

    def restaurar(self):
        """Volta para a cópia anterior e fica nela até a pessoa pedir para atualizar. Devolve a versão."""
        anterior = self.pasta / "anterior"
        with self.trava:
            try:
                bruto = conferir(anterior / "index.cache", LIMITES[0])
                indice(bruto)
            except FALHAS:
                raise ValueError("Ainda não há versão anterior guardada.") from None
            salvar(self.pasta / "fixa", b"")
            self.fixa = True
            for velho in (*(self.pasta / n.replace(".json", ".cache") for n in ARQUIVOS), *self.pasta.glob("profiles/*.cache")):
                velho.unlink(missing_ok=True)
            salvar(self.pasta / "index-reserva.cache", pacote(bruto))
            for arquivo in anterior.rglob("*.cache"):
                salvar(self.pasta / arquivo.relative_to(anterior), arquivo.read_bytes())
            self.tabela = self.digest = self.especificacoes = self.recursos = None
            self.revisao = 0
        return self.versao_local()[0]

    def comparar(self):
        """Confere a cópia deste computador contra o GitHub, arquivo por arquivo, e só então a atualiza.

        Devolve None sem resposta do GitHub. Uma cópia mais nova que a publicada nunca é trocada.
        """
        with self.trava:
            self._indice(False)
            antes = self._arquivos_locais()
            local = situar(antes, self._versoes(False))
            revisao = self.revisao
            self.proxima = {}
            self.conferido = self.especificacoes_conferidas = self.recursos_conferidos = self.linha_conferida = float("-inf")
            publicados = {}
            try:
                bruto = self._rede("index.json", LIMITES[0])
                revisao_github, _ = indice(bruto)
                publicados["index.json"] = sha256(bruto).hexdigest()
            except FALHAS:
                return None
            for nome in ARQUIVOS[1:]:
                try:
                    publicados[nome] = sha256(self._rede(nome, LIMITES[0])).hexdigest()
                except HTTPError as e:
                    if e.code != 404:
                        return None
                except FALHAS:
                    return None
            linha = self._versoes(True)
            atual, local = situar(publicados, linha), local or situar(antes, linha)
            diferentes = [n for n in ARQUIVOS if antes.get(n) != publicados.get(n)]
            recuo = revisao > revisao_github or bool(local and atual and linha.index(local) > linha.index(atual))
            situacao = "vazia" if not antes else "igual" if not diferentes else "adiantada" if recuo else "atrasada"
            if not recuo:
                self.fixa = False
                (self.pasta / "fixa").unlink(missing_ok=True)
                self.proxima = {}
                self._indice(True)
                self._especificacoes(True)
                self._recursos(True)
            return dict(conferidos=self._arquivos_locais() == publicados, situacao=situacao, diferentes=diferentes, linha=linha, revisao=revisao, revisao_github=revisao_github,
                        local=local and local["versao"], github=atual and atual["versao"])

    def _arquivos_locais(self):
        saida = {}
        for nome in ARQUIVOS:
            try:
                saida[nome] = sha256(conferir(self.pasta / nome.replace(".json", ".cache"), LIMITES[0])).hexdigest()
            except FALHAS:
                continue
        return saida

    def _versoes(self, online):
        """A linha do tempo só anda para a frente: uma resposta mais antiga que a guardada é ignorada."""
        arquivo = self.pasta / "versoes.cache"
        if self.linha is None:
            try:
                self.linha = versoes(conferir(arquivo, LIMITES[0]))
            except FALHAS:
                self.linha = []
        if online and monotonic() >= self.linha_conferida + 21600:
            try:
                bruto = self._rede(VERSOES, LIMITES[0])
                nova = versoes(bruto)
                numero = lambda l: tuple(map(int, l[-1]["versao"].split("."))) if l else (0, 0)
                exigir(numero(nova) >= numero(self.linha))
                self.linha, self.linha_conferida = nova, monotonic()
                salvar(arquivo, pacote(bruto))
            except FALHAS:
                pass
        return self.linha

    def _atual(self, nome, bruto):
        """O GitHub pode entregar por alguns minutos a cópia antiga de um arquivo já trocado. Ela não substitui a nova."""
        linha = self._versoes(True)
        digest = sha256(bruto).hexdigest()
        exigir(not linha or linha[-1]["arquivos"].get(nome) == digest or all(v["arquivos"].get(nome) != digest for v in linha))

    def atualizar(self):
        """Traz o índice publicado para a tela da biblioteca, no máximo a cada cinco minutos."""
        with self.trava:
            self._indice(not self.encerrado, 300)
        return self.tabela

    def limpar(self):
        """Apaga só o que esta classe baixou e esquece o que está na memória. Devolve (apagados, em uso)."""
        with self.trava:
            self.tabela = self.digest = self.especificacoes = self.recursos = self.linha = None
            self.revisao = 0
            self.proxima = {}
            self.conferido = self.especificacoes_conferidas = self.recursos_conferidos = self.linha_conferida = float("-inf")
            apagados = presos = 0
            self.fixa = False
            for padrao in ("*.cache", "fixa", "anterior/*.cache", "anterior/profiles/*.cache", "images/*.png", "profiles/*.cache", "models/*.glb", "models/*.parts.json"):
                for arquivo in list(self.pasta.glob(padrao)):
                    try:
                        arquivo.unlink()
                        apagados += 1
                    except OSError:
                        presos += 1
            return apagados, presos

    def _rede(self, caminho, limite):
        exigir(not self.encerrado and monotonic() >= self.proxima.get(caminho, 0))
        self.proxima[caminho] = monotonic() + 300
        return self.obter(caminho, limite)

    def _indice(self, online, validade=21600):
        caminho = "index.json"
        arquivo = self.pasta / "index.cache"
        reserva = self.pasta / "index-reserva.cache"
        if self.tabela is None:
            self.tabela = {}
            for fonte in (arquivo, reserva):
                try:
                    bruto = conferir(fonte, LIMITES[0])
                    self.revisao, self.tabela = indice(bruto)
                    self.digest = sha256(bruto).digest()
                    break
                except FALHAS:
                    continue
        if not online or self.fixa or monotonic() < max(self.conferido + validade, self.proxima.get(caminho, 0)):
            return
        try:
            bruto = self._rede(caminho, LIMITES[0])
            digest = sha256(bruto).digest()
            if digest != self.digest:
                revisao, tabela = indice(bruto)
                # Já houve duas publicações com a mesma revisão. Aí quem decide é a linha do tempo.
                exigir(revisao > self.revisao or revisao == self.revisao and self._versoes(True)
                       and self.linha[-1]["arquivos"].get(caminho) == digest.hex())
                integro = pacote(bruto)
                if self.digest:
                    self._guardar_anterior()
                salvar(arquivo, integro)
                self.revisao, self.tabela, self.digest = revisao, tabela, digest
                salvar(reserva, integro)
            self.conferido = monotonic()
        except FALHAS:
            pass

    def _especificacoes(self, online):
        arquivo = self.pasta / "especificacoes.cache"
        if self.especificacoes is None:
            try:
                self.especificacoes = especificacoes(conferir(arquivo, LIMITES[0]))
            except FALHAS:
                self.especificacoes = {}
        if online and not self.fixa and monotonic() >= self.especificacoes_conferidas + 21600:
            try:
                bruto = self._rede(ESPECIFICACOES, LIMITES[0])
                self._atual(ESPECIFICACOES, bruto)
                self.especificacoes = especificacoes(bruto)
                self.especificacoes_conferidas = monotonic()
                self._trocar(arquivo, bruto)
            except FALHAS:
                pass
        return self.especificacoes

    def _recursos(self, online):
        arquivo = self.pasta / "recursos.cache"
        if self.recursos is None:
            try:
                self.recursos = recursos(conferir(arquivo, LIMITES[0]))
            except FALHAS:
                self.recursos = {}
        if online and not self.fixa and monotonic() >= self.recursos_conferidos + 21600:
            try:
                bruto = self._rede(RECURSOS_EXTRAS, LIMITES[0])
                self._atual(RECURSOS_EXTRAS, bruto)
                self.recursos = recursos(bruto)
                self.recursos_conferidos = monotonic()
                self._trocar(arquivo, bruto)
            except FALHAS:
                pass
        return self.recursos

    def _modelo3d(self, id, online):
        """GLB e manifesto lado a lado, com o mesmo nome, como a prévia espera. Sem os dois, não há modelo."""
        d = self._recursos(online).get(id)
        if not d:
            return None
        glb = self.pasta / "models" / f"{d['glb'][:32]}-{d['pecas'][:16]}.glb"
        try:
            for arquivo, chave, sufixo, limite, valida in (
                    (glb.with_suffix(".parts.json"), "pecas", ".json", LIMITE_PECAS, pecas_3d),
                    (glb, "glb", ".glb", LIMITE_3D, modelo_glb)):
                try:
                    valida(local(arquivo, limite), d[chave])
                except FALHAS:
                    exigir(online)
                    salvar(arquivo, valida(self._rede(f"models/{d[chave]}{sufixo}", limite), d[chave]))
        except FALHAS:
            return None
        return str(glb), d["credito"]

    def _foto(self, meta, online):
        if not meta:
            return None
        digest = meta["sha256"]
        caminho = f"images/{digest}.png"
        arquivo = self.pasta / caminho
        try:
            return imagem(local(arquivo, LIMITES[2]), digest)
        except FALHAS:
            exigir(online)
        dados = imagem(self._rede(caminho, LIMITES[2]), digest)
        salvar(arquivo, dados)
        return dados

    def _modelo(self, m, identificacao, online):
        # O recibo conserva a identificação da última revisão íntegra de cada
        # modelo, mesmo se o índice já avançou e o novo PNG ainda não chegou.
        caminho = caminho_perfil(m)
        arquivo = self.pasta / f"profiles/{m['id']}.json.cache"

        def foto_da_variante(p, rede):
            opcoes = [v for v in p["variantes"] if v["identificacao"] == identificacao]
            exigir(len(opcoes) == 1)
            return self._foto(opcoes[0].get("imagem") or p["imagem"], rede)
        anterior = None
        try:
            recibo, bruto = conferir(arquivo, LIMITES[1]+32001).split(b"\n", 1)
            rev, _ = indice(recibo)
            antigo = ler(recibo, 32000)["modelos"][0]
            exigir(antigo["id"] == m["id"] and antigo["tipo"] == m["tipo"] and rev <= self.revisao)
            if rev == self.revisao:
                exigir(m == antigo)
            p = perfil(bruto, antigo, rev, self.app)
            foto = foto_da_variante(p, online and rev == self.revisao)
            anterior = (p, foto)
            if rev == self.revisao:
                return anterior
        except FALHAS:
            pass
        if online:
            try:
                bruto = self._rede(caminho, LIMITES[1])
                p = perfil(bruto, m, self.revisao, self.app)
                foto = foto_da_variante(p, True)
                recibo = json.dumps(dict(schema=p["schema"], revisao=self.revisao, modelos=[m])).encode()
                exigir(len(recibo) <= 32000)
                salvar(arquivo, pacote(recibo+b"\n"+bruto))
                return p, foto
            except FALHAS:
                pass
        return anterior

    def resolver(self, alvos, online=True):
        if not alvos or self.encerrado:
            return {}
        with self.trava:
            self._indice(online)
            resultado, vistos, modelos3d = {}, {}, {}
            for uid, alvo in alvos.items():
                if self.encerrado:
                    break
                par = escolher(self.tabela, alvo)
                if not par:
                    continue
                m, identificacao = par
                chave = (m["id"], m["variantes"].index(identificacao))
                if chave not in vistos:
                    vistos[chave] = self._modelo(m, identificacao, online)
                pacote = vistos[chave]
                if pacote is None:
                    continue
                p, foto = pacote
                variantes = [v for v in p["variantes"] if v["identificacao"] == identificacao]
                if len(variantes) != 1:
                    continue
                v = variantes[0]
                if m["id"] not in modelos3d:
                    modelos3d[m["id"]] = self._modelo3d(m["id"], online) if m["tipo"] == "mouse" else None
                adaptador = alvo.driver if v["adaptador"] == alvo.driver != "HarknessU" else None
                meta = v.get("imagem") or p["imagem"]
                credito = " · ".join(meta[k] for k in ("autor", "licenca", "origem") if k in meta) if meta else ""
                resultado[uid] = Ficha(f'{p["marca"]} {p["modelo"]}', p["revisao"], adaptador,
                                       tuple(v["recursos"].items()), foto, credito,
                                       alvo.pid, v.get("leituras"), v.get("familia"),
                                       self._especificacoes(online).get(alvo.pid, {}), modelos3d[m["id"]])
            return resultado
