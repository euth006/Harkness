"""Partes comuns às leituras próprias de cada marca."""
from time import monotonic

from . import familias

PRAZO = .5  # Segundos de espera por uma resposta.


def canal(itens, serve):
    """(coleção, descritor) quando só uma serve. Na dúvida não escolhe, porque o envio poderia ir ao lugar errado."""
    achados = {}
    for i in itens:
        if i.get("path") and i.get("bus_type") != 2 and i["path"] not in achados:
            caps = familias.descritor(i["path"])
            if caps and serve(i, caps):
                achados[i["path"]] = caps
    return next(iter(achados.items())) if len(achados) == 1 else None


def trocar(dev, pacote, tamanho, aceita):
    """Envia uma pergunta e devolve o primeiro valor que `aceita` reconhecer na resposta."""
    for _ in range(8):
        if not dev.read(tamanho, 1):
            break
    if dev.write(pacote) != len(pacote):
        raise OSError("Consulta HID incompleta.")
    limite = monotonic() + PRAZO
    while (tempo := limite - monotonic()) > 0:
        r = bytes(dev.read(tamanho, max(1, int(tempo * 1000))))
        if not r:
            break
        valor = aceita(r)
        if valor is not None:
            return valor
    raise TimeoutError("O aparelho não respondeu.")


def executar(estado, sem_fio, *passos):
    """Faz as leituras em ordem. Uma falha depois da primeira não apaga o que já foi lido."""
    respondeu = False
    for passo in passos:
        try:
            passo()
            respondeu = True
        except OSError as exc:
            if respondeu:
                return
            if not (sem_fio and isinstance(exc, TimeoutError)):
                raise
            desligado(estado)
            return


def desligado(estado):
    estado.online = False
    estado.avisos.append("Receptor detectado. O dispositivo pode estar dormindo ou desligado.")
