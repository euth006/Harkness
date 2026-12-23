"""Identidade física separada da rota HID usada na consulta."""
from collections import defaultdict
from functools import lru_cache
from hashlib import sha256
import re
import sys

from contrato import Conexao

RADIO = "25a7:fa7e"
CABO = "25a7:fab0"
# Um grupo por modelo, com um código por conexão. O primeiro dá nome ao perfil e aos ajustes salvos.
# Os demais pares vêm do catálogo (dispositivos_db.json).
MODELOS = ((RADIO, CABO), ("373b:11cb", "373b:11ca"), ("373b:1155", "373b:124f", "373b:1154"),
           ("373b:1216", "373b:124c"), ("089d:062f", "088d:062e"))
SONY = {"054c:05c4", "054c:09cc", "054c:0ce6", "054c:0df2"}
RECEPTOR = re.compile(r"\b(?:dongle|receiver|receptor)\b", re.I)
LIGACAO = re.compile(r"\b(?:dongle|receiver|receptor|wireless|wired|bluetooth|bt|ble|usb|2[.,]4\s?g(?:hz)?)\b")
COMUNS = {"mouse", "keyboard", "teclado", "headset", "headphones", "controller", "gamepad", "gaming", "device",
          "hid", "optical", "composite", "mode", "sem", "fio", "de", "with", "and"}


def caminho(d):
    valor = d.get("path") or d.get("raw_path") or ""
    return (valor.decode(errors="replace") if isinstance(valor, bytes) else str(valor)).lower()


def recipiente(path, barramento="HID"):
    # Todas as coleções do mesmo USB composto compartilham o ContainerID.
    partes = path.split("#")
    if sys.platform == "win32" and len(partes) >= 3:
        import winreg
        chave = "SYSTEM\\CurrentControlSet\\Enum\\" + barramento + "\\" + "\\".join(partes[1:3])
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, chave) as k:
                valor = winreg.QueryValueEx(k, "ContainerID")[0].lower()
                if valor not in ("{00000000-0000-0000-0000-000000000000}",
                                 "{00000000-0000-0000-ffff-ffffffffffff}"):
                    return valor
        except OSError:
            pass
    return ""


def bcd(v):
    return f"{v >> 8:x}.{v & 255:02x}"


def versao_usb(itens):
    """Número de versão do descritor USB, que o Windows já guarda; vazio se faltar ou se houver mais de um."""
    versoes = {d["release_number"] for d in itens if d.get("release_number") and d.get("bus_type") != 2}
    if len(versoes) != 1:
        return ""
    return bcd(versoes.pop())


def transporte(pid, itens):
    if any(d.get("bus_type") == 2 or "bth" in caminho(d) for d in itens):
        return Conexao.BLUETOOTH
    from .drivers import familias, logitech, marcas
    if indicada := marcas.conexao(pid):
        return indicada
    if pid in familias.BIT:
        return Conexao.COM_FIO if familias.BIT[pid][2] else Conexao.SEM_FIO
    if pid in familias.COMPX:
        return Conexao.COM_FIO if familias.COMPX[pid] else Conexao.SEM_FIO
    if pid in familias.AJAZZ:
        return Conexao.SEM_FIO
    if pid in familias.CB:
        return Conexao.COM_FIO if familias.CB[pid] else Conexao.SEM_FIO
    if pid in familias.TELINK:
        return Conexao.SEM_FIO
    if logitech.no_cabo(pid) and any(d.get("bus_type") == 1 for d in itens):
        return Conexao.COM_FIO  # Mouse sem fio usado no cabo: o nome continua "Wireless".
    if pid in SONY and any(d.get("bus_type") == 1 for d in itens):
        return Conexao.COM_FIO  # O nome "Wireless Controller" é o mesmo no cabo.
    if pid in ("373b:11ca", CABO):
        return Conexao.COM_FIO
    if pid in (RADIO, "373b:11cb", "25a7:fa70", "1038:1260", "1038:12ad", "03f0:0696", "03f0:018b", "3142:00c3"):
        return Conexao.SEM_FIO
    nomes = " ".join(d.get("product_string") or "" for d in itens).lower()
    if any(t in nomes.replace(" ","").replace(",",".") for t in ("2.4g","lightspeedreceiver")):
        return Conexao.SEM_FIO
    if any(d.get("bus_type") == 1 for d in itens) and not any(
            s in nomes for s in ("wireless", "receiver", "dongle", "receptor")):
        return Conexao.COM_FIO
    return Conexao.DESCONHECIDA


