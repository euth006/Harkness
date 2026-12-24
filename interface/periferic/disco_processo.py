"""Processo separado da análise. Ler um milhão de arquivos não trava a tela, e a memória volta ao fechar."""
import json
import os
import queue
import re
import shutil
import sys
import threading
import time
from pathlib import Path

from . import disco, disco_apagar, disco_regras

MUDOU = 100 << 20  # Mudança menor que isto não entra na comparação com a análise anterior.
HISTORICO = Path(os.getenv("LOCALAPPDATA") or Path.home())/"OpenPeriferic"/"Armazenamento"


class Atendente:
    """Recebe pedidos e responde com dicionários. Não conhece a tela."""

    def __init__(self, responder, lugares=disco_regras.atuais, instalados=disco_regras.instalados, abertos=disco_regras.abertos,
                 historico=HISTORICO, so_leitura=False, em_uso=disco_regras.em_uso):
        self.responder, self.ver_lugares, self.ver_apps, self.ver_abertos = responder, lugares, instalados, abertos
        self.historico, self.so_leitura, self.ver_uso, self.usadas = historico, so_leitura, em_uso, []
        self.analise, self.lugares, self.apps, self.mudancas, self.segundos, self.medidas = None, None, [], None, 0, {}

    def pedir(self, p):
        cmd = p.get("cmd")
        try:
            if cmd not in ("analisar", "pasta", "arquivos", "apagar", "mover", "limpar", "esvaziar"):
                raise ValueError("Pedido desconhecido.")
            if cmd != "analisar" and self.analise is None:
                raise ValueError("Analise o disco primeiro.")
            if self.so_leitura and cmd in ("apagar", "mover", "limpar", "esvaziar"):
                raise ValueError("No modo simulado nada é apagado.")
            getattr(self, cmd)(p)
        except (OSError, ValueError, KeyError) as e:
            self.responder({"erro": str(e) or "Não foi possível concluir."})

    def cancelar(self):
        if self.analise:
            self.analise.parar()

    # ---------- pedidos ----------
    def analisar(self, p):
        raiz, inicio, visto = p["raiz"], time.time(), [0.]
        usado = shutil.disk_usage(raiz).used or 1

        def progresso(lidos, tam):
            if time.time()-visto[0] > .2:
                visto[0] = time.time()
                self.responder({"progresso": {"arquivos": lidos, "bytes": tam, "parte": min(.99, tam/usado)}})
        self.lugares, self.medidas = self.ver_lugares(raiz), {}
        antigos = threading.Thread(target=disco_regras.medir_antigos, args=(self.lugares, self.medidas), daemon=True)
        antigos.start()
        self.analise = a = disco.Analise(raiz)
        if not a.varrer(progresso):
            self.analise = None
            self.responder({"cancelado": True})
            return
        antigos.join()
        self.apps, self.usadas, self.segundos = self.ver_apps(), self.ver_uso(), time.time()-inicio
        self.mudancas = self._comparar()
        self.resumo()

    def resumo(self):
        a, lug = self.analise, self.lugares
        disco_ = shutil.disk_usage(a.raiz)
        apps = []
        for app in self.apps:
            i = a.achar(app["pasta"]) if app["pasta"] else None
            if app["pasta"] and os.path.splitdrive(app["pasta"])[0].lower() != os.path.splitdrive(a.raiz)[0].lower():
                continue  # Está em outro disco.
            medido = bool(i and a.total[i] and not (app["palpite"] and a.total[i] < app["bytes"]))
            apps.append({**app, "bytes": a.total[i] if medido else app["bytes"], "medido": medido})
        lixeira = disco_apagar.tamanho_lixeira()
        ias = disco_regras.ias(a, lug, self.ver_abertos())
        for i in ias:
            self._marcar(i["itens"])
        self.responder({"resumo": {
            "raiz": a.raiz, "total": disco_.total, "livre": disco_.free, "usado": disco_.used, "lido": a.total[0],
            "arquivos": a.quantos[0], "pastas": len(a.nome), "negadas": len(a.negadas), "segundos": self.segundos,
            "categorias": disco_regras.categorias(a, lug), "dias": a.por_dia(30), "tipos": a.por_tipo(),
            "principais": self._marcar(disco_regras.principais(a, lug)), "limpeza": disco_regras.limpeza(lug, a, self.medidas),
            "conferir": self._marcar(disco_regras.conferir(a, lug, self.apps, self.usadas)), "ias": ias,
            "apps": sorted(apps, key=lambda x: -x["bytes"]), "lixeira": {"bytes": lixeira[0], "itens": lixeira[1]},
            "mudancas": self.mudancas, "so_leitura": self.so_leitura}})

    def pasta(self, p):
        i = self.analise.achar(p["caminho"])
        if i is None:
            raise ValueError("Esta pasta não faz parte da análise.")
        caminho = self.analise.caminho(i)
        itens = [f for f in self.analise.filhos_de(i) if f["arquivos"]]
        try:
            for nome, atr, ocupa, criado, gravado, _, _ in disco.ler(caminho):
                if not atr & 0x10:
                    itens.append({"nome": nome, "caminho": os.path.join(caminho, nome), "bytes": ocupa, "arquivos": 1,
                                  "quando": gravado, "criado": criado, "tipo": disco.tipo_de(nome), "pasta": False})
        except OSError:
            pass
        itens.sort(key=lambda f: -f["bytes"])
        self.responder({"pasta": {"caminho": caminho, "bytes": self.analise.total[i], "arquivos": self.analise.quantos[i],
                                  "itens": self._marcar(itens[:500]), "sobra": max(0, len(itens)-500)}})

    def arquivos(self, p):
        itens = self.analise.arquivos(p.get("tipo"), p.get("dia"))
        self.responder({"arquivos": {"tipo": p.get("tipo"), "dia": p.get("dia"), "itens": self._marcar(itens)}})

    def apagar(self, p):
        self._feito("apagar", disco_apagar.apagar(p["caminhos"], p["modo"], self.lugares, self.apps, self._andamento), p["caminhos"])

    def mover(self, p):
        caminhos = p["caminhos"]
        self._feito("mover", disco_apagar.mover(caminhos, p["destino"], self.lugares, self.apps, self._andamento), [*caminhos, p["destino"]])

    def limpar(self, p):
        pastas = [c for i in p["itens"] for c in disco_regras._pastas(i, self.lugares)] if p["itens"] else []
        self._feito("limpar", disco_apagar.limpar(p["itens"], self.lugares, self._andamento), pastas)

    def esvaziar(self, _):
        antes = disco_apagar.tamanho_lixeira()[0]
        ok = disco_apagar.esvaziar_lixeira() or not disco_apagar.tamanho_lixeira()[1]
        self._feito("esvaziar", {"apagados": int(ok), "arquivos": 0, "bytes": antes if ok else 0,
                                 "falhas": [] if ok else [{"caminho": "Lixeira", "motivo": "O Windows não esvaziou a Lixeira."}]},
                    [self.analise.raiz.rstrip("\\")+"\\$Recycle.Bin"])

    # ---------- apoio ----------
    def _marcar(self, itens):
        for i in itens:
            i["protegido"] = disco_regras.protegido(i["caminho"], self.lugares, self.apps)
            i["programa"] = disco_regras.de_programa(i["caminho"], self.lugares)
        return itens

    def _andamento(self, n, total, nome):
        self.responder({"andamento": {"n": n, "total": total, "nome": nome}})

    def _feito(self, acao, conta, caminhos):
        for c in caminhos:
            perto = os.path.normcase(c)+"\\"
            for p in [p for p in self.medidas if perto.startswith(os.path.normcase(p)+"\\") or (os.path.normcase(p)+"\\").startswith(perto)]:
                del self.medidas[p]
            if self.analise.achar(os.path.dirname(c)) is not None:
                # Um arquivo solto só muda a pasta onde estava.
                self.analise.reler(c if self.analise.achar(c) is not None else os.path.dirname(c))
        livre = shutil.disk_usage(self.analise.raiz).free
        self.responder({"feito": {"acao": acao, **conta, "falhas": conta["falhas"][:50], "n_falhas": len(conta["falhas"]), "livre": livre}})
        self.resumo()

    def _comparar(self):
        """O que mudou desde a última análise deste disco. Guarda a de agora para a próxima."""
        a = self.analise
        arquivo = Path(self.historico)/f"{re.sub(r'[^A-Za-z0-9]', '_', a.raiz)[-80:]}.json"
        agora = {a.caminho(i): a.total[i] for i in a._abaixo(0) if a.total[i] >= MUDOU}
        livre = shutil.disk_usage(a.raiz).free
        try:
            antes = json.loads(arquivo.read_text(encoding="utf8"))
            pastas = dict(antes["pastas"])
            livres = [x for x in antes["livres"] if len(x) == 2][-59:]
        except (OSError, ValueError, KeyError, TypeError):
            antes, pastas, livres = None, {}, []
        livres.append([time.time(), livre])
        try:
            arquivo.parent.mkdir(parents=True, exist_ok=True)
            arquivo.write_text(json.dumps({"quando": time.time(), "livres": livres, "pastas": agora}), encoding="utf8")
        except OSError:
            pass
        if antes is None:
            return None
        muda = {p: agora.get(p, 0)-pastas.get(p, 0) for p in {*agora, *pastas}}
        muda = {p: d for p, d in muda.items() if abs(d) >= MUDOU}
        # A pasta que contém a mudança só interessa quando nenhuma dentro dela já explica quase tudo.
        explicadas = set()
        for p, d in muda.items():
            pai = os.path.dirname(p)
            while pai in muda and len(pai) < len(p):
                if d*muda[pai] > 0 and abs(d) >= .8*abs(muda[pai]):
                    explicadas.add(pai)
                if os.path.dirname(pai) == pai:
                    break
                pai = os.path.dirname(pai)
        itens = sorted(({"nome": os.path.basename(p) or p, "caminho": p, "bytes": d, "pasta": True} for p, d in muda.items() if p not in explicadas),
                       key=lambda x: -abs(x["bytes"]))[:8]
        return {"quando": antes.get("quando", 0), "livre": livres[-2][1] if len(livres) > 1 else livre, "livres": livres, "itens": itens}


