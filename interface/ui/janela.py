"""Janela principal: barra lateral, páginas, atualização em segundo plano, bandeja e alertas."""
import time
import json
from periferic.carga import Cargas
from pathlib import Path

from PySide6.QtCore import QObject, QRunnable, QSettings, Qt, QThreadPool, QTimer, Signal
from PySide6.QtGui import QAction, QIcon, QPainter, QPixmap, QColor
from PySide6.QtWidgets import (QApplication, QButtonGroup, QFrame, QHBoxLayout, QLabel, QMainWindow,
                               QMenu, QPushButton, QStackedWidget, QSystemTrayIcon, QVBoxLayout, QWidget)

from contrato import ErroDispositivo, EstadoBateria
from periferic import controle, audio

from . import tema
from .teclado import Teclado
from .mapeamentos import Mapeamentos
from .som import Som
from PySide6.QtWidgets import QScrollArea, QMessageBox
from .paginas import PaginaConfig, PaginaDispositivo, pagina_rolavel
from .inicio import PaginaHome, botao
from .produto import Produto
from .widgets import CampoAscii, IconeBateria, icone, rotulo

INTERVALO_MS = 5000


class _Sinais(QObject):
    ok = Signal(object)
    erro = Signal(str)


class Tarefa(QRunnable):
    """Roda uma chamada de backend fora da thread da tela (pode demorar ~1 s)."""

    def __init__(self, fn):
        super().__init__()
        self.fn, self.sinais = fn, _Sinais()
        self.setAutoDelete(False)

    def run(self):
        try:
            self.sinais.ok.emit(self.fn())
        except ErroDispositivo as e:
            self.sinais.erro.emit(str(e))
        except Exception as e:  # noqa: BLE001
            self.sinais.erro.emit(f"Falha inesperada: {e}")


class LinhaDispositivo(QFrame):
    clicou = Signal(str)

    def __init__(self, info, estado):
        super().__init__()
        self.id = info.id
        self.setCursor(Qt.PointingHandCursor)
        h = QHBoxLayout(self)
        h.setContentsMargins(10, 6, 10, 6)
        h.setSpacing(8)
        h.addWidget(Produto(info.id,mini=True,tipo=info.tipo,nome=f"{info.marca} {info.nome}"))
        self.detalhes = QWidget()
        v = QVBoxLayout(self.detalhes)
        v.setContentsMargins(0,0,0,0)
        v.setSpacing(2)
        self.setToolTip(f"{info.marca} {info.nome}")
        nome = QLabel(self.fontMetrics().elidedText(self.toolTip(),Qt.ElideRight,154))
        nome.setObjectName("nomeLateral")
        v.addWidget(nome)
        sub = QHBoxLayout()
        if estado and estado.online:
            carga = estado.bateria_estado == EstadoBateria.CARREGANDO
            sub.addWidget(IconeBateria(estado.bateria_percent,carga))
            texto = "Bateria indisponível" if estado.bateria_percent is None else f"{estado.bateria_percent}%"
            if carga:
                texto += " · Carregando"
        else:
            texto = "Remapear teclas" if info.tipo == "teclado" else "Sem leitura" if info.suportado else "Somente identificação"
        if estado and estado.avisos:
            self.setToolTip(self.toolTip()+"\n"+"\n".join(estado.avisos))
        legenda = QLabel(texto)
        legenda.setObjectName("pequeno")
        sub.addWidget(legenda)
        sub.addStretch()
        v.addLayout(sub)
        h.addWidget(self.detalhes,1)
        self.setObjectName("itemLateral")
        self.setFixedHeight(54)

    def mousePressEvent(self, _):
        self.clicou.emit(self.id)


