"""Janela principal: barra lateral, páginas, atualização em segundo plano, bandeja e alertas."""
import time
import json
from types import SimpleNamespace
from periferic.carga import Cargas
from pathlib import Path

from PySide6.QtCore import QObject, QRunnable, QSettings, Qt, QThreadPool, QTimer, Signal
from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import (QApplication, QFrame, QHBoxLayout, QLabel, QMainWindow, QMenu, QMessageBox,
                               QStackedWidget, QSystemTrayIcon, QVBoxLayout, QWidget)

from contrato import NOME_CONEXAO, ErroDispositivo, EstadoBateria
from periferic import controle, audio

from . import fechamento, movimento, tema
from .carregamento import Carregamento
from .lateral import Item, Lateral, NAV_EXPLODER
from .teclado import Teclado
from .mapeamentos import Mapeamentos
from .mouse3d import guardar_vista
from .som import Som
from .paginas import PaginaConfig, PaginaDispositivo, abas_do, pagina_rolavel
from .inicio import PaginaHome, botao, topo
from .produto import Produto
from .retorno import Aviso, Brilho, painel_em_uso
from .vidro import Fundo, reler
from .widgets import icone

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


class Principal(QWidget):
    """Coluna principal: páginas por cima e o aviso flutuante."""

    def __init__(self):
        super().__init__()
        self.setObjectName("transparente")
        self.aviso = Aviso(self)

    def resizeEvent(self, e):
        self.aviso.posicionar()


