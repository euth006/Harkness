"""Histórico local do painel."""
import json


SEMANA = 7*86400


def historico(cfg,id,agora,nivel):
    chave = "historico/"+id.replace(":","-")
    try:
        dados = json.loads(cfg.value(chave,"[]")) if cfg is not None else []
        pontos = [(t,v) for t,v in dados if agora-SEMANA<=t<=agora and 0<=v<=100]
    except (TypeError,ValueError):
        pontos = []
    if nivel is not None and 0<=nivel<=100:
        if len(pontos)>1 and pontos[-1][0]//300==agora//300:
            pontos.pop()
        pontos.append((agora,nivel))
    if cfg is not None:
        cfg.setValue(chave,json.dumps(pontos,separators=(",",":")))
    return pontos
