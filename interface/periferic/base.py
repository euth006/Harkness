"""Base de dados declarativa. Nunca carrega módulos ou executa comandos de um pacote."""
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
from threading import RLock
from urllib.request import Request, urlopen

from .atualizacao import origem

EMBUTIDA = Path(__file__).with_name("dispositivos_db.json")
PASTA = Path(os.getenv("LOCALAPPDATA") or Path.home()) / "OpenPeriferic" / "DeviceDB"
LIMITE = 12_000_000
TRAVA = RLock()
TIPOS = {"mouse","teclado","headset","controle","microfone","fone","receptor","outro"}
ATIVA = None
PUBLICADA = "HarknessHIDLib"  # Origem de quem não está na lista do app, só no índice do GitHub.


def validar(bruto):
    if len(bruto) > LIMITE:
        raise ValueError("Base muito grande.")
    pacote = json.loads(bruto)
    if not isinstance(pacote,dict) or pacote.get("schema") != 1 or type(pacote.get("versao")) is not int or pacote["versao"] < 1:
        raise ValueError("Formato da biblioteca incompatível.")
    if not isinstance(pacote.get("fontes"),dict):
        raise ValueError("Fontes ausentes.")
    registros = pacote.get("dispositivos")
    if not isinstance(registros, dict) or not 1 <= len(registros) <= 25000:
        raise ValueError("Quantidade de dispositivos inválida.")
    for chave, d in registros.items():
        if not re.fullmatch("[a-f0-9]{4}:[a-f0-9]{4}",chave) or not isinstance(d,dict) or d.get("tipo") not in TIPOS:
            raise ValueError("Identificador ou categoria inválida.")
        for campo in ("marca","modelo","origem","protocolo","atualizado","driver","nivel"):
            v = d.get(campo)
            if not isinstance(v,str) or not v.strip() or len(v)>400 or any(c in v for c in "<>\n\r\0"):
                raise ValueError(f"Campo inválido em {chave} · {campo}.")
        if d.get("layout") not in ("","ANSI","ISO","JIS","ABNT2"):
            raise ValueError("Layout inválido.")
        m = d.get("matriz")
        if m is not None and not (isinstance(m,list) and len(m)==2 and all(type(i)==int and 1<=i<=128 for i in m)):
            raise ValueError("Matriz inválida.")
        for campo in ("hardware","firmware","recursos","bateria","conexoes"):
            if not isinstance(d.get(campo),list) or any(not isinstance(x,str) or len(x)>128 for x in d[campo]):
                raise ValueError("Metadados inválidos.")
        d.setdefault("imagem", None)
        img = d["imagem"]
        if img is not None:
            if not isinstance(img,dict) or any(not isinstance(img.get(k),str) or not img[k] for k in ("arquivo","licenca","origem","sha256")):
                raise ValueError("Imagem sem atribuição.")
            if not re.fullmatch(r"[a-z0-9_-]+\.(?:svg|png|webp)",img["arquivo"]) or not re.fullmatch("[a-f0-9]{64}",img["sha256"]):
                raise ValueError("Referência de imagem inválida.")
            if "dados" in img:
                if not isinstance(img["dados"],str):
                    raise ValueError("Conteúdo de imagem inválido.")
                arquivo = base64.b64decode(img["dados"],validate=True)
                if len(arquivo)>2000000 or not arquivo.startswith(b"\x89PNG\r\n\x1a\n") or hashlib.sha256(arquivo).hexdigest()!=img["sha256"]:
                    raise ValueError("Imagem do pacote inválida.")
                if len(arquivo)<24 or any(not 0<int.from_bytes(arquivo[i:i+4],"big")<=2048 for i in (16,20)):
                    raise ValueError("Dimensões de imagem inválidas.")
    return pacote


def local(nome):
    dados = (PASTA/nome).read_bytes()
    if len(dados)>LIMITE+65 or dados[:65] != hashlib.sha256(dados[65:]).hexdigest().encode()+b"\n":
        raise ValueError("Falha de integridade da biblioteca.")
    return validar(dados[65:])