class Principal(QWidget):
    """Coluna principal: campo ASCII ao fundo, páginas por cima e o aviso flutuante."""

    def __init__(self):
        super().__init__()
        self.setObjectName("raiz")
        self.campo = CampoAscii(self)
        self.campo.lower()
        self.aviso = QLabel(self)
        self.aviso.setObjectName("aviso")
        self.aviso.hide()

    def resizeEvent(self, e):
        self.campo.setGeometry(self.rect())
        self.posicionar_aviso()

    def posicionar_aviso(self):
        self.aviso.adjustSize()
        self.aviso.move((self.width() - self.aviso.width()) // 2, self.height() - self.aviso.height() - 24)


class Janela(QMainWindow):
    evento_recebido = Signal(object)

    def __init__(self, backend, modo_simulado=False):
        super().__init__()
        self.backend, self.modo_simulado = backend, modo_simulado
        from periferic.atualizacao import edicao, nome_app
        self.nome_app = nome_app()
        self.edicao = edicao()
        self.setWindowTitle(self.nome_app + (" · "+self.edicao.split()[-1] if self.edicao!="Preview" else ""))
        self.resize(1280, 800)
        self.setMinimumSize(900,600)
        self.compacta = False
        self.manual = False
        self.infos, self.estados, self.historico = [], {}, {}
        self._avisados, self._tarefas, self._coletando, self._assinatura = set(), set(), False, None
        self.slots_xinput = []
        from .dicas import instalar
        instalar()
        self._cfg = QSettings("OpenPeriferic", "OpenPeriferic")
        self.popups_carga = []
        def dados(chave):
            if not modo_simulado:
                try:
                    valor = json.loads(self._cfg.value(chave, "{}"))
                    if isinstance(valor, dict):
                        return valor
                except (ValueError, TypeError):
                    pass
            return {}
        self.cargas = Cargas(dados("cargas/v1"))
        if hasattr(backend, "identidades"):
            backend.identidades = dados("identidades/v1")
        self.tema_atual = self._cfg.value("interface/tema","emerald")
        if self.tema_atual not in tema.TEMAS:
            self.tema_atual = "emerald"
        tema.selecionar(self.tema_atual)
        QApplication.instance().setStyleSheet(tema.ESTILO)
        self.instantaneo = self._cfg.value("interface/instantaneo",False,type=bool)
        self.limite = int(self._cfg.value("limite", 20))
        self.avisos_ligados = str(self._cfg.value("avisos", "true")).lower() == "true"
        self.pool = QThreadPool.globalInstance()

        raiz = QWidget()
        raiz.setObjectName("raiz")
        self.setCentralWidget(raiz)
        h = QHBoxLayout(raiz)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        self.icone_app = QIcon(str(Path(__file__).with_name("OpenPeriferic.ico")))
        if self.icone_app.isNull():
            self.icone_app = QIcon(str(Path(__file__).with_name("marca.svg")))
        QApplication.setWindowIcon(self.icone_app)
        self.setWindowIcon(self.icone_app)
        # O primeiro QQuickWidget criado após show() recria o HWND no Windows.
        # Reserve a superfície antes de exibir a janela. A cena continua sob demanda.
        if QApplication.platformName() == "windows":
            try:
                from PySide6.QtQuickWidgets import QQuickWidget
                self._superficie = QQuickWidget(self)
                self._superficie.hide()
            except ImportError:
                pass
        h.addWidget(self._lateral())

        self.principal = Principal()
        col = QVBoxLayout(self.principal)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(0)
        self.faixa = QFrame(objectName="faixa")
        self.faixa.setFixedHeight(41)
        aviso = QHBoxLayout(self.faixa)
        aviso.setContentsMargins(18, 0, 16, 0)
        detalhe = QLabel()
        detalhe.setPixmap(icone("info",16).pixmap(16,16,QIcon.Normal,QIcon.On))
        aviso.addWidget(detalhe)
        self.texto_driver = QLabel()
        aviso.addWidget(self.texto_driver, 1)
        self.instalar = botao("Instalar driver de ajustes", "ficha", self._instalar)
        self.instalar.setToolTip("Baixar @openmouse/protocol 0.88.0 do npm para este projeto")
        aviso.addWidget(self.instalar)
        aviso.addWidget(botao("×", "menuDispositivo", self.faixa.hide))
        col.addWidget(self.faixa)
        if not modo_simulado and hasattr(backend, "controle_ativo"):
            backend.controle_ativo = controle.instalado()
        self._status_driver()
        self.pilha = QStackedWidget()
        self.pilha.setObjectName("transparente")
        col.addWidget(self.pilha)
        h.addWidget(self.principal, 1)

        self.home = PaginaHome(atalhos=True)
        self.home.abrir.connect(self.abrir_periferico)
        self.home.buscar.connect(self.buscar)
        self.b_disp.setChecked(True)
        self.config = pagina_rolavel(PaginaConfig(self))
        self.pilha.addWidget(self.home)
        self.pilha.addWidget(self.config)
        self.pagina_disp = None

        self._bandeja()
        self.teclado = Teclado(self._cfg, self.pausa, modo_simulado)
        self.teclado.desconectado.connect(self._aviso_gamer)
        self.mapeamentos = Mapeamentos(self,self.pausa_mouse)
        self.pag_teclado = pagina_rolavel(self.mapeamentos)
        self.pilha.addWidget(self.pag_teclado)
        from .microfone import Microfone
        self.microfone = Microfone(self)
        self.pag_microfone = pagina_rolavel(self.microfone)
        self.pilha.addWidget(self.pag_microfone)
        self.som = Som(modo_simulado)
        from .widgets import Segmentado
        self.audio=QWidget()
        layout=QVBoxLayout(self.audio)
        self.abas_audio=Segmentado([("audio","Áudio"),("mic","Microfone"),("eq","Equalizador")],"audio")
        layout.addWidget(self.abas_audio)
        self.pa_audio=QStackedWidget()
        layout.addWidget(self.pa_audio)
        self.abas_audio.mudou.connect(lambda k:self.pa_audio.setCurrentIndex(("audio","mic","eq").index(k)))
        self.pag_eq=pagina_rolavel(self.microfone.eq)
        self.paineis_audio=(self.som,self.pag_microfone,self.pag_eq)
        self.mover_audio(self.pa_audio)
        self.pilha.addWidget(self.audio)
        self.som.mudou.connect(self._refazer_lateral)
        from .som import Jogos
        self.jogos = Jogos(self)
        self.pilha.addWidget(self.jogos)
        from .teste_mouse import TesteMouse
        self.diagnostico = TesteMouse(self)
        self.teste = pagina_rolavel(self.diagnostico)
        self.pilha.addWidget(self.teste)
        from .controles import Controles
        self.controles = Controles(self)
        self.pag_controles = pagina_rolavel(self.controles)
        self.pilha.addWidget(self.pag_controles)
        from .monitor import Monitor
        self.monitor = Monitor(self)
        self.pilha.currentChanged.connect(self.preferencias.pagina)
        self.preferencias.traduzir()
        self.sinal_dpi=QTimer(self,singleShot=True)
        self.sinal_dpi.timeout.connect(self.monitor.pulso)
        self.amostra = {}
        self.situacoes={}
        self.geracao_usb = 0
        self._catalogando = False
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.coletar)
        self.mudanca_usb = QTimer(self)
        self.mudanca_usb.setSingleShot(True)
        self.mudanca_usb.timeout.connect(self._atualizar_usb)
        self.timer.start(INTERVALO_MS)
        self.tema_inicial = self.tema_atual
        self.pilha.currentChanged.connect(self.tema_pagina)
        self.microfone.listar_entradas()
        self.evento_recebido.connect(self._evento, Qt.QueuedConnection)
        self.backend.assinar_eventos(self.evento_recebido.emit)
        from .atualizacao import Atualizacao
        self.atualizador = Atualizacao(self)
        self.coletar()

    # ---------- construção ----------
    def tema_pagina(self, *_):
        pagina = self.pilha.currentWidget()
        if pagina and getattr(pagina, "_tema", self.tema_inicial) != self.tema_atual:
            pagina.setStyleSheet(tema.ESTILO)
            pagina._tema = self.tema_atual

    def aplicar_tema(self):
        self.mapeamentos.catalogo.aplicar_tema()
        # O Qt recalcula recursivamente o estilo. Adiar as páginas invisíveis.
        self.setUpdatesEnabled(False)
        try:
            self.tema_pagina()
            for parte in (self.lat, self.faixa, self.principal.aviso):
                parte.setStyleSheet(tema.ESTILO)
            self.principal.campo._cache = None
            self.principal.campo.update()
        finally:
            self.setUpdatesEnabled(True)

    def _lateral(self):
        self.lat = lat = QFrame()
        lat.setObjectName("lateral")
        lat.setFixedWidth(248)
        v = QVBoxLayout(lat)
        v.setContentsMargins(10, 18, 10, 14)
        v.setSpacing(4)
        topo = QHBoxLayout()
        self.marca = QWidget()
        marca = QHBoxLayout(self.marca)
        marca.setContentsMargins(8,0,0,0)
        simbolo = QLabel()
        simbolo.setPixmap(self.icone_app.pixmap(32,32))
        marca.addWidget(simbolo)
        txt = QVBoxLayout()
        txt.setSpacing(0)
        nome = QLabel(self.nome_app)
        nome.setWordWrap(True)
        nome.setObjectName("marca")
        txt.addWidget(nome)
        modo = QLabel(self.edicao + (" · Simulado" if self.modo_simulado else " · Windows"))
        modo.setObjectName("pequeno")
        txt.addWidget(modo)
        marca.addLayout(txt,1)
        topo.addWidget(self.marca,1)
        self.toggle = botao("","menuDispositivo",self.alternar)
        self.toggle.setIcon(icone("barra"))
        self.toggle.setFixedSize(32,32)
        self.toggle.setToolTip("Recolher ou expandir a barra lateral")
        topo.addWidget(self.toggle)
        v.addLayout(topo)
        v.addSpacing(14)
        self.nav = QButtonGroup(self)
        self.b_disp = self._nav("Dispositivos", "grade", self.mostrar_home)
        v.addWidget(self.b_disp)
        self.b_mapa = self._nav("Mapeamentos", "botoes", lambda: self.abrir_mapa(self.mapeamentos.tipo))
        v.addWidget(self.b_mapa)
        v.addWidget(self._nav("Teste de hardware", "pulso", lambda: self.pilha.setCurrentWidget(self.teste)))
        v.addWidget(self._nav("Jogos", "jogos", lambda: self.pilha.setCurrentWidget(self.jogos)))
        self.b_teclado = self._nav("Teclado", "teclado", lambda: self.abrir_mapa("teclado"))
        self.b_som = self._nav("Volume", "volume", self.abrir_som)
        self.b_controles = self._nav("Controles","jogos",self.abrir_controles)
        for b in (self.b_teclado,self.b_som,self.b_controles):
            b.setParent(self)
            b.hide()
        v.addWidget(rotulo("Seus dispositivos"))
        v.addSpacing(8)
        self.rolagem = QScrollArea()
        self.rolagem.setFrameShape(QFrame.NoFrame)
        self.rolagem.setWidgetResizable(True)
        self.rolagem.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        corpo = QWidget(objectName="transparente")
        self.lista = QVBoxLayout(corpo)
        self.lista.setContentsMargins(0,0,0,0)
        self.lista.setSpacing(3)
        self.lista.setAlignment(Qt.AlignTop)
        self.rolagem.setWidget(corpo)
        v.addWidget(self.rolagem,1)
        v.addWidget(QFrame(objectName="linha"))
        self.rodape = self._pequeno("Modo simulado" if self.modo_simulado else "USB direto  ·  HID")
        self.extras = {}
        v.addWidget(self._nav("Espelhamento","grade",lambda:self.abrir_extra("Espelhamento")))
        v.addWidget(self._nav("ResetExplode","pulso",lambda:self.abrir_extra("ResetExplode")))
        self.ajuda = botao(" Ajuda", "nav", self._ajuda)
        self.ajuda.setIcon(icone("livro"))
        self.ajuda.setToolTip("Ajuda")
        v.addWidget(self.ajuda)
        self.atualizacoes = botao(" Atualizações", "nav", lambda: self.atualizador.consultar())
        self.atualizacoes.setIcon(icone("atualizacoes"))
        self.atualizacoes.setToolTip("Atualizações")
        v.addWidget(self.atualizacoes)
        self.novidades = botao(" Novidades", "nav", lambda: QMessageBox.information(
            self, "Novidades", "A barra lateral agrupa periféricos por tipo. Clique na categoria para recolher.\n\n"
            "Em Volume, escolha a saída do Windows. Em Jogos, salve o volume para aplicar depois."))
        self.novidades.setIcon(icone("novidades"))
        self.novidades.setToolTip("Novidades")
        v.addWidget(self.novidades)
        self.b_conf = self._nav("Configurações", "ajustes", self.mostrar_config)
        v.addWidget(self.b_conf)
        v.addWidget(self.rodape)
        return lat

    def _ajuda(self):
        from PySide6.QtWidgets import QMessageBox
        self.faixa.show()
        QMessageBox.information(self, "OpenPeriferic",
            "Conecte o receptor e mova o mouse. Clique no cartão para ver a bateria.\n\n"
            "O M719 usa o driver local do OpenPeriferic. Após a leitura, marque a permissão "
            "de edição e use Desempenho ou Iluminação. Feche outros configuradores se houver conflito.\n\n"
            "Para encerrar, use Sair no ícone ao lado do relógio.")

    def _status_driver(self):
        ativo = getattr(self.backend, "controle_ativo", False)
        self.instalar.setVisible(not ativo and not self.modo_simulado)
        self.texto_driver.setText("Simulação  ·  As alterações não afetam seus dispositivos." if self.modo_simulado
            else "Driver local instalado  ·  Ajustes do M719 por USB" if ativo
            else "Redragon M719  ·  Ajustes locais de DPI e iluminação")

    def _instalar(self):
        self.instalar.setEnabled(False)
        self.texto_driver.setText("Baixando e verificando o driver do M719…")
        def pronto(_):
            self._status_driver()
            self.buscar()
        def falhou():
            self.instalar.setEnabled(True)
            self.texto_driver.setText("Falha na instalação. Confira a internet e o Node.js.")
        self.executar(self.backend.ativar_controle, pronto, falhou)

    def alternar(self):
        self.compacta = not self.compacta
        self.toggle.setIcon(icone("expandir" if self.compacta else "barra"))
        self.lat.setFixedWidth(68 if self.compacta else 248)
        for w in [self.marca,self.rodape]:
            w.setVisible(not self.compacta)
        for b in [*self.nav.buttons(), self.ajuda, self.atualizacoes, self.novidades]:
            b.setText("" if self.compacta else " "+b.toolTip())
        self._refazer_lateral()

    def buscar(self):
        self.manual = True
        self.aviso("Buscando dispositivos…")
        self.coletar()

    def _pequeno(self, t):
        l = QLabel(t)
        l.setObjectName("pequeno")
        l.setContentsMargins(10, 0, 0, 0)
        return l

    def _nav(self, texto, ic, fn):
        b = QPushButton(" " + texto)
        b.setObjectName("nav")
        b.setToolTip(texto)
        b.setCheckable(True)
        b.setIcon(icone(ic))
        b.setCursor(Qt.PointingHandCursor)
        b.clicked.connect(fn)
        self.nav.addButton(b)
        return b

    def _aviso_gamer(self, texto):
        if not self.notificacoes.permitido("25a7:fa70"):
            return
        self.aviso(texto, erro=True)
        self.bandeja.showMessage("Modo Gamer · Teclado desconectado", texto,
                                 QSystemTrayIcon.Warning, 10000)

    def restaurar(self):
        if self.isMinimized():
            self.showNormal()
        else:
            self.show()
        self.raise_()
        self.activateWindow()

    def _bandeja(self):
        self.setWindowIcon(self.icone_app)
        self.bandeja = QSystemTrayIcon(self.icone_app, self)
        self.menu = QMenu()
        abrir = QAction("Abrir", self)
        abrir.triggered.connect(self.restaurar)
        sair = QAction("Sair", self)
        sair.triggered.connect(self.sair)
        self.pausa = QAction("Pausar remapeamento do teclado", self)
        self.pausa_mouse = QAction("Pausar remapeamento do mouse", self)
        atualizar = QAction("Atualizar bateria",self)
        atualizar.triggered.connect(self.coletar)
        self.menu.addActions([abrir, atualizar, self.pausa, self.pausa_mouse, sair])
        self.menu.setToolTipsVisible(True)
        abrir.setToolTip("Exibe a janela principal.")
        atualizar.setToolTip("Consulta novamente a carga dos dispositivos conectados.")
        self.pausa.setToolTip("Interrompe os atalhos e remapeamentos do teclado sem apagar as regras.")
        self.pausa_mouse.setToolTip("Interrompe o perfil do mouse no Windows sem apagar as regras.")
        sair.setToolTip("Encerra o aplicativo, o monitoramento e os remapeamentos do Windows.")
        self.bandeja.setContextMenu(self.menu)
        from .bandeja import Bandeja
        self.monitor_bandeja = Bandeja(self,self.menu)
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.bandeja.show()

    # ---------- navegação ----------
    def abrir_extra(self,nome):
        if nome not in self.extras:
            if nome=="Espelhamento":
                from .espelhamento import Espelhamento as Tela
            else:
                from .resetexplode import ResetExplode as Tela
            tela = Tela(self)
            tela.setProperty("central", True)
            area = pagina_rolavel(tela)
            self.extras[nome] = tela,area
            self.pilha.addWidget(area)
        self.pilha.setCurrentWidget(self.extras[nome][1])

    def mostrar_home(self):
        self.b_disp.setChecked(True)
        self.pilha.setCurrentWidget(self.home)

    def mostrar_config(self):
        self.compartilhar.atualizar()
        self.b_conf.setChecked(True)
        self.pilha.setCurrentWidget(self.config)

    def mover_audio(self,destino):
        if destino is self.pa_audio:
            if self.microfone.vinculo:
                self.microfone.parar()
                self.microfone.vinculo=None
                self.microfone.preencher()
        for painel in self.paineis_audio:
            if destino.indexOf(painel)<0:
                destino.addWidget(painel)
                if destino is self.pa_audio:
                    painel.setVisible(painel is destino.currentWidget())

    def abrir_microfone(self, uid):
        self.mover_audio(self.pa_audio)
        self.abas_audio.botoes["mic"].click()
        self.pilha.setCurrentWidget(self.audio)
        mic = self.microfone
        for i in range(mic.entrada.count()):
            if bytes(mic.entrada.itemData(i).id()) == uid:
                if i != mic.entrada.currentIndex():
                    mic.parar()
                mic.entrada.setCurrentIndex(i)
                mic.escolher(i)
                break

    def abrir_som(self, uid=None):
        pg=self.pagina_disp
        if pg and pg.info.tipo=="headset" and self.pilha.currentWidget() is pg:
            pg.abas.botoes["geral"].click()
            if uid:
                self.som.selecionar(uid)
            return
        self.mover_audio(self.pa_audio)
        self.abas_audio.botoes["audio"].click()
        self.b_som.setChecked(True)
        self.pilha.setCurrentWidget(self.audio)
        if uid:
            self.som.selecionar(uid)

    def abrir_mapa(self, tipo, id=None):
        self.b_mapa.setChecked(True)
        self.mapeamentos.abrir(tipo,id)
        self.pilha.setCurrentWidget(self.pag_teclado)
        self.pag_teclado.verticalScrollBar().setValue(0)

    def abrir_slot(self,indice):
        self.abrir_controles()
        for i in range(self.controles.lista.count()):
            if self.controles.lista.itemData(i)[1]==indice:
                self.controles.lista.setCurrentIndex(i)
                break

    def abrir_controles(self):
        self.b_controles.setChecked(True)
        self.pilha.setCurrentWidget(self.pag_controles)

    def abrir_periferico(self, id):
        info = next((i for i in self.infos if i.id == id), None)
        if not info:
            return
        if info.tipo == "controle":
            self.abrir_controles()
            if info.vid==0x054c:
                for i in range(self.controles.lista.count()):
                    if self.controles.lista.itemData(i)[1]==info.pid:
                        self.controles.lista.setCurrentIndex(i)
                        break
        elif info.tipo == "microfone":
            self.abrir_microfone(self.entrada_microfone(info))
        elif info.tipo == "teclado":
            self.abrir_mapa("teclado",id)
        elif info.tipo == "mouse" and id not in self.estados:
            self.abrir_mapa("mouse",id)
        elif id in self.estados:
            self.mostrar_dispositivo(id)
        elif info.tipo == "headset":
            self.abrir_som()
            self.som.selecionar(self.saida_headset(info))
        else:
            QMessageBox.information(self, "Dispositivo HID",
                f"{info.marca} {info.nome}\nVID / PID   {id.upper()}\n\nSem acesso aos ajustes deste dispositivo.")

    def microfone_headset(self,uid):
        saida=next((s for s in self.som.saidas if s.id==uid),None)
        ligado=audio.integrada(saida,self.microfone.fisicas)
        return ligado.encode() if ligado else None

    def entrada_microfone(self, info):
        from periferic.conexoes import normalizar_container
        grupo=normalizar_container(info.container_id)
        if grupo:
            ids=[m.id for m in self.microfone.fisicas if normalizar_container(m.container_id)==grupo]
            if ids:
                return ids[0].encode() if len(ids)==1 else None
        from periferic.dispositivos import normalizar
        nome = normalizar(info.nome)
        if len(nome)<5 or sum(i.tipo=="microfone" and normalizar(i.nome)==nome for i in self.infos)!=1:
            return None
        entradas = [bytes(m.id()) for m in self.microfone.entradas if nome in normalizar(m.description())]
        return entradas[0] if len(entradas)==1 else None

    def saida_headset(self, info):
        return audio.associar(info, self.infos, self.som.saidas)

    def mostrar_dispositivo(self, id):
        info = next((i for i in self.infos if i.id == id), None)
        if not info or id not in self.estados:
            return
        if self.pagina_disp:
            self.mover_audio(self.pa_audio)
            self.pilha.removeWidget(self.pagina_disp)
            self.pagina_disp.deleteLater()
        self.pagina_disp = PaginaDispositivo(info, self.estados[id], self)
        self.pilha.addWidget(self.pagina_disp)
        self.pilha.setCurrentWidget(self.pagina_disp)
        self.b_disp.setChecked(True)

    # ---------- dados ----------
    def executar(self, fn, ok=None, ao_falhar=None):
        t = Tarefa(fn)
        self._tarefas.add(t)

        def fim():
            self._tarefas.discard(t)

        if ok:
            t.sinais.ok.connect(ok)
        t.sinais.erro.connect(lambda msg: (self.aviso(msg, erro=True), ao_falhar and ao_falhar()))
        t.sinais.ok.connect(fim)
        t.sinais.erro.connect(fim)
        self.pool.start(t)

    def nativeEvent(self, tipo, mensagem):
        # WM_DEVICECHANGE / DBT_DEVNODES_CHANGED
        import sys
        if sys.platform == "win32" and hasattr(self, "mudanca_usb"):
            from ctypes.wintypes import MSG
            msg = MSG.from_address(int(mensagem))
            if msg.message == 0x219 and msg.wParam in (7,0x8000,0x8004):
                self.geracao_usb += 1
                self.mudanca_usb.start(65)
        return super().nativeEvent(tipo, mensagem)

    def _atualizar_usb(self):
        if self._coletando:
            self.mudanca_usb.start(75)
        else:
            self.coletar()

    def coletar(self):
        if self._coletando:
            return
        self._coletando = True

        geracao = self.geracao_usb
        def tarefa():
            if self.modo_simulado:
                infos = self.backend.listar()
                return infos,{i.id:self.backend.estado(i.id) for i in infos if i.suportado},[]
            from periferic.controles import slots
            return self.backend.listar(rapido=True),None,slots()

        def receber(r):
            if geracao!=self.geracao_usb:
                self._coletando = False
                self.mudanca_usb.start(30)
                return
            forcar = self.manual
            self._aplicar(r)
            if not self.modo_simulado:
                self.monitor.pulso(forcar)
                if not self._catalogando:
                    from periferic.catalogo import biblioteca
                    grupos = self.backend.grupos
                    self._catalogando = True
                    def pronto(dados=None):
                        self._catalogando = False
                        if dados and geracao==self.geracao_usb and self.backend.biblioteca!=dados:
                            self.backend.biblioteca = dados
                            from .imagens import fotos
                            fotos().identificar(dados)
                            self.mapeamentos.sincronizar()
                    self.executar(lambda:biblioteca(grupos),pronto,pronto)

        self.executar(tarefa,receber,ao_falhar=lambda:setattr(self,"_coletando",False))

    def _aplicar(self, resultado):
        self._coletando = False
        infos,estados = resultado[:2]
        self.monitor.rotas(infos)
        if estados is None:
            from contrato import EstadoDispositivo
            antes = {i.id:i.rota_atual for i in self.infos}
            estados = {i.id:self.estados[i.id] if i.id in self.estados and antes.get(i.id)==i.rota_atual
                       else EstadoDispositivo(i.id,online=False,conexao=i.conexao,avisos=["Consultando dispositivo…"])
                       for i in infos if i.suportado}
        self.infos,self.estados = infos,estados
        if len(resultado)>2 and self.slots_xinput!=resultado[2]:
            self.slots_xinput = resultado[2]
            self._assinatura = None
        self._publicar()

    def _publicar(self):
        from .imagens import fotos
        fotos().identificar(getattr(self.backend,"biblioteca",{}))
        self.notificacoes.atualizar(self.infos)
        self.teclado.verificar_conexao(self.infos)
        self.mapeamentos.sincronizar()
        if self.manual:
            self.manual = False
            self.aviso("Lista atualizada." if self.infos else "Nenhum receptor compatível encontrado.")
        agora = time.time()
        for id, e in self.estados.items():
            from .preferencias import historico
            pontos=self.historico.get(id,[])
            chave="situacoes/"+id
            if id not in self.situacoes:
                try:
                    situacao=json.loads(self._cfg.value(chave,"{}"))
                except (TypeError,ValueError):
                    situacao={}
                self.situacoes[id]=situacao if isinstance(situacao,dict) else {}
            from .paginas import NOME_BATERIA
            estado=NOME_BATERIA[e.bateria_estado]
            if self.modo_simulado:
                if e.bateria_percent is not None:
                    self.historico.setdefault(id, []).append((agora, e.bateria_percent))
                    self.historico[id] = self.historico[id][-400:]
            elif not pontos or agora-pontos[-1][0]>=295 or pontos[-1][1]!=e.bateria_percent or self.situacoes[id].get(str(pontos[-1][0]))!=estado:
                self.historico[id] = historico(self._cfg,id,agora,e.bateria_percent if e.online else None)
            if self.historico.get(id) and self.historico[id][-1][0]==agora:
                situacao=self.situacoes[id]
                situacao[str(agora)]=estado
                self.situacoes[id]={str(t):situacao[str(t)] for t,_ in self.historico[id] if str(t) in situacao}
                if not self.modo_simulado:
                    self._cfg.setValue(chave,json.dumps(self.situacoes[id]))
            evento = self.cargas.observar(e, agora)
            if (evento and not self.modo_simulado and self.notificacoes.opcoes["carga"].isChecked()
                    and self.notificacoes.permitido(id)):
                from .notificacoes import exibir_carga
                info = next(i for i in self.infos if i.id == id)
                self.preferencias.tocar(3 if e.bateria_percent==100 else 2)
                exibir_carga(self, evento, f"{info.marca} {info.nome}".strip(), e)
        if not self.modo_simulado:
            for chave, dados in (("cargas/v1", self.cargas.dados),
                                 ("identidades/v1", getattr(self.backend, "identidades", {}))):
                valor = json.dumps(dados)
                if self._cfg.value(chave) != valor:
                    self._cfg.setValue(chave, valor)
        assinatura = tuple((i.id, i.suportado, i.conexao, i.pid, i.tipo, i.nome, i.marca, i.container_id) + (
            (e.online, e.conexao, e.tempo_carga, e.bateria_percent, e.bateria_estado, e.dpi, e.polling_hz) if (e := self.estados.get(i.id)) else ())
            for i in self.infos)
        if assinatura != self._assinatura:
            self._assinatura = assinatura
            self.home.definir(self.infos, self.estados)
            self._refazer_lateral()
        if self.pagina_disp and self.pilha.currentWidget() is self.pagina_disp:
            estado = self.estados.get(self.pagina_disp.info.id)
            if estado is None:
                self.mostrar_home()
            else:
                self.pagina_disp.info = next(i for i in self.infos if i.id == estado.id)
                self.pagina_disp.atualizar(estado)
        self.monitor_bandeja.atualizar()

        if not self.modo_simulado:
            self._alertas()

    def _refazer_lateral(self):
        while self.lista.count():
            w = self.lista.takeAt(0).widget()
            if w:
                w.hide()
                w.deleteLater()
        self.grupos = {}
        for tipo, titulo in [("mouse","Mouse"), ("teclado","Teclado"),
                             ("headset","Headsets"), ("microfone","Microfones"), ("controle","Controles"), ("outro","Desconhecidos")]:
            itens = [i for i in self.infos if i.tipo == tipo]
            extras = []
            if tipo == "headset":
                usados = {self.saida_headset(i) for i in itens}
                extras = [s for s in self.som.saidas if s.headset and s.id not in usados]
            slots = self.slots_xinput if tipo=="controle" and not any(i.vid==0x045e for i in itens) else []
            entradas = []
            if tipo == "microfone":
                usados = {self.entrada_microfone(i) for i in itens}
                integrados = {self.microfone_headset(self.saida_headset(i)) for i in self.infos
                              if i.tipo=="headset" and i.id in self.estados} - {None}
                itens = [i for i in itens if self.entrada_microfone(i) not in integrados]
                usados.update(integrados)
                entradas = [m for m in self.microfone.entradas if bytes(m.id()) not in usados]
            total = len(itens) + len(extras)+len(slots)+len(entradas)
            self.grupos[tipo] = total
            cab = QPushButton("" if self.compacta else f"  {titulo}   ·   {total}",objectName="categoria")
            cab.setToolTip(f"{titulo} ({total})")
            cab.setIcon(icone(tipo,15))
            cab.setCheckable(True)
            cab.setChecked(self._cfg.value("categorias/"+tipo,True,type=bool))
            cab.setEnabled(bool(total) or tipo in ("controle","headset"))
            self.lista.addWidget(cab)
            cab.setVisible(self.categorizar)
            linhas = []
            if tipo == "headset" or (tipo == "controle" and not total):
                linha=QPushButton("" if self.compacta else ("Todas as saídas" if tipo=="headset" else "Procurar controles"),objectName="nav")
                linha.setIcon(icone("volume" if tipo == "headset" else tipo))
                if tipo == "headset":
                    linha.setToolTip("Volume de todas as saídas do Windows")
                linha.clicked.connect(self.abrir_som if tipo=="headset" else self.abrir_controles)
                linhas.append(linha)
            for info in itens:
                linha = LinhaDispositivo(info, self.estados.get(info.id))
                linha.clicou.connect(self.abrir_periferico)
                linha.detalhes.setVisible(not self.compacta)
                if self.compacta:
                    linha.layout().setContentsMargins(4,4,4,4)
                linhas.append(linha)
            for mic in entradas:
                nome = mic.description()
                linha = QPushButton("" if self.compacta else self.fontMetrics().elidedText(nome,Qt.ElideRight,146),objectName="nav")
                linha.setToolTip(nome)
                linha.setIcon(icone("microfone"))
                linha.clicked.connect(lambda _, uid=bytes(mic.id()): self.abrir_microfone(uid))
                linhas.append(linha)
            for nome,indice,_ in slots:
                linha = QPushButton("" if self.compacta else nome,objectName="nav")
                linha.setIcon(icone("controle"))
                linha.clicked.connect(lambda _,n=indice:self.abrir_slot(n))
                linhas.append(linha)
            for s in extras:
                linha = QPushButton("" if self.compacta else self.fontMetrics().elidedText(s.nome,Qt.ElideRight,146), objectName="nav")
                linha.setToolTip(s.nome)
                from .imagens import fotos
                from PySide6.QtGui import QIcon
                foto,_ = fotos().carregar(s.id,s.nome,"headset")
                linha.setIcon(icone("headset") if foto.isNull() else QIcon(foto))
                linha.clicked.connect(lambda _, uid=s.id: self.abrir_som(uid))
                linhas.append(linha)
            for linha in linhas:
                self.lista.addWidget(linha)
                linha.setVisible(not self.categorizar or cab.isChecked())
                cab.toggled.connect(linha.setVisible)
            if not self.modo_simulado:
                cab.toggled.connect(lambda valor, chave=tipo: self._cfg.setValue("categorias/"+chave, valor))

    def _evento(self, ev):
        if ev.tipo in ("estagio_dpi","perfil"):
            self.monitor.espera[ev.id] = 0
            self.sinal_dpi.start(20)
        elif ev.tipo in ("conectado","desconectado"):
            self.mudanca_usb.start(65)

    # ---------- alertas ----------
    def _alertas(self):
        if not self.avisos_ligados:
            return
        nomes = {i.id: f"{i.marca} {i.nome}" for i in self.infos}
        for id, e in self.estados.items():
            p = e.bateria_percent
            if not e.online or p is None or (e.bateria_estado == EstadoBateria.DESCONHECIDO and not e.fonte_bateria):
                continue
            opcoes = getattr(self,"notificacoes",None)
            limite = opcoes.limite(id) if opcoes else self.limite
            if p <= limite and (not opcoes or opcoes.permitido(id)) and e.bateria_estado != EstadoBateria.CARREGANDO and id not in self._avisados:
                self._avisados.add(id)
                if hasattr(self,"preferencias"):
                    self.preferencias.tocar(4)
                self.bandeja.showMessage("Bateria baixa", f"{nomes.get(id, id)}: {p}%", QSystemTrayIcon.Warning, 10_000)
                self.aviso(f"Bateria baixa: {nomes.get(id, id)} está com {p}%.", erro=True)
            elif p > limite + 5 or e.bateria_estado == EstadoBateria.CARREGANDO:
                self._avisados.discard(id)

    def aviso(self, texto, erro=False):
        if erro and hasattr(self,"preferencias") and self.notificacoes.permitido(self.monitor.id):
            self.preferencias.tocar(5)
        a = self.principal.aviso
        a.setText(texto)
        a.setProperty("erro", "true" if erro else "false")
        a.style().unpolish(a)
        a.style().polish(a)
        a.show()
        a.raise_()
        self.principal.posicionar_aviso()
        QTimer.singleShot(4500, a.hide)

    def salvar_config(self):
        if self.modo_simulado:
            return
        self._cfg.setValue("limite", self.limite)
        self._cfg.setValue("avisos", self.avisos_ligados)

    # ---------- ciclo de vida ----------
    def closeEvent(self, e):
        if self.bandeja.isVisible():
            e.ignore()
            self.hide()
        else:
            self.sair()

    def sair(self):
        if self.atualizador.instalando:
            self.atualizador.mostrar()
            return
        espelho=self.extras.get("Espelhamento")
        if espelho and not espelho[0].encerrar():
            if not getattr(self,"_aguardando_captura",False):
                self._aguardando_captura=True
                def tentar_sair():
                    self._aguardando_captura=False
                    self.sair()
                QTimer.singleShot(300,tentar_sair)
            return
        if "ResetExplode" in self.extras:
            self.extras["ResetExplode"][0].parar()
        self.monitor_bandeja.parar()
        self.bandeja.hide()
        self.atualizador.parar()
        self.microfone.parar()
        self.controles.revisao.stop()
        self.controles.parar()
        self.mapeamentos.mouse.parar()
        self.teclado.parar()
        self.mudanca_usb.stop()
        self.timer.stop()
        self.monitor.relogio.stop()
        self.monitor.agrupar.stop()
        self.sinal_dpi.stop()
        self.pool.waitForDone(2000)
        self.backend.fechar()
        QApplication.quit()
