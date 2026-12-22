"""Mouses SteelSeries por cabo. Só consultas.
Referência MIT: libratbag/libratbag, src/driver-steelseries.c. O aparelho não repete a pergunta
na resposta, por isso ela só vale quando chega sozinha.
"""
from .leitura import canal as escolher, executar, trocar
from .marcas_modelos import STEELSERIES

NOME = "SteelSeries"
VERSAO = {1: 0x10, 2: 0x90, 3: 0x10}  # Junto com AJUSTES, os únicos comandos enviados.
AJUSTES = 0x92


def conhecido(pid):
    return pid in STEELSERIES


def conexao(_):
    return None


def canal(pid, itens):
    # Os ajustes ficam sempre na primeira interface.
    return escolher(itens, lambda i, caps: i.get("usage_page", 0) >= 0xff00 and i.get("interface_number", -1) in (0, -1)
                    and caps[3] in (33, 65) and caps[2] > 2)


def ler(dev, info, caps, estado, _):
    protocolo = STEELSERIES[info.vid_pid]

    def pedir(comando):
        r = trocar(dev, bytes([0, comando]).ljust(caps[3], b"\0"), caps[2] - 1, lambda r: r)
        if dev.read(caps[2] - 1, 1):
            raise OSError("O aparelho enviou mais de uma resposta.")
        return r

    def versao():
        r = pedir(VERSAO[protocolo])
        estado.firmware = f"{r[1]}.{r[0]}" if any(r[:2]) else None

    def ajustes():
        if protocolo == 2:
            r = pedir(AJUSTES)
            estado.detectados.add("dpi")
            if r[1] in (1, 2) and r[2 * r[1]] < 120:
                estado.dpi = 100 * (1 + r[2 * r[1]])

    executar(estado, False, versao, ajustes)
