"""Coordena leitura, prévia e gravação. Só o thread do Qt publica resultados."""
from collections import deque
from copy import deepcopy
from time import monotonic,strftime
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QMessageBox
from .perfis import NOMES
from .retorno import painel_em_uso

NOMES.update(definir_quantidade="Estágios em uso",definir_indicador="Indicador de DPI")


def previa(real,passos):
    e = deepcopy(real)
    for fn,args in passos:
        op = fn.__name__
        v = args[0] if args else None
        if op=="definir_quantidade":
            if v<=len(e.dpi_estagios):
                e.dpi_estagios=e.dpi_estagios[:v]
                e.estagio_ativo=min(e.estagio_ativo or 1,v)
        elif op=="definir_estagio_ativo":
            e.estagio_ativo = v
        elif op=="definir_dpi":
            if 1<=args[1]<=len(e.dpi_estagios):
                e.dpi_estagios[args[1]-1] = v
        elif op=="definir_polling":
            e.polling_hz = v
        elif op=="definir_botao":
            e.botoes[v] = args[1]
        elif op=="definir_indicador":
            e.indicador["mode"] = v
        elif op=="definir_luz":
            e.luz.update({k:x for k,x in v.items() if x is not None and k!="color"})
            e.cor = v.get("color") or e.cor
        elif op=="definir_cor":
            if args[1] is None:
                e.cor = v
            elif args[1]<=len(e.cores_dpi):
                e.cores_dpi[args[1]-1] = v
    n = e.estagio_ativo
    if n and n<=len(e.dpi_estagios):
        e.dpi = e.dpi_estagios[n-1]
        if n<=len(e.cores_dpi):
            e.cor_estagio = e.cores_dpi[n-1]
    return e


NA_TELA = 5  # Segundos entre leituras do aparelho que a pessoa está vendo.


