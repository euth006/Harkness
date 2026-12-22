"""Consulta local adaptada de OpenMouse src/features/bridge/bridge.ts. AGPL-3.0."""
import json
import re
from http.client import HTTPConnection, HTTPException

from contrato import ErroDispositivo, EstadoBridge


def consultar():
    conexao = HTTPConnection("127.0.0.1", 17846, timeout=1)
    try:
        conexao.request("GET", "/v1/status", headers={"Accept": "application/json"})
        resposta = conexao.getresponse()
        if resposta.status != 200:
            raise ErroDispositivo(f"O serviço local respondeu com HTTP {resposta.status}.")
        dados = json.loads(resposta.read(65537))
        if not isinstance(dados,dict):
            raise ValueError()
        versao = dados.get("version")
        limite = dados.get("batteryThresholdPercent")
        if not isinstance(versao,str) or not re.fullmatch(r"[a-zA-Z0-9.+_-]{1,48}",versao):
            raise ValueError()
        if type(limite) is not int or not 0 <= limite <= 100:
            raise ValueError()
        return EstadoBridge(versao, limite)
    except (ValueError, RecursionError) as exc:
        raise ErroDispositivo("Resposta de status do serviço local inválida.") from exc
    except (OSError, HTTPException) as exc:
        raise ErroDispositivo("Serviço local indisponível. A leitura USB continua independente.") from exc
    finally:
        conexao.close()
