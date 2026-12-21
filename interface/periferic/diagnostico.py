"""Inspeção offline de identidade e recursos, sem escrever no periférico."""
from collections import Counter
from . import base, conexoes
from .dispositivos import corresponde, suporte


def analisar(info, estado=None, itens=(), simulado=False):
    registro = base.registro(info.vid_pid)
    achados = list(info.conflitos)
    caminhos = [conexoes.caminho(d) for d in itens if conexoes.caminho(d)]
    repetidas = sum(n-1 for n in Counter(caminhos).values())
    ids = {conexoes.normalizar_container(d.get("container_id")) for d in itens} - {""}
    if repetidas:
        achados.append("Interface repetida no inventário HID e Raw Input.")
    if len(ids)>1:
        achados.append("A rota contém mais de um dispositivo físico.")
    if info.tipo == "outro":
        achados.append("Categoria desconhecida.")
    if registro and registro["imagem"] and not corresponde(registro,info.nome):
        achados.append("Ilustração descartada por divergência de modelo.")
    if registro and registro["tipo"] != info.tipo:
        achados.append("Protocolo do cadastro não confirmado para esta categoria.")
    if estado:
        achados.extend(estado.avisos)
        if estado.conexao != info.conexao:
            achados.append("Conexão da leitura difere do inventário.")
        if not estado.online:
            achados.append("Dispositivo sem resposta.")
        if "bateria" in estado.capacidades and estado.bateria_percent is None:
            achados.append("Bateria sem leitura válida.")
        for recurso, dados in (("dpi",estado.dpi_opcoes),("polling",estado.polling_suportados),
                               ("estagio",estado.dpi_estagios)):
            if recurso in estado.capacidades and not dados:
                achados.append(f"{recurso} sem opções válidas.")
    return dict(id=info.id, modelo=info.nome, tipo=info.tipo, conexao=info.conexao,
                origem="simulação" if simulado else "inventário local", driver=info.driver,
                suporte=suporte(info,estado), criterio=info.criterio, confianca=info.confianca,
                base=base.obter()["versao"], cadastro=registro["origem"] if registro else None,
                interfaces_repetidas=repetidas, recursos=sorted(estado.capacidades) if estado else [],
                achados=list(dict.fromkeys(achados)))
