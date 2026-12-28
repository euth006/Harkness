"""O que a versão instalada faz depois de abrir: confirmar que abriu e apagar as anteriores.

As versões ficam em <raiz>/versoes/<número>, e o iniciador (native/Iniciador) escolhe qual abrir por
atual.txt e nova.txt. Fora do aplicativo instalado, nada aqui age.
"""
import os
import re
import shutil
import sys
from pathlib import Path

NUMERO = re.compile(r"\d{1,9}\.\d{1,9}\.\d{1,9}")
SOBRA = ".apagar"


def raiz():
    pasta = Path(sys.executable).parent
    if getattr(sys, "frozen", False) and pasta.parent.name == "versoes" and NUMERO.fullmatch(pasta.name):
        return pasta.parent.parent
    return None


def _ler(nome):
    try:
        texto = (raiz()/nome).read_text("ascii").strip()
    except (OSError, ValueError, TypeError):
        return ""
    return texto if NUMERO.fullmatch(texto) else ""


def recusada():
    """A última versão que não abriu neste PC, ou vazio."""
    return _ler("recusada.txt")


def confirmar():
    """Registra que esta versão abriu. False quando ela foi aberta por fora, no lugar da atual."""
    pasta = raiz()
    if not pasta:
        return False
    eu, atual = Path(sys.executable).parent.name, _ler("atual.txt")
    if atual != eu:
        if atual and _ler("nova.txt") != eu and (pasta/"versoes"/atual/"OpenPeriferic.exe").is_file():
            return False
        try:
            (pasta/"atual.tmp").write_text(eu, "ascii")
            os.replace(pasta/"atual.tmp", pasta/"atual.txt")
        except OSError:
            return False
    for nome in ("nova.txt", "recusada.txt"):
        if _ler(nome) == eu:
            try:
                (pasta/nome).unlink()
            except OSError:
                pass
    return True


def limpar():
    """Apaga as outras versões. Só age depois da confirmação, e deixa a que espera o reinício."""
    pasta = raiz()
    if not pasta or _ler("atual.txt") != Path(sys.executable).parent.name:
        return
    ficam = {_ler("atual.txt"), _ler("nova.txt")}
    for p in list((pasta/"versoes").iterdir()):
        numero = p.name.removesuffix(SOBRA)
        if not NUMERO.fullmatch(numero) or p.name in ficam or p.is_symlink() or p.is_junction() or not p.is_dir():
            continue
        if p.name == numero:
            try:
                p = p.rename(p.with_name(numero+SOBRA))  # Falha se algum arquivo está em uso: a versão fica inteira.
            except OSError:
                continue
        shutil.rmtree(p, ignore_errors=True)


def renovar_cache():
    """Refaz o cache de imagens e de desenho quando a versão muda. Chamar antes de criar a janela."""
    local = os.getenv("LOCALAPPDATA")
    if not raiz() or not local:
        return
    cache, eu = Path(local)/"OpenPeriferic"/"cache", Path(sys.executable).parent.name
    marca = cache/"versao.txt"
    try:
        if marca.is_file() and marca.read_text("ascii") == eu:
            return
        cache.mkdir(parents=True, exist_ok=True)
        for p in list(cache.iterdir()):
            if p.is_dir() and not p.is_junction():
                shutil.rmtree(p, ignore_errors=True)
            else:
                p.unlink(missing_ok=True)
        marca.write_text(eu, "ascii")
    except (OSError, ValueError):
        pass  # Sem cache novo o aplicativo abre do mesmo jeito.
