"""Consulta somente as versões estáveis do repositório da compilação."""
import json
import re
from pathlib import Path
from urllib.request import Request, urlopen

INSTALADOR = "OpenPeriferic-Setup.exe"


def origem():
    arquivo = Path(__file__).with_name("versao.json")
    if not arquivo.is_file():
        return "euth006/OpenPeriferic", "0.0.0"
    dados = json.loads(arquivo.read_text("utf-8-sig"))
    return dados["repositorio"], dados["versao"]


def numero(valor):
    if not re.fullmatch(r"\d{1,9}\.\d{1,9}\.\d{1,9}", valor):
        raise ValueError("Versão inválida")
    return tuple(map(int, valor.split(".")))


def consultar(repo, atual):
    if not re.fullmatch(r"[a-zA-Z0-9-]+/[a-zA-Z0-9_-]+", repo):
        raise ValueError("Repositório inválido")
    req = Request(f"https://api.github.com/repos/{repo}/releases/latest",
                  headers={"Accept":"application/vnd.github+json", "User-Agent":"OpenPeriferic/"+atual})
    with urlopen(req, timeout=6) as resposta:
        dados = json.loads(resposta.read(1024*1024))
    if dados.get("draft") or dados.get("prerelease"):
        return None
    tag = dados["tag_name"]
    nova = tag.removeprefix("v")
    if numero(nova) <= numero(atual):
        return None
    url = f"https://github.com/{repo}/releases/download/{tag}/{INSTALADOR}"
    if not any(a.get("browser_download_url") == url and a.get("state") == "uploaded"
               for a in dados.get("assets", [])):
        raise ValueError("Instalador ausente")
    return nova, url


def verificar():
    try:
        repo, atual = origem()
        if not repo:
            return None, "Cópia de desenvolvimento sem repositório configurado."
        nova = consultar(repo, atual)
        if nova:
            return nova[1], (f"OpenPeriferic {nova[0]} disponível. Versão atual: {atual}.\n\n"
                             "Deseja baixar a atualização? Abra o instalador baixado para concluir.")
        return None, f"OpenPeriferic {atual} está atualizado."
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None, "Não foi possível verificar a versão no GitHub. Tente novamente mais tarde."
