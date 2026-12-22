"""Registro local de adaptadores e transporte de configuração do M719."""
from functools import lru_cache
import base64
import hashlib
import io
import json
import re
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
from threading import Thread, Timer, Event, Lock
from urllib.request import urlopen

from contrato import ErroDispositivo

PASTA = Path(__file__).resolve().parent
MODULO = PASTA / "node_modules/@openmouse/protocol"
URL = "https://registry.npmjs.org/@openmouse/protocol/-/protocol-0.88.0.tgz"
# Integridade de openmouse-main/package-lock.json
HASH = "EYWg/HXQfLo5/c3PyJ1DTqtSv8lTCDwWEcqiN+u+RjvMJFStXaFH2NHf8LSf7bJOG/+okjDXTKvVFjgpmqN9TQ=="
M719 = "25a7:fa7e"


def runtime():
    local = PASTA/"runtime"/"node.exe"
    return str(local) if local.is_file() else shutil.which("node")


def instalado():
    return (MODULO / "package.json").is_file()


def instalar():
    if not runtime():
        raise ErroDispositivo("Instale o Node.js 22 ou superior.")
    if instalado():
        return
    with urlopen(URL, timeout=20) as resposta:
        dados = resposta.read(32 * 1024 * 1024)
    if base64.b64encode(hashlib.sha512(dados).digest()).decode() != HASH:
        raise ErroDispositivo("O pacote baixado não corresponde à versão esperada do protocolo.")
    MODULO.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=MODULO.parent) as pasta:
        with tarfile.open(fileobj=io.BytesIO(dados), mode="r:gz") as arquivo:
            arquivo.extractall(pasta, filter="data")
        (Path(pasta) / "package").rename(MODULO)


def descritores(canal):
    interfaces = []
    for pagina in (0xff02, 0xff01):
        d = next(x for x in canal.colecoes if x["usage_page"] == pagina)
        interfaces.append(dict(vendorId=d["vendor_id"], productId=d["product_id"],
            productName=d.get("product_string") or "",
            collections=[dict(usagePage=pagina, usage=d.get("usage", 0),
                children=[], outputReports=[], inputReports=[dict(reportId=9),dict(reportId=10)]
                if pagina == 0xff01 else [], featureReports=[dict(reportId=8)] if pagina == 0xff02 else [])]))
    return interfaces


def selecionar(interfaces):
    if not instalado() or not runtime():
        return None
    return _registro(json.dumps(dict(op="select", interfaces=interfaces)))


