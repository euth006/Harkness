"""Logitech HID++ 1.0 e 2.0 por cabo, Bluetooth ou receptor. Só consultas.
Referência GPL-2.0-or-later: pwr-Solaar/Solaar, lib/logitech_receiver (base_usb.py, receiver.py, hidpp20.py).
"""
from contextlib import contextmanager
from dataclasses import dataclass
from weakref import WeakKeyDictionary

from contrato import Conexao, EstadoBateria
from ..base import obter
from .logitech_g203 import Hidpp, Recusado, opcoes

BOLT = 0xc548
# Receptores e quantos aparelhos supor quando eles não informam. O de 27 MHz usa outro protocolo.
RECEPTORES = {BOLT: 6, 0xc534: 2, **dict.fromkeys(
    (0xc52b, 0xc532, 0xc52f, 0xc518, 0xc51a, 0xc51b, 0xc521, 0xc525, 0xc526, 0xc52e, 0xc531, 0xc535, 0xc537,
     0xc539, 0xc53a, 0xc53d, 0xc53f, 0xc541, 0xc545, 0xc547, 0xc54d), 1)}
TIPOS = {1: "teclado", 2: "mouse", 3: "teclado", 8: "mouse", 9: "mouse"}
LUZES = (0x8070, 0x8071, 0x8080, 0x8081, 0x1990, 0x1981, 0x1982, 0x1983)
ESTADOS = {0: EstadoBateria.DESCARREGANDO, 1: EstadoBateria.CARREGANDO, 2: EstadoBateria.CARREGANDO,
           3: EstadoBateria.CHEIA, 4: EstadoBateria.CARREGANDO}
TENSAO = ((4186, 100), (4067, 90), (3989, 80), (3922, 70), (3859, 60), (3811, 50), (3778, 40),
          (3751, 30), (3717, 20), (3671, 10), (3646, 5), (3579, 2), (3500, 0))
_memoria = WeakKeyDictionary()


@dataclass(frozen=True)
class Pareado:
    numero: int
    wpid: int
    tipo: str
    nome: str


def receptor(pid):
    return pid.startswith("046d:") and int(pid[5:], 16) in RECEPTORES


def no_cabo(pid):
    """Pelo rádio só aparece o código do receptor (c5xx). Mouse ou teclado com código próprio no USB está no cabo."""
    registro = obter()["dispositivos"].get(pid, {})
    return "046d:c000" <= pid < "046d:c500" and registro.get("protocolo", "").startswith("hidpp")


def caminho(itens, *uso):
    caminhos = {d["path"] for d in itens if d.get("path") and (d.get("usage_page"), d.get("usage")) == uso}
    return caminhos.pop() if len(caminhos) == 1 else None


def portas(info, itens):
    """(longa, curta) do canal HID++ deste aparelho; None quando ele não existe ou é ambíguo."""
    if info.vid != 0x046d or info.tipo not in ("mouse", "teclado") or info.conflitos:
        return
    if info.numero:
        par = caminho(itens, 0xff00, 2), caminho(itens, 0xff00, 1)
        return par if all(par) else None
    if 0xc500 <= info.pid <= 0xc5ff or info.conexao not in (Conexao.BLUETOOTH, Conexao.COM_FIO):
        return
    if any(t in info.nome.casefold() for t in ("receiver", "receptor", "dongle", "unifying", "bolt")):
        return
    longa = caminho(itens, *((0xff43, 0x0202) if info.conexao == Conexao.BLUETOOTH else (0xff00, 2)))
    return (longa, None) if longa else None


@contextmanager
def abrir(hid, longa, curta=None, **opcoes_do_canal):
    abertos = []
    try:
        for path in filter(None, (longa, curta)):
            abertos.append(hid.device())
            abertos[-1].open_path(path)
        yield Hidpp(abertos[0], curto=abertos[1] if curta else None, **opcoes_do_canal)
    finally:
        for dev in abertos:
            dev.close()


def pareados(hid, pid, itens):
    """Aparelhos registrados no receptor, mesmo dormindo. O receptor só recebe leituras de registro."""
    longa, curta = caminho(itens, 0xff00, 2), caminho(itens, 0xff00, 1)
    if not longa or not curta:
        return []
    pid = int(pid[5:], 16)
    achados = []
    with abrir(hid, longa, curta) as canal:
        total = RECEPTORES[pid]
        if pid != BOLT:
            try:
                informado = canal.registro(0x2b5, 3)[6]
                total = informado if 1 <= informado <= 6 else total
            except Recusado:
                pass
        for n in range(1, total + 1):
            try:
                r = canal.registro(0x2b5, (0x50 if pid == BOLT else 0x1f) + n)
            except Recusado:
                continue  # Posição vazia.
            wpid = int.from_bytes(r[3:1:-1] if pid == BOLT else r[3:5], "big")
            tipo = TIPOS.get(r[1 if pid == BOLT else 7] & 15)
            if wpid and tipo:
                achados.append(Pareado(n, wpid, tipo, nome(canal, n, pid == BOLT)))
    return achados


def nome(canal, n, bolt):
    try:
        r = canal.registro(0x2b5, 0x60 + n, 1) if bolt else canal.registro(0x2b5, 0x3f + n)
    except Recusado:
        return ""
    inicio = 3 if bolt else 2
    texto = r[inicio:inicio + r[inicio - 1]].decode("ascii", "ignore")
    return "".join(c for c in texto if c.isprintable() and c not in "<>").strip()