class Monitor:
    def __init__(self,j):
        self.j = j
        self.logs = deque(maxlen=160)
        self.versao = {}
        self.lendo = set()
        self.espera = {}
        self.lido = {}
        self.fila = {}
        self.pendentes = {}
        self.ocupado = None
        self.obsoleto=False
        self.id = None
        self.ultimo = {}
        self.relogio = QTimer(j)
        self.relogio.timeout.connect(self.pulso)
        self.agrupar = QTimer(j,singleShot=True)
        self.agrupar.timeout.connect(self.proximo)
        if not j.modo_simulado:
            self.relogio.start(350)

    def registrar(self,id,texto,inicio=None):
        ms = f" · {(monotonic()-inicio)*1000:.0f} ms" if inicio else ""
        self.ultimo[id] = texto+ms
        self.logs.append(f"{strftime('%H:%M:%S')}  {id}  {texto}{ms}")
        p = self.j.pagina_disp
        if p and hasattr(p,"tecnico") and p.isVisible():
            p.tecnico.registros()

    def invalidar(self,id):
        self.versao[id] = self.versao.get(id,0)+1
        self.espera.pop(id,None)
        self.lido.pop(id,None)

    def rotas(self,infos):
        antes = {i.id:i.rota_atual for i in self.j.infos}
        agora = {i.id:i.rota_atual for i in infos}
        for id in antes.keys()|agora.keys():
            if antes.get(id)!=agora.get(id):
                self.invalidar(id)
                self.registrar(id,"Conectado · "+agora[id][0] if id in agora else "Desconectado")
                if id==self.id:
                    self.obsoleto=bool(self.ocupado)
                    self.fila.clear()
                    self.pendentes.clear()

    def na_tela(self,id):
        pg = self.j.pagina_disp
        return bool(pg and pg.info.id==id and pg.isVisible() and self.j.isVisible() and not self.j.isMinimized())

    def pulso(self,forcar=False):
        if self.j._coletando:
            return
        for item in self.j.infos:
            id = item.id
            if not item.suportado or id in self.lendo or (id==self.id and (self.ocupado or self.fila)):
                continue
            agora = monotonic()
            if forcar or agora>=self.espera.get(id,0) or (agora-self.lido.get(id,agora)>=NA_TELA and self.na_tela(id)):
                self.ler(id,forcar)

    def ler(self,id,completa):
        versao = self.versao.get(id,0)
        self.lendo.add(id)
        inicio = monotonic()
        def fim(e=None):
            self.lendo.discard(id)
            self.j._etapa_leitura()
            if self.versao.get(id,0)!=versao:
                return
            if e is None:
                self.espera[id]=monotonic()+3
                self.lido.pop(id,None)
                self.registrar(id,"Falha de leitura",inicio)
                return
            anterior = self.j.estados.get(id)
            intervalo = 10 if not e.capacidades else 1.2 if e.online else 2.8
            if any(i.id == id and i.tipo in ("teclado","mouse","headset","controle")
                   and i.id.split("-")[0] not in ("25a7:fa7e","373b:11cb") for i in self.j.infos):
                intervalo = 30 if e.bateria_percent is None else 15
            self.lido[id] = monotonic()
            self.espera[id] = self.lido[id]+intervalo
            msg = f"Leitura HID · {e.dpi or '—'} DPI · bateria {e.bateria_percent if e.bateria_percent is not None else '—'} · {e.bateria_estado.value}"
            if e.avisos:
                msg += " · "+" · ".join(e.avisos)
            self.registrar(id,msg,inicio)
            if anterior and e.conexao == anterior.conexao and e.bateria_estado == anterior.bateria_estado:
                e.tempo_carga=anterior.tempo_carga
            if anterior and e.conexao == anterior.conexao:
                e.firmware = e.firmware or anterior.firmware  # Pode ter vindo da leitura completa.
            if e!=anterior or monotonic()-self.j.amostra.get(id,0)>60:
                self.j.amostra[id] = monotonic()
                self.j.estados[id]=e
                self.j._publicar()
        self.j.executar(lambda:self.j.backend.estado(id,rapido=not completa),fim,fim)

    def projetar(self,e):
        if e.id!=self.id:
            return e
        passos = ([self.ocupado] if self.ocupado and not self.obsoleto else [])+list(self.fila.values())+list(self.pendentes.values())
        return previa(e,passos) if passos else e

    def tela(self):
        pg = self.j.pagina_disp
        if pg and pg.info.id==self.id and self.id in self.j.estados:
            pg.atualizar(self.j.estados[self.id])

    def ajustar(self,id,fn,args,adiar=False):
        if self.id!=id and (self.ocupado or self.fila or self.pendentes):
            return self.j.aviso("Conclua os ajustes do dispositivo anterior.")
        self.id = id
        op = fn.__name__
        chave = (op,args[0] if op=="definir_botao" else args[1] if op in ("definir_cor","definir_dpi") else None)
        if op=="definir_quantidade":
            for campo in list(self.pendentes):
                if campo[0] in ("definir_dpi","definir_cor") and campo[1] and campo[1]>args[0]:
                    del self.pendentes[campo]
                elif campo[0]=="definir_estagio_ativo" and self.pendentes[campo][1][0]>args[0]:
                    del self.pendentes[campo]
        passo = fn,args
        if op=="executar" and (self.pendentes or self.fila or self.ocupado):
            return self.j.aviso("Conclua os ajustes antes de importar um perfil.")
        if (not adiar and self.j.instantaneo and not self.pendentes) or op=="executar":
            self.fila[chave] = passo
            self.agrupar.start(75)
        else:
            self.pendentes[chave] = passo
            self.dispensar(id,chave)
        self.tela()

    def dispensar(self,id,chave):
        """Voltou ao valor que já está no mouse: não há o que gravar."""
        real = self.j.estados.get(id)
        fn,args = self.pendentes[chave]
        if real is None or self.ocupado or self.fila:
            return
        if fn.__name__=="definir_quantidade":
            igual = args[0]==len(real.dpi_estagios)
        else:
            igual = not any(c[0]=="definir_quantidade" for c in self.pendentes) and previa(real,[(fn,args)])==real
        if igual:
            del self.pendentes[chave]

    def descartar(self):
        self.pendentes.clear()
        self.tela()

    def descricao(self):
        return "\n".join(NOMES.get(fn.__name__,"Perfil")+"   "+" · ".join(map(str,args))
                          for fn,args in self.pendentes.values())

    def aplicar(self):
        if not (self.j.modo_simulado or self.j.backend.permitir_escrita):
            return self.j.aviso("Permita alterações no mouse para aplicar.")
        self.fila.update(self.pendentes)
        self.pendentes.clear()
        self.tela()
        self.proximo()

    def proximo(self):
        if self.ocupado or not self.fila:
            return
        id = self.id
        if id not in self.j.estados or not (self.j.modo_simulado or self.j.backend.permitir_escrita):
            self.fila.clear()
            self.tela()
            return
        self.obsoleto=False
        fn,args = self.fila.pop(next(iter(self.fila)))
        estado = self.j.estados[id]
        recurso = {"definir_dpi":"dpi", "definir_estagio_ativo":"estagio",
                   "definir_polling":"polling", "definir_botao":"botoes",
                   "definir_cor":"cor_estagio" if len(args)>1 and args[1] else "iluminacao"}.get(fn.__name__)
        if (not estado.online or (recurso and recurso not in estado.capacidades)
                or (fn.__name__=="definir_luz" and not estado.luz and "iluminacao" not in estado.capacidades)
                or (fn.__name__=="definir_quantidade" and not estado.max_estagios)
                or (fn.__name__=="definir_indicador" and not estado.indicador.get("modes"))):
            self.fila.clear()
            self.tela()
            return self.j.aviso("A função não está disponível nesta conexão.")
        self.ocupado=fn,args
        painel=painel_em_uso()  # Ao confirmar, o foco pode já estar em outro lugar.
        self.invalidar(id)
        revisao = self.versao[id]
        inicio = monotonic()
        nome = NOMES.get(fn.__name__,"Perfil")
        self.registrar(id,"Enviando · "+nome)
        def fim(e=None):
            self.ocupado = None
            if revisao==self.versao[id] and id in self.j.estados:
                self.registrar(id,nome+(" confirmado" if e else " falhou"),inicio)
                if e is None:
                    self.fila.clear()
                    self.espera[id]=0
                else:
                    self.j.estados[id]=e
                    self.espera[id]=monotonic()+1
                self.j._publicar()
                if e and not self.fila:
                    self.j.feito(onde=painel)
            self.proximo()
        self.j.executar(lambda:fn(id,*args),fim,fim)