@lru_cache(maxsize=32)
def _registro(pedido):
    # Só metadados. Nunca guardar handles, caminhos HID ou o estado do aparelho.
    # Carregar o registro de adaptadores leva uns 3 s com o PC livre; a folga é para o PC ocupado.
    proc = subprocess.run([runtime(), str(PASTA / "mouse.mjs")], input=pedido.encode()+b"\n",
                          capture_output=True, timeout=20, check=True,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return json.loads(proc.stdout)["result"]


def canal_hero(itens):
    nomes = {d["product_string"].strip() for d in itens if d.get("product_string")}
    if not nomes or not all(re.search(r"\bG502\s+HERO\b", n, re.I) for n in nomes):
        return None
    candidatos = [d for d in itens if d.get("path") and d.get("usage_page")==0xff00
                  and d.get("usage")==2]
    if len(candidatos)!=1:
        return None
    d = candidatos[0]
    interface = dict(vendorId=d["vendor_id"], productId=d["product_id"],
                     productName=d.get("product_string") or min(nomes),
                     collections=[dict(usagePage=d["usage_page"], usage=d["usage"],
                                       children=[], inputReports=[], outputReports=[], featureReports=[])])
    try:
        if selecionar([interface])=="logitech_hidpp":
            return d
    except (OSError, subprocess.SubprocessError, ValueError, KeyError):
        pass
    return None


def executar(canal, op="read", value=None, stage=None):
    interfaces = descritores(canal)
    node = runtime()
    if not node:
        raise ErroDispositivo("Node.js não encontrado.")
    with subprocess.Popen([node, str(PASTA / "mouse.mjs")], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) as proc:
        fim = Event()
        trava = Lock()
        limite = Timer(14, proc.kill)

        def enviar(obj):
            with trava:
                proc.stdin.write(json.dumps(obj).encode()+b"\n")
                proc.stdin.flush()

        def receber():
            try:
                while not fim.is_set():
                    bruto = canal.entrada.read(64, 60)
                    if bruto:
                        enviar({"input": list(bruto)})
            except (OSError, ValueError):
                if not fim.is_set():
                    proc.kill()

        leitor = Thread(target=receber, daemon=True)
        limite.start()
        leitor.start()
        try:
            enviar(dict(interfaces=interfaces, op=op, value=value, stage=stage))
            for linha in proc.stdout:
                msg = json.loads(linha)
                if "error" in msg:
                    raise ErroDispositivo(str(msg["error"])[:180])
                if "result" in msg:
                    return msg["result"]
                p = bytes(msg["send"])
                if len(p) != 17 or p[0] != 8 or sum(p)%256 != 0x55:
                    raise ErroDispositivo("Pacote incompatível com o receptor M719.")
                if canal.saida.send_feature_report(p) < len(p):
                    raise ErroDispositivo("Envio incompleto ao mouse.")
                enviar({"ack": True})
            raise ErroDispositivo("Driver encerrado ou sem resposta. Confira o Node.js e o receptor.")
        finally:
            limite.cancel()
            fim.set()
            proc.kill()
            leitor.join()


def preencher(e, r):
    e.max_estagios = r.get("maxStages",0)
    e.indicador = r.get("indicator",{})
    e.luz = r.get("lighting",{})
    e.cores_dpi = r.get("colors",[])
    e.botoes = r.get("buttons", {})
    e.acoes = r.get("actions", [])
    e.fixos = r.get("fixed", [])
    if e.botoes and e.acoes:
        e.capacidades.add("botoes")
    e.dpi_estagios = r["stages"]
    i = r.get("index")
    if type(i) is int and 0 <= i < len(e.dpi_estagios):
        e.estagio_ativo = i + 1
        e.dpi = e.dpi_estagios[i]
        if r["canDpi"] and r["options"]:
            e.dpi_opcoes = r["options"]
            e.capacidades.add("dpi")
        if r["canStage"]:
            e.capacidades.add("estagio")
        if r["canStageColor"] and i < len(r["colors"]) and r["colors"][i]:
            e.cor_estagio = r["colors"][i]
            e.capacidades.add("cor_estagio")
    e.polling_hz = r.get("hz")
    if r["rates"] and r["canRate"]:
        e.polling_suportados = r["rates"]
        e.capacidades.add("polling")
    if r["canColor"]:
        e.cor = r.get("color")
        e.capacidades.add("iluminacao")


def confirmar(r, op, valor, i):
    if op == "count":
        return len(r.get("stages",[])) == valor
    if op == "indicator":
        return r.get("indicator",{}).get("mode")==valor
    if op == "lighting":
        luz = r.get("lighting",{})
        return (luz.get("mode") == valor["mode"] and
                (valor.get("brightness") is None or luz.get("brightness") == valor["brightness"]) and
                (not valor.get("color") or str(r.get("color")).lower() == valor["color"].lower()))
    if op == "button":
        return r.get("buttons", {}).get(valor[0]) == valor[1]
    if op == "stage":
        return r.get("index") == i
    if op == "rate":
        return r.get("hz") == valor
    if op == "color":
        return str(r.get("color")).lower() == valor.lower()
    lista = r["stages" if op == "dpi" else "colors"]
    return i is not None and 0 <= i < len(lista) and str(lista[i]).lower() == str(valor).lower()
