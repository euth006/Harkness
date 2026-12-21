"""Identidade física separada da rota HID usada na consulta."""
from collections import defaultdict
from hashlib import sha256
import sys

from contrato import Conexao

RADIO = "25a7:fa7e"
CABO = "25a7:fab0"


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


def transporte(pid, itens):
    if any(d.get("bus_type") == 2 or "bth" in caminho(d) for d in itens):
        return Conexao.BLUETOOTH
    from .drivers import familias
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
    if pid == "373b:11ca":
        return Conexao.COM_FIO
    if pid == CABO:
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


def rotas(grupos, radio_ativo, memoria):
    saida = {}
    for pid in sorted(grupos, key=lambda x: x == CABO):
        unidades = separar(grupos[pid])
        series = {k: next((serie(d) for d in itens if serie(d)), "")
                  for k, itens in unidades.items()}
        for chave, itens in sorted(unidades.items()):
            base = RADIO if pid == CABO else pid
            serial = series[chave]
            if list(series.values()).count(serial) != 1:
                serial = ""
            token = sha256((pid + str(chave)).encode()).hexdigest()[:16]
            registro = pid + "/" + token
            # Havendo série única, a mudança de porta não deve trocar o perfil.
            assinatura = "serie/" + sha256((base + serial).encode()).hexdigest()[:16]
            uid = memoria.get(assinatura) if serial else None
            uid = uid or memoria.get(registro)
            if pid == CABO and len(unidades) == 1:
                # Uma troca de porta ou uma resposta transitória do receptor
                # pode ter deixado um segundo ID salvo. Reavalie a cada busca.
                receptores = [k for k, (tipo, _) in saida.items() if tipo == RADIO]
                if len(receptores) == 1:
                    uid = receptores[0]
            if not uid:
                ocupados = {v for k,v in memoria.items() if k.startswith(pid + "/")}
                uid = base if base not in ocupados else base + "-" + token
            if uid in saida:
                anterior, colecoes = saida[uid]
                # Um receptor ocioso pode permanecer conectado com o mouse no cabo.
                if pid != CABO or anterior != RADIO or radio_ativo(colecoes):
                    uid = base + "-" + token
            memoria[registro] = uid
            if serial:
                memoria[assinatura] = uid
            saida[uid] = (pid, itens)
    return saida
