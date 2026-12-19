"""Perfis locais v1. O arquivo contém valores e nunca nomes de métodos executáveis."""
import re

FORMATO = "OpenPeriferic/1"


def perfil(e):
    luz = e.luz
    efeito = luz.get("mode")
    ajustes = {}
    if e.dpi_opcoes:
        ajustes["dpi"] = e.dpi_estagios[:]
    if "estagio" in e.capacidades:
        ajustes["ativo"] = e.estagio_ativo
    if "polling" in e.capacidades:
        ajustes["hz"] = e.polling_hz
    if "cor_estagio" in e.capacidades and all(e.cores_dpi):
        ajustes["cores"] = e.cores_dpi[:]
    if efeito and efeito in luz.get("modes",[]):
        ajustes["luz"] = dict(mode=efeito,brightness=luz.get("brightness") if efeito!="Off" else None,
                              color=e.cor if efeito in luz.get("colors",[]) else None)
    if e.indicador.get("mode") and e.indicador["mode"] in e.indicador.get("modes",[]):
        ajustes["indicador"]=e.indicador["mode"]
    if e.botoes:
        ajustes["botoes"] = {k:v for k,v in e.botoes.items() if k not in e.fixos and
                             k!="Left (1)" and v in e.acoes and v!="Left click"}
    return {"formato":FORMATO,"modelo":e.id,"ajustes":ajustes}


def validar(ok):
    if not ok:
        raise ValueError("Perfil inválido ou incompatível com os recursos deste mouse.")


def cor(valor):
    return isinstance(valor,str) and re.fullmatch("#[0-9a-fA-F]{6}",valor)


def plano(e,dados):
    validar(isinstance(dados,dict) and dados.get("formato")==FORMATO and dados.get("modelo")==e.id)
    atual = perfil(e)["ajustes"]
    novos = dados.get("ajustes")
    validar(isinstance(novos,dict) and novos and novos.keys()<=atual.keys())
    passos = []
    for k in ("dpi","cores"):
        if k not in novos:
            continue
        valores = novos[k]
        validar(isinstance(valores,list))
        if len(valores)!=len(atual[k]):
            raise ValueError("Ajuste a quantidade de estágios para coincidir com o perfil antes de importar.")
        for n,v in enumerate(valores,1):
            validar((type(v) is int and v in e.dpi_opcoes) if k=="dpi" else cor(v))
            if v!=atual[k][n-1]:
                passos.append(("definir_dpi" if k=="dpi" else "definir_cor",(v,n)))
    for k,op,opcoes in [("ativo","definir_estagio_ativo",range(1,len(e.dpi_estagios)+1)),
                        ("hz","definir_polling",e.polling_suportados)]:
        if k in novos:
            v = novos[k]
            validar(type(v) is int and v in opcoes)
            if v!=atual[k]:
                passos.append((op,(v,)))
    if "indicador" in novos:
        modo=novos["indicador"]
        validar(isinstance(modo,str) and modo in e.indicador["modes"])
        if modo!=atual["indicador"]:
            passos.append(("definir_indicador",(modo,)))
    if "luz" in novos:
        v = novos["luz"]
        validar(isinstance(v,dict) and v.keys()=={"mode","brightness","color"})
        validar(v["mode"] in e.luz["modes"])
        validar(v["brightness"] is None if v["mode"]=="Off" else
                type(v["brightness"]) is int and v["brightness"] in e.luz["levels"])
        validar(cor(v["color"]) if v["mode"] in e.luz["colors"] else v["color"] is None)
        if v!=atual["luz"]:
            passos.append(("definir_luz",(v,)))
    if "botoes" in novos:
        botoes = novos["botoes"]
        validar(isinstance(botoes,dict) and botoes.keys()<=atual["botoes"].keys())
        for k,v in botoes.items():
            validar(v in e.acoes and v!="Left click")
            if v!=e.botoes[k]:
                passos.append(("definir_botao",(k,v)))
    return passos
