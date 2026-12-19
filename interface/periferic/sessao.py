"""Um par de coleções e um processo por sessão do M719. Chamadas sob trava do backend."""
import json
import subprocess
from queue import Queue
from threading import Thread,Lock,Event,Timer
from contrato import ErroDispositivo
from . import controle
from .hid_io import Canal


class Sessao:
    def __init__(self,hid,itens,evento):
        self.chave = caminhos(itens)
        self.fim = Event()
        self.lock = Lock()
        self.evento = evento
        self.canal = Canal(hid,itens,False)
        self.canal.__enter__()
        try:
            self.interfaces = controle.descritores(self.canal)
            self.proc = subprocess.Popen([controle.runtime(),str(controle.PASTA/"mouse.mjs")],
                        stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                        creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        except Exception:
            self.canal.__exit__()
            raise
        self.respostas = Queue()
        self.saida = Thread(target=self.despachar,daemon=True)
        self.saida.start()
        self.thread = Thread(target=self.receber,daemon=True)
        self.thread.start()

    def enviar(self,obj):
        with self.lock:
            self.proc.stdin.write(json.dumps(obj).encode()+b"\n")
            self.proc.stdin.flush()

    def despachar(self):
        # Notificações físicas não precisam aguardar a próxima consulta.
        try:
            for linha in self.proc.stdout:
                msg=json.loads(linha)
                if msg.get("changed"):
                    self.evento()
                else:
                    self.respostas.put(msg)
        except (OSError,ValueError):
            pass
        finally:
            self.respostas.put(None)

    def receber(self):
        try:
            while not self.fim.is_set():
                entrada = self.canal.entrada.read(64,80)
                if entrada:
                    self.enviar({"input":list(entrada)})
        except (ValueError,OSError):
            self.proc.kill()

    def pedir(self,op,valor=None,i=None):
        limite = Timer(12,self.proc.kill)
        limite.start()
        try:
            self.enviar(dict(interfaces=self.interfaces,op=op,value=valor,stage=i,keep=True))
            while (msg := self.respostas.get()) is not None:
                if "result" in msg:
                    return msg["result"]
                if "error" in msg:
                    raise ErroDispositivo(msg["error"][:180])
                p = bytes(msg["send"])
                if len(p)!=17 or p[0]!=8 or sum(p)%256!=85:
                    raise ErroDispositivo("Relatório do M719 inválido.")
                if self.canal.saida.send_feature_report(p)<17:
                    raise ErroDispositivo("Envio incompleto.")
                self.enviar({"ack":True})
            raise ErroDispositivo("Sessão interrompida ou tempo de resposta esgotado.")
        finally:
            limite.cancel()

    def fechar(self):
        self.fim.set()
        self.proc.kill()
        self.thread.join()
        self.proc.wait()
        self.proc.stdin.close()
        self.saida.join()
        self.proc.stdout.close()
        self.canal.__exit__()


def caminhos(itens):
    return tuple(sorted(d["path"] for d in itens if d.get("path") and d.get("usage_page") in (0xff01,0xff02)))