def serie(d):
    valor = (d.get("serial_number") or "").strip().lower()
    if len(set(valor)) <= 1 or valor in ("123456", "12345678", "123456789"):
        return ""
    return valor


def normalizar_container(valor):
    valor = str(valor or "").strip().lower().strip("{}")
    if valor in ("", "00000000-0000-0000-0000-000000000000", "00000000-0000-0000-ffff-ffffffffffff"):
        return ""
    return "{" + valor + "}" if len(valor) == 36 else valor


def separar(itens):
    grupos = defaultdict(list)
    # HIDAPI e Raw Input podem descrever o mesmo caminho com metadados
    # diferentes. Propague o ContainerID antes de recorrer à série.
    recipientes = {}
    for d in itens:
        path = caminho(d)
        if path and (path not in recipientes or d.get("container_id")):
            recipientes[path] = normalizar_container(d.get("container_id")) or recipiente(path)
    series = {caminho(d): serie(d) for d in itens if caminho(d) and serie(d)}
    por_serie = defaultdict(set)
    for path, serial in series.items():
        if recipientes.get(path):
            por_serie[serial].add(recipientes[path])
    for d in itens:
        path = caminho(d)
        serial = series.get(path) or serie(d)
        candidatos = por_serie.get(serial, ())
        chave = normalizar_container(d.get("container_id")) or recipientes.get(path)
        if chave:
            d["container_id"] = chave
        if not chave:
            chave = next(iter(candidatos)) if len(candidatos) == 1 else serial
        grupos[chave].append(d)
    if len(grupos) == 2 and "" in grupos and all("raw_path" in d for d in grupos[""]):
        extras = grupos.pop("")
        next(iter(grupos.values())).extend(extras)
    elif len(grupos) > 1 and "" in grupos and all("raw_path" in x for x in grupos[""]):
        del grupos[""]
    return grupos


def perfis(infos, rotas, memoria):
    """Compartilha regras locais sem reutilizar o endereço de comunicação."""
    por_chave = defaultdict(list)
    for info in infos:
        info.perfil_id = info.id
        if info.tipo not in ("mouse","teclado") or info.id not in rotas:
            continue
        series = {serie(d) for d in rotas[info.id][1] if serie(d)}
        if len(series) != 1 or info.conflitos:
            continue
        serial = series.pop()
        if len(serial)<6 or serial in ("unknown","default","abcdef","serialnumber"):
            continue
        nome = info.nome.casefold().strip()
        if info.vid_pid in nome or "receiver" in nome or "receptor" in nome:
            continue
        chave = "perfil/" + sha256(f"{info.vid}/{info.tipo}/{nome}/{serial}".encode()).hexdigest()
        por_chave[chave].append(info)
    for chave, grupo in por_chave.items():
        if len(grupo)==1:
            info = grupo[0]
            info.perfil_id = memoria.setdefault(chave,info.id)


@lru_cache(maxsize=1)
def equivalentes():
    """{identificador: identificador principal} dos modelos com um VID/PID por conexão."""
    from .base import obter
    saida = {pid: grupo[0] for grupo in MODELOS for pid in grupo}
    grupos = defaultdict(list)
    for pid, d in obter()["dispositivos"].items():
        if pid not in saida and d.get("conexoes") and d.get("modelo"):
            grupos[pid[:4], d.get("marca"), d["modelo"], d.get("tipo")].append((d["conexoes"][0], pid))
    for grupo in grupos.values():
        # Vários códigos com a mesma conexão são revisões do produto, não o mesmo aparelho.
        if len({c for c, _ in grupo}) > 1:
            principal = min(grupo)[1]
            saida.update((pid, principal) for _, pid in grupo)
    return saida


def nome_modelo(nome):
    """Nome do produto sem as palavras que só descrevem a conexão ou a categoria."""
    return " ".join(p for p in re.findall(r"[^\W_]+", LIGACAO.sub(" ", nome.casefold())) if p not in COMUNS)


def modelo(pid, itens):
    """O que duas conexões do mesmo produto têm em comum; o próprio pid quando nada é conhecido."""
    principal = equivalentes().get(pid)
    if principal:
        return principal
    nomes = {nome_modelo(d.get("product_string") or "") for d in itens} - {""}
    fabricante = {nome_modelo(d.get("manufacturer_string") or "") for d in itens}
    if len(nomes) != 1 or nomes & fabricante:
        return pid
    return "modelo/" + sha256(f"{pid[:4]}/{nomes.pop()}".encode()).hexdigest()[:16]


