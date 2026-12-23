"""Bateria de teclados. Só consulta o dispositivo identificado pelo inventário."""
import ctypes as c
import sys
from uuid import UUID

from contrato import Conexao
from .. import bateria_windows, conexoes


class Identificador(c.Structure):
    _fields_ = [("curto", c.c_ubyte), ("valor", c.c_uint32 * 4)]

    def corresponde(self, codigo):
        if self.curto:
            return self.valor[0] & 0xffff == codigo
        return bytes(self.valor) == UUID(f"{codigo:08x}-0000-1000-8000-00805f9b34fb").bytes_le


class Servico(c.Structure):
    _fields_ = [("uuid", Identificador), ("atributo", c.c_ushort)]


class Caracteristica(c.Structure):
    _fields_ = [("servico", c.c_ushort), ("uuid", Identificador),
                ("atributo", c.c_ushort), ("valor", c.c_ushort), ("flags", c.c_ubyte * 8)]


def interface_ble(itens):
    if sys.platform != "win32":
        return
    ids = {d.get("container_id") or conexoes.recipiente(conexoes.caminho(d)) for d in itens}
    ids.discard("")
    if len(ids) != 1:
        return
    cm = c.windll.cfgmgr32
    guid = UUID("781aee18-7733-4ce4-add0-91f41c67b592").bytes_le
    n = c.c_uint()
    if cm.CM_Get_Device_Interface_List_SizeW(c.byref(n), guid, None, 0) or not n.value:
        return
    buf = c.create_unicode_buffer(n.value)
    if cm.CM_Get_Device_Interface_ListW(guid, None, buf, n, 0):
        return
    portas = [p for p in buf[:].split("\0") if p and conexoes.recipiente(p, "BTHLE") in ids]
    if len(portas) == 1:
        return portas[0]


def listar(fn, tipo, *args):
    total = c.c_ushort()
    fn(*args, 0, None, c.byref(total), 0)
    if not total.value:
        return ()
    itens = (tipo * total.value)()
    if fn(*args, total.value, itens, c.byref(total), 0):
        return ()
    return itens[:total.value]


def ler_gatt(api, h):
    niveis = []
    for servico in listar(api.BluetoothGATTGetServices, Servico, h):
        if not servico.uuid.corresponde(0x180f):
            continue
        for campo in listar(api.BluetoothGATTGetCharacteristics, Caracteristica, h, c.byref(servico)):
            if not campo.uuid.corresponde(0x2a19) or not campo.flags[1]:
                continue
            valor = (c.c_uint32 * 2)()
            tamanho = c.c_ushort()
            erro = api.BluetoothGATTGetCharacteristicValue(
                h, c.byref(campo), c.sizeof(valor), valor, c.byref(tamanho), 4)
            if not erro and tamanho.value >= 5 and valor[0] == 1 and bytes(valor)[4] <= 100:
                niveis.append(bytes(valor)[4])
    if len(niveis) == 1:
        return niveis[0]


# Serviço padrão de identificação. O número de série (2a25) fica de fora por identificar a unidade.
IDENTIDADE = {0x2a29: "Fabricante", 0x2a24: "Modelo de fábrica", 0x2a26: "Firmware", 0x2a27: "Hardware", 0x2a28: "Software"}


def identidade_gatt(api, h):
    lidos = {}
    for servico in listar(api.BluetoothGATTGetServices, Servico, h):
        if not servico.uuid.corresponde(0x180a):
            continue
        for campo in listar(api.BluetoothGATTGetCharacteristics, Caracteristica, h, c.byref(servico)):
            nome = next((n for codigo, n in IDENTIDADE.items() if campo.uuid.corresponde(codigo)), None)
            if not nome or not campo.flags[1]:
                continue
            valor, tamanho = (c.c_uint32 * 130)(), c.c_ushort()
            if api.BluetoothGATTGetCharacteristicValue(h, c.byref(campo), c.sizeof(valor), valor, c.byref(tamanho), 0):
                continue
            try:
                texto = bytes(valor)[4:4 + min(valor[0], 512)].decode().strip("\0 ")
            except UnicodeDecodeError:
                continue
            if texto:
                lidos.setdefault(nome, texto)
    return lidos


def abrir_ble(itens, ler):
    path = interface_ble(itens)
    if not path:
        return
    kernel = c.WinDLL("kernel32", use_last_error=True)
    kernel.CreateFileW.restype = c.c_void_p
    h = c.c_void_p(kernel.CreateFileW(path, 0x80000000, 3, None, 3, 0, None))
    if h.value == c.c_void_p(-1).value:
        raise c.WinError(c.get_last_error())
    try:
        return ler(c.windll.BluetoothApis, h)
    finally:
        kernel.CloseHandle(h)


def bluetooth(itens):
    return abrir_ble(itens, ler_gatt)


def identidade(itens):
    return abrir_ble(itens, identidade_gatt)


def interfaces_hid():
    """Inclui coleções de configuração que não geram eventos de entrada."""
    if sys.platform != "win32":
        return ()
    cm = c.windll.cfgmgr32
    guid = UUID("4d1e55b2-f16f-11cf-88cb-001111000030").bytes_le
    n = c.c_uint()
    if cm.CM_Get_Device_Interface_List_SizeW(c.byref(n), guid, None, 0) or not n.value:
        return ()
    buf = c.create_unicode_buffer(n.value)
    if cm.CM_Get_Device_Interface_ListW(guid, None, buf, n, 0):
        return ()
    return buf[:].split("\0")


def colecoes_usb(pid, itens):
    if not itens or ":" not in pid:
        return itens
    vid, produto = pid.lower().split(":", 1)
    prefixo = f"hid#vid_{vid}&pid_{produto}"
    atuais = {conexoes.caminho(d) for d in itens}
    novos = [p for p in interfaces_hid() if prefixo in p.lower() and p.lower() not in atuais]
    if not novos:
        return itens
    ids = {d.get("container_id") or conexoes.recipiente(conexoes.caminho(d)) for d in itens}
    ids.discard("")
    if len(ids) != 1:
        return itens
    return [*itens, *({"raw_path": p} for p in novos if conexoes.recipiente(p) in ids)]


def consultar_padrao(pid, itens, estado):
    if estado.conexao == Conexao.BLUETOOTH:
        try:
            nivel = bluetooth(itens)
        except OSError:
            nivel = None
        if nivel is not None:
            estado.bateria_percent = nivel
            estado.capacidades.add("bateria")
            estado.fonte_bateria = "Bluetooth LE · GATT"
            return
    else:
        itens = colecoes_usb(pid, itens)
    bateria_windows.consultar(itens, estado)


def avisar_receptor(pid, estado):
    if pid == "25a7:fa70" and estado.bateria_percent is None:
        estado.avisos.append("Compx 2.4 GHz · O receptor foi detectado sem leitura de bateria. "
                             "Se disponível, tente o Bluetooth do teclado.")


def consultar(pid, itens, estado):
    consultar_padrao(pid, itens, estado)
    avisar_receptor(pid, estado)
