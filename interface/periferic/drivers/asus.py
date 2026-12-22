"""Mouses ASUS ROG e TUF por cabo ou receptor. Só consultas.
Referências: libratbag/libratbag, src/asus.c (MIT), e OpenRGB, AsusAuraMouseController (GPL-2.0-or-later),
para o canal do Windows e o formato da versão. A bateria não é lida: nenhuma das duas fontes a descreve.
"""
from contrato import Conexao
from .leitura import canal as escolher, executar, trocar
from .marcas_modelos import ASUS

NOME = "ASUS"
PERFIL, AJUSTES = b"\x12\x00", b"\x12\x04"  # Únicos comandos enviados. Os de gravação começam com 0x50 e 0x51.
TAXAS = (125, 250, 500, 1000)
SEM_FIO = {"0b05:" + p for p in ("18e5", "1949", "1960", "1979", "1a1a", "1a68")}
COM_FIO = {"0b05:" + p for p in ("18e3", "1947", "195e", "1977", "1a18", "1a66")}
# Posição e formato da versão. Os modelos ausentes não têm o formato confirmado.
VERSAO = {**{"0b05:" + p: (4, "texto") for p in ("1845", "1846", "1877", "18cd")}, "0b05:1847": (4, "decimal"),
          **{"0b05:" + p: (4, "hexa") for p in ("18e1", "1947", "1958", "195c", "195e", "1977", "1a18", "1a66",
                                                "1a88", "1a9b")},
          **{"0b05:" + p: (13, "hexa") for p in ("18e5", "1949", "1960", "1979")},
          **{"0b05:" + p: (14, "hexa") for p in ("1a1a", "1a68")}}


def conhecido(pid):
    return pid in ASUS


def conexao(pid):
    return Conexao.SEM_FIO if pid in SEM_FIO else Conexao.COM_FIO if pid in COM_FIO else None


def canal(pid, itens):
    return escolher(itens, lambda i, caps: i.get("usage_page") == 0xff01 and caps[2:4] == (65, 65))


def versao(r, pid):
    inicio, formato = VERSAO.get(pid, (0, None))
    v = r[inicio:inicio + 4]
    if formato == "texto":
        return v.decode("ascii") if v.isalnum() else None
    if formato == "decimal":
        return "{}.{:02d}.{:02d}".format(*v[1:]) if any(v[1:]) else None
    if formato:
        return f"{v[2]:X}.{v[1]:02X}.{v[0]:02X}" if any(v[:3]) else None


def ler(dev, info, caps, estado, _):
    total, maximo, dobro, eixos, novo = ASUS[info.vid_pid]

    def pedir(comando, parte=0):
        def aceita(r):
            if r[:2] == b"\xff\xaa":
                raise TimeoutError("O mouse está dormindo ou desligado.")
            return r if len(r) == 64 and r.startswith(comando) else None
        return trocar(dev, (b"\0" + comando + bytes([parte])).ljust(65, b"\0"), 64, aceita)

    def perfil():
        r = pedir(PERFIL)
        estado.firmware = versao(r, info.vid_pid)
        estado.estagio_ativo = r[11] if 1 <= r[11] <= total else None

    def ajustes():
        r = pedir(AJUSTES)
        posicao = 4 + 2 * total
        taxa = r[posicao] & 7 if novo else int.from_bytes(r[posicao:posicao + 2], "little")
        estado.polling_hz = TAXAS[taxa] if taxa < len(TAXAS) else None
        passo = 2
        if eixos:
            r, passo = pedir(AJUSTES, 2), 4
        valores = [(int.from_bytes(r[p:p + 2], "little") + 1) * (100 if dobro else 50)
                   for p in range(4, 4 + total * passo, passo)]
        estado.detectados |= {"dpi", "polling"}
        if max(valores) <= maximo:
            estado.dpi_estagios = valores
            estado.dpi = valores[estado.estagio_ativo - 1] if estado.estagio_ativo else None

    executar(estado, info.conexao != Conexao.COM_FIO, perfil, ajustes)
