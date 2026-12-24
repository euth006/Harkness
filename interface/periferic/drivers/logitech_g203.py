"""Logitech G102/G203 USB. HID++ 2.0 via relatórios longos (0x11)."""
from contextlib import contextmanager
from time import monotonic
from . import rgb as iluminacao
from ..hid_io import escrever

PIDS = {"046d:c084": "Prodigy", "046d:c092": "LIGHTSYNC", "046d:c09d": "LIGHTSYNC"}


def opcoes(resposta, maximo=8000):
    valores = []
    for pos in range(1, len(resposta)-1, 2):
        n = int.from_bytes(resposta[pos:pos+2], "big")
        if not n:
            break
        valores.append(n)
    if len(valores) == 3 and valores[1] >= 0xe000:
        inicio, passo, fim = valores
        passo &= 0x1fff
        if passo and 0 < inicio < fim <= maximo and (fim-inicio) % passo == 0:
            return list(range(inicio, fim+1, passo))
    elif valores and valores == sorted(set(valores)) and valores[-1] <= maximo:
        return valores
    raise OSError("Lista de DPI inválida ou incompatível.")


class Recusado(OSError):
    """O canal respondeu com um código de erro. É diferente de não responder."""
    def __init__(self, codigo):
        super().__init__(f"Dispositivo recusou o comando HID++ ({codigo:02X}).")
        self.codigo = codigo


class Hidpp:
    """`numero` é a posição no receptor. O Windows entrega relatórios curtos em outra coleção (`curto`)."""
    def __init__(self, dev, *, bluetooth=False, numero=0xff, curto=None):
        self.dev = dev
        self.bluetooth = bluetooth
        self.numero = numero
        self.curto = curto
        self.seq = 9

    def _ler(self, limite):
        while (ms := int((limite-monotonic())*1000)) > 0:
            r = bytes(self.dev.read(20, max(1, ms) if self.curto is None else 5))
            if not r and self.curto is not None:
                r = bytes(self.curto.read(7, 1))
            if r or self.curto is None:
                return r
        return b""

    def registro(self, registro, sub=0, extra=0):
        """Lê um registro HID++ 1.0; acima de 0xff, a resposta vem no formato longo. Não existe caminho para gravar."""
        longo = registro > 0xff
        pedido = bytes([0x10, self.numero, 0x83 if longo else 0x81, registro & 0xff, sub, extra, 0])
        escrever(self.curto, pedido, "Falha ao enviar HID++.")
        limite = monotonic() + 0.5
        while r := self._ler(limite):
            if r[:5] == bytes([0x10, self.numero, 0x8f]) + pedido[2:4]:
                raise Recusado(r[5])
            if r[0] in (0x10, 0x11) and r[1:4] == pedido[1:4] and (registro != 0x2b5 or r[4] == sub):
                return r[4:]
        raise OSError("Sem resposta HID++.")

    def pedir(self, indice, funcao, dados=b""):
        self.seq = self.seq % 15 + 1
        cab = bytes([0x11, self.numero, indice, funcao << 4 | self.seq])
        escrever(self.dev, (cab + dados).ljust(20, b"\0"), "Falha ao enviar HID++.")
        limite = monotonic() + 0.35
        while r := self._ler(limite):
            if self.bluetooth and len(r) == 20 and r[:2] == b"\x11\x00":
                r = b"\x11\xff" + r[2:]
            if len(r) == 20 and r[:4] == cab:
                return r[4:]
            if len(r) >= 6 and r[1] == self.numero and r[3:5] == cab[2:] and (r[0], r[2]) in ((0x11, 0xff), (0x10, 0x8f)):
                raise Recusado(r[5])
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

    def polling(self, idx):
        """Recurso 0x8060: o intervalo atual entre relatórios, em milissegundos."""
        ms = self.pedir(idx, 1)[0]
        return 1000 // ms if 1 <= ms <= 8 else None

    def dpi(self, idx):
        r = self.pedir(idx, 2)
        if r[0]:
            raise OSError("Sensor inesperado.")
        return int.from_bytes(r[1:3], "big") or int.from_bytes(r[3:5], "big")


@contextmanager
def conectar(hid, itens):
    caminhos = {d["path"] for d in itens if d.get("path") and d.get("usage_page") == 0xff00
                and d.get("usage", 2) == 2 and d.get("bus_type") != 2}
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


def efeito(ajuste, moderno):
    modo, brilho, canais = iluminacao.validar(ajuste)
    dados = bytearray(13)
    dados[12] = int(bool(moderno))
    if modo == "Static":
        dados[1] = 1
        dados[2:5] = bytes(round(c * brilho / 100) for c in canais)
        dados[5] = 0 if moderno else 2
    elif modo == "Breathing single":
        dados[1] = 4 if moderno else 3
        dados[2:5] = canais
        dados[5:7] = (3000).to_bytes(2, "big")
        dados[8] = brilho
    elif modo == "Neon":
        dados[1] = 2
        dados[7:9] = (5000).to_bytes(2, "big")
        dados[9] = brilho
    return bytes(dados)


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
            taxa = canal.indice(0x8060)
            if taxa:
                estado.detectados.add("polling")
                estado.polling_hz = canal.polling(taxa)
        except OSError as erro:
            estado.avisos.append(str(erro))
        try:
            rgb = canal.indice(0x8071)
            led = rgb or canal.indice(0x8070)
            if led:
                estado.capacidades.add("iluminacao")
                estado.luz = iluminacao.painel()
        except OSError as erro:
            led = None
            estado.avisos.append(str(erro))
        if op in ("color", "lighting"):
            if not led:
                raise OSError("O G203 não informou controle de iluminação.")
            ajuste = dict(mode="Static", color=valor, brightness=100) if op == "color" else valor
            dados = efeito(ajuste, rgb)
            if rgb:
                canal.pedir(led, 5, b"\x01\x03\x05")
            canal.pedir(led, 1 if rgb else 3, dados)
            estado.cor = ajuste.get("color")
            estado.luz.update(mode=ajuste["mode"], brightness=ajuste.get("brightness") or 100)
