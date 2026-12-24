"""Processo separado do áudio. A tela ocupada não atrasa a voz, e ele termina junto com o Harkness."""
import gc
import json
import sys

from . import audio, ia_voz
from .adaptativo import Adaptativo
from .fluxo import Fila
from .ia_voz import Ia
from .limpeza import Limpeza
from .microfones import VIRTUAL
from .voz_motor import Motor

AUSENTE = "O microfone escolhido não está conectado."


def escolher(preferido, reserva, presentes):
    """O microfone a captar: o preferido, depois a reserva ("auto" aceita qualquer outro). Nunca o próprio virtual."""
    reais = [m for m in presentes if m.usb != VIRTUAL]
    ids = [m.id for m in reais]
    if preferido in ids:
        return preferido
    if reserva in ids:
        return reserva
    padrao = next((m.id for m in reais if m.padrao), ids[0] if ids else None)
    return padrao if reserva == "auto" or not preferido else None


def qual_ia(pedido, auto, ruido, carga, falando, lentas):
    """A IA a carregar, ou None, e se o som deve abaixar nas pausas enquanto não houver IA."""
    if not (pedido and pedido.get("limpeza")):
        return None, False
    escolha = pedido["ia"]
    portao = escolha in ("auto", "gator")
    if escolha == "auto":
        escolha = auto.decidir(ruido, carga, falando, lentas)
    return None if escolha == "gator" else escolha, portao


def principal(nome):
    from PySide6.QtCore import QCoreApplication, QObject, QTimer, Signal
    from PySide6.QtNetwork import QLocalSocket

    class Processo(QObject):
        aviso = Signal(str, dict)

        def __init__(self):
            super().__init__()
            self.pedido = {}
            self.canal = QLocalSocket(self)
            self.canal.readyRead.connect(self.ler)
            self.canal.disconnected.connect(self.sair)
            self.aviso.connect(self.enviar)
            self.motores, self.ligacao, self.ia = {}, None, None
            self.auto = Adaptativo(ia_voz.presente)
            self.revisao = QTimer(self, interval=2000)
            self.revisao.timeout.connect(self.rever)
            # Só procura aparelhos quando está sem o preferido.
            self.procura = QTimer(self, interval=2000)
            self.procura.timeout.connect(self.aplicar)
            self.canal.connectToServer(nome)
            if not self.canal.waitForConnected(5000):
                raise SystemExit(1)

        def motor(self, rota):
            if rota not in self.motores:
                avisar = lambda dados: self.aviso.emit(rota, dados)
                limpeza = None
                if rota == "virtual":
                    self.ia = Ia(avisar)
                    limpeza = self.limpeza = Limpeza(self.ia)
                m = self.motores[rota] = Motor(avisar, limpeza)
                if rota == "virtual":
                    from .microfone_usb import Ligacao
                    fila = m.filas["usb"] = Fila(firme=True)
                    self.ligacao = Ligacao(fila.tirar, avisar)
            return self.motores[rota]

        def ler(self):
            while self.canal.canReadLine():
                self.pedido = json.loads(bytes(self.canal.readLine()))
            self.aplicar()

        def aplicar(self):
            procurar, presentes = False, None
            for rota in ("virtual", "teste"):
                p = self.pedido.get(rota)
                if not p:
                    if rota in self.motores:
                        self.motores[rota].definir(entrada=None)
                    continue
                if presentes is None:
                    try:
                        presentes = audio.listar(1)
                    except OSError:
                        presentes = []
                uid = escolher(p["entrada"], p["reserva"], presentes)
                if uid is None:
                    self.enviar(rota, {"erro": AUSENTE})
                procurar = procurar or uid is None or uid != (p["entrada"] or uid)
                self.motor(rota)
                portao = rota == "virtual" and self.rever()
                self.motores[rota].definir(**{**p, "portao": portao, "entrada": uid, "dividir": bool(self.pedido.get("virtual"))})
            if self.ligacao:
                virtual = self.pedido.get("virtual")
                self.ligacao.definir(bool(virtual))
                self.rever()
            if procurar != self.procura.isActive():
                self.procura.start() if procurar else self.procura.stop()

        def rever(self):
            """Liga a IA escolhida. Na automática, confere de novo a cada 2 segundos."""
            import psutil
            pedido, d = self.pedido.get("virtual"), self.limpeza.detector
            ia, portao = qual_ia(pedido, self.auto, d.ruido, psutil.cpu_percent(), d.estado != "espera", self.ia.lentas())
            self.ia.definir(ia)
            automatica = bool(pedido and pedido.get("limpeza") and pedido["ia"] == "auto")
            if automatica != self.revisao.isActive():
                self.revisao.start() if automatica else self.revisao.stop()
            return portao

        def enviar(self, rota, dados):
            p = self.pedido.get(rota)
            if not p:
                return
            if "falha" in dados:
                self.aplicar()  # O aparelho pode ter saído: tenta a reserva.
                dados = {"erro": "O Windows bloqueou o microfone. Confira a privacidade do microfone nas configurações."
                         if "80070005" in dados["falha"] else "O microfone foi interrompido. Tentando de novo."}
            elif "entrada" in dados:
                dados["reserva"] = bool(p["entrada"]) and dados["entrada"] != p["entrada"]
            self.canal.write(json.dumps({rota: dados}).encode()+b"\n")
            self.canal.flush()

        def sair(self):
            if self.ligacao:
                self.ligacao.fechar()
                self.ia.fechar()
            for m in self.motores.values():
                m.parar()
            QCoreApplication.quit()

    # Os fios de som não podem esperar 5 ms pela vez, nem uma limpeza de memória longa.
    sys.setswitchinterval(.0005)
    app = QCoreApplication([])
    processo = Processo()
    gc.collect()
    gc.freeze()
    codigo = app.exec()
    del processo
    return codigo