def porcentagem(mv):
    if mv >= TENSAO[0][0]:
        return 100
    for (alto, p_alto), (baixo, p_baixo) in zip(TENSAO, TENSAO[1:]):
        if mv >= baixo:
            return round(p_baixo + (mv - baixo) * (p_alto - p_baixo) / (alto - baixo))
    return 0


def bateria(canal, indice, estado):
    def definir(nivel, situacao, fonte):
        estado.bateria_percent, estado.bateria_estado = nivel, situacao
        estado.fonte_bateria = "Logitech HID++ · " + fonte
        if nivel is not None:
            estado.capacidades.add("bateria")
    # 0x1004 só fornece porcentagem quando a capacidade State of Charge existe.
    i = indice(0x1004)
    if i and canal.pedir(i, 0)[1] & 2:
        nivel, _, situacao = canal.pedir(i, 1)[:3]
        if nivel <= 100:
            return definir(nivel, ESTADOS.get(situacao, EstadoBateria.DESCONHECIDO), "0x1004")
    i = indice(0x1000)
    if i:
        nivel, _, situacao = canal.pedir(i, 0)[:3]
        if nivel <= 100:
            # Durante a carga, zero significa nível não medido.
            return definir(None if situacao and not nivel else nivel,
                           ESTADOS.get(situacao, EstadoBateria.DESCONHECIDO), "0x1000")
    i = indice(0x1001)
    if i:
        r = canal.pedir(i, 0)
        mv = int.from_bytes(r[:2], "big")
        if 2500 <= mv <= 5000:
            estado.bateria_mv = mv
            carga = {0: EstadoBateria.CARREGANDO, 1: EstadoBateria.CHEIA}.get(r[2] & 7, EstadoBateria.DESCONHECIDO)
            definir(porcentagem(mv), carga if r[2] & 0x80 else EstadoBateria.DESCARREGANDO,
                    "0x1001, estimada pela tensão")


def dpi(canal, indice, estado, fixos):
    i = indice(0x2201)
    if i:
        estado.detectados.add("dpi")
        estado.dpi = canal.dpi(i) or None
        if "dpi" not in fixos:
            r = canal.pedir(i, 1)
            try:
                fixos["dpi"] = opcoes(r, 60000)
            except OSError:
                fixos["dpi"] = []
        estado.dpi_opcoes = list(fixos["dpi"])
        return
    i = indice(0x2202)
    if i:
        estado.detectados.add("dpi")
        r = canal.pedir(i, 5)
        estado.dpi = int.from_bytes(r[1:3], "big") or int.from_bytes(r[3:5], "big") or None


def polling(canal, indice, estado, _):
    i = indice(0x8060)
    if i:
        estado.detectados.add("polling")
        ms = canal.pedir(i, 1)[0]
        estado.polling_hz = 1000 // ms if 1 <= ms <= 8 else None
        return
    i = indice(0x8061)
    if i:
        estado.detectados.add("polling")
        n = canal.pedir(i, 2)[0]
        estado.polling_hz = 125 << n if n <= 6 else None


def tecnicos(canal, indice, estado, fixos):
    if any(indice(r) for r in LUZES):
        estado.detectados.add("iluminacao")
    if indice(0x8100):
        estado.detectados.add("memoria")
    if "firmware" not in fixos:
        fixos["firmware"] = canal.firmware() if indice(3) else None
    estado.firmware = fixos["firmware"]


def preencher(canal, tipo, estado, fixos):
    """Lê o que o aparelho declara ter. `fixos` guarda o que não muda entre as leituras."""
    def indice(recurso):
        if recurso not in fixos:
            n = canal.indice(recurso)
            fixos[recurso] = n if n < 0xff else 0
        return fixos[recurso]
    if estado.bateria_percent is None:
        try:
            bateria(canal, indice, estado)
        except Recusado:
            pass  # Uma recusa não impede as outras leituras.
    for ler in ((dpi, polling) if tipo == "mouse" else ()) + (tecnicos,):
        try:
            ler(canal, indice, estado, fixos)
        except Recusado:
            continue
        except OSError:
            break  # O aparelho parou de responder. O que já foi lido continua válido.


def memoria(hid, *chave):
    return _memoria.setdefault(hid, {}).setdefault(chave, {})


def esquecer(hid):
    """A próxima leitura de cada aparelho volta a perguntar tudo."""
    _memoria.pop(hid, None)


def antigo(canal, estado):
    """HID++ 1.0: a bateria fica em um registro do próprio aparelho."""
    try:
        r = canal.registro(0x0d)
    except Recusado:
        return
    if r[0] <= 100:
        estado.bateria_percent = r[0]
        estado.bateria_estado = {0x30: EstadoBateria.DESCARREGANDO, 0x50: EstadoBateria.CARREGANDO,
                                 0x90: EstadoBateria.CHEIA}.get(r[2] & 0xf0, EstadoBateria.DESCONHECIDO)
        estado.fonte_bateria = "Logitech HID++ 1.0"
        estado.capacidades.add("bateria")


def consultar(hid, info, itens, estado):
    par = portas(info, itens)
    if not par:
        return
    with abrir(hid, *par, bluetooth=info.conexao == Conexao.BLUETOOTH, numero=info.numero or 0xff) as canal:
        if info.numero:
            try:
                canal.pedir(0, 1)
            except Recusado as erro:
                if erro.codigo == 1:
                    return antigo(canal, estado)
                estado.online = False
            except OSError:
                estado.online = False
            if not estado.online:
                estado.avisos.append("Receptor detectado. O dispositivo pode estar dormindo ou desligado.")
                return
        preencher(canal, info.tipo, estado, memoria(hid, par[0], info.vid_pid, info.numero))
