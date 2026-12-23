"""Monitor local opcional. O microfone só é aberto por ação explícita."""
import json
from base64 import b64decode
from PySide6.QtCore import Qt,QTimer
from PySide6.QtWidgets import QWidget,QVBoxLayout,QHBoxLayout,QComboBox,QSlider,QCheckBox,QPushButton,QProgressBar
from contrato import NOME_CONEXAO
from periferic.microfones import VIRTUAL
from periferic.voz import PRESETS
from . import experimental
from .motor_voz import MotorVoz
from .produto import Produto
from .widgets import Painel,rotulo


class Microfone(QWidget):
    def __init__(self,j):
        super().__init__()
        self.j = j
        self.testando = False
        self.motor = MotorVoz(self)
        self.motor.teste.connect(self.atualizar_teste)
        self.motor.caiu.connect(lambda: self.testando and self.parar("O teste foi interrompido. Inicie de novo."))
        v = QVBoxLayout(self)
        v.setContentsMargins(0,0,0,0)
        self.aparelho = Painel()
        linha = QHBoxLayout()
        linha.setSpacing(24)
        self.aparelho.lay.addLayout(linha)
        self.lugar_arte = QVBoxLayout()
        linha.addLayout(self.lugar_arte)
        self.arte = None
        textos = QVBoxLayout()
        linha.addLayout(textos,1)
        textos.addStretch()
        self.nome_aparelho = rotulo("","tituloPainel",True)
        self.dados_aparelho = rotulo("","meta",True)
        textos.addWidget(self.nome_aparelho)
        textos.addWidget(self.dados_aparelho)
        textos.addStretch()
        self.aparelho.hide()
        v.addWidget(self.aparelho)
        self.virtual = None
        if experimental.microfone_virtual:
            self.virtual = experimental.microfone_virtual.MicrofoneVirtual(j,self.motor)
            v.addWidget(self.virtual)
        p = Painel("Entrada e monitoramento")
        p.add(rotulo("Teste local. O áudio não é salvo nem enviado a outros aplicativos.",wrap=True))
        v.addWidget(p)
        self.fisicas = []
        self.vinculo = None
        self.entrada = p.add(QComboBox())
        self.entrada.setToolTip('Escolha o microfone usado no teste local.')
        self.preferido = bytes.fromhex(j._cfg.value("audio/entrada",""))
        self.entradas = []
        self.entrada.activated.connect(self.escolher)
        if not j.modo_simulado:
            from PySide6.QtMultimedia import QMediaDevices
            self.dispositivos = QMediaDevices(self)
            self.dispositivos.audioInputsChanged.connect(self.listar_entradas)
        self.entrada.currentIndexChanged.connect(lambda *_:(self.nivel_windows(),self.mostrar_aparelho()))
        self.entrada_real=p.add(QSlider(Qt.Horizontal))
        self.entrada_real.setRange(0,100)
        self.entrada_real.setToolTip("Sensibilidade da entrada no Windows. Afeta os programas que usam este microfone.")
        self.entrada_real.sliderReleased.connect(lambda:self.nivel_windows(self.entrada_real.value()))
        self.mudo=p.add(QCheckBox("Silenciar microfone no Windows"))
        self.mudo.setToolTip("Desativa ou reativa a entrada selecionada para todos os programas.")
        self.mudo.clicked.connect(lambda v:self.nivel_windows(mudo=v))
        self.ouvir = p.add(QCheckBox("Ouvir na saída padrão · use fones de ouvido para evitar retorno"))
        self.ouvir.setToolTip("Reproduz a sua voz nos fones durante o teste.")
        self.rapido = p.add(QCheckBox("Atraso mínimo · os outros programas ficam sem som e sem microfone durante o teste"))
        self.rapido.setToolTip("Usa o microfone e os fones direto, sem passar pelo misturador do Windows. Desmarque para ouvir junto com jogos e chamadas.")
        self.rapido.setChecked(j._cfg.value("audio/atraso_minimo","1") == "1")
        self.rapido.toggled.connect(lambda v:(j._cfg.setValue("audio/atraso_minimo","1" if v else "0"),self.enviar()))
        self.ouvir.toggled.connect(lambda v:(self.rapido.setEnabled(v),self.enviar()))
        self.rapido.setEnabled(False)
        def controle(titulo,padrao,dica):
            label=p.add(rotulo(""))
            slider=p.add(QSlider(Qt.Horizontal))
            slider.setToolTip(dica)
            slider.setRange(0,100)
            slider.valueChanged.connect(lambda v:label.setText(f"{titulo}, {v}%"))
            slider.setValue(padrao)
            return slider
        self.ganho=controle("Nível de entrada do teste",100,"Ajusta o nível captado pelo teste.")
        self.volume=controle("Volume do retorno local",15,"Ajusta o volume da sua voz nos fones durante o teste.")
        for item in (self.ganho,self.volume):
            item.valueChanged.connect(self.enviar)
        self.nivel = p.add(QProgressBar())
        self.nivel.setRange(0,32768)
        self.nivel.setTextVisible(False)
        self.nivel.setFixedHeight(8)
        self.status = p.add(rotulo("Microfone desligado",wrap=True))
        self.status.setToolTip("O atraso é medido no computador, da captura até a saída. Fones sem fio somam o atraso do próprio rádio.")
        linha = QHBoxLayout()
        p.lay.addLayout(linha)
        self.botao = QPushButton("Iniciar teste",objectName="primario")
        linha.addWidget(self.botao)
        self.botao.setToolTip("Inicia a captura local para testar a voz e o retorno. O áudio não é salvo.")
        self.botao.clicked.connect(self.alternar)
        self.amostra = bytearray()
        self.reproducao = None
        self.gravar = QPushButton("Gravar teste de 5 segundos",objectName="btn")
        linha.addWidget(self.gravar)
        self.gravar.setToolTip("Grava uma amostra processada somente na memória. Use fones para ouvir.")
        self.gravar.clicked.connect(self.gravar_teste)
        self.reproduzir = QPushButton("Ouvir gravação",objectName="btn")
        linha.addWidget(self.reproduzir)
        linha.addStretch()
        self.reproduzir.setToolTip("Reproduz a última amostra na saída padrão.")
        self.reproduzir.setEnabled(False)
        self.reproduzir.clicked.connect(self.ouvir_teste)
        self.gravando=False
        self.fim_gravacao=QTimer(self,singleShot=True,interval=5000)
        self.fim_gravacao.timeout.connect(self.parar)
        self.eq = fx = Painel("Equalizador e processamento de voz")
        v.addWidget(fx)
        self.perfil = fx.add(QComboBox())
        self.perfil.setToolTip('Carrega os ajustes de voz salvos para este perfil.')
        self.perfil.addItems(PRESETS.keys())
        self.controles = []
        for nome,a,b,unidade in (("Noise gate",-75,-20," dB"),("Compressor",-40,0," dB"),
                                ("Razão",1,8,":1"),("Graves",-12,12," dB"),("Agudos",-12,12," dB")):
            h = QHBoxLayout()
            fx.lay.addLayout(h)
            l = rotulo(nome,"valor")
            l.setFixedWidth(120)
            h.addWidget(l)
            slider = QSlider(Qt.Horizontal)
            slider.setToolTip({
                "Noise gate":"Atenua sons abaixo deste nível para reduzir o ruído nas pausas.",
                "Compressor":"Define o nível a partir do qual os sons fortes são reduzidos.",
                "Razão":"Define quanto reduzir os picos acima do limite do compressor.",
                "Graves":"Realça ou reduz as frequências baixas da voz.",
                "Agudos":"Realça ou reduz as frequências altas da voz.",
            }[nome])
            slider.setRange(a,b)
            h.addWidget(slider,1)
            valor = rotulo("")
            valor.setFixedWidth(58)
            h.addWidget(valor)
            slider.valueChanged.connect(lambda x,t=valor,u=unidade:t.setText(str(x)+u))
            valor.setText(str(slider.value())+unidade)
            self.controles.append(slider)
            slider.valueChanged.connect(self.enviar)
        self.auto = fx.add(QCheckBox("Ganho automático"))
        self.auto.toggled.connect(self.enviar)
        salvar = QPushButton("Salvar neste perfil",objectName="btn")
        fx.lay.addWidget(salvar,0,Qt.AlignLeft)
        salvar.clicked.connect(self.salvar)
        salvar.setEnabled(not j.modo_simulado)
        self.perfil.currentTextChanged.connect(self.carregar)
        self.carregar()
        v.addStretch()

    def mostrar_aparelho(self,uid=None):
        """Desenho e nome do microfone escolhido, enquanto ele está conectado."""
        mic = self.entrada.currentData()
        uid = uid or (bytes(mic.id()) if mic else None)
        info = next((i for i in getattr(self.j,"infos",()) if uid and i.tipo=="microfone"
                     and self.j.entrada_microfone(i)==uid),None)
        self.aparelho.setVisible(info is not None)
        nome = f"{info.marca} {info.nome}".strip() if info else ""
        if not info or self.arte and (self.arte.id,self.arte.nome)==(info.id,nome):
            return
        if self.arte:
            self.arte.deleteLater()
        self.arte = Produto(info.id,tipo="microfone",nome=nome,maximo=190)
        self.arte.setFixedSize(150,210)
        self.lugar_arte.addWidget(self.arte)
        self.nome_aparelho.setText(nome)
        self.dados_aparelho.setText(f"Conectado   ·   {NOME_CONEXAO[info.conexao]}   ·   {info.vid_pid.upper()}")

    def encerrar(self):
        """Na saída do aplicativo: retira o microfone virtual do Windows."""
        self.parar()
        if self.virtual and self.virtual.chave.ligado:
            self.virtual.desligar()
        self.motor.fechar()

    def nivel_windows(self,nivel=None,mudo=None):
        from periferic.audio import volume
        mic=self.entrada.currentData()
        uid=bytes(mic.id()).decode(errors="replace") if mic else ""
        disponivel=not self.j.modo_simulado and any(m.id==uid for m in self.fisicas)
        if disponivel:
            try:
                valor,silencio=volume(uid,nivel,mudo)
                self.entrada_real.setValue(valor)
                self.mudo.setChecked(silencio)
            except OSError:
                disponivel=False
        self.entrada_real.setVisible(disponivel)
        self.mudo.setVisible(disponivel)

    def carregar(self):
        nome = self.perfil.currentText()
        valores = PRESETS[nome]
        try:
            dados = json.loads(self.j._cfg.value("voz/"+nome,"null"))
            if isinstance(dados,list) and len(dados)==6 and all(type(v) is int for v in dados[:5]):
                valores = dados
        except (ValueError,TypeError):
            pass
        for s,v in zip(self.controles,valores):
            s.setValue(v)
        self.auto.setChecked(bool(valores[-1]))

    def ajustes(self):
        return [s.value() for s in self.controles]+[self.auto.isChecked()]

    def salvar(self):
        self.j._cfg.setValue("voz/"+self.perfil.currentText(),json.dumps(self.ajustes()))
        self.j.aviso("Perfil de voz salvo.")

    def escolher(self, indice):
        mic = self.entrada.itemData(indice)
        if mic and not self.j.modo_simulado:
            self.preferido = bytes(mic.id())
            self.j._cfg.setValue("audio/entrada", self.preferido.hex())

    def listar_entradas(self):
        if self.j.modo_simulado:
            return
        from periferic.audio import listar
        try:
            self.fisicas = listar(1)
        except OSError:
            self.fisicas = []
        if self.virtual:
            self.virtual.mostrar_entradas(self.fisicas)
        # O Harkness Microphone é uma saída da voz: captar dele criaria um eco sem fim.
        virtuais = {m.id.encode() for m in self.fisicas if m.usb == VIRTUAL}
        self.fisicas = [m for m in self.fisicas if m.usb != VIRTUAL]
        self.entradas = [m for m in self.dispositivos.audioInputs() if bytes(m.id()) not in virtuais]
        if self.testando and self.entrada.currentData() not in self.entradas:
            self.parar("Microfone desconectado.")
        if not self.testando:
            self.preencher()
        self.j._refazer_lateral()
        self.j._som_mudou()  # Muitos microfones só aparecem aqui, sem aviso HID.

    def showEvent(self,e):
        self.preencher()

    def preencher(self):
        if self.testando:
            return
        self.entrada.clear()
        for mic in self.entradas:
            if self.vinculo and bytes(mic.id())!=self.vinculo:
                continue
            self.entrada.addItem(mic.description(),mic)
            if bytes(mic.id()) == self.preferido:
                self.entrada.setCurrentIndex(self.entrada.count()-1)
        self.botao.setEnabled(bool(self.entrada.count()))
        self.gravar.setEnabled(bool(self.entrada.count()) and not self.j.modo_simulado)
        if self.entrada.count():
            self.status.setText("Microfone desligado")
        if not self.entrada.count():
            self.status.setText("Teste indisponível na simulação." if self.j.modo_simulado else "Sem entrada de áudio.")

    def hideEvent(self,e):
        self.parar()

    def gravar_teste(self):
        if self.testando or self.j.modo_simulado:
            return
        self.amostra.clear()
        self.gravando=True
        self.alternar()
        if self.testando:
            self.status.setText("Abrindo o microfone para gravar…")

    def ouvir_teste(self):
        from PySide6.QtMultimedia import QAudioFormat,QAudioSink,QMediaDevices
        from PySide6.QtCore import QBuffer,QIODevice
        saida=QMediaDevices.defaultAudioOutput()
        formato=QAudioFormat()  # O motor sempre entrega neste formato.
        formato.setSampleFormat(QAudioFormat.Int16)
        formato.setChannelCount(1)
        formato.setSampleRate(48000)
        if not saida.isFormatSupported(formato):
            return self.status.setText("A saída padrão não suporta o formato desta amostra.")
        if self.reproducao:
            self.reproducao.stop()
            self.reproducao.deleteLater()
        self.reproducao=QAudioSink(saida,formato,self)
        self.memoria=QBuffer(self.reproducao)
        self.memoria.setData(bytes(self.amostra))
        self.memoria.open(QIODevice.ReadOnly)
        self.reproducao.setVolume(self.volume.value()/100)
        self.reproducao.start(self.memoria)

    def alternar(self):
        if self.testando:
            return self.parar()
        if self.j.modo_simulado or not self.entrada.currentData():
            self.gravando = False
            return
        if self.reproducao:
            self.reproducao.stop()
        self.testando = True
        self.enviar()
        self.gravar.setEnabled(False)
        self.reproduzir.setEnabled(False)
        self.entrada.setEnabled(False)
        self.botao.setText("Parar teste")
        self.botao.setToolTip("")
        self.status.setText("Abrindo o microfone…")

    def enviar(self,*_):
        """Manda ao motor de áudio o que está na tela. Só o microfone escolhido é aberto."""
        if not self.testando:
            return
        self.motor.definir(teste={
            "entrada":bytes(self.entrada.currentData().id()).decode(),"reserva":"",
            "saida":"" if self.ouvir.isChecked() else None,"exclusivo":self.rapido.isChecked(),
            "volume":self.volume.value()/100,"ganho":self.ganho.value()/100,"ajustes":self.ajustes(),"gravar":self.gravando})

    def atualizar_teste(self,dados):
        if not self.testando:
            return
        if "erro" in dados:
            return self.parar(dados["erro"])
        self.nivel.setValue(dados.get("pico",0))
        if self.gravando and "pcm" in dados:
            self.amostra.extend(b64decode(dados["pcm"]))
            if not self.fim_gravacao.isActive():
                self.fim_gravacao.start()
        partes = ["Gravando por até 5 segundos" if self.gravando else "Microfone ativo"]
        if "atraso" in dados:
            partes.append(f"Atraso de {dados['atraso']:.0f} ms")
            if self.rapido.isChecked() and not dados["exclusivo"]:
                partes.append("Este aparelho não aceitou o atraso mínimo")
        self.status.setText("   ·   ".join(partes))

    def parar(self,msg="Microfone desligado"):
        self.fim_gravacao.stop()
        self.gravando=False
        self.gravar.setEnabled(self.entrada.count()>0 and not self.j.modo_simulado)
        self.reproduzir.setEnabled(bool(self.amostra))
        self.testando = False
        self.motor.definir(teste=None)
        self.nivel.setValue(0)
        self.entrada.setEnabled(True)
        self.botao.setText("Iniciar teste")
        self.botao.setToolTip("Inicia a captura local para testar a voz e o retorno. O áudio não é salvo.")
        self.status.setText(msg)
