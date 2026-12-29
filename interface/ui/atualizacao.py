"""Central de atualizações e seleção de canal."""
import os
import re
import subprocess
import time
from datetime import datetime

from PySide6.QtCore import QObject, Qt, QTimer, Signal, Slot
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget

from periferic.atualizacao import edicao, instalar, verificar
from periferic.instalacao import recusada
from .halo import BarraHalo, JanelaHalo, Marca, Miolo
from .icones import BotaoIcone, icone
from .widgets import rotulo


def destaques(notas, limite=5):
    """Tópicos das notas da versão, sem a marcação de Markdown."""
    linhas = [l.strip() for l in notas.splitlines() if l.strip()]
    topicos = [l[2:] for l in linhas if l[:2] in ("- ", "* ")] or [l for l in linhas if not l.startswith("#")]
    limpos = (re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", l).replace("**", "").replace("`", "").strip() for l in topicos)
    return [l if len(l) <= 110 else l[:109].rstrip()+"…" for l in limpos if l][:limite]


class Atualizacao(QObject):
    progresso = Signal(str, int)

    def __init__(self, janela):
        super().__init__(janela)
        self.janela = janela
        self.ocupado = self.instalando = False
        self.pacote = self.exe = None
        self.cfg = getattr(janela,"_cfg",None) if not getattr(janela,"modo_simulado",False) else None
        self.chave = "atualizacao/" + ("preview/" if edicao()=="Preview" else "publica/")
        self.caixa = JanelaHalo(janela, "Atualizações do Harkness")
        self.caixa.finished.connect(lambda *_: self.giro.ocupar(False))
        v = self.caixa.v
        v.setSpacing(16)
        cab = QHBoxLayout()
        cab.addSpacing(34)
        cab.addStretch()
        cab.addWidget(Marca(getattr(janela,"icone_app",QIcon())))
        cab.addStretch()
        x = BotaoIcone("", "fechar", "fecharHalo", acao=self.caixa.close, tam=16)
        x.setAccessibleName("Fechar")
        x.setFixedSize(34, 34)
        cab.addWidget(x, 0, Qt.AlignTop)
        v.addLayout(cab)
        self.titulo = rotulo("Atualizações", "tituloPainel", True)
        self.sub = rotulo("", "meta", True)
        nomes = QVBoxLayout()
        nomes.setSpacing(4)
        for w in (self.titulo, self.sub):
            w.setAlignment(Qt.AlignCenter)
            nomes.addWidget(w)
        v.addLayout(nomes)

        miolo = Miolo()
        v.addWidget(miolo)
        self.novidades = rotulo("Novidades", "h2")
        miolo.lay.addWidget(self.novidades)
        self.lista = rotulo("", "texto", True)
        self.lista.setTextFormat(Qt.PlainText)
        miolo.lay.addWidget(self.lista)
        self.linha = QWidget(objectName="transparente")
        h = QHBoxLayout(self.linha)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(8)
        self.giro = BotaoIcone("", "girar", "redondo")
        self.giro.setFixedSize(24, 24)
        self.giro.setFocusPolicy(Qt.NoFocus)
        self.giro.setAttribute(Qt.WA_TransparentForMouseEvents)
        h.addWidget(self.giro, 0, Qt.AlignTop)
        self.texto = rotulo("", "valor", True)
        self.texto.setTextFormat(Qt.PlainText)
        h.addWidget(self.texto, 1)
        self.porcento = rotulo("", "valor")
        h.addWidget(self.porcento, 0, Qt.AlignTop)
        miolo.lay.addWidget(self.linha)
        self.barra = BarraHalo()
        self.barra.setRange(0, 100)
        miolo.lay.addWidget(self.barra)
        self.detalhe = rotulo("", "meta", True)
        miolo.lay.addWidget(self.detalhe)

        fim = QHBoxLayout()
        fim.setSpacing(10)
        self.fechar = QPushButton("Fechar", objectName="btn")
        self.fechar.clicked.connect(self.adiar)
        self.acao = BotaoIcone("Atualizar agora", "atualizacoes", "primario", "cai", self.confirmar)
        self.acao.hide()
        fim.addWidget(self.fechar, 1)
        fim.addWidget(self.acao, 1)
        v.addLayout(fim)

        self.mostrar_opcoes = QPushButton("Canal, histórico e biblioteca", objectName="ligacao", checkable=True)
        self.mostrar_opcoes.setCursor(Qt.PointingHandCursor)
        self.mostrar_opcoes.setIcon(icone("baixo", 16))
        v.addWidget(self.mostrar_opcoes, 0, Qt.AlignHCenter)
        self.opcoes = QWidget(objectName="transparente")
        self.opcoes.hide()
        self.mostrar_opcoes.toggled.connect(self.opcoes.setVisible)
        v.addWidget(self.opcoes)
        v = QVBoxLayout(self.opcoes)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(10)
        self.beta = QCheckBox("Participar do programa Beta")
        padrao = edicao().startswith("Beta")
        self.beta.setChecked(self.cfg.value(self.chave+"beta",padrao,type=bool) if self.cfg else padrao)
        self.beta.setToolTip("Receba antecipadamente atualizações, correções de bugs, patches de compatibilidade, melhorias de desempenho e novas funcionalidades antes do lançamento oficial. As versões Beta podem apresentar instabilidades e recursos em desenvolvimento. Você poderá retornar ao canal estável a qualquer momento.")
        self.resumo = rotulo("","meta",True)
        v.addWidget(self.resumo)
        v.addWidget(self.beta)
        v.addWidget(rotulo("O canal muda após a instalação. Versões Beta recebem correções antecipadas e podem apresentar instabilidades.",wrap=True))
        self.beta.toggled.connect(self.mudar)
        self.buscar = BotaoIcone("Buscar atualizações", "girar", "btn", "volta", self.consultar)
        self.buscar.setToolTip("Consulta as versões publicadas no canal selecionado.")
        self.historico = QPlainTextEdit(readOnly=True)
        self.historico.setFixedHeight(158)
        self.historico.hide()
        notas = QPushButton("Histórico de versões",checkable=True,objectName="btn")
        notas.setToolTip("Mostra as notas publicadas nas versões deste canal.")
        notas.toggled.connect(self.historico.setVisible)
        h = QHBoxLayout()
        h.addWidget(self.buscar, 1)
        h.addWidget(notas, 1)
        v.addLayout(h)
        v.addWidget(self.historico)
        self.consulta_id = 0
        self.prazo = QTimer(self,singleShot=True,interval=265000)
        self.prazo.timeout.connect(self.expirar)
        self.notas = []
        self.ultima = self.cfg.value(self.chave+"ultima","") if self.cfg else ""
        self.atualizar_resumo()
        self.base_ocupada = False
        h = QHBoxLayout()
        self.base_buscar = QPushButton("Atualizar biblioteca", objectName="btn")
        self.base_voltar = QPushButton("Restaurar biblioteca", objectName="btn")
        self.base_buscar.clicked.connect(lambda: self.biblioteca())
        self.base_voltar.clicked.connect(lambda: self.biblioteca(voltar=True))
        for b in (self.base_buscar, self.base_voltar):
            b.setEnabled(not getattr(janela,"modo_simulado",False))
            h.addWidget(b, 1)
        v.addLayout(h)
        self.base_status = rotulo("A HarknessHIDLib tem os dados de todos os modelos. Fichas, imagens e modelos 3D só são baixados dos aparelhos que você conecta.", "meta", True)
        self.base_status.setTextFormat(Qt.PlainText)
        v.addWidget(self.base_status)
        self._mostrar_novidades()
        self.progresso.connect(self.andamento)
        self.automatica = edicao()!="Preview" and not getattr(janela, "modo_simulado", False)
        self.informacao = ("Verificação automática a cada 30 minutos." if self.automatica
                           else "Verificação manual nesta edição.")
        self.silenciosa = False
        self.lembrar = self.cfg.value(self.chave+"lembrar",0.,type=float) if self.cfg else 0.
        self.avisada = self.cfg.value(self.chave+"aviso","") if self.cfg else ""
        self.inicio = QTimer(self)
        self.inicio.setSingleShot(True)
        self.periodica = QTimer(self)
        for timer in (self.inicio, self.periodica):
            timer.timeout.connect(self.verificar_em_segundo_plano)
        if self.automatica:
            self.inicio.start(1500)
            self.periodica.start(30 * 60 * 1000)

    def atualizar_resumo(self):
        self.canal = "beta" if self.beta.isChecked() else "estavel"
        nome = "Beta" if self.beta.isChecked() else "Estável"
        self.resumo.setText(f"Canal {nome}. " + (f"Última consulta em {self.ultima}." if self.ultima else "Ainda sem consulta."))
        self.sub.setText(f"Você usa a versão {edicao()}")
        for w in (self.beta,self.buscar):
            w.setEnabled(not self.ocupado and not self.exe)

    def _mostrar_novidades(self, pacote=None):
        itens = destaques(pacote.notas) if pacote else []
        self.lista.setText("\n".join("•  "+i for i in itens) or "Correções e melhorias. O histórico tem os detalhes.")
        for w in (self.novidades, self.lista):
            w.setVisible(bool(pacote))

    def adiar(self):
        """Lembrar mais tarde vale por um dia, inclusive depois de reiniciar."""
        if self.pacote and not self.exe and not self.instalando:
            self._agendar()
        self.caixa.hide()

    def _agendar(self):
        self.lembrar = time.time()+86400
        if self.cfg:
            self.cfg.setValue(self.chave+"lembrar", self.lembrar)

    def mudar(self,ativo):
        if self.cfg:
            self.cfg.setValue(self.chave+"beta",ativo)
        self.atualizar_resumo()
        self.consultar()

    def iniciar_consulta(self):
        self.atualizar_resumo()
        self.notas = []
        canal, notas = self.canal, self.notas
        self.consulta_id+=1
        numero=self.consulta_id
        self.prazo.start()
        self.janela.executar(lambda: verificar(canal,notas),
            lambda dados:self.resultado(dados) if numero==self.consulta_id else None,
            lambda:self.falha() if numero==self.consulta_id else None)

    def expirar(self):
        self.consulta_id+=1
        self.falha("Tempo limite da consulta atingido. Verifique sua conexão.")

    def biblioteca(self, voltar=False):
        from periferic.compatibilidade import somar
        from .dados_biblioteca import situacao
        if self.base_ocupada or self.instalando or getattr(self.janela,"modo_simulado",False):
            return
        catalogo = self.janela.catalogo_perfis
        self.base_ocupada = True
        self.base_status.setText("Verificando a HarknessHIDLib…")
        self.base_buscar.setEnabled(False)
        self.base_voltar.setEnabled(False)
        def tarefa():
            try:
                if voltar:
                    msg = f"HarknessHIDLib restaurada para a versão {catalogo.restaurar()}. Ela fica assim até você clicar em Atualizar biblioteca."
                else:
                    r = catalogo.comparar()
                    msg = "HarknessHIDLib. " + situacao(r).split("\n")[0]
                    if r is None:
                        return msg, False
                somar(catalogo)
                return msg, True
            except Exception as exc:
                return f"HarknessHIDLib mantida. {exc}", False
        def pronto(resultado):
            self.base_ocupada = False
            self.base_buscar.setEnabled(True)
            self.base_voltar.setEnabled(True)
            msg, mudou = resultado
            self.base_status.setText(msg)
            if mudou:
                from .imagens import ilustracao
                ilustracao.cache_clear()
                self.janela.reler_perfis()
                self.janela.reidentificar()
                self.janela._cfg.setValue("base/pausada",voltar)
        self.janela.executar(tarefa,pronto)

    def parar(self):
        self.inicio.stop()
        self.periodica.stop()
        self.prazo.stop()
        self.consulta_id+=1

    def verificar_em_segundo_plano(self):
        if not self.automatica or self.ocupado or self.exe or self.caixa.isVisible():
            return
        self.silenciosa = self.ocupado = True
        if hasattr(self.janela,"_cfg"):
            cfg = self.janela._cfg
            if not cfg.value("base/pausada",False,type=bool) and time.time()-cfg.value("base/ultima",0,type=float)>86400:
                cfg.setValue("base/ultima",time.time())
                self.biblioteca()
        self.iniciar_consulta()

    def mostrar(self):
        self.caixa.show()
        self.caixa.raise_()
        self.caixa.activateWindow()
        self.giro.ocupar(self.ocupado)

    def consultar(self):
        self.inicio.stop()
        if self.silenciosa:
            self.silenciosa = False
            self.andamento("Consultando o GitHub…", -1)
        if not self.ocupado and not self.exe:
            self.ocupado = True
            self.pacote = None
            self.andamento("Verificando se há uma nova versão…", -1)
            self.iniciar_consulta()
        self.mostrar()

    @Slot(str, int)
    def andamento(self, texto, percentual):
        if percentual >= 0:
            texto = texto.replace(f" · {percentual}%", "").replace(" · ", ", ")
        self.texto.setText(texto)
        self.porcento.setText(f"{percentual}%" if percentual >= 0 else "")
        self.linha.show()
        self._mostrar_novidades()
        self.titulo.setText(f"Harkness {self._nome(self.pacote)}" if self.pacote else "Atualizações")
        if self.instalando and self.pacote:
            self.sub.setText(f"{self.pacote.tamanho/1048576:.0f} MB" if self.pacote.tamanho > 1048576 else "")
        if not self.exe:
            self.giro.trocar("girar")
            if not self.giro.trabalhando:
                self.giro.ocupar(True)
        self.barra.show()
        self.barra.setRange(0, 0 if percentual < 0 else 100)
        if percentual >= 0:
            self.barra.setValue(percentual)
        self.acao.hide()
        self.fechar.setText("Ocultar")
        self.detalhe.setText("Você pode continuar usando o aplicativo." if self.instalando
                             else self.informacao)

    @Slot(object)
    def resultado(self, dados):
        self.prazo.stop()
        pacote, mensagem = dados
        automatica = self.silenciosa
        self.ocupado = self.silenciosa = False
        self.ultima = datetime.now().strftime("%d/%m/%Y %H:%M")
        if self.cfg:
            self.cfg.setValue(self.chave+"ultima",self.ultima)
        self.atualizar_resumo()
        self.historico.setPlainText("\n\n".join(self.notas) or "Nenhuma nota disponível para esta consulta.")
        aviso = self.canal + "/" + pacote.versao if pacote else ""
        self.giro.ocupar(False)
        if automatica and (not pacote or pacote.versao == recusada() or aviso == self.avisada and time.time() < self.lembrar):
            return
        self.pacote = pacote
        if pacote:
            self.avisada = aviso
            if self.cfg:
                self.cfg.setValue(self.chave+"aviso",aviso)
            self._agendar()
        self.barra.hide()
        self.texto.setText(mensagem)
        self.porcento.clear()
        self.giro.trocar("info")
        self.linha.setVisible(not pacote)
        self._mostrar_novidades(pacote)
        self.titulo.setText(f"Harkness {self._nome(pacote)}" if pacote else "Atualizações")
        self.acao.trocar("atualizacoes")
        self.acao.setText("Atualizar agora")
        self.acao.setToolTip("Instala a versão oferecida. Depois, escolha quando reiniciar.")
        self.acao.setVisible(bool(self.pacote))
        self.fechar.setText("Lembrar mais tarde" if self.pacote else "Fechar")
        self.fechar.setToolTip("Avisa de novo amanhã." if self.pacote else "")
        self.detalhe.setText("O aplicativo só reiniciará com sua confirmação." + (mensagem.partition("\n")[2] and " "+mensagem.partition("\n")[2]) if self.pacote
                             else self.informacao)

        if automatica:
            if self.janela.isHidden() and hasattr(self.janela,"bandeja"):
                self.janela.bandeja.showMessage("Atualização disponível",mensagem)
            else:
                self.mostrar()

    def confirmar(self):
        if self.ocupado:
            return
        if self.exe:
            try:
                subprocess.Popen([str(self.exe), "--aguardar-reinicio"], cwd=str(self.exe.parent),
                                 env=dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1"))
            except OSError:
                self.detalhe.setText("Não foi possível abrir a nova versão. Tente novamente.")
                return
            self.caixa.hide()
            self.janela.sair()
        elif self.pacote:
            self.ocupado = self.instalando = True
            self.atualizar_resumo()
            self.andamento("Preparando download…", -1)
            self.janela.executar(self.tarefa, self.concluida)

    def tarefa(self):
        try:
            return instalar(self.pacote, self.progresso.emit), ""
        except Exception as erro:
            return None, str(erro)

    @Slot(object)
    def concluida(self, dados):
        self.exe, erro = dados
        self.ocupado = self.instalando = False
        self.atualizar_resumo()
        if not self.exe:
            self.falha(erro)
            return
        self.parar()
        self.andamento("Reinicie para começar a usar.", 100)
        self.giro.ocupar(False)
        self.giro.trocar("certo", tracar=True)
        self.titulo.setText("Atualização instalada")
        self.sub.setText("Harkness " + self._nome(self.pacote))
        self.porcento.clear()
        self.barra.hide()
        self.detalhe.clear()
        self.fechar.setToolTip("")
        self.acao.trocar("girar")
        self.acao.setToolTip("")
        self.acao.setText("Reiniciar agora")
        self.acao.show()
        self.fechar.setText("Mais tarde")
        self.mostrar()

    @staticmethod
    def _nome(pacote):
        return ("Beta " if pacote.canal == "beta" else "") + pacote.versao

    def falha(self, erro=""):
        self.prazo.stop()
        self.ocupado = False
        self.atualizar_resumo()
        if self.silenciosa:
            self.ocupado = self.silenciosa = False
            return
        self.ocupado = self.instalando = False
        self.barra.hide()
        self.giro.ocupar(False)
        self.giro.trocar("alerta")
        self.porcento.clear()
        self.linha.show()
        self._mostrar_novidades()
        self.atualizar_resumo()
        self.titulo.setText("Atualização interrompida")
        self.fechar.setToolTip("")
        self.acao.trocar("girar")
        self.texto.setText("Não foi possível concluir a atualização.")
        self.detalhe.setText(erro or "Verifique sua conexão e tente novamente.")
        self.fechar.setText("Fechar")
        self.acao.setToolTip("")
        self.acao.setText("Tentar novamente")
        self.acao.setVisible(bool(self.pacote))
        self.mostrar()
