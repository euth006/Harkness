"""Canais públicos e instalação verificada do OpenPeriferic."""
import time
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from typing import NamedTuple
import re
from pathlib import Path
from urllib.request import Request, urlopen

INSTALADOR = "OpenPeriferic-Setup.exe"
REPOSITORIO = "euth006/Harkness"


def repositorio(nome):
    """O repositório se chamava OpenPeriferic, e as versões daquela época ainda gravam esse nome."""
    return REPOSITORIO if nome == "euth006/OpenPeriferic" else nome


class Pacote(NamedTuple):
    versao: str
    url: str
    tamanho: int
    digest: str
    notas: str = ""
    canal: str = "beta"


def origem():
    arquivo = Path(__file__).with_name("versao.json")
    if not arquivo.is_file():
        return REPOSITORIO, "0.0.0"
    dados = json.loads(arquivo.read_text("utf-8-sig"))
    return repositorio(dados["repositorio"]), dados["versao"]


def edicao():
    if not getattr(sys, "frozen", False):
        return "Preview"
    meta = json.loads(Path(__file__).with_name("versao.json").read_text("utf-8-sig"))
    return ("Estável " if meta.get("canal")=="estavel" else "Beta ") + meta["versao"]


def nome_app():
    return "Harkness" + {"Estável":"", "Beta":" Beta", "Preview":" Preview"}[edicao().split()[0]]


def numero(valor):
    if not re.fullmatch(r"\d{1,9}\.\d{1,9}\.\d{1,9}", valor):
        raise ValueError("Versão inválida")
    return tuple(map(int, valor.split(".")))


def consultar(repo, atual, canal="beta", historico=None):
    beta = canal == "beta"
    if not re.fullmatch(r"[a-zA-Z0-9-]+/[a-zA-Z0-9_-]+", repo):
        raise ValueError("Repositório inválido")
    req = Request(f"https://api.github.com/repos/{repo}/releases?per_page=100",
                  headers={"Accept":"application/vnd.github+json", "User-Agent":"OpenPeriferic/"+atual})
    with urlopen(req, timeout=6) as resposta:
        dados = json.loads(resposta.read(1024*1024))
    if not isinstance(dados, list):
        raise ValueError("Resposta inválida do GitHub.")
    pacotes = []
    for release in dados:
        if release.get("draft") or release.get("prerelease") is not beta:
            continue
        tag = release.get("tag_name", "")
        if not re.fullmatch(r"v[0-9]{1,9}\.[0-9]{1,9}\.[0-9]{1,9}" + ("-beta" if beta else ""), tag):
            continue
        nova = tag[1:].removesuffix("-beta")
        notas = str(release.get("body") or "")[:6000]
        if historico is not None:
            historico.append(tag+"\n"+notas)
        url = f"https://github.com/{repo}/releases/download/{tag}/{INSTALADOR}"
        for a in release.get("assets", []):
            if a.get("browser_download_url") == url and a.get("state") == "uploaded":
                pacotes.append(Pacote(nova, url, a.get("size", 0), a.get("digest") or "", notas, canal))
                break
        else:
            if numero(nova) > numero(atual):
                raise ValueError("Instalador ausente")
    if not pacotes and atual == "0.0.0":
        return None
    melhor = max(pacotes, key=lambda p: numero(p.versao), default=None)
    return melhor if melhor and numero(melhor.versao) > numero(atual) else None


def verificar(canal="beta", historico=None):
    try:
        repo, atual = origem()
        if not repo:
            return None, "Cópia de desenvolvimento sem repositório configurado."
        instalado = "estavel" if edicao().startswith("Estável") else "beta"
        nova = consultar(repo, atual if instalado==canal else "0.0.0", canal, historico)
        rotulo = "Beta" if canal=="beta" else "Estável"
        if nova:
            aviso = "" if getattr(sys, "frozen", False) else (
                "\nA instalação será feita separadamente do código-fonte.")
            return nova, f"{rotulo} {nova.versao} disponível. Edição atual: {edicao()}.{aviso}"
        if not getattr(sys, "frozen", False):
            return None, f"Preview local. Nenhuma versão {rotulo} disponível para instalar."
        return None, f"Sem atualização disponível no canal {rotulo}."
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None, "Não foi possível verificar a versão no GitHub. Tente novamente mais tarde."

