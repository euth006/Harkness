"""Corsair por cabo ou receptor. Só consultas.
Referência GPL-2.0: ckb-next/ckb-next, src/daemon (firmware, dpi, device e bragi_common), e
OpenRGB, CorsairPeripheralController e CorsairPeripheralV2Controller, para os canais do Windows.
Os modelos Bragi podem recusar perguntas enquanto usam os ajustes da própria memória. Mudar esse
modo seria uma gravação, por isso a recusa é aceita.
"""
from contrato import Conexao, EstadoBateria
from . import bateria
from .leitura import canal as escolher, desligado, executar, trocar
from .marcas_modelos import CORSAIR

NOME = "Corsair"
NXP, BRAGI = 0x0e, 0x02  # Comandos de leitura dos dois protocolos. Nenhum outro é enviado.
FAIXAS = {1: 15, 2: 30, 3: 50, 4: 100}  # Crítica, baixa, média e alta.


def conhecido(pid):
    return pid in CORSAIR


def conexao(pid):
    if pid in CORSAIR:
        return Conexao.SEM_FIO if CORSAIR[pid][2] else Conexao.COM_FIO


def canal(pid, itens):
    pagina, tamanhos = (0xff42, (65, 129, 1025)) if CORSAIR[pid][0] == "bragi" else (0xffc2, (65,))
    return escolher(itens, lambda i, caps: i.get("usage_page") == pagina and caps[2] == caps[3] in tamanhos)


def plausivel(dpi):
    return dpi if 50 <= dpi <= 60000 else None


def ler(dev, info, caps, estado, fixos):
    (ler_bragi if CORSAIR[info.vid_pid][0] == "bragi" else ler_nxp)(dev, info, caps, estado, fixos)


def ler_nxp(dev, info, caps, estado, fixos):
    _, com_bateria, receptor = CORSAIR[info.vid_pid]

    def pedir(*campos):
        pergunta = bytes([NXP, *campos])
        pacote = (b"\0" + pergunta).ljust(65, b"\0")

        def aceita(r):
            return r if len(r) == 64 and r.startswith(pergunta) else None
        if not fixos.get("antigo"):
            try:
                return trocar(dev, pacote, 64, aceita)
            except TimeoutError:
                if caps[4] != 65:
                    raise
        # Firmwares antigos respondem por um relatório de controle.
        dev.send_feature_report(pacote)
        r = aceita(bytes(dev.get_feature_report(0, 65))[-64:])
        if r is None:
            raise TimeoutError("O aparelho não respondeu.")
        fixos["antigo"] = True
        return r

    def identidade():
        r = pedir(1)
        if r[12:14] != b"\x1c\x1b":
            raise OSError("A resposta não é de um aparelho Corsair.")
        versao = int.from_bytes(r[8:10], "little")
        estado.firmware = f"{versao >> 8:x}.{versao & 255:02x}" if versao else None
        estado.polling_hz = 1000 // r[16] if r[16] in (1, 2, 4, 8) else None
        estado.detectados.add("polling")

    def carga():
        if com_bateria:
            r = pedir(0x50)
            if r[4] == 0 and receptor:
                desligado(estado)
            elif r[4] in FAIXAS:
                bateria(estado, FAIXAS[r[4]], r[5] == 2)
                if r[5] == 1:
                    estado.bateria_estado = EstadoBateria.DESCARREGANDO
                estado.fonte_bateria = "Corsair · HID, estimada por faixas"

    def dpi():
        if info.tipo == "mouse":
            estagio = pedir(0x13, 2, 1)[4]
            if estagio < 6:
                estado.dpi = plausivel(int.from_bytes(pedir(0x13, 0xd0 | estagio, 1)[5:7], "little"))
                estado.detectados.add("dpi")

    executar(estado, receptor, identidade, carga, dpi)


def ler_bragi(dev, info, caps, estado, _):
    _, com_bateria, receptor = CORSAIR[info.vid_pid]
    alvo = 0  # Zero é o que está no USB. O receptor numera os pareados de 1 a 7.

    def pedir(propriedade):
        """Valor da propriedade; None quando o aparelho recusa a pergunta."""
        r = trocar(dev, bytes([0, 8 | alvo, BRAGI, propriedade]).ljust(caps[3], b"\0"), caps[2] - 1,
                   lambda r: r if len(r) == caps[2] - 1 and r[0] & 7 == alvo and r[1] == BRAGI else None)
        return None if r[2] else r[3:7]

    def numero(propriedade):
        r = pedir(propriedade)
        return None if r is None else int.from_bytes(r[:2], "little")

    def conferir():
        # A resposta não diz a qual pergunta pertence. O número do produto mostra se a ordem está certa.
        produto = numero(0x12)
        if produto is not None and produto != fixo.setdefault("produto", produto):
            raise ValueError("As respostas chegaram fora de ordem. Outro programa pode estar usando o aparelho.")

    def carga():
        if com_bateria:
            nivel, situacao = numero(0x0f), pedir(0x10)
            if nivel and nivel <= 1000:
                bateria(estado, round(nivel / 10), bool(situacao and situacao[0] == 1))
                if situacao and situacao[0] == 2:
                    estado.bateria_estado = EstadoBateria.DESCARREGANDO
                estado.fonte_bateria = "Corsair · HID"

    def ajustes():
        taxa = pedir(0x01)
        if taxa and 1 <= taxa[0] <= 7:
            estado.polling_hz = 125 << taxa[0] - 1
            estado.detectados.add("polling")
        dpi = numero(0x21) if info.tipo == "mouse" else None
        if dpi:
            estado.dpi = plausivel(dpi)
            estado.detectados.add("dpi")
        if pedir(0x02) or pedir(0x44):
            estado.detectados.add("iluminacao")

    def versao():
        v = pedir(0x13)
        estado.firmware = "{}.{}.{}".format(*v) if v and any(v[:3]) else None

    fixo = {}
    if receptor:
        pareados = pedir(0x36)
        if pareados:
            alvo = next((n for n in range(1, 8) if pareados[0] >> n & 1), 0)
            if not alvo:
                desligado(estado)
                return
        else:
            alvo = 1
    else:
        fixo["produto"] = info.pid
    executar(estado, receptor, conferir, versao, carga, ajustes, conferir)