def principal(nome, so_leitura=False):
    from PySide6.QtCore import QCoreApplication, QObject, Signal
    from PySide6.QtNetwork import QLocalSocket

    class Processo(QObject):
        saiu = Signal(dict)

        def __init__(self):
            super().__init__()
            self.fila = queue.Queue()
            self.atendente = Atendente(self.saiu.emit, so_leitura=so_leitura)
            self.saiu.connect(self.enviar)
            self.canal = QLocalSocket(self)
            self.canal.readyRead.connect(self.ler)
            self.canal.disconnected.connect(QCoreApplication.quit)
            self.canal.connectToServer(nome)
            if not self.canal.waitForConnected(5000):
                raise SystemExit(1)
            threading.Thread(target=self.trabalhar, daemon=True).start()

        def trabalhar(self):
            while True:
                pedido = self.fila.get()
                try:
                    self.atendente.pedir(pedido)
                except Exception as e:  # noqa: BLE001 - a tela precisa saber, e o próximo pedido ainda vale.
                    self.saiu.emit({"erro": f"Falha inesperada: {e}"})

        def ler(self):
            while self.canal.canReadLine():
                p = json.loads(bytes(self.canal.readLine()))
                self.atendente.cancelar() if p.get("cmd") == "cancelar" else self.fila.put(p)

        def enviar(self, dados):
            self.canal.write(json.dumps(dados).encode()+b"\n")
            self.canal.flush()

    app = QCoreApplication([])
    processo = Processo()
    codigo = app.exec()
    processo.atendente.cancelar()
    sys.stdout and sys.stdout.flush()
    os._exit(codigo)  # O fio de leitura pode estar no meio de uma pasta lenta.