def via(pid, itens):
    tipo = transporte(pid, itens)
    if tipo == Conexao.DESCONHECIDA and any(RECEPTOR.search(d.get("product_string") or "") for d in itens):
        return Conexao.SEM_FIO
    return tipo


ORDEM = {Conexao.SEM_FIO: 0, Conexao.DESCONHECIDA: 0, Conexao.BLUETOOTH: 1, Conexao.COM_FIO: 2}


def rotas(grupos, radio_ativo, memoria, juntos=None):
    """{uid: (pid, itens)}: um uid por aparelho, na conexão em uso (cabo, Bluetooth, receptor).

    `radio_ativo(pid, itens, conhecido)` diz se há outro aparelho falando com o receptor.
    `juntos` recebe as conexões que ficaram de fora: {uid: [(pid, itens)]}.
    """
    unidades, vias = [], defaultdict(set)
    for pid in grupos:
        separadas = separar(grupos[pid])
        series = [next((serie(d) for d in itens if serie(d)), "") for itens in separadas.values()]
        for (chave, itens), serial in zip(separadas.items(), series):
            v, m = via(pid, itens), modelo(pid, itens)
            iguais = [s for s, i in zip(series, separadas.values()) if via(pid, i) == v]
            unidades.append((pid, str(chave), itens, serial if iguais.count(serial) == 1 else "", v, m))
            vias[m].add(v)
    unidades.sort(key=lambda u: (ORDEM[u[4]] if len(vias[u[5]]) > 1 else 0, list(grupos).index(u[0]), u[1]))
    saida, atuais = {}, {}
    for pid, chave, itens, serial, v, m in unidades:
        base = memoria.get(m, pid) if m.startswith("modelo/") else m
        token = sha256((pid + chave).encode()).hexdigest()[:16]
        registro = pid + "/" + token
        # Havendo série única, a mudança de porta não deve trocar o perfil.
        assinatura = "serie/" + sha256((base + serial).encode()).hexdigest()[:16]
        lembrado = (memoria.get(assinatura) if serial else None) or memoria.get(registro)
        if lembrado == pid != base:
            lembrado = None  # Salvo antes de cabo e receptor serem reconhecidos como o mesmo aparelho.
        outros = {u: a for u, a in atuais.items() if a[0] == m and a[1] != v}
        mesmo = next((u for u, a in outros.items() if serial and a[2] == serial), None)
        if not mesmo:
            # Um receptor ocioso pode permanecer conectado com o aparelho no cabo.
            # Já um segundo Bluetooth ou cabo só existe na lista quando está em uso.
            livres = [u for u, a in outros.items() if a[1] not in (Conexao.BLUETOOTH, Conexao.COM_FIO)
                      and not radio_ativo(*saida[u], lembrado == u)]
            mesmo = lembrado if lembrado in livres else livres[0] if len(livres) == 1 else None
        if mesmo:
            uid = mesmo
            if juntos is not None:
                juntos.setdefault(uid, []).append(saida[uid])
            if m.startswith("modelo/"):
                memoria.setdefault(m, uid.split("-")[0])
        else:
            uid = lembrado
            if not uid:
                ocupados = {v for k, v in memoria.items() if k.startswith(pid + "/")} - {pid if pid != base else None}
                uid = base if base not in ocupados else base + "-" + token
            if uid in saida:
                uid = base + "-" + token
        memoria[registro] = uid
        if serial:
            memoria[assinatura] = uid
        saida[uid] = (pid, itens)
        atuais[uid] = (m, v, serial)
    return saida


def endereco_sony(hid, itens):
    """No cabo, o DualShock 4 e o DualSense informam o mesmo endereço que usam no Bluetooth."""
    for d in itens:
        relatorio = {0x05c4: 0x12, 0x09cc: 0x12, 0x0ce6: 9, 0x0df2: 9}.get(d["product_id"])
        if relatorio and d.get("path") and d.get("usage_page") == 1 and d.get("usage") in (4, 5):
            dev = hid.device()
            try:
                dev.open_path(d["path"])
                r = bytes(dev.get_feature_report(relatorio, 64))
                return r[6:0:-1].hex() if len(r) >= 7 and any(r[1:7]) else ""
            except (OSError, ValueError):
                return ""
            finally:
                dev.close()
    return ""
