"""Razer por cabo ou receptor. Só consultas.
Referência GPL-2.0-or-later: openrazer/openrazer, driver/ (razercommon, razerchromacommon e razerkraken_driver).
Cada pergunta leva o número de transação do modelo. Um modelo fora da tabela não recebe nada.
"""
from functools import reduce
from operator import xor
from time import sleep

from contrato import Conexao
from . import bateria
from .leitura import canal as escolher, executar, trocar
from .razer_modelos import KRAKEN, MODELOS

NOME = "Razer"
LEITURA = 0x80  # Bit que diferencia ler de gravar em todos os comandos.


def conhecido(pid):
    return pid in MODELOS or pid in KRAKEN


def conexao(pid):
    """Cada identificador Razer vale para uma conexão; None quando a fonte não a informa."""
    sem_fio = MODELOS[pid].sem_fio if pid in MODELOS else None
    return None if sem_fio is None else Conexao.SEM_FIO if sem_fio else Conexao.COM_FIO


def canal(pid, itens):
    # A interface varia entre os modelos, por isso vale o descritor do Windows.
    return escolher(itens, lambda i, caps: caps[2:4] == (33, 37) if pid in KRAKEN else caps[4] == 91)


def pedir(dev, espera, transacao, classe, comando, tamanho, *args):
    """Argumentos da resposta; None quando o aparelho recusa a pergunta."""
    if not comando & LEITURA:
        raise ValueError("Só comandos de leitura são permitidos.")
    p = bytearray(90)
    p[1], p[5], p[6], p[7] = transacao, tamanho, classe, comando
    p[8:8 + len(args)] = bytes(args)
    p[88] = reduce(xor, p[2:88])
    if dev.send_feature_report(b"\0" + bytes(p)) < 90:
        raise OSError("Consulta Razer incompleta.")
    for _ in range(5):
        sleep(max(espera, .002))
        r = bytes(dev.get_feature_report(0, 91))[-90:]
        # Uma resposta anterior ou ainda em preparo não vale.
        if len(r) < 90 or r[2:4] != p[2:4] or r[6:8] != p[6:8] or r[0] < 2:
            continue
        if r[0] == 2:
            return r[8:88]
        if r[0] == 4:
            raise TimeoutError("O aparelho Razer não respondeu ao receptor.")
        return None
    raise OSError("Sem resposta válida do aparelho Razer.")


def ler_bateria(perguntar, m, estado, _):
    if m.bateria is None:
        return
    r = perguntar(m.bateria, 7, 0x80, 2)
    if r and r[1]:  # Zero aparece quando o aparelho ainda não mediu.
        c = perguntar(m.carga, 7, 0x84, 2) if m.carga is not None else None
        bateria(estado, round(r[1] * 100 / 255), bool(c and c[1] == 1))
        estado.fonte_bateria = "Razer · HID"


def ler_dpi(perguntar, m, estado, _):
    if m.dpi is None:
        return
    if m.dpi_formato == "byte":
        estado.detectados.add("dpi")
        return
    r = perguntar(m.dpi, 4, 0x85, 7, m.dpi_formato)
    if r:
        estado.detectados.add("dpi")
        valor = int.from_bytes(r[1:3], "big")
        estado.dpi = valor if 50 <= valor <= 60000 else None


def ler_taxa(perguntar, m, estado, _):
    if m.taxa is None:
        return
    r = perguntar(m.taxa, 0, 0xc0 if m.taxa_nova else 0x85, 1)
    if r:
        estado.detectados.add("polling")
        base, divisor = (8000, r[1]) if m.taxa_nova else (1000, r[0])
        estado.polling_hz = base // divisor if divisor in (1, 2, 4, 8, 16, 32, 64) else None


def ler_versao(perguntar, m, estado, fixos):
    if "firmware" not in fixos:
        r = perguntar(m.firmware, 0, 0x81, 2)
        fixos["firmware"] = f"{r[0]}.{r[1]}" if r else None
    estado.firmware = fixos["firmware"]


def ler(dev, info, caps, estado, fixos):
    if info.vid_pid in KRAKEN:
        # Lê dois bytes da memória permanente, onde fica a versão.
        r = trocar(dev, bytes([4, 0x20, 2, 0, 0x30]).ljust(37, b"\0"), 33,
                   lambda r: r if len(r) == 33 and r[0] == 5 else None)
        estado.firmware = f"{r[1]:x}.{r[2]:x}"
        return
    m = MODELOS[info.vid_pid]

    def perguntar(*pergunta):
        return pedir(dev, m.espera, *pergunta)
    executar(estado, m.sem_fio, *(lambda passo=passo: passo(perguntar, m, estado, fixos)
                                  for passo in (ler_bateria, ler_dpi, ler_taxa, ler_versao)))
