"""Monitor local opcional. O microfone só é aberto por ação explícita."""
import json
from PySide6.QtCore import Qt,QTimer
from PySide6.QtWidgets import QWidget,QVBoxLayout,QHBoxLayout,QComboBox,QSlider,QCheckBox,QPushButton,QProgressBar
from periferic.voz import PRESETS,Voz
from .widgets import Painel,rotulo


class Microfone(QWidget):
    def __init__(self,j):
        super().__init__()
        self.j = j
        self.fonte = self.saida = None
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.ler)
        v = QVBoxLayout(self)
        v.addWidget(rotulo("Microfone","titulo"))
        v.addWidget(rotulo("Teste local. O áudio não é salvo nem enviado a outros aplicativos.",wrap=True))
        p = Painel("Entrada e monitoramento")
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
        self.entrada.currentIndexChanged.connect(lambda *_:self.nivel_windows())
        self.entrada_real=p.add(QSlider(Qt.Horizontal))
        self.entrada_real.setRange(0,100)
        self.entrada_real.setToolTip("Sensibilidade da entrada no Windows. Afeta os programas que usam este microfone.")
        self.entrada_real.sliderReleased.connect(lambda:self.nivel_windows(self.entrada_real.value()))
        self.mudo=p.add(QCheckBox("Silenciar microfone no Windows"))
        self.mudo.setToolTip("Desativa ou reativa a entrada selecionada para todos os programas.")
        self.mudo.clicked.connect(lambda v:self.nivel_windows(mudo=v))
        self.ouvir = p.add(QCheckBox("Ouvir na saída padrão · use fones de ouvido para evitar retorno"))
        def controle(titulo,padrao,dica):
            label=p.add(rotulo(""))
            slider=p.add(QSlider(Qt.Horizontal))
            slider.setToolTip(dica)
            slider.setRange(0,100)
            slider.valueChanged.connect(lambda v:label.setText(f"{titulo}   ·   {v}%"))
            slider.setValue(padrao)
            return slider
        self.ganho=controle("Nível de entrada do teste",100,"Ajusta o nível captado pelo teste.")
        self.volume=controle("Volume do retorno local",15,"Ajusta o volume da sua voz nos fones durante o teste.")
        self.ganho.valueChanged.connect(lambda v:self.fonte and self.fonte.setVolume(v/100))
        self.volume.valueChanged.connect(lambda v:self.saida and self.saida.setVolume(v/100))
        self.nivel = p.add(QProgressBar())
        self.nivel.setRange(0,32768)
        self.nivel.setTextVisible(False)
        self.nivel.setStyleSheet("QProgressBar{background:#101315;border:none;max-height:8px;} QProgressBar::chunk{background:#5dde89;}")
        self.status = p.add(rotulo("Microfone desligado",wrap=True))
        self.botao = p.add(QPushButton("Iniciar teste",objectName="primario"))
        self.botao.setToolTip("Inicia a captura local para testar a voz e o retorno. O áudio não é salvo.")
        self.botao.clicked.connect(self.alternar)
        self.amostra = bytearray()
        self.reproducao = None
        self.gravar = p.add(QPushButton("Gravar teste de 5 segundos",objectName="btn"))
        self.gravar.setToolTip("Grava uma amostra processada somente na memória. Use fones para ouvir.")
        self.gravar.clicked.connect(self.gravar_teste)
        self.reproduzir = p.add(QPushButton("Ouvir gravação",objectName="btn"))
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
        for caixa in (self.entrada,self.perfil):
            caixa.setStyleSheet("background:#191c20;color:#eef0f2;padding:7px;")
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
        self.auto = fx.add(QCheckBox("Ganho automático"))
        salvar = fx.add(QPushButton("Salvar neste perfil",objectName="btn"))
        salvar.clicked.connect(self.salvar)
        salvar.setEnabled(not j.modo_simulado)
        self.perfil.currentTextChanged.connect(self.carregar)
        self.carregar()
        v.addStretch()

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
        self.entradas = list(self.dispositivos.audioInputs())
        from periferic.audio import listar
        try:
            self.fisicas = listar(1)
        except OSError:
            self.fisicas = []
        if self.fonte and self.entrada.currentData() not in self.entradas:
            self.parar("Microfone desconectado.")
        if not self.fonte:
            self.preencher()
        self.j._refazer_lateral()

    def showEvent(self,e):
        self.preencher()

    def preencher(self):
        if self.fonte:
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
        if self.fonte or self.j.modo_simulado:
            return
        self.alternar()
        if self.fonte:
            self.amostra.clear()
            self.gravando=True
            self.status.setText("Gravando por até 5 segundos…")
            self.fim_gravacao.start()

    def ouvir_teste(self):
        from PySide6.QtMultimedia import QAudioSink,QMediaDevices
        from PySide6.QtCore import QBuffer,QIODevice
        saida=QMediaDevices.defaultAudioOutput()
        if not saida.isFormatSupported(self.formato_teste):
            return self.status.setText("A saída padrão não suporta o formato desta amostra.")
        if self.reproducao:
            self.reproducao.stop()
            self.reproducao.deleteLater()
        self.reproducao=QAudioSink(saida,self.formato_teste,self)
        self.memoria=QBuffer(self.reproducao)
        self.memoria.setData(bytes(self.amostra))
        self.memoria.open(QIODevice.ReadOnly)
        self.reproducao.setVolume(self.volume.value()/100)
        self.reproducao.start(self.memoria)

    def alternar(self):
        if self.fonte:
            return self.parar()
        if self.j.modo_simulado or not self.entrada.currentData():
            return
        from PySide6.QtMultimedia import QAudioFormat,QAudioSource,QAudioSink,QMediaDevices
        mic = self.entrada.currentData()
        saida = QMediaDevices.defaultAudioOutput()
        formato = QAudioFormat()
        formato.setSampleFormat(QAudioFormat.Int16)
        for canais,taxa in [(c,t) for c in (1,2) for t in (48000,44100,16000)]:
            formato.setChannelCount(canais)
            formato.setSampleRate(taxa)
            if mic.isFormatSupported(formato) and (not self.ouvir.isChecked() or saida.isFormatSupported(formato)):
                break
        else:
            self.status.setText("Formato de áudio de 16 bits indisponível. Tente sem monitoramento.")
            return
        if self.reproducao:
            self.reproducao.stop()
        self.formato_atual=formato
        self.canais = canais
        self.fx = Voz(taxa)
        self.fonte = QAudioSource(mic,formato,self)
        self.fonte.setVolume(self.ganho.value()/100)
        self.leitura = self.fonte.start()
        if not self.leitura:
            return self.parar("Não foi possível abrir o microfone. Confira as permissões do Windows.")
        if self.ouvir.isChecked():
            self.saida = QAudioSink(saida,formato,self)
            self.saida.setVolume(self.volume.value()/100)
            self.escrita = self.saida.start()
            if not self.escrita:
                return self.parar("Saída de áudio indisponível.")
        self.gravar.setEnabled(False)
        self.reproduzir.setEnabled(False)
        self.entrada.setEnabled(False)
        self.ouvir.setEnabled(False)
        self.botao.setText("Parar teste")
        self.botao.setToolTip("")
        self.status.setText(f"Microfone ativo   ·   {taxa} Hz   ·   Processamento local")
        self.timer.start(15)

    def ler(self):
        if self.fonte.error().value or (self.saida and self.saida.error().value not in (0,3)):
            return self.parar("Fluxo interrompido. Confira os dispositivos de áudio.")
        quadro = 2*self.canais
        n = min(8192,self.fonte.bytesAvailable())//quadro*quadro
        if n:
            dados = bytes(self.leitura.read(n))
            dados = dados[:len(dados)//quadro*quadro]
            if self.canais == 2:
                from array import array
                amostras = array("h", dados)
                dados = array("h", ((a+b)//2 for a,b in zip(amostras[::2],amostras[1::2]))).tobytes()
            pcm,pico = self.fx.processar(dados,self.ajustes())
            self.nivel.setValue(pico)
            if self.saida or self.gravando:
                if self.canais == 2:
                    pcm = array("h", (v for x in array("h",pcm) for v in (x,x))).tobytes()
                if self.gravando:
                    self.formato_teste=self.formato_atual
                    self.amostra.extend(pcm)
                if self.saida:
                    self.escrita.write(pcm)

    def parar(self,msg="Microfone desligado"):
        self.timer.stop()
        self.fim_gravacao.stop()
        self.gravando=False
        self.gravar.setEnabled(self.entrada.count()>0 and not self.j.modo_simulado)
        self.reproduzir.setEnabled(bool(self.amostra))
        for item in (self.fonte,self.saida):
            if item:
                item.stop()
                item.deleteLater()
        self.fonte = self.saida = None
        self.nivel.setValue(0)
        self.entrada.setEnabled(True)
        self.ouvir.setEnabled(True)
        self.botao.setText("Iniciar teste")
        self.botao.setToolTip("Inicia a captura local para testar a voz e o retorno. O áudio não é salvo.")
        self.status.setText(msg)
