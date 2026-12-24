"""Backend HID do OpenPeriferic, AGPL-3.0."""
from hashlib import sha256
from threading import Lock
import re
from time import monotonic
from .sessao import Sessao,caminhos
from .drivers import bateria
from .drivers import ficha as leitor, headsets, harknessu, logitech, logitech_g203, x68, familias, marcas, teclado, via
from . import base, controle, controles, catalogo, conexoes, bateria_windows, informacoes, ligacao, microfones, virtuais

from contrato import Conexao, ErroDispositivo, EstadoDispositivo, Evento, InfoDispositivo
from .drivers import atk, atk_serial, redragon_m719
from .hid_io import Canal
from .dispositivos import SONY, identificar, classificar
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
        self._fichas = {}
        self._infos = {}
        self._receptores = {}
        self._universais = {}
        self._hero = {}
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
        self._bluetooth = {}
        self._juntos = {}
        self._enderecos = {}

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
        self._enderecar(grupos)
        juntos = {}
        rotas = conexoes.rotas(grupos, self._radio_ativo, self.identidades, juntos)
        rotas, pareados = self._abrir_receptores(rotas)
        conhecidos = []
        universais = {}
        hero = {}
        conflitos = set()
        for uid, (pid, itens) in rotas.items():
            base = uid.split("-")[0]
            if self.inventario_windows:
                completar_produto(itens)
            detectado = generico(pid, itens)
            driver = None
            familia = ligacao.familia(pid, self._fichas.get(uid))
            # O mesmo receptor OEM pode vir com mouse ou teclado.
            receptor_generico = base == "25a7:fa70" and detectado.tipo in ("mouse", "controle", "headset")
            categoria = ("mouse" if pid in logitech_g203.PIDS else "teclado" if pid == x68.PID
                         else CATALOGO[base][2] if base in CATALOGO else None)
            divergente = categoria and detectado.tipo not in (categoria, "outro")
            if base == "373b:11cb" and not any(d.get("product_string") for d in itens):
                divergente = False
            if (pid in logitech_g203.PIDS or pid == x68.PID) and conexoes.transporte(pid, itens) in (Conexao.BLUETOOTH, Conexao.SEM_FIO):
                divergente = True
            pareado = pareados.get(uid)
            if pareado:
                info = InfoDispositivo(uid, "Logitech", pareado.nome or f"{pareado.tipo.capitalize()} {pid.upper()}",
                                       pareado.tipo, 0x046d, pareado.wpid, True, numero=pareado.numero)
                familia = familia or ("hidpp10" if pareado.wpid < 0x3000 else "hidpp20")
            elif divergente and base != "25a7:fa70":
                conflitos.add(uid)
                info = detectado
                info.id = uid
            elif ligacao.DRIVERS.get(familia) == "familias" and detectado.tipo=="mouse":
                info = detectado
                info.id = uid
                info.driver = "familias"
                # Cadastro registra variantes de receptores, não força o nome do produto.
                info.confianca = "média"
            elif headsets.canal(pid, itens, familia):
                info = detectado
                info.id, info.tipo = uid, "headset"
                info.driver = "headsets"
                marca = {"03f0":"HyperX","3142":"FIFINE","1038":"SteelSeries"}.get(pid[:4], "")
                info.marca = "" if info.nome.casefold().startswith(marca.casefold()) else marca
            elif (pid == "046d:c08b" and detectado.tipo == "mouse"
                  and conexoes.transporte(pid, itens) == Conexao.COM_FIO
                  and (canal := controle.canal_hero(itens)) is not None):
                info = InfoDispositivo(uid, "Logitech", "G502 HERO", "mouse", 0x046d, 0xc08b, True)
                info.driver = "logitech_hidpp"
                hero[uid] = canal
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
            descritores = itens if not pareado else [dict(
                usage_page=1, usage=2 if info.tipo == "mouse" else 6, product_string=pareado.nome)]
            classificar(info, descritores, info.driver not in ("HarknessU","familias"))
            info.familia, info.funcoes = familia, harknessu.funcoes(info.tipo)
            if info.tipo == "controle":
                sony = info.vid == 0x054c and info.pid in SONY
                info.virtual = next(filter(None, (virtuais.barramento(conexoes.caminho(d)) for d in itens)), "")
                if info.virtual:
                    modelo = SONY[info.pid] if sony else "Xbox 360" if info.vid_pid == "045e:028e" else ""
                    info.marca, info.nome = "", f"Controle virtual {modelo}".strip()
                elif sony:
                    info.driver, info.suportado = "controles", True
            if uid in conflitos:
                info.conflitos = ("Driver específico bloqueado por conflito com a categoria HID.",)
                info.confianca = "baixa"
            if self.inventario_windows and info.tipo in harknessu.TIPOS:
                info.suportado = True
                if driver is None and uid not in hero:
                    universais[uid] = (info, itens)
            info.container_id = next((d["container_id"] for d in itens if d.get("container_id")), "")
            info.conexao = Conexao.SEM_FIO if pareado else conexoes.transporte(pid, itens)
            if info.driver == "HarknessU" and logitech.portas(info, itens):
                info.driver = "logitech"
            elif info.driver == "HarknessU" and via.porta(info, itens):
                info.driver = "via"
            elif info.driver == "HarknessU" and marcas.atende(info):
                info.driver = info.familia
            info.outros = tuple(sorted({d["container_id"] for _, i in juntos.get(uid, ()) for d in i
                                        if d.get("container_id")} - {info.container_id}))
            if uid not in conflitos and (pid in logitech_g203.PIDS or pid == x68.PID):
                info.conexao = Conexao.COM_FIO
            info.versao_usb = conexoes.versao_usb(itens)
            conhecidos.append(info)
        bluetooth = self._unir_bluetooth(conhecidos, rotas)
        self._lembrar_conexoes(conhecidos)
        conexoes.perfis(conhecidos,rotas,self.identidades)
        anterior=self._rotas.get(controle.M719)
        atual=rotas.get(controle.M719)
        if not anterior or not atual or anterior[0]!=atual[0] or caminhos(anterior[1])!=caminhos(atual[1]):
            self._retomar=0
        self._conflitos = conflitos
        self._infos = {i.id: i for i in conhecidos}
        self._universais = universais
        self._hero = hero
        for uid in list(self._cores_g203):
            if uid not in rotas or uid not in self._rotas or caminhos(rotas[uid][1]) != caminhos(self._rotas[uid][1]):
                self._cores_g203.pop(uid, None)
        self._rotas = rotas
        self._bluetooth = bluetooth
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
        if self.inventario_windows:
            conhecidos.extend(microfones.do_windows(conhecidos))
        return conhecidos

    def _abrir_receptores(self, rotas):
        """Troca cada receptor Logitech pelos aparelhos registrados nele.
        O primeiro da categoria que o receptor já mostrava conserva o identificador e os ajustes salvos.
        """
        saida, pareados, lidos = {}, {}, {}
        for uid, (pid, itens) in rotas.items():
            lista = []
            if logitech.receptor(pid):
                chave = tuple(sorted(conexoes.caminho(d) for d in itens))
                quando, lista = self._receptores.get(chave, (None, []))
                if quando is None or monotonic()-quando > 30:
                    try:
                        lista = logitech.pareados(self._hid, pid, itens)
                    except (OSError, ValueError, IndexError):
                        pass  # Mantém a última lista conhecida.
                    quando = monotonic()
                lidos[chave] = quando, lista
            if not lista:
                saida[uid] = pid, itens
                continue
            tipo = generico(pid, itens).tipo
            principal = next((p for p in lista if p.tipo == tipo), lista[0])
            for p in lista:
                novo = uid if p is principal else uid + "-" + sha256(f"{p.numero}/{p.wpid}".encode()).hexdigest()[:16]
                saida[novo] = f"046d:{p.wpid:04x}", itens
                pareados[novo] = p
        self._receptores = lidos
        return saida, pareados

    def _enderecar(self, grupos):
        """Dá ao controle no cabo a série que ele usa no Bluetooth, para reconhecer o mesmo aparelho."""
        vistos = {}
        for pid, itens in grupos.items():
            cabo = [d for d in itens if d.get("bus_type") == 1]
            sem_fio = [d for d in itens if d.get("bus_type") == 2]
            if not pid.startswith("054c:") or not cabo or not sem_fio:
                continue
            for unidade in conexoes.separar(cabo).values():
                chave = tuple(sorted(conexoes.caminho(d) for d in unidade))
                mac = vistos[chave] = self._enderecos.get(chave) or conexoes.endereco_sony(self._hid, unidade)
                for d in unidade if mac else ():
                    d["serial_number"] = mac
            for d in sem_fio:
                d["serial_number"] = re.sub("[:-]", "", d.get("serial_number") or "")
        self._enderecos = vistos

    def _fones_bluetooth(self):
        if not self.inventario_windows:
            return []
        from .audio import listar
        try:
            return [s for s in listar() if s.barramento.upper().startswith("BTH") and s.container_id]
        except OSError:
            return []

    def _unir_bluetooth(self, infos, rotas):
        """No Bluetooth o headset só aparece como áudio: liga essa saída ao item que já existe."""
        fones = {}
        for s in self._fones_bluetooth():
            chave = conexoes.normalizar_container(s.container_id)
            nome = re.search(r"\((?:\d+- )?(.+)\)$", s.nome)
            _, padrao = fones.get(chave, ("", False))
            fones[chave] = conexoes.nome_modelo(nome[1] if nome else s.nome), padrao or s.padrao
        ligados = {}
        nomes = [n for n, _ in fones.values()]
        for caixa, (nome, padrao) in fones.items():
            registro = "bt/" + caixa
            iguais = [i for i in infos if i.tipo == "headset" and i.id not in ligados
                      and conexoes.nome_modelo(f"{i.marca} {i.nome}") == nome]
            info = next((i for i in iguais if i.id == self.identidades.get(registro)), None)
            if not info and len(iguais) == 1 and nomes.count(nome) == 1:
                info = iguais[0]
            if info:
                pid, itens = rotas[info.id]
                # O cabo tem prioridade; entre receptor e Bluetooth vale o que está em uso.
                if info.conexao != Conexao.COM_FIO and (padrao or not self._radio_ativo(pid, itens)):
                    info.outros = tuple(sorted({*info.outros, info.container_id} - {""}))
                    info.conexao, info.container_id = Conexao.BLUETOOTH, caixa
                else:
                    info.outros = tuple(sorted({*info.outros, caixa}))
            elif not iguais:
                base = next((k for k, d in CATALOGO.items() if d[2] == "headset"
                             and conexoes.nome_modelo(f"{d[0]} {d[1]}") == nome), None)
                if not base:
                    continue
                uid = self.identidades.get(registro) or base
                if any(i.id == uid for i in infos):
                    uid = base + "-" + sha256(caixa.encode()).hexdigest()[:16]
                marca, modelo, tipo, _ = CATALOGO[base]
                info = InfoDispositivo(uid, marca, modelo, tipo, *[int(n, 16) for n in base.split(":")], True,
                                       conexao=Conexao.BLUETOOTH, container_id=caixa, driver="atk")
                classificar(info, [], True)
                infos.append(info)
            else:
                continue
            self.identidades[registro] = info.id
            ligados[info.id] = info.conexao
        return {uid for uid, c in ligados.items() if c == Conexao.BLUETOOTH}

    def _lembrar_conexoes(self, infos):
        """O som de uma conexão some do Windows depois do HID: sem isto ele viraria outro item por instantes."""
        atuais = {conexoes.normalizar_container(i.container_id) for i in infos}
        for info in infos:
            if info.tipo == "headset":
                for caixa in {info.container_id, *info.outros} - {""}:
                    self.identidades["caixa/" + conexoes.normalizar_container(caixa)] = info.id
        for info in infos:
            if info.tipo == "headset":
                antigas = {k[6:] for k, v in self.identidades.items() if k.startswith("caixa/") and v == info.id}
                info.outros = tuple(sorted({*info.outros, *(antigas - atuais)}))

    def _radio_ativo(self, pid, itens, conhecido=False):
        chave = pid, tuple(sorted(conexoes.caminho(d) for d in itens))
        if not self._enlace(pid, itens):
            self._juntos.pop(chave, None)
            return False
        # O rádio leva um instante para cair depois que o cabo entra.
        if conhecido:
            return monotonic()-self._juntos.setdefault(chave, monotonic()) > 4
        return True

    def _enlace(self, pid, itens):
        """True só quando o receptor confirma um aparelho ligado a ele agora."""
        if pid == controle.M719:
            return self._enlace_m719(itens)
        estado = EstadoDispositivo(pid)
        try:
            if pid == "373b:11cb" and self.inventario_windows:
                with self._travas[pid]:
                    porta = atk_serial.localizar(itens)
                    if not porta:
                        return False
                    atk_serial.consultar(porta, estado)
            elif pid in familias.COMPX:
                info = InfoDispositivo(pid, "", "", "mouse", *[int(n, 16) for n in pid.split(":")], True)
                familias.consultar(self._hid, info, itens, estado)
            elif porta := headsets.canal(pid, itens):
                headsets.consultar(self._hid, pid, porta, estado)
        except (OSError, ValueError):
            return False
        return estado.online and estado.bateria_percent is not None

    def _enlace_m719(self, itens):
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

    def definir_fichas(self, fichas):
        """Recebe da biblioteca a família e as leituras dos aparelhos já listados."""
        self._fichas = fichas
        for uid, ficha in fichas.items():
            info = self._infos.get(uid)
            if not info or info.conflitos or info.familia or info.driver != "HarknessU":
                continue
            info.familia = ligacao.familia(info.vid_pid, ficha)
            itens = self._rotas.get(uid, ("", ()))[1]
            if (familias.atende(info.vid_pid, info.familia) and info.tipo == "mouse"
                    or headsets.canal(info.vid_pid, itens, info.familia) or via.porta(info, itens)
                    or marcas.atende(info)):
                info.driver = ligacao.DRIVERS[info.familia]

    def _pela_ficha(self, id, pid, itens, estado):
        """Tenta a leitura da biblioteca. False deixa o driver interno seguir."""
        ficha = self._fichas.get(id)
        if not ficha or not ficha.leituras or ficha.pid != pid:
            return False
        try:
            with Canal(self._hid, itens, False) as canal:
                leitor.consultar_bateria(canal, ficha.leituras["bateria"], estado)
        except (OSError, ValueError) as exc:
            estado.avisos.append(f"Leitura da biblioteca · {exc}")
            return False
        return True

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
        if not self.permitir_escrita:
            raise ErroDispositivo("A gravação de ajustes está desativada.")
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
        if id in self._bluetooth:
            return EstadoDispositivo(id, conexao=Conexao.BLUETOOTH, avisos=["Bateria indisponível pelo Bluetooth."])
        if base in logitech_g203.PIDS and id not in self._conflitos:
            return self._g203(id)
        canal = self._hero.get(id)
        if canal is not None:
            estado = EstadoDispositivo(id, conexao=Conexao.COM_FIO)
            with self._lock_rgb:
                if self._fechado or self._hero.get(id) is not canal:
                    raise ErroDispositivo("O mouse mudou de conexão.")
                try:
                    with logitech.abrir(self._hid, canal["path"]) as hidpp:
                        logitech.preencher(hidpp, "mouse", estado, logitech.memoria(self._hid, canal["path"], id, 0))
                except (OSError, ValueError):
                    estado.avisos.append("Sem resposta no canal HID++ do G502 HERO.")
            return estado
        info = self._infos.get(id)
        if info and info.driver == "controles":
            estado = EstadoDispositivo(id, conexao=info.conexao)
            with self._leituras[hash(id) % len(self._leituras)]:
                if self._fechado:
                    raise ErroDispositivo("Backend encerrado.")
                try:
                    controles.consultar(self._hid, self._rotas[id][1], estado)
                except (OSError, ValueError) as exc:
                    estado.online = False
                    estado.avisos.append(str(exc))
            return estado
        rota = self._universais.get(id)
        if rota:
            info, itens = rota
            estado = EstadoDispositivo(id, conexao=info.conexao)
            with self._leituras[hash(id) % len(self._leituras)]:
                if self._fechado:
                    raise ErroDispositivo("Backend encerrado.")
                harknessu.consultar(self._hid, info, itens, estado)
                if estado.bateria_percent is None and estado.online and not info.conflitos:
                    fim = len(estado.avisos)
                    if self._pela_ficha(id, info.vid_pid, itens, estado):
                        del estado.avisos[:fim]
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
                if not self._pela_ficha(id, pid, colecoes, estado):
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

    def informacoes(self, id, de_novo=False):
        """(estado, dados de todas as fontes). O estado é None quando não há driver para o aparelho.
        `de_novo` esquece o que ficou guardado: o aparelho podia estar dormindo na primeira consulta.
        """
        info = self._infos.get(id)
        if self._fechado or not info:
            raise ErroDispositivo("Aparelho desconectado.")
        if de_novo:
            logitech.esquecer(self._hid)
        try:
            estado = self.estado(id)
        except ErroDispositivo:
            estado = None
        itens = self._rotas.get(id, ("", ()))[1]
        fixos = logitech.memoria(self._hid, "informacoes", id, caminhos(itens))
        if "hid" not in fixos:
            fixos["hid"] = informacoes.do_hid(info, itens)
            fixos["windows"] = informacoes.do_windows(itens)
        if not fixos.get("bluetooth") and info.conexao == Conexao.BLUETOOTH:
            try:
                fixos["bluetooth"] = teclado.identidade(itens)
            except OSError:
                pass  # Dormindo ou fora de alcance: a próxima leitura tenta outra vez.
        return estado, informacoes.coletar(info, itens, estado, registro=base.registro(info.vid_pid),
                                           ficha=self._fichas.get(id), **fixos)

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

    def definir_luz(self,id,ajustes,*,confirmado=False):
        if getattr(self,"rgb_exploder",False):
            raise ErroDispositivo("Devolva o controle RGB em Exploder → Integração antes de editar a iluminação.")
        if id.split("-")[0] == x68.PID:
            if not (self.permitir_escrita or confirmado):
                raise ErroDispositivo("A gravação de ajustes está desativada.")
            with self._lock_rgb:
                rota = self._rotas.get(id)
                if self._fechado or not rota or rota[0] != x68.PID or id in self._conflitos:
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
        if getattr(self,"rgb_exploder",False):
            raise ErroDispositivo("Devolva o controle RGB em Exploder → Integração antes de editar a iluminação.")
        if not re.fullmatch("#[0-9a-fA-F]{6}", cor):
            raise ErroDispositivo("Cor inválida.")
        return self._alterar(id, "color" if estagio is None else "stageColor", cor, estagio)
