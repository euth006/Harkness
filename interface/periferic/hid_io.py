"""Transporte HID do OpenPeriferic. AGPL-3.0."""
from contextlib import ExitStack
from time import monotonic

from .quadro import pacote, validar


def escrever(dev, pacote, aviso="Envio HID incompleto."):
    """O Windows completa o pacote e confirma o tamanho do canal, que pode ser maior. Menos que o pacote é falha."""
    if dev.write(pacote) < len(pacote):
        raise OSError(aviso)


class Canal:
    def __init__(self, hid, colecoes, atk):
        self.hid = hid
        self.colecoes = colecoes
        self.atk = atk
        self.recursos = ExitStack()

    def _abrir(self, pagina):
        caminhos = {d["path"] for d in self.colecoes if "path" in d and d["usage_page"] == pagina
                    and (not self.atk or d.get("usage") == 2)}
        if len(caminhos) != 1:
            raise OSError(f"Coleção HID {pagina:#06x} ausente ou ambígua.")
        dispositivo = self.hid.device()
        dispositivo.open_path(caminhos.pop())
        self.recursos.callback(dispositivo.close)
        return dispositivo

    def __enter__(self):
        with self.recursos as pilha:
            self.saida = self._abrir(0xff02)
            self.entrada = self.saida if self.atk else self._abrir(0xff01)
            self.recursos = pilha.pop_all()
        return self

    def __exit__(self, *args):
        self.recursos.close()

    def trocar(self, comando, dados=b"", evento=None):
        mensagem = pacote(comando, dados, self.atk)
        enviar = self.saida.write if self.atk else self.saida.send_feature_report
        if enviar(mensagem) < len(mensagem):
            raise OSError("Envio HID incompleto.")
        if comando == 2:
            return
        fim = monotonic() + 0.9
        while (restante := fim - monotonic()) > 0:
            bruto = bytes(self.entrada.read(64, max(1, int(restante * 1000))))
            if not bruto:
                break
            p = validar(bruto, 8 if self.atk else 9)
            if p is None:
                continue
            if p[0] == comando and p[1] == 0:
                return p
            if evento and p[0] == 10:
                evento(p)
        raise TimeoutError(f"Sem resposta válida para {comando:#04x}.")
