"""Logitech G102/G203 USB. HID++ 2.0 via relatórios longos (0x11)."""
from contextlib import contextmanager
from time import monotonic

PIDS = {"046d:c084": "Prodigy", "046d:c092": "LIGHTSYNC", "046d:c09d": "LIGHTSYNC"}


def opcoes(resposta):
    valores = []
    for pos in range(1, len(resposta)-1, 2):
        n = int.from_bytes(resposta[pos:pos+2], "big")
        if not n:
            break
        valores.append(n)
    if len(valores) == 3 and valores[1] >= 0xe000:
        inicio, passo, fim = valores
        passo &= 0x1fff
        if passo and 0 < inicio < fim <= 8000 and (fim-inicio) % passo == 0:
            return list(range(inicio, fim+1, passo))
    elif valores and valores == sorted(set(valores)) and valores[-1] <= 8000:
        return valores
    raise OSError("Lista de DPI inválida ou incompatível.")


class Hidpp:
    def __init__(self, dev):
        self.dev = dev
        self.seq = 9

    def pedir(self, indice, funcao, dados=b""):
        self.seq = self.seq % 15 + 1
        cab = bytes([0x11, 0xff, indice, funcao << 4 | self.seq])
        if self.dev.write((cab + dados).ljust(20, b"\0")) != 20:
            raise OSError("Falha ao enviar HID++.")
        limite = monotonic() + 0.35
        while monotonic() < limite:
            r = bytes(self.dev.read(20, max(1, int((limite-monotonic())*1000))))
            if not r:
                break
            if len(r) == 20 and r[:4] == cab:
                return r[4:]
            if len(r) >= 6 and r[:3] == b"\x11\xff\xff" and r[3:5] == cab[2:]:
                raise OSError(f"Mouse recusou o comando HID++ ({r[5]:02X}).")
        raise OSError("Sem resposta HID++.")

    def indice(self, recurso):
        return self.pedir(0, 0, recurso.to_bytes(2, "big"))[0]

    def firmware(self):
        idx = self.indice(3)
        if idx:
            for n in range(min(self.pedir(idx, 0)[0], 8)):
                r = self.pedir(idx, 1, bytes([n]))
                if r[0] & 15 == 0:
                    nome = r[1:4].decode("ascii", "replace").strip("\0 ")
                    return f"{nome} {r[4]:02X}.{r[5]:02X} B{int.from_bytes(r[6:8], 'big'):04X}".strip()
        raise OSError("Versão do firmware não informada pelo mouse.")

    def dpi(self, idx):
        r = self.pedir(idx, 2)
        if r[0]:
            raise OSError("Sensor inesperado.")
        return int.from_bytes(r[1:3], "big") or int.from_bytes(r[3:5], "big")


@contextmanager
def conectar(hid, itens):
    caminhos = {d["path"] for d in itens if d.get("path") and d.get("usage_page") == 0xff00}
    for path in sorted(caminhos, key=str):
        dev = hid.device()
        try:
            try:
                dev.open_path(path)
                canal = Hidpp(dev)
                sensor = canal.indice(0x2201)
            except (OSError, ValueError):
                continue
            if sensor:
                yield canal, sensor
                return
        finally:
            dev.close()
    raise OSError("Canal HID++ do G203 indisponível. Feche o G HUB e reconecte o mouse por USB.")


def consultar(hid, itens, estado, op=None, valor=None):
    with conectar(hid, itens) as (canal, sensor):
        try:
            estado.dpi = canal.dpi(sensor)
            estado.dpi_opcoes = opcoes(canal.pedir(sensor, 1))
            if estado.dpi not in estado.dpi_opcoes:
                raise OSError("DPI atual fora da lista do sensor.")
            estado.capacidades.add("dpi")
        except OSError as erro:
            estado.avisos.append(str(erro))
        if op == "dpi":
            if "dpi" not in estado.capacidades or valor not in estado.dpi_opcoes:
                raise OSError("DPI não suportado pelo sensor.")
            canal.pedir(sensor, 3, b"\0" + valor.to_bytes(2, "big"))
            estado.dpi = canal.dpi(sensor)
            if estado.dpi != valor:
                raise OSError("O mouse não confirmou o DPI. Verifique o perfil ativo no G HUB.")
        if "dpi" in estado.capacidades:
            estado.dpi_estagios = [estado.dpi]
            estado.estagio_ativo = 1
            estado.avisos.append("O DPI vale para a sessão atual. Trocar de perfil ou usar o botão DPI pode restaurar o valor salvo no mouse.")
        try:
            estado.firmware = canal.firmware()
        except OSError as erro:
            estado.avisos.append(str(erro))
        try:
            rgb = canal.indice(0x8071)
            led = rgb or canal.indice(0x8070)
            if led:
                estado.capacidades.add("iluminacao")
        except OSError as erro:
            led = None
            estado.avisos.append(str(erro))
        if op == "color":
            if not led:
                raise OSError("O G203 não informou controle de iluminação.")
            cor = bytes.fromhex(valor[1:])
            if rgb:
                canal.pedir(led, 5, b"\x01\x03\x05")
                canal.pedir(led, 1, b"\x00\x01" + cor + bytes(7) + b"\x01")
            else:
                canal.pedir(led, 3, b"\x00\x01" + cor + b"\x02")
            estado.cor = valor