def destino():
    if getattr(sys, "frozen", False):
        pasta = Path(sys.executable).parent
        if pasta.parent.name == "versoes":
            return pasta.parent.parent
        return pasta
    return Path(os.environ["LOCALAPPDATA"]) / "Programs" / "OpenPeriferic"


def baixar(pacote, arquivo, progresso):
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", pacote.digest) or not 0 < pacote.tamanho <= 1024**3:
        raise ValueError("O GitHub não forneceu dados de integridade válidos.")
    soma = hashlib.sha256()
    inicio = time.monotonic()
    recebido = 0
    ultimo = -1
    with urlopen(pacote.url, timeout=30) as resposta, arquivo.open("xb") as f:
        while bloco := resposta.read(256*1024):
            recebido += len(bloco)
            if recebido > pacote.tamanho:
                raise ValueError("Tamanho incorreto do instalador.")
            f.write(bloco)
            soma.update(bloco)
            atual = recebido * 100 // pacote.tamanho
            if atual != ultimo:
                velocidade = recebido / max(.01,time.monotonic()-inicio) / 1048576
                progresso(f"Baixando atualização · {atual}% · {velocidade:.1f} MB/s", atual)
                ultimo = atual
    progresso("Verificando integridade", -1)
    if recebido != pacote.tamanho or "sha256:" + soma.hexdigest() != pacote.digest:
        raise ValueError("O arquivo está incompleto ou foi alterado. Instalação cancelada.")


def instalar(pacote, progresso):
    numero(pacote.versao)
    raiz = destino()
    pasta = raiz / "versoes" / pacote.versao
    exe = pasta / "OpenPeriferic.exe"
    with tempfile.TemporaryDirectory(prefix="OpenPeriferic-", ignore_cleanup_errors=True) as tmp:
        arquivo = Path(tmp) / INSTALADOR
        baixar(pacote, arquivo, progresso)
        progresso("Instalando a versão " + pacote.versao, -1)
        args = [str(arquivo), "/SP-", "/VERYSILENT", "/SUPPRESSMSGBOXES",
                "/NORESTART", "/NOCLOSEAPPLICATIONS", "/NORESTARTAPPLICATIONS",
                "/DIR=" + str(raiz), "/OPINTERNO=1"]
        with subprocess.Popen(args, cwd=tmp) as proc:
            ultimo = -1
            while True:
                try:
                    codigo = proc.wait(timeout=0.25)
                    break
                except subprocess.TimeoutExpired:
                    try:
                        n = int((Path(tmp)/"progresso.txt").read_text("ascii"))
                    except (OSError, ValueError):
                        continue
                    if ultimo < n < 100:
                        progresso("Instalando a versão " + pacote.versao, n)
                        ultimo = n
        if codigo:
            raise OSError(f"O instalador retornou o código {codigo}.")
    progresso("Confirmando a instalação", -1)
    meta = pasta / "_internal" / "periferic" / "versao.json"
    if not exe.is_file() or not meta.is_file():
        raise OSError("Não foi possível confirmar a instalação da nova versão.")
    dados = json.loads(meta.read_text("utf-8-sig"))
    if dados.get("canal","beta") != pacote.canal or dados.get("versao") != pacote.versao or repositorio(dados.get("repositorio")) != origem()[0]:
        raise ValueError("A versão instalada não corresponde à solicitada.")
    iniciador = raiz / "Harkness.exe"
    return iniciador if iniciador.is_file() else exe
