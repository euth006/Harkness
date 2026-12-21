"""Backend HID do OpenPeriferic, AGPL-3.0."""
from threading import Lock
import re
from time import monotonic
from .sessao import Sessao,caminhos
from .drivers import bateria
from .drivers import headsets, universal, logitech_g203, x68, familias
from . import controle, catalogo, conexoes, bateria_windows

from contrato import Conexao, ErroDispositivo, EstadoDispositivo, Evento, InfoDispositivo
from .drivers import atk, atk_serial, redragon_m719
from .hid_io import Canal
from .dispositivos import identificar, classificar
from .inventario import X68, completar_produto, generico, raw_input


CATALOGO = {
    "25a7:fa7e": ("Redragon", "M719RGB-PRO", "mouse", redragon_m719),
    "373b:11cb": ("ATK", "N9 PRO", "headset", atk),
    "373b:11ca": ("ATK", "N9 PRO", "headset", atk),
    "25a7:fa70": ("Compx", "Receptor 2.4G", "teclado", None),
}


class BackendHid:
    def __init__(self, transporte=None, permitir_escrita=False):
        self.permitir_escrita = permitir_escrita
        self.controle_ativo = False
        self.biblioteca = {}
        self.inventario_windows = transporte is None
        if transporte is None:
            import hid
            transporte = hid
        self._hid = transporte
        self._travas = {id: Lock() for id in CATALOGO}
        self.identidades = {}
        self._rotas = {}
        self._universais = {}
        self._conflitos = set()
        self._leituras = [Lock() for _ in range(16)]
        self._lock_rgb = Lock()
        self._cores_g203 = {}
        self._ouvintes = []
        self._ultimas = {}
        self._fechado = False
        self._sessao = None
        self._completa = 0
        self._retomar = 0

    def _colecoes(self):
        if self._fechado:
            raise ErroDispositivo("Backend encerrado.")
        grupos = {}
        try:
            for d in self._hid.enumerate():
                id = f"{d['vendor_id']:04x}:{d['product_id']:04x}"
                grupos.setdefault(id, []).append(d)
        except OSError as exc:
            raise ErroDispositivo(f"Não foi possível listar os dispositivos HID: {exc}") from exc
        return grupos

    def consultar_bridge(self):
        from .bridge import consultar
        return consultar()

    def listar(self, *, rapido=False):
        grupos = self._colecoes()
        acpi = False
        if self.inventario_windows:
            for d in raw_input():
                if d.get("acpi_teclado"):
                    acpi = True
                    continue
                id = f"{d['vendor_id']:04x}:{d['product_id']:04x}"
                grupos.setdefault(id, []).append(d)
        if self.inventario_windows:
            self.grupos = grupos
            if not rapido:
                self.biblioteca = catalogo.biblioteca(grupos)
        rotas = conexoes.rotas(grupos, self._radio_ativo, self.identidades)
        conhecidos = []
        universais = {}
        conflitos = set()
        for uid, (pid, itens) in rotas.items():
            base = uid.split("-")[0]
            if self.inventario_windows:
                completar_produto(itens)
            detectado = generico(pid, itens)
            driver = None
            # O mesmo receptor OEM pode vir com mouse ou teclado.
            receptor_generico = base == "25a7:fa70" and detectado.tipo in ("mouse", "controle", "headset")
            categoria = ("mouse" if pid in logitech_g203.PIDS else "teclado" if pid == x68.PID
                         else CATALOGO[base][2] if base in CATALOGO else None)
            divergente = categoria and detectado.tipo not in (categoria, "outro")
            if base == "373b:11cb" and not any(d.get("product_string") for d in itens):
                divergente = False
            if (pid in logitech_g203.PIDS or pid == x68.PID) and conexoes.transporte(pid, itens) in (Conexao.BLUETOOTH, Conexao.SEM_FIO):
                divergente = True
            if divergente and base != "25a7:fa70":
                conflitos.add(uid)
                info = detectado
                info.id = uid
            elif pid in (familias.IDS) and detectado.tipo=="mouse":
                info = detectado
                info.id = uid
                info.driver = "familias"
                # Cadastro registra variantes de receptores, não força o nome do produto.
                info.confianca = "média"
            elif headsets.canal(pid, itens):
                info = detectado
                info.id, info.tipo = uid, "headset"
                info.driver = "headsets"
                marca = {"03f0":"HyperX","3142":"FIFINE","1038":"SteelSeries"}[pid[:4]]
                info.marca = "" if info.nome.casefold().startswith(marca.casefold()) else marca
            elif pid in logitech_g203.PIDS:
                modelo = next((m for m in ("G203", "G102") if any(
                    m in (d.get("product_string") or "").upper() for d in itens)), "G102/G203")
                info = InfoDispositivo(uid, "Logitech", modelo + " " + logitech_g203.PIDS[pid],
                                       "mouse", detectado.vid, detectado.pid, True)
                driver = logitech_g203
            elif pid == x68.PID:
                nome = detectado.nome if X68.fullmatch(detectado.nome) else "X68 HE"
                info = InfoDispositivo(uid, "Attack Shark", nome, "teclado",
                                       detectado.vid, detectado.pid, True)
            elif base in CATALOGO and not receptor_generico and not X68.fullmatch(detectado.nome):
                marca, nome, tipo, driver = CATALOGO[base]
                info = InfoDispositivo(uid, marca, nome, tipo, *[int(n,16) for n in pid.split(":")],
                                       driver is not None or (self.inventario_windows and base == "25a7:fa70"))
            else:
                info = identificar(detectado, itens)
                info.id = uid
            if driver:
                info.driver = driver.__name__.split(".")[-1]
            elif pid == x68.PID and uid not in conflitos:
                info.driver = "x68"
            classificar(info, itens, info.driver not in ("universal","familias"))
            if uid in conflitos:
                info.conflitos = ("Driver específico bloqueado por conflito com a categoria HID.",)
                info.confianca = "baixa"
            if self.inventario_windows and info.tipo in universal.TIPOS:
                info.suportado = True
                if driver is None:
                    universais[uid] = (info, itens)
            info.container_id = next((d["container_id"] for d in itens if d.get("container_id")), "")
            info.conexao = conexoes.transporte(pid, itens)
            if uid not in conflitos and (pid in logitech_g203.PIDS or pid == x68.PID):
                info.conexao = Conexao.COM_FIO
            conhecidos.append(info)
        conexoes.perfis(conhecidos,rotas,self.identidades)
        anterior=self._rotas.get(controle.M719)
        atual=rotas.get(controle.M719)
        if not anterior or not atual or anterior[0]!=atual[0] or caminhos(anterior[1])!=caminhos(atual[1]):
            self._retomar=0
        self._conflitos = conflitos
        self._universais = universais
        for uid in list(self._cores_g203):
            if uid not in rotas or uid not in self._rotas or caminhos(rotas[uid][1]) != caminhos(self._rotas[uid][1]):
                self._cores_g203.pop(uid, None)
        self._rotas = rotas
        rota=rotas.get(controle.M719)
        sessao=self._sessao
        if sessao and (not rota or sessao.chave!=caminhos(rota[1])):
            with self._travas[controle.M719]:
                self._encerrar()
        ordem = list(CATALOGO)
        conhecidos.sort(key=lambda i: ordem.index(i.id) if i.id in ordem else len(ordem))
        if acpi:
            from .inventario import teclado_acpi
            conhecidos.append(teclado_acpi())
        return conhecidos

    def _radio_ativo(self, itens):
        try:
            with self._travas[controle.M719]:
                if self._sessao and self._sessao.chave==caminhos(itens):
                    try:
                        return self._sessao.pedir("online")
                    except (ErroDispositivo,OSError,ValueError):
                        self._encerrar()
                with Canal(self._hid, itens, False) as canal:
                    p = canal.trocar(3)
                    return bool(p[5] if p[4] == 1 else p[5] or p[4])
        except (OSError, ValueError, KeyError):
            return False

    def _rota(self, uid):
        if uid in self._conflitos:
            raise ErroDispositivo("Protocolo incompatível com as interfaces detectadas.")
        if uid in self._rotas:
            pid, itens = self._rotas[uid]
            return pid, [d for d in itens if "path" in d]
        if self._rotas or "-" in uid:
            raise ErroDispositivo("Dispositivo desconectado.")
        return uid, self._colecoes().get(uid, [])

    def _encerrar(self):
        if self._sessao:
            self._sessao.fechar()
            self._sessao = None
        self._completa = 0

    def _mudou(self):
        for cb in self._ouvintes:
            cb(Evento("estagio_dpi",controle.M719,{}))

    def _consultar(self,estado,itens,op,valor=None,i=None):
        if self._fechado:
            raise ErroDispositivo("Sessão encerrada.")
        if self._sessao and self._sessao.chave!=caminhos(itens):
            self._encerrar()
        try:
            if not self._sessao:
                self._sessao = Sessao(self._hid,itens,self._mudou)
            if op=="quick" and monotonic()-self._completa>=60:
                op="read"
            r = self._sessao.pedir(op,valor,i)
            if op=="read":
                self._completa = monotonic()
            if op not in ("read","quick") and not controle.confirmar(r,op,valor,i):
                raise ErroDispositivo("O dispositivo não confirmou o ajuste.")
            if r.get("battery") is not None:
                bateria(estado,r["battery"],r.get("charging"))
            estado.firmware = r.get("firmware")
            controle.preencher(estado,r)
            return estado
        except (OSError,ValueError,ErroDispositivo,KeyError,StopIteration) as exc:
            self._encerrar()
            self._retomar = monotonic()+8
            raise ErroDispositivo(str(exc) or "Coleção HID ausente.") from exc

    def _g203(self, id, op=None, valor=None):
        estado = EstadoDispositivo(id, conexao=Conexao.COM_FIO)
        with self._lock_rgb:
            rota = self._rotas.get(id)
            if self._fechado or not rota or rota[0] not in logitech_g203.PIDS:
                raise ErroDispositivo("G203 desconectado.")
            try:
                logitech_g203.consultar(self._hid, rota[1], estado, op, valor)
            except (OSError, ValueError) as exc:
                if op:
                    raise ErroDispositivo(str(exc)) from exc
                estado.avisos.append(str(exc))
            if estado.luz:
                anterior, cor = self._cores_g203.get(id, ({}, None))
                if op in ("color", "lighting"):
                    estado.cor = estado.cor or cor
                    if estado.luz["mode"] == "Off":
                        estado.luz["brightness"] = anterior.get("brightness", 100)
                    self._cores_g203[id] = (estado.luz.copy(), estado.cor)
                else:
                    estado.luz.update(anterior)
                    estado.cor = cor
        return estado

    def cor_teclado(self, id, cor):
        if not re.fullmatch("#[0-9a-fA-F]{6}", cor):
            raise ErroDispositivo("Cor inválida.")
        with self._lock_rgb:
            rota = self._rotas.get(id)
            if self._fechado or not rota or rota[0] != x68.PID or id in self._conflitos:
                raise ErroDispositivo("X68 HE USB não encontrado.")
            try:
                return x68.aplicar(self._hid, rota[1], cor)
            except (OSError, ValueError) as exc:
                raise ErroDispositivo(str(exc)) from exc

    def estado(self, id,rapido=False):
        base = id.split("-")[0]
        if self._fechado:
            raise ErroDispositivo("Backend encerrado.")
        if base in logitech_g203.PIDS and id not in self._conflitos:
            return self._g203(id)
        rota = self._universais.get(id)
        if rota:
            info, itens = rota
            estado = EstadoDispositivo(id, conexao=info.conexao)
            with self._leituras[hash(id) % len(self._leituras)]:
                if self._fechado:
                    raise ErroDispositivo("Backend encerrado.")
                universal.consultar(self._hid, info, itens, estado)
                atual = (estado.bateria_percent, estado.bateria_estado)
                anterior = self._ultimas.get(id)
                self._ultimas[id] = atual
            if atual[0] is not None and atual != anterior:
                for callback in tuple(self._ouvintes):
                    callback(Evento("bateria", id, {"percentual": atual[0], "estado": atual[1]}))
            return estado
        if base not in CATALOGO or CATALOGO[base][3] is None:
            raise ErroDispositivo("Sem driver para este dispositivo.")
        driver = CATALOGO[base][3]
        pid, colecoes = self._rota(id)
        estado = EstadoDispositivo(id, conexao=conexoes.transporte(pid, colecoes), capacidades={"bateria"})
        eventos = []
        itens = self._rotas.get(id, (pid, colecoes))[1]
        if driver is atk and self.inventario_windows and not any(
                d.get("usage_page")==0xff02 and d.get("usage")==2 for d in colecoes):
            colecoes = [dict(d, path=d["raw_path"].encode()) for d in itens
                        if d.get("raw_path") and d.get("usage_page")==0xff02 and d.get("usage")==2]
        with self._travas[base]:
            if driver is atk and self.inventario_windows:
                try:
                    porta = atk_serial.localizar(itens)
                    if porta:
                        atk_serial.consultar(porta, estado)
                        return estado
                except (OSError,ValueError) as exc:
                    estado.avisos.append(f"N9 Pro via USB serial: {exc}")
            if driver is atk and self.inventario_windows:
                # O N9 PRO usa SoundMai serial, não BitMouse ou Compx.
                bateria_windows.consultar(itens,estado)
                return estado
            if not colecoes:
                estado.online = pid == conexoes.CABO
                estado.avisos.append("Sem acesso ao canal HID de bateria.")
                estado.capacidades.clear()
                if driver is atk and self.inventario_windows:
                    bateria_windows.consultar(itens, estado)
                return estado
            if self.inventario_windows and self.controle_ativo and id==controle.M719 and monotonic()>=self._retomar:
                try:
                    return self._consultar(estado,colecoes,"quick" if rapido else "read")
                except ErroDispositivo as exc:
                    estado.avisos.append(f"Ajustes indisponíveis. {exc}")
            try:
                with Canal(self._hid, colecoes, driver is atk) as canal:
                    driver.consultar(canal, estado, eventos)
                    if not self.inventario_windows and self.controle_ativo and id == controle.M719 and estado.online:
                        try:
                            controle.preencher(estado, controle.executar(canal))
                        except (ErroDispositivo, OSError, ValueError) as exc:
                            estado.avisos.append(f"Ajustes indisponíveis. {exc}")
            except (OSError, ValueError) as exc:
                estado.online = pid == conexoes.CABO
                estado.avisos.append(str(exc))
                if driver is atk and self.inventario_windows:
                    bateria_windows.consultar(itens, estado)
            for evento in eventos:
                evento.id = id
            atual = (estado.bateria_percent, estado.bateria_estado)
            if atual[0] is not None and self._ultimas.get(id) != atual:
                eventos.append(Evento("bateria", id, {"percentual": atual[0], "estado": atual[1]}))
            self._ultimas[id] = atual
        for evento in eventos:
            for callback in tuple(self._ouvintes):
                callback(evento)
        return estado

    def assinar_eventos(self, callback):
        self._ouvintes.append(callback)

    def fechar(self):
        self._fechado = True
        with self._travas[controle.M719]:
            self._encerrar()
        self._ouvintes.clear()
        self._universais.clear()
        for trava in self._leituras:
            with trava:
                pass
        with self._lock_rgb:
            self._cores_g203.clear()
        for trava in self._travas.values():
            with trava:
                pass

    def ativar_controle(self):
        controle.instalar()
        self.controle_ativo = True

    def _alterar(self, id, op, valor, estagio=None, confirmado=False):
        if self._fechado or id in self._conflitos:
            raise ErroDispositivo("Canal de configuração indisponível.")
        if id.split("-")[0] in logitech_g203.PIDS:
            if not self.permitir_escrita or op not in ("dpi", "color", "lighting") or estagio not in (None, 1):
                raise ErroDispositivo("Ajuste indisponível ou gravação desativada.")
            return self._g203(id, op, valor)
        if id != controle.M719 or not self.controle_ativo or not (self.permitir_escrita or (op == "button" and confirmado)):
            raise ErroDispositivo("A gravação de ajustes está desativada.")
        i = estagio - 1 if estagio is not None else None
        with self._travas[id]:
            pid, colecoes = self._rota(id)
            if not colecoes:
                raise ErroDispositivo("Receptor desconectado.")
            if self.inventario_windows:
                estado = EstadoDispositivo(id,conexao=conexoes.transporte(pid,colecoes),capacidades={"bateria"})
                return self._consultar(estado,colecoes,op,valor,i)
            try:
                with Canal(self._hid, colecoes, False) as canal:
                    controle.executar(canal, op, valor, i)
                with Canal(self._hid, colecoes, False) as canal:
                    lido = controle.executar(canal)
                if not controle.confirmar(lido, op, valor, i):
                    raise ErroDispositivo("O mouse não confirmou o ajuste. Atualize para conferir.")
            except (OSError, ValueError) as exc:
                raise ErroDispositivo(f"Falha ao confirmar o ajuste. {exc}") from exc
        return self.estado(id)

    def definir_quantidade(self,id,quantidade):
        return self._alterar(id,"count",quantidade)

    def definir_dpi(self, id, dpi, estagio=None):
        return self._alterar(id, "dpi", dpi, estagio)

    def definir_botao(self, id, botao, acao, *, confirmado=False):
        return self._alterar(id, "button", [botao, acao], confirmado=confirmado)

    def definir_estagio_ativo(self, id, estagio):
        return self._alterar(id, "stage", None, estagio)

    def definir_polling(self, id, hz):
        return self._alterar(id, "rate", hz)

    def definir_indicador(self,id,modo):
        return self._alterar(id,"indicator",modo)

    def definir_luz(self,id,ajustes):
        if id.split("-")[0] == x68.PID:
            with self._lock_rgb:
                rota = self._rotas.get(id)
                if self._fechado or not rota or rota[0] != x68.PID:
                    raise ErroDispositivo("X68 HE USB não encontrado.")
                try:
                    from .drivers import rgb
                    lido = x68.configurar(self._hid, rota[1], ajustes)
                    estado = EstadoDispositivo(id, conexao=Conexao.COM_FIO, capacidades={"iluminacao"},
                                               cor=lido["color"], luz=rgb.painel(x68.NIVEIS))
                    estado.luz.update(mode=lido["mode"], brightness=lido["brightness"])
                    return estado
                except (OSError, ValueError) as exc:
                    raise ErroDispositivo(str(exc)) from exc
        return self._alterar(id,"lighting",ajustes)

    def definir_cor(self, id, cor, estagio=None):
        if not re.fullmatch("#[0-9a-fA-F]{6}", cor):
            raise ErroDispositivo("Cor inválida.")
        return self._alterar(id, "color" if estagio is None else "stageColor", cor, estagio)
