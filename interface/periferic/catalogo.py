"""Biblioteca local de protocolos. Reconhecimento não habilita gravações."""
import json
import subprocess
from functools import lru_cache
from . import controle


def descritores(grupos):
    dados = []
    for chave, colecoes in grupos.items():
        for d in colecoes:
            dados.append(dict(id=chave, vendorId=d["vendor_id"], productId=d["product_id"],
                              productName=d.get("product_string") or "",
                              collections=[dict(usagePage=d.get("usage_page",0),usage=d.get("usage",0),
                                                children=[],inputReports=[],outputReports=[],featureReports=[])]))
    return json.dumps(dados,sort_keys=True)


@lru_cache(maxsize=6)
def consultar(dados):
    node = controle.runtime()
    if not node:
        raise OSError("Node.js não encontrado.")
    proc = subprocess.run([node,str(controle.PASTA / "catalogo.mjs")],input=dados.encode(),
                          capture_output=True,timeout=15,check=True,
                          creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    return json.loads(proc.stdout)


def biblioteca(grupos):
    if not controle.instalado():
        return {"erro":"Instale o pacote de protocolos pela faixa superior para consultar as marcas."}
    try:
        return consultar(descritores(grupos))
    except (OSError,ValueError,subprocess.SubprocessError):
        return {"erro":"Não foi possível consultar o catálogo. Confira o Node.js e o pacote de protocolos."}