def obter():
    global ATIVA
    if ATIVA is None:
        with TRAVA:
            if ATIVA is None:
                original = validar(EMBUTIDA.read_bytes())
                for nome in ("ativa","anterior"):
                    try:
                        atual = local(nome)
                        if atual["versao"] >= original["versao"]:
                            ATIVA = atual
                            return atual
                    except (OSError,ValueError,TypeError,RecursionError):
                        continue
                ATIVA = original
    return ATIVA


def registro(chave):
    return obter()["dispositivos"].get(chave.split("-")[0])


def completar(novos):
    """Soma à lista do app os aparelhos que só a HarknessHIDLib publicada tem. Devolve se algo mudou."""
    global ATIVA
    with TRAVA:
        pacote = obter()
        proprios = {k: d for k, d in pacote["dispositivos"].items() if d["origem"] != PUBLICADA}
        todos = {**novos, **proprios}
        if todos == pacote["dispositivos"]:
            return False
        ATIVA = validar(json.dumps(dict(pacote, dispositivos=todos)).encode())
    return True


def salvar(nome, pacote):
    dados = json.dumps(pacote, ensure_ascii=False, separators=(",",":")).encode()
    validar(dados)
    PASTA.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=PASTA, delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(hashlib.sha256(dados).hexdigest().encode()+b"\n"+dados)
            f.flush()
            os.fsync(f.fileno())
        except OSError:
            f.close()
            tmp.unlink(missing_ok=True)
            raise
    try:
        os.replace(tmp,PASTA/nome)
    finally:
        tmp.unlink(missing_ok=True)


def instalar(dados, digest, versao):
    global ATIVA
    if digest != "sha256:"+hashlib.sha256(dados).hexdigest():
        raise ValueError("O SHA-256 do pacote não confere.")
    novo = validar(dados)
    with TRAVA:
        antigo = obter()
        if novo["versao"] != versao or versao <= antigo["versao"]:
            raise ValueError("Versão recusada.")
        salvar("anterior",antigo)
        salvar("ativa",novo)
        ATIVA = novo
    return f"Biblioteca v{versao} instalada."


def reverter():
    global ATIVA
    with TRAVA:
        if not (PASTA/"anterior").is_file():
            raise ValueError("Ainda não há versão anterior.")
        anterior = local("anterior")
        if anterior["versao"] >= obter()["versao"] or anterior["versao"] < validar(EMBUTIDA.read_bytes())["versao"]:
            raise ValueError("Não há versão anterior compatível.")
        salvar("ativa",anterior)
        ATIVA = anterior
    return f"Biblioteca restaurada para v{anterior['versao']}."


def baixar(url, limite):
    req = Request(url,headers={"User-Agent":"OpenPeriferic-DeviceDB"})
    with urlopen(req,timeout=12) as r:
        if not r.geturl().startswith("https://"):
            raise ValueError("Origem não segura.")
        dados = r.read(limite+1)
    if len(dados)>limite:
        raise ValueError("Download acima do limite.")
    return dados


def atualizar():
    repo = origem()[0]
    if not re.fullmatch(r"[a-zA-Z0-9-]+/[a-zA-Z0-9_-]+",repo):
        raise ValueError("Repositório inválido.")
    lista = json.loads(baixar(f"https://api.github.com/repos/{repo}/releases?per_page=100",2000000))
    candidatos = []
    for release in lista:
        tag = release.get("tag_name","")
        m = re.fullmatch(r"db-v([1-9][0-9]{0,8})",tag)
        if not m or release.get("draft") or release.get("prerelease"):
            continue
        url = f"https://github.com/{repo}/releases/download/{tag}/dispositivos_db.json"
        for a in release.get("assets",[]):
            if a.get("browser_download_url")==url and a.get("state")=="uploaded":
                candidatos.append((int(m[1]),url,a))
    atual = obter()["versao"]
    if not candidatos or max(c[0] for c in candidatos)<=atual:
        return f"Biblioteca v{atual}. Nenhum pacote mais recente disponível."
    versao,url,asset = max(candidatos,key=lambda x:x[0])
    if not 0 < asset["size"] <= LIMITE or not asset.get("digest"):
        raise ValueError("Pacote sem tamanho ou SHA-256 válido.")
    dados = baixar(url,asset["size"])
    if len(dados)!=asset["size"]:
        raise ValueError("Download incompleto.")
    return instalar(dados,asset["digest"],versao)