class Janela(QMainWindow):
    evento_recebido = Signal(object)

    def __init__(self, backend, modo_simulado=False):
        super().__init__()
        self.backend, self.modo_simulado = backend, modo_simulado
        from periferic.atualizacao import edicao, nome_app
        self.nome_app = nome_app()
        self.edicao = edicao()
        self.setWindowTitle(self.nome_app + (" · "+self.edicao.split()[-1] if self.edicao!="Preview" else ""))
        self.resize(1390, 855)
        self.setMinimumSize(900,600)
        self.fim_sessao, self._encerrada = 0, False
        QApplication.instance().commitDataRequest.connect(self._sessao_terminando)
        self.manual = False
        self._lendo_tudo = False
        self._estreita = False
        self.infos, self.estados, self.historico = [], {}, {}
        self._avisados, self._tarefas, self._coletando, self._assinatura = set(), set(), False, None
        self.slots_xinput = []
        self._cfg = QSettings("OpenPeriferic", "OpenPeriferic")
        self.popups_carga = []
        self.extras = {}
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
        self.instantaneo = False  # Ajustes físicos dependem de Aplicar.
        self.limite = int(self._cfg.value("limite", 20))
        self.avisos_ligados = str(self._cfg.value("avisos", "true")).lower() == "true"
        self.pool = QThreadPool.globalInstance()

        self.fundo = Fundo()
        self.setCentralWidget(self.fundo)
        raiz = QHBoxLayout(self.fundo)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(0)
        self.exploder = self.armazenamento = None
        self.pergunta_admin, self.sem_admin = None, False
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
        self._lateral()
        raiz.addWidget(self.lateral)
        self.moldura = moldura = QVBoxLayout()
        moldura.setContentsMargins(10, 10, 10, 10)
        self.area = QFrame(objectName="area")
        moldura.addWidget(self.area)
        raiz.addLayout(moldura, 1)
        self.corpo_area = corpo = QVBoxLayout(self.area)
        corpo.setContentsMargins(1, 1, 1, 1)
        self.ambientes = QStackedWidget()
        self.ambientes.setObjectName("transparente")
        corpo.addWidget(self.ambientes)

        self.principal = Principal()
        self.ambientes.addWidget(self.principal)
        self.ambientes.currentChanged.connect(
            lambda _: self.fundo.luzes.calar(self.exploder is not None and self.ambientes.currentWidget() is self.exploder))
        self.carregamento = Carregamento(self.area)
        self.limite_leitura = QTimer(self, singleShot=True, interval=12000)
        self.limite_leitura.timeout.connect(self._fim_leitura)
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
        self.instalar.setToolTip("Baixar o pacote de protocolos 0.88.0 do npm")
        aviso.addWidget(self.instalar)
        aviso.addWidget(botao("×", "menuDispositivo", self.faixa.hide))
        if not modo_simulado and hasattr(backend, "controle_ativo"):
            backend.controle_ativo = controle.instalado()
        self._status_driver()
        self.pilha = QStackedWidget()
        self.pilha.setObjectName("transparente")
        col.addWidget(self.pilha, 1)
        col.addWidget(self.faixa)
        self.faixa.setVisible(not modo_simulado and not getattr(backend, "controle_ativo", False))

        self.home = PaginaHome(atalhos=True)
        self.home.abrir.connect(self.abrir_periferico)
        self.home.secao.connect(self.abrir_secao)
        self.home.buscar.connect(self.buscar)
        self.config = pagina_rolavel(PaginaConfig(self))
        self.pilha.addWidget(self.home)
        self.pilha.addWidget(self.config)
        self.pagina_disp = None
        self.paginas_disp = {}  # Telas de aparelhos já montadas, da mais antiga à mais recente.
        self.pilha.currentChanged.connect(self._selecao)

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
        layout.setContentsMargins(0,0,0,0)
        layout.setSpacing(0)
        cab=QVBoxLayout()
        cab.setContentsMargins(32,28,32,0)
        cab.setSpacing(16)
        cab.addLayout(topo("Áudio","Volume, microfone e voz pelo Windows.")[0])
        layout.addLayout(cab)
        self.abas_audio=Segmentado([("audio","Áudio"),("mic","Microfone"),("eq","Equalizador")],"audio")
        cab.addWidget(self.abas_audio)
        self.pa_audio=QStackedWidget()
        layout.addWidget(self.pa_audio)
        self.abas_audio.mudou.connect(lambda k:self.pa_audio.setCurrentIndex(("audio","mic","eq").index(k)))
        self.pag_eq=pagina_rolavel(self.microfone.eq)
        self.paineis_audio=(self.som,self.pag_microfone,self.pag_eq)
        self.mover_audio(self.pa_audio)
        self.pilha.addWidget(self.audio)
        self.som.mudou.connect(self._refazer_lateral)
        # Um headset que entra pelo Bluetooth só avisa como saída de som.
        if not modo_simulado:
            self.som.mudou.connect(self._som_mudou)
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
        self.entrada = movimento.Entrada(self.pilha)
        self.pilha.currentChanged.connect(lambda _: self.entrada.iniciar())
        self.preferencias.traduzir()
        self.sinal_dpi=QTimer(self,singleShot=True)
        self.sinal_dpi.timeout.connect(self.monitor.pulso)
        self.amostra = {}
        self.situacoes={}
        self.geracao_usb = 0
        self._catalogando = False
        from periferic.compatibilidade import Catalogo
        self.catalogo_perfis = Catalogo() if not self.modo_simulado else None
        self._consulta_perfis = None
        self._verificar_perfis = 0
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.coletar)
        self.mudanca_usb = QTimer(self)
        self.mudanca_usb.setSingleShot(True)
        self.mudanca_usb.timeout.connect(self._atualizar_usb)
        self.timer.start(INTERVALO_MS)
        self.microfone.listar_entradas()
        self.evento_recebido.connect(self._evento, Qt.QueuedConnection)
        self.backend.assinar_eventos(self.evento_recebido.emit)
        from .atualizacao import Atualizacao
        self.atualizador = Atualizacao(self)
        self.preparacao = QTimer(self,singleShot=True,interval=1200)
        self.preparacao.timeout.connect(self.preparar_exploder)
        # Só agora: com o estilo ligado desde o início, o Qt o recalcula a cada peça encaixada.
        QApplication.instance().setStyleSheet(tema.ESTILO)
        if QApplication.platformName()=="windows":
            self.criar_exploder()
            self.exploder.area.winId()
            if not self.modo_simulado:
                self.preparacao.start()
        # Estes dois veem cada evento do aplicativo: antes daqui, só atrasariam a montagem.
        from . import dicas, rolagem
        dicas.instalar()
        rolagem.instalar()
        self._iniciar_leitura()
        self.coletar()

    # ---------- construção ----------
    def _lateral(self):
        self.lateral = lat = Lateral(self.icone_app, self.edicao + (" · Simulado" if self.modo_simulado else " · Windows"))
        lat.area_mudou.connect(lambda k: self.entrar_exploder() if k == "exp" else self.voltar_perifericos())
        self.troca = lat.troca.botoes["exp"]
        self._estrutura = None
        self.trilha = lat.trilhas["per"]
        exp = lat.trilhas["exp"]
        for secao, paginas in NAV_EXPLODER:
            exp.rotulo(secao)
            for pagina, texto, simbolo in paginas:
                exp.item(Item(pagina, texto, simbolo, lambda *_, p=pagina: self.pagina_exploder(p)))
        self.b_atualizar = lat.rodape("atualizacoes", "Atualizações", lambda: self.atualizador.consultar(), True, "cai")
        self.b_ajuda = lat.rodape("info", "Ajuda", self._menu_ajuda)
        self.b_conf = lat.rodape("ajustes", "Configurações", self.mostrar_config, efeito="volta")
        self.b_conf.setCheckable(True)

    def _menu_ajuda(self):
        menu = QMenu(self)
        menu.setToolTipsVisible(True)
        from .dicas import DICAS
        for texto, acao in (("Ajuda", self._ajuda), ("Novidades", self._novidades)):
            menu.addAction(texto, acao).setToolTip(DICAS[texto])
        menu.exec(self.b_ajuda.mapToGlobal(self.b_ajuda.rect().topLeft()))
        menu.deleteLater()

    def _novidades(self):
        QMessageBox.information(self, "Novidades",
            "O botão no topo da barra lateral alterna entre Perifferics e Exploder.\n\n"
            "Clique em um periférico para ver o resumo e abrir suas seções. Em Desempenho, arraste a régua ou digite o DPI "
            "e grave quando estiver pronto.\n\n"
            "Em Volume, escolha a saída do Windows. Em Jogos, salve o volume para aplicar depois.")

    def _ajuda(self):
        self.faixa.show()
        QMessageBox.information(self, "Harkness",
            "Conecte o receptor e mova o mouse. Clique no periférico para ver a bateria.\n\n"
            "O M719 usa o driver local do Harkness. Após a leitura, marque a permissão "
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

    # ---------- seleção na barra lateral ----------
    def _onde(self):
        """Chave do item da barra que corresponde à tela aberta."""
        pg = self.pilha.currentWidget()
        if pg is self.pagina_disp and pg is not None:
            return f"dev:{pg.info.id}/{pg.aba}" if f"dev:{pg.info.id}/{pg.aba}" in self.trilha.itens else "dev:"+pg.info.id
        if pg is self.pag_teclado:
            m = self.mapeamentos
            if m.tipo == "livro":
                return "livro"
            uid = f"dev:{m.caixas[m.tipo].currentData()}" if m.tipo in m.caixas else ""
            return uid if m.tipo == "teclado" and uid in self.trilha.itens else "mapa"
        if pg is self.extras.get("Espelhamento", (0, 0))[1]:
            return "espelho"
        return {id(self.home): "home", id(self.audio): "som", id(self.jogos): "jogos",
                id(self.teste): "teste", id(self.pag_controles): "controles"}.get(id(pg))

    def _selecao(self, *_):
        if not hasattr(self, "monitor"):
            return
        self.b_conf.setChecked(self.pilha.currentWidget() is self.config)
        self.trilha.marcar(self._onde())

    def estilo_troca(self):
        ativo = self.troca.isEnabled()
        self.troca.setToolTip("Exploder" if ativo else "Carregando…")

    def resizeEvent(self, e):
        super().resizeEvent(e)
        estreita = self.width() < 1000
        if estreita != self._estreita:
            self._estreita = estreita
            self.lateral.recolher(estreita, animar=False)

    def buscar(self):
        self.manual = True
        self._iniciar_leitura()
        self.coletar()

    def _iniciar_leitura(self):
        """A tela de espera só aparece se a leitura passar de meio segundo."""
        self._lendo_tudo = True
        self.limite_leitura.start()
        self.carregamento.iniciar("Procurando dispositivos", 1, 2)

    def _etapa_leitura(self):
        if not self._lendo_tudo or self._coletando:
            return
        faltam = [i for i in self.infos if i.id in self.monitor.lendo]
        if not faltam:
            return self._fim_leitura()
        self.carregamento.etapa("Lendo " + f"{faltam[0].marca} {faltam[0].nome}".strip(), 2, 2)

    def _fim_leitura(self):
        self._lendo_tudo = False
        self.limite_leitura.stop()
        self.carregamento.terminar()

    def _aviso_gamer(self, texto):
        if not self.notificacoes.permitido("25a7:fa70"):
            return
        self.aviso(texto, erro=True)
        from .notificacoes import popup_harkness
        popup_harkness(self, "25a7:fa70", "Modo Gamer · Teclado desconectado", texto)

    def abertura(self):
        """Som de carregamento e a luz que atravessa o arco. O main chama uma vez, ao abrir o programa."""
        self.fundo.luzes.abrir()
        self.notificacoes.sons.abertura()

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
    def criar_exploder(self):
        if self.exploder is None:
            from .exploder import Exploder
            self.exploder=Exploder(self.modo_simulado)
            self.ambientes.addWidget(self.exploder)
            self.exploder.voltar.connect(self.voltar_perifericos)
            self.exploder.pagina_mudou.connect(self.lateral.trilhas["exp"].marcar)
            self.exploder.pronto.connect(self.exploder_preparado)
            self.exploder.indisponivel.connect(self.exibir_exploder)
            self.exploder.terminou.connect(self.sair)
            if not self.modo_simulado:
                self.exploder.rgb.connect(lambda ativo:setattr(self.backend,"rgb_exploder",ativo))
    def preparar_exploder(self):
        if self.exploder and not self.exploder.ativo and self.isVisible():
            self.exploder.resize(self.ambientes.size())
            self.exploder.iniciar()

    def exploder_preparado(self):
        if not self.troca.isEnabled():
            self.exibir_exploder()

    def entrar_exploder(self):
        """Sem administrador, a pessoa escolhe antes. A resposta vale até o Harkness fechar."""
        from . import administrador
        self.pergunta_admin = None
        if self.modo_simulado or self.sem_admin or administrador.elevacao.elevado():
            self.abrir_exploder()
            return
        self.pergunta_admin = d = administrador.Pergunta(self)
        d.entrar.connect(self._entrar_sem_admin)
        d.rejected.connect(self.voltar_perifericos)
        d.open()

    def _entrar_sem_admin(self):
        self.sem_admin = True
        self.abrir_exploder()

    def abrir_exploder(self):
        self.preparacao.stop()
        self.lateral.definir_area("exp")
        if self.exploder is None:
            self.criar_exploder()
        if self.exploder.ativo:
            self.exibir_exploder()
            return
        self.troca.setEnabled(False)
        self.estilo_troca()
        self.carregamento.iniciar("Abrindo o Exploder")
        self.exploder.resize(self.ambientes.size())
        self.exploder.iniciar()

    def _emoldurar(self, sim):
        """O painel nativo vai de ponta a ponta: a moldura arredondada só vale para as telas do Qt."""
        self.area.setObjectName("area" if sim else "transparente")
        self.area.style().unpolish(self.area)
        self.area.style().polish(self.area)
        self.moldura.setContentsMargins(*[10*sim]*4)
        self.corpo_area.setContentsMargins(*[1*sim]*4)

    def exibir_exploder(self):
        if self.troca.isEnabled() and not self.exploder.ativo:
            return
        if not self.troca.isEnabled():
            self.troca.setEnabled(True)
            self.estilo_troca()
        if self.ambientes.currentIndex()==0:
            self.carregamento.terminar()
            self._titulo_anterior=self.windowTitle()
            self.setWindowTitle("Harkness | Exploder")
            self._emoldurar(False)
            self.ambientes.setCurrentWidget(self.exploder)
            self.lateral.trilhas["exp"].marcar(self.exploder.pagina)

    def pagina_exploder(self, pagina):
        """Quase todas as páginas são do painel nativo. Armazenamento é uma tela do próprio Harkness."""
        if pagina == "armazenamento":
            if self.armazenamento is None:
                from .armazenamento import Armazenamento
                self.disco = Armazenamento(self)
                self.armazenamento = pagina_rolavel(self.disco)
                self.ambientes.addWidget(self.armazenamento)
            self._emoldurar(True)
            self.ambientes.setCurrentWidget(self.armazenamento)
            self.lateral.trilhas["exp"].marcar(pagina)
        elif self.exploder:
            if self.ambientes.currentWidget() is not self.exploder:
                self._emoldurar(False)
                self.ambientes.setCurrentWidget(self.exploder)
            self.exploder.navegar(pagina)

    def voltar_perifericos(self):
        self.lateral.definir_area("per")
        if not self.troca.isEnabled():
            # Desistiu enquanto abria: o painel termina de carregar em segundo plano.
            self.troca.setEnabled(True)
            self.estilo_troca()
            self.carregamento.terminar()
        if self.ambientes.currentIndex():
            self.ambientes.setCurrentIndex(0)
            self._emoldurar(True)
            self.setWindowTitle(self._titulo_anterior)

    def abrir_extra(self,nome):
        if nome!="Espelhamento":
            return
        if nome not in self.extras:
            from .espelhamento import Espelhamento as Tela
            tela = Tela(self)
            tela.setProperty("central", True)
            area = pagina_rolavel(tela, self.pilha)
            self.extras[nome] = tela,area
            self.pilha.addWidget(area)
        self.pilha.setCurrentWidget(self.extras[nome][1])

    def mostrar_home(self):
        self.pilha.setCurrentWidget(self.home)

    def mostrar_config(self):
        self.compartilhar.atualizar()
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
            pg.abrir("audio")
            if uid:
                self.som.selecionar(uid)
            return
        self.mover_audio(self.pa_audio)
        self.abas_audio.botoes["audio"].click()
        self.pilha.setCurrentWidget(self.audio)
        if uid:
            self.som.selecionar(uid)

    def abrir_mapa(self, tipo, id=None):
        self.mapeamentos.abrir(tipo,id)
        self.pilha.setCurrentWidget(self.pag_teclado)
        self._selecao()
        self.pag_teclado.verticalScrollBar().setValue(0)

    def abrir_slot(self,indice):
        self.abrir_controles()
        for i in range(self.controles.lista.count()):
            if self.controles.lista.itemData(i)[1]==indice:
                self.controles.lista.setCurrentIndex(i)
                break

    def abrir_controles(self):
        self.pilha.setCurrentWidget(self.pag_controles)

    def definir_avisos(self, ligado):
        """Um só interruptor para o aplicativo inteiro, onde quer que ele apareça."""
        self.avisos_ligados = ligado
        self.salvar_config()
        self.pagina_config.chave.definir(ligado)
        if self.pagina_disp:
            self.pagina_disp.ch_aviso.definir(ligado)
            self.pagina_disp._dizer_aviso()

    def abrir_secao(self, id, aba):
        if id in self.estados:
            self.mostrar_dispositivo(id)
            self.pagina_disp.abrir(aba)

    def abrir_periferico(self, id):
        info = next((i for i in self.infos if i.id == id), None)
        if not info:
            return
        if info.tipo == "controle":
            self.abrir_controles()
            for i in range(self.controles.lista.count()):
                _,pid,path,virtual = self.controles.lista.itemData(i)
                if (pid,virtual)==(info.pid,info.virtual) if info.vid==0x054c else path is None:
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

    def mostrar_dispositivo(self, id, aba="geral"):
        info = next((i for i in self.infos if i.id == id), None)
        if not info or id not in self.estados:
            return
        pg = self.paginas_disp.pop(id, None)
        if pg and pg.info.tipo != info.tipo:
            self._descartar_pagina(pg)
            pg = None
        if self.pagina_disp and pg is not self.pagina_disp:
            self.mover_audio(self.pa_audio)
        if pg is None:
            pg = PaginaDispositivo(info, self.estados[id], self)
            self.pilha.addWidget(pg)
            pg.mudou.connect(self._selecao)
        else:
            if pg is not self.pagina_disp:
                pg.voltar(info)
            pg.atualizar(self.estados[id])
        self.pagina_disp = self.paginas_disp[id] = pg
        pg.abrir(aba)
        self.pilha.setCurrentWidget(pg)
        for i, velha in list(self.paginas_disp.items())[:-1]:
            if i not in self.estados or len(self.paginas_disp) > 4:
                self._descartar_pagina(self.paginas_disp.pop(i))

    def _descartar_pagina(self, pg):
        if pg is self.pagina_disp:
            self.mover_audio(self.pa_audio)
            self.pagina_disp = None
        guardar_vista(pg)
        self.pilha.removeWidget(pg)
        pg.deleteLater()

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
            if msg.message == 0x312 and self.microfone.virtual:  # WM_HOTKEY
                self.microfone.virtual.tecla_apertada(msg.wParam)
            if msg.message == movimento.WM_SETTINGCHANGE:
                movimento.reler_windows()
            if msg.message == 0x219 and msg.wParam in (7,0x8000,0x8004):
                self.geracao_usb += 1
                self.mudanca_usb.start(65)
        return super().nativeEvent(tipo, mensagem)

    def _som_mudou(self):
        if hasattr(self, "mudanca_usb"):
            self.mudanca_usb.start(75)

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
            if self.modo_simulado:
                self._fim_leitura()
            if not self.modo_simulado:
                self._perfis_conectados()
                self.monitor.pulso(forcar or self._lendo_tudo)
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
                self._etapa_leitura()

        def falhou():
            self._coletando = False
            self._fim_leitura()

        self.executar(tarefa,receber,ao_falhar=falhou)

    def reler_perfis(self):
        """Depois de limpar a biblioteca: aplica o que acabou de ser baixado, ou nada."""
        self._consulta_perfis = None
        self._perfis_conectados()
        self.mapeamentos.catalogo.medir()

    def reidentificar(self):
        self._assinatura = None
        self.geracao_usb += 1
        self._atualizar_usb()

    def _perfis_conectados(self):
        from periferic.compatibilidade import detectar, somar
        from .imagens import fotos
        catalogo = self.catalogo_perfis
        alvos = detectar(self.infos, self.backend._rotas)
        chave = (self.geracao_usb, alvos, {i.id: i.rota_atual for i in self.infos})
        if chave == self._consulta_perfis and time.monotonic() < self._verificar_perfis:
            return
        if chave != self._consulta_perfis:
            fotos().definir_perfis({})
        self._consulta_perfis = chave
        self._verificar_perfis = time.monotonic() + 300
        if not alvos:
            return

        def atual():
            return (not catalogo.encerrado and chave is self._consulta_perfis
                    and chave[0] == self.geracao_usb)

        def trazer(online):
            return catalogo.resolver(alvos, online=online), somar(catalogo)

        def aplicar(resultado):
            fichas, novos = resultado
            if atual():
                fotos().definir_perfis(fichas)
                self.backend.definir_fichas(fichas)
            if novos:  # O índice trouxe aparelhos que o app não conhecia: identifica os conectados de novo.
                self.reidentificar()

        def atualizar(locais):
            if atual():
                aplicar(locais)
                self.executar(lambda: trazer(True), aplicar)

        self.executar(lambda: trazer(False), atualizar)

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
        self.microfone.mostrar_aparelho()

        if not self.modo_simulado:
            self._alertas()

    def _dispositivos_lateral(self):
        """[(tipo, título, [(chave, texto, símbolo, extra, dica, ação, info ou None)])]"""
        from periferic.conexoes import normalizar_container
        from .imagens import fotos
        grupos = []
        for tipo, titulo in [("mouse","Mouses"), ("teclado","Teclados"), ("headset","Headsets"),
                             ("microfone","Microfones"), ("controle","Controles"), ("outro","Outros")]:
            itens = [i for i in self.infos if i.tipo == tipo]
            linhas = []
            entradas, extras, slots = [], [], []
            if tipo == "headset":
                usados = {self.saida_headset(i) for i in itens}
                caixas = {normalizar_container(c) for i in itens for c in (i.container_id, *i.outros)} - {""}
                extras = [s for s in self.som.saidas if s.headset and s.id not in usados
                          and normalizar_container(s.container_id) not in caixas]
            elif tipo == "controle" and not any(i.vid==0x045e for i in itens):
                slots = self.slots_xinput
            elif tipo == "microfone":
                usados = {self.entrada_microfone(i) for i in itens}
                integrados = {self.microfone_headset(self.saida_headset(i)) for i in self.infos
                              if i.tipo=="headset" and i.id in self.estados} - {None}
                itens = [i for i in itens if self.entrada_microfone(i) not in integrados]
                usados.update(integrados)
                # O microfone das outras conexões do headset é o mesmo microfone.
                caixas = {normalizar_container(c) for i in self.infos if i.tipo == "headset" for c in i.outros}
                usados.update(m.id.encode() for m in self.microfone.fisicas
                              if normalizar_container(m.container_id) in caixas - {""})
                entradas = [m for m in self.microfone.entradas if bytes(m.id()) not in usados]
            for i in itens:
                e = self.estados.get(i.id)
                nome = f"{i.marca} {i.nome}".strip()
                extra = f"{e.bateria_percent}%" if e and e.online and e.bateria_percent is not None else ""
                situacao = ("Carregando" if e.bateria_estado == EstadoBateria.CARREGANDO else "") if e and e.online else (
                    "Remapear teclas" if tipo == "teclado" else "Sem leitura" if i.suportado else "Somente identificação")
                dica = "\n".join([nome, NOME_CONEXAO[i.conexao], *([situacao] if situacao else []), *(e.avisos if e else [])])
                linhas.append(("dev:"+i.id, i.nome or nome, tipo, extra, dica, lambda uid=i.id: self._clique(uid), i))
            for m in entradas:
                uid = bytes(m.id())
                linhas.append(("mic:"+uid.hex(), m.description(), "microfone", "", m.description(),
                               lambda uid=uid: self.abrir_microfone(uid), None))
            for nome, indice, *_ in slots:
                linhas.append((f"slot:{indice}", nome, "controle", "", nome, lambda n=indice: self.abrir_slot(n), None))
            for s in extras:
                foto, _ = fotos().carregar(s.id, s.nome, "headset")
                linhas.append(("saida:"+s.id, s.nome, "headset", "", s.nome, lambda uid=s.id: self.abrir_som(uid),
                               None if foto.isNull() else SimpleNamespace(id=s.id, tipo="headset", marca="", nome=s.nome)))
            grupos.append((tipo, titulo, linhas))
        return grupos

    def _refazer_lateral(self):
        """Só recria a lista quando a estrutura muda; carga e avisos entram no item existente."""
        grupos = self._dispositivos_lateral()
        paginas = {i.id: abas_do(i) for i in self.infos if i.id in self.estados and i.tipo in ("mouse", "headset")}
        estrutura = (self.categorizar, tuple((t, tuple((l[0], l[1], l[0][4:] in paginas) for l in linhas)) for t, _, linhas in grupos))
        t = self.trilha
        if estrutura == self._estrutura:
            for _, _, linhas in grupos:
                for chave, _, _, extra, dica, *_ in linhas:
                    item = t.itens[chave]
                    if (item.extra, item.toolTip()) != (extra, dica):
                        item.extra = extra
                        item.setToolTip(dica)
                        item.update()
            return self._selecao()
        self._estrutura = estrutura
        self.grupos = {tipo: len(linhas) for tipo, _, linhas in grupos}
        self.disp = {}
        abertos = {g.item.chave for g in t.grupos if g.aberto}
        t.limpar()
        t.item(Item("home", "Início", "geral", self.mostrar_home, dica="Todos os periféricos conectados"))
        if any(linhas for _, _, linhas in grupos) and not self.categorizar:
            t.rotulo("Periféricos")
        for tipo, titulo, linhas in grupos:
            if not linhas:
                continue
            cab = None
            if self.categorizar:
                aberto = self._cfg.value("categorias/"+tipo, True, type=bool)
                cab = t.rotulo(titulo, aberto)
                if not self.modo_simulado:
                    cab.mudou.connect(lambda valor, chave=tipo: self._cfg.setValue("categorias/"+chave, valor))
            for chave, texto, simbolo, extra, dica, acao, info in linhas:
                produto = Produto(info.id, mini=True, tipo=info.tipo, nome=f"{info.marca} {info.nome}".strip()) if info else None
                item = Item(chave, texto, simbolo, acao, produto, extra, dica)
                uid = chave[4:]
                if chave.startswith("dev:") and uid in paginas:
                    filhos = [Item(f"{chave}/{k}", nome, acao=lambda u=uid, a=k: self.mostrar_dispositivo(u, a), sub=True)
                              for k, nome in paginas[uid]]
                    w = self.disp[uid] = t.grupo(item, filhos, chave in abertos)
                else:
                    w = t.item(item)
                if cab:
                    cab.ligar(w)
        t.rotulo("Ferramentas")
        for chave, texto, simbolo, acao in (
                ("som", "Volume e microfone", "volume", self.abrir_som),
                ("mapa", "Mapeamentos", "teclado", lambda: self.abrir_mapa("teclado" if self.mapeamentos.tipo == "livro" else self.mapeamentos.tipo)),
                ("controles", "Controles", "controle", self.abrir_controles),
                ("jogos", "Jogos e apps", "apps", lambda: self.pilha.setCurrentWidget(self.jogos)),
                ("espelho", "Espelhamento", "espelho", lambda: self.abrir_extra("Espelhamento")),
                ("teste", "Teste de hardware", "pulso", lambda: self.pilha.setCurrentWidget(self.teste)),
                ("livro", "Compatibilidade", "livro", lambda: self.abrir_mapa("livro"))):
            t.item(Item(chave, texto, simbolo, acao))
        t.compactar(self.lateral.compacta)
        self.preferencias.traduzir()
        self._selecao()

    def _clique(self, uid):
        """Primeiro clique abre o resumo; com o periférico já em uso, recolhe ou abre as seções."""
        grupo = self.disp.get(uid)
        if not grupo:
            return self.abrir_periferico(uid)
        if self.lateral.compacta:
            return self._menu_secoes(uid, grupo)
        if self.pilha.currentWidget() is self.pagina_disp and self.pagina_disp and self.pagina_disp.info.id == uid:
            grupo.abrir(not grupo.aberto)
            self.trilha.acordar()
        else:
            self.mostrar_dispositivo(uid)

    def _menu_secoes(self, uid, grupo):
        """Com a barra recolhida, as seções do periférico aparecem ao lado do ícone."""
        antigo = getattr(self, "menu_secoes", None)
        if antigo:
            antigo.deleteLater()
        self.menu_secoes = menu = QMenu(self)
        for item in grupo.filhos:
            aba = item.chave.rpartition("/")[2]
            acao = menu.addAction(item.text(), lambda a=aba: self.mostrar_dispositivo(uid, a))
            acao.setCheckable(True)
            acao.setChecked(item.isChecked())
        menu.popup(grupo.item.mapToGlobal(grupo.item.rect().topRight()))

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
                from .notificacoes import popup_harkness
                popup_harkness(self, id, "Bateria baixa", nomes.get(id,id), p)
            elif p > limite + 5 or e.bateria_estado == EstadoBateria.CARREGANDO:
                self._avisados.discard(id)

    def aviso(self, texto, erro=False):
        if erro and hasattr(self,"preferencias") and self.notificacoes.permitido(self.monitor.id):
            self.preferencias.tocar(5)
        self.principal.aviso.mostrar(texto, "erro" if erro else "info")

    def feito(self, texto=None, onde=None):
        """Uma função foi aplicada: som curto, luz na borda do painel usado e, se houver texto, aviso."""
        if texto:
            self.principal.aviso.mostrar(texto, "certo")
        Brilho.passar(painel_em_uso(onde))
        self.notificacoes.sons.aplicado()

    def salvar_config(self):
        if self.modo_simulado:
            return
        self._cfg.setValue("limite", self.limite)
        self._cfg.setValue("avisos", self.avisos_ligados)

    # ---------- ciclo de vida ----------
    def changeEvent(self, e):
        from PySide6.QtCore import QEvent
        super().changeEvent(e)
        if e.type() == QEvent.ActivationChange and self.isActiveWindow() and reler():
            self.update()
            for w in self.findChildren(QWidget):
                w.update()
        if e.type() == QEvent.WindowStateChange:
            espelho = getattr(self,"extras",{}).get("Espelhamento")
            if espelho:
                QTimer.singleShot(0, espelho[0].sincronizar_previa)

    def closeEvent(self, e):
        if self._encerrada:  # O Qt fecha as janelas ao sair; recusar aqui repetiria o encerramento.
            return e.accept()
        e.ignore()
        fechamento.fechar(self)

    def _sessao_terminando(self, _=None):
        self.fim_sessao = time.monotonic()+30

    def sair(self):
        self.preparacao.stop()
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
        if self.exploder and not self.exploder.encerrar():
            return
        if self.armazenamento:
            self.disco.motor.fechar()
        self.monitor_bandeja.parar()
        self.bandeja.hide()
        self.atualizador.parar()
        self.microfone.encerrar()
        self.controles.revisao.stop()
        self.controles.parar()
        self.mapeamentos.mouse.parar()
        self.teclado.parar()
        self.mudanca_usb.stop()
        self.timer.stop()
        self.monitor.relogio.stop()
        self.monitor.agrupar.stop()
        self.sinal_dpi.stop()
        if self.catalogo_perfis:
            self.catalogo_perfis.encerrado = True
        self.pool.waitForDone(2000)
        self.backend.fechar()
        self._encerrada = True
        QApplication.quit()
