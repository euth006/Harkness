"""Leitura de bateria publicada pelo Windows ou pelo descritor HID."""
import ctypes as c
import sys
from uuid import UUID


def propriedade(path):
    partes = path.split("#")
    if len(partes) < 3 or sys.platform != "win32":
        return
    cm = c.windll.cfgmgr32
    dev = c.c_uint()
    if cm.CM_Locate_DevNodeW(c.byref(dev), "HID\\" + "\\".join(partes[1:3]), 0):
        return
    chave = UUID("104ea319-6ee2-4701-bd47-8ddbf425bbe5").bytes_le + (2).to_bytes(4,"little")
    for _ in range(3):
        tipo, valor, tam = c.c_uint(), c.c_uint(), c.c_uint(4)
        if not cm.CM_Get_DevNode_PropertyW(dev,chave,c.byref(tipo),c.byref(valor),c.byref(tam),0):
            if tipo.value in (3,5,7) and valor.value <= 100:
                return valor.value
        pai = c.c_uint()
        if cm.CM_Get_Parent(c.byref(pai),dev,0):
            break
        dev = pai


class Valor(c.Structure):
    _fields_ = [("pagina", c.c_ushort), ("relatorio", c.c_ubyte),
                ("campos", c.c_ubyte * 37), ("minimo", c.c_int), ("maximo", c.c_int),
                ("restante", c.c_ubyte * 24)]


def ler_nivel(hid, h, dados, caps, diagnostico=None):
    # Generic Device / Battery Strength e Battery System / Relative State of Charge.
    ok = 0x110000
    for tipo, indice, obter in [(2,4,hid.HidD_GetFeature),(0,2,hid.HidD_GetInputReport)]:
        tamanho = caps[indice]
        if not tamanho:
            continue
        for pagina, uso in ((6, 0x20), (0x85, 0x66)):
            item, n = Valor(), c.c_ushort(1)
            status = hid.HidP_GetSpecificValueCaps(tipo,pagina,0,uso,c.byref(item),c.byref(n),dados)
            if status != ok or n.value != 1:
                if diagnostico is not None and status:
                    diagnostico["consultas"][f"{tipo}/{pagina:04x}:{uso:04x}"] = f"{status & 0xffffffff:08x}"
                continue
            campo = dict(tipo="feature" if tipo == 2 else "entrada", id=item.relatorio,
                         uso=f"{pagina:04x}:{uso:04x}", limites=[item.minimo,item.maximo])
            if diagnostico is not None:
                diagnostico["campos_bateria"].append(campo)
            if item.minimo != 0 or item.maximo <= 0:
                campo["resultado"] = "intervalo invalido"
                continue
            buf = (c.c_ubyte * tamanho)()
            buf[0] = item.relatorio
            if not obter(h,buf,tamanho):
                campo["resultado"] = "falha ao obter relatorio"
                continue
            valor = c.c_uint()
            if hid.HidP_GetUsageValue(tipo,pagina,0,uso,c.byref(valor),dados,buf,tamanho) != ok:
                campo["resultado"] = "falha ao interpretar valor"
                continue
            campo["resultado"] = "fora da faixa" if valor.value > item.maximo or (pagina == 0x85 and valor.value > 100) else "ok"
            if valor.value > item.maximo:
                continue
            if pagina == 0x85:
                if valor.value <= 100:
                    return valor.value
            else:
                return round(100 * valor.value / item.maximo)


def relatorio_curto(hid, h, dados, caps, pid):
    """Diagnóstico do GD68. Só lê o ID declarado de uma coleção curta conhecida."""
    assinatura = (pid, caps[1], caps[0], caps[4])
    if assinatura not in {("25a7:fa70", 0xff02, 2, 8), ("258a:013b", 0xff00, 1, 6)}:
        return
    ids = set()
    # HIDP_BUTTON_CAPS e HIDP_VALUE_CAPS têm 72 bytes e o mesmo prefixo.
    for quantidade, listar in ((caps[29], hid.HidP_GetButtonCaps), (caps[30], hid.HidP_GetValueCaps)):
        if not quantidade:
            continue
        campos = (Valor * quantidade)()
        n = c.c_ushort(quantidade)
        if listar(2, campos, c.byref(n), dados) != 0x110000:
            return {"erro": "campos indisponiveis"}
        ids.update(item.relatorio for item in campos[:n.value])
    if len(ids) != 1:
        return {"erro": "sem ID unico"}
    buf = (c.c_ubyte * caps[4])()
    rid = buf[0] = ids.pop()
    if not hid.HidD_GetFeature(h, buf, len(buf)) or buf[0] != rid:
        return {"id": rid, "erro": "sem resposta valida"}
    return {"id": rid, "dados_hex": bytes(buf).hex()}


def padrao(path, diagnostico=None, pid=None):
    if sys.platform != "win32":
        return
    hid = c.windll.hid
    abrir = c.WinDLL("kernel32", use_last_error=True).CreateFileW
    abrir.restype = c.c_void_p
    h = c.c_void_p(abrir(path,0,3,None,3,0,None))
    if h.value == c.c_void_p(-1).value:
        raise c.WinError(c.get_last_error())
    dados = c.c_void_p()
    try:
        if not hid.HidD_GetPreparsedData(h,c.byref(dados)):
            if diagnostico is not None:
                diagnostico["erro"] = "descritor indisponivel"
            return
        caps = (c.c_ushort * 32)()
        ok = 0x110000
        if hid.HidP_GetCaps(dados,caps) != ok:
            if diagnostico is not None:
                diagnostico["erro"] = "falha ao consultar capacidades"
            return
        if diagnostico is not None:
            diagnostico.update(uso=f"{caps[1]:04x}:{caps[0]:04x}", entrada=caps[2],
                               saida=caps[3], feature=caps[4], campos_bateria=[], consultas={})
            curto = relatorio_curto(hid, h, dados, caps, pid)
            if curto is not None:
                diagnostico["relatorio_curto"] = curto
        return ler_nivel(hid, h, dados, caps, diagnostico)
    finally:
        if dados:
            hid.HidD_FreePreparsedData(dados)
        c.windll.kernel32.CloseHandle(h)


def consultar(itens, estado):
    caminhos = set()
    for d in itens:
        path = d.get("raw_path") or d.get("path")
        if isinstance(path, bytes):
            path = path.decode(errors="replace")
        if isinstance(path, str):
            caminhos.add(path)
    erro = None
    for fn in (propriedade, padrao):
        for path in sorted(caminhos):
            try:
                nivel = fn(path)
            except OSError as exc:
                erro = exc
                continue
            if type(nivel) is int and 0 <= nivel <= 100:
                estado.fonte_bateria = "Windows" if fn is propriedade else "HID · Bateria"
                estado.online = True
                estado.bateria_percent = nivel
                estado.capacidades.add("bateria")
                return
    estado.capacidades.discard("bateria")
    estado.avisos.append("Bateria indisponível. " + (str(erro) if erro else "Sem nível informado pelo Windows ou HID."))
