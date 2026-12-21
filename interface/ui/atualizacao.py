"""Central de atualizações e seleção de canal."""
from datetime import datetime
from PySide6.QtWidgets import QCheckBox, QPlainTextEdit
import os
import subprocess
from PySide6.QtCore import QObject, Signal, Slot, Qt, QTimer
from PySide6.QtWidgets import QDialog, QHBoxLayout, QProgressBar, QPushButton, QVBoxLayout
from .widgets import rotulo
from periferic.atualizacao import verificar, instalar, edicao


class Atualizacao(QObject):
    progresso = Signal(str, int)

    def __init__(self, janela):
        super().__init__(janela)
        self.janela = janela
        self.ocupado = self.instalando = False
        self.pacote = self.exe = None
        self.caixa = QDialog(janela)
        self.caixa.setWindowTitle("Atualizações do OpenPeriferic")
        self.caixa.setMinimumWidth(510)
        v = QVBoxLayout(self.caixa)
        v.setContentsMargins(24, 22, 24, 22)
        v.setSpacing(15)
        v.addWidget(rotulo("Atualizações", "titulo"))
        self.cfg = getattr(janela,"_cfg",None) if not getattr(janela,"modo_simulado",False) else None
        self.chave = "atualizacao/" + ("preview/" if edicao()=="Preview" else "publica/")
        self.beta = QCheckBox("Participar do programa Beta")
        padrao = edicao().startswith("Beta")
        self.beta.setChecked(self.cfg.value(self.chave+"beta",padrao,type=bool) if self.cfg else padrao)
        self.beta.setToolTip("Receba antecipadamente atualizações, correções de bugs, patches de compatibilidade, melhorias de desempenho e novas funcionalidades antes do lançamento oficial. As versões Beta podem apresentar instabilidades e recursos em desenvolvimento. Você poderá retornar ao canal estável a qualquer momento.")
        self.resumo = rotulo("","valor",True)
        v.addWidget(self.resumo)
        v.addWidget(self.beta)
        v.addWidget(rotulo("O canal muda após a instalação. Versões Beta recebem correções antecipadas e podem apresentar instabilidades.",wrap=True))
        self.beta.toggled.connect(self.mudar)
        self.buscar = QPushButton("Buscar atualizações",objectName="btn")
        self.buscar.setToolTip("Consulta as versões publicadas no canal selecionado.")
        self.buscar.clicked.connect(self.consultar)
        self.historico = QPlainTextEdit(readOnly=True)
        self.historico.setMaximumHeight(158)
        self.historico.hide()
        notas = QPushButton("Histórico de versões",checkable=True,objectName="btn")
        notas.setToolTip("Mostra as notas publicadas nas versões deste canal.")
        notas.toggled.connect(self.historico.setVisible)
        h = QHBoxLayout()
        h.addWidget(self.buscar)
        h.addWidget(notas)
        v.addLayout(h)
        v.addWidget(self.historico)
        self.consulta_id = 0
        self.prazo = QTimer(self,singleShot=True,interval=265000)
        self.prazo.timeout.connect(self.expirar)
        self.notas = []
        self.ultima = self.cfg.value(self.chave+"ultima","—") if self.cfg else "—"
        self.atualizar_resumo()
        self.texto = rotulo("", "valor", True)
        self.texto.setTextFormat(Qt.PlainText)
        v.addWidget(self.texto)
        self.barra = QProgressBar()
        self.barra.setRange(0, 100)
        v.addWidget(self.barra)
        self.detalhe = rotulo("", "meta", True)
        v.addWidget(self.detalhe)
        linha = QHBoxLayout()
        linha.addStretch()
        self.fechar = QPushButton("Fechar", objectName="btn")
        self.fechar.clicked.connect(self.caixa.hide)
        self.acao = QPushButton("Instalar atualização",objectName="primario")
        self.acao.hide()
        self.acao.clicked.connect(self.confirmar)
        linha.addWidget(self.fechar)
        linha.addWidget(self.acao)
        v.addLayout(linha)
        self.base_ocupada = False
        opcoes = QHBoxLayout()
        self.base_buscar = QPushButton("Atualizar biblioteca")
        self.base_voltar = QPushButton("Restaurar biblioteca")
        self.base_buscar.clicked.connect(lambda: self.biblioteca())
        self.base_voltar.clicked.connect(lambda: self.biblioteca(voltar=True))
        for b in (self.base_buscar, self.base_voltar):
            b.setEnabled(not getattr(janela,"modo_simulado",False))
            opcoes.addWidget(b)
        v.addLayout(opcoes)
        self.base_status = rotulo("Modelos e imagens · atualização independente", "meta", True)
        self.base_status.setTextFormat(Qt.PlainText)
        v.addWidget(self.base_status)
        self.progresso.connect(self.andamento)
        self.automatica = edicao()!="Preview" and not getattr(janela, "modo_simulado", False)
        self.informacao = ("Verificação automática a cada 30 minutos." if self.automatica
                           else "Verificação manual nesta edição.")
        self.silenciosa = False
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
        self.resumo.setText(f"Instalada · {edicao()}     Canal · {nome}\nÚltima consulta · {self.ultima}")
        for w in (self.beta,self.buscar):
            w.setEnabled(not self.ocupado and not self.exe)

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
        from periferic import base
        if self.base_ocupada or self.instalando or getattr(self.janela,"modo_simulado",False):
            return
        self.base_ocupada = True
        self.base_status.setText("Verificando biblioteca…")
        self.base_buscar.setEnabled(False)
        self.base_voltar.setEnabled(False)
        def tarefa():
            try:
                antes = base.obter()["versao"]
                msg = base.reverter() if voltar else base.atualizar()
                return msg, antes != base.obter()["versao"]
            except Exception as exc:
                return f"Biblioteca mantida. {exc}", False
        def pronto(resultado):
            self.base_ocupada = False
            self.base_buscar.setEnabled(True)
            self.base_voltar.setEnabled(True)
            msg, mudou = resultado
            self.base_status.setText(msg)
            if mudou:
                from .imagens import ilustracao
                ilustracao.cache_clear()
                self.janela._assinatura = None
                self.janela.geracao_usb += 1
                self.janela._atualizar_usb()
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
            import time
            cfg = self.janela._cfg
            if not cfg.value("base/pausada",False,type=bool) and time.time()-cfg.value("base/ultima",0,type=float)>86400:
                cfg.setValue("base/ultima",time.time())
                self.biblioteca()
        self.iniciar_consulta()

    def mostrar(self):
        self.caixa.show()
        self.caixa.raise_()
        self.caixa.activateWindow()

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
        self.texto.setText(texto)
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
        if automatica and (not pacote or aviso == self.avisada):
            return
        self.pacote = pacote
        if pacote:
            self.avisada = aviso
            if self.cfg:
                self.cfg.setValue(self.chave+"aviso",aviso)
        self.barra.hide()
        self.texto.setText(mensagem)
        self.acao.setText("Instalar atualização")
        self.acao.setToolTip("Instala a versão oferecida. Depois, escolha quando reiniciar.")
        self.acao.setVisible(bool(self.pacote))
        self.fechar.setText("Mais tarde" if self.pacote else "Fechar")
        self.detalhe.setText("O aplicativo só reiniciará com sua confirmação." if self.pacote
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
        self.andamento("Versão " + self.pacote.versao + " instalada com sucesso.", 100)
        self.detalhe.setText("Reiniciar o OpenPeriferic agora para usar a nova versão?")
        self.acao.setToolTip("")
        self.acao.setText("Reiniciar agora")
        self.acao.show()
        self.fechar.setText("Mais tarde")
        self.mostrar()

    def falha(self, erro=""):
        self.prazo.stop()
        self.ocupado = False
        self.atualizar_resumo()
        if self.silenciosa:
            self.ocupado = self.silenciosa = False
            return
        self.ocupado = self.instalando = False
        self.barra.hide()
        self.texto.setText("Não foi possível concluir a atualização.")
        self.detalhe.setText(erro or "Verifique sua conexão e tente novamente.")
        self.fechar.setText("Fechar")
        self.acao.setToolTip("")
        self.acao.setText("Tentar novamente")
        self.acao.setVisible(bool(self.pacote))
        self.mostrar()
