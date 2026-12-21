"""Captura em janela separada. ADB lista apenas aparelhos já autorizados."""
from pathlib import Path
import ipaddress
import re
import shutil
import secrets
from periferic import iphone
from PySide6.QtCore import QProcess, QTimer, Qt
from PySide6.QtWidgets import (QWidget,QVBoxLayout,QHBoxLayout,QFormLayout,QComboBox,
                               QPushButton,QCheckBox,QSpinBox,QLineEdit,QStackedWidget,QLabel)
from .widgets import Painel,rotulo

TITULO = "OpenPeriferic • Captura"
PASTA = Path(__file__).resolve().parents[1]/"runtime"/"scrcpy"
MODOS = {"Gamer":(1080,60,12,0),"Streaming":(1080,60,12,50),
         "Qualidade":(0,60,24,40),"Econômico":(720,30,4,20)}


def dispositivos(texto):
    itens = {}
    for linha in texto.splitlines():
        campos = linha.split()
        if len(campos)<2 or campos[1]!="device":
            continue
        serial = campos[0]
        nome = next((x[6:].replace("_"," ") for x in campos if x.startswith("model:")),serial)
        via = "Wi-Fi" if ":" in serial or "_adb-tls" in serial else "USB"
        itens[serial] = f"{nome} · {via} · {serial}"
    return itens


def argumentos(serial,modo,res,fps,mbps,codec,hw,opcoes):
    resolucao = MODOS[modo][0] if res=="Automática" else int(res.rstrip("p")) if res!="Nativa" else 0
    args = ["--serial="+serial,"--no-control","--window-title="+TITULO,"--print-fps",
            f"--max-fps={fps}",f"--video-bit-rate={mbps}M","--video-codec="+codec,
            "--hwdec="+hw,f"--video-buffer={MODOS[modo][3]}"]
    if resolucao:
        args.append("--max-size="+str({720:1280,1080:1920,1440:2560}[resolucao]))
    if "no-audio" not in opcoes:
        args.append(f"--audio-buffer={max(20,MODOS[modo][3])}")
    return args+["--"+k for k in opcoes]


def endereco(texto):
    ip,porta = texto.strip().rsplit(":",1)
    host = ipaddress.IPv4Address(ip)
    if not host.is_private or host.is_loopback or host.is_multicast or host.is_unspecified or not 0<int(porta)<65536:
        raise ValueError()
    return f"{host}:{int(porta)}"


class Espelhamento(QWidget):
    def __init__(self,j):
        super().__init__()
        self.j=j
        self.parando=False
        self.pendente=b""
        self.consultando=False
        self.espera=QTimer(self,interval=1000)
        self.espera.timeout.connect(self.progresso)
        self.alvo=None
        self.comando=None
        self.tentativas=0
        self.ios_temp=None
        self.geracao=0
        self.ux=shutil.which("uxplay.exe")
        self.adb=QProcess(self)
        self.limite=QTimer(self,singleShot=True,interval=6500)
        self.limite.timeout.connect(self.adb.kill)
        self.adb.finished.connect(self.lista)
        self.adb.errorOccurred.connect(lambda *_:self.status.setText("ADB indisponível. Confira o pacote Android."))
        self.proc=QProcess(self)
        self.proc.setProcessChannelMode(QProcess.MergedChannels)
        self.proc.readyReadStandardOutput.connect(self.ler)
        self.proc.finished.connect(self.fim)
        self.proc.errorOccurred.connect(self.erro)
        self.timer=QTimer(self,interval=4000)
        self.timer.timeout.connect(self.detectar)
        v=QVBoxLayout(self)
        topo=QHBoxLayout()
        topo.addWidget(rotulo("Espelhamento","titulo"),1)
        v.addLayout(topo)
        corpo=QHBoxLayout()
        corpo.setSpacing(12)
        v.addLayout(corpo,1)
        fontes=Painel("Fontes")
        fontes.setFixedWidth(184)
        corpo.addWidget(fontes)
        self.origem=QComboBox(self)
        self.origem.hide()
        self.fontes=[]
        for i,nome in enumerate(("Android","iPhone • AirPlay","iPhone • USB")):
            self.origem.addItem(nome)
            b=fontes.add(QPushButton(nome,objectName="btn",checkable=True))
            b.setMinimumHeight(53)
            b.setStyleSheet("QPushButton{border-radius:11px;text-align:left;padding-left:10px;} QPushButton:checked{border:1px solid #559ff1;background:rgba(61,145,238,38);}")
            b.setToolTip(("Android via USB ou depuração Wi-Fi","Receber pela rede local","Usar o cabo de dados Apple")[i])
            b.clicked.connect(lambda _,k=i:self.selecionar(k))
            self.fontes.append(b)
        self.info=fontes.add(rotulo("",wrap=True))
        self.info.setMinimumHeight(112)
        fontes.lay.addStretch()
        self.verificar=fontes.add(QPushButton("Verificar USB",objectName="btn"))
        self.verificar.setToolTip("Consulta o aparelho e o filtro USB sem alterar drivers.")
        self.verificar.clicked.connect(self.diagnostico)
        p=Painel()
        corpo.addWidget(p,1)
        self.ferramentas=QWidget()
        barra=QHBoxLayout(self.ferramentas)
        barra.setContentsMargins(0,0,0,0)
        for nome,cmd,dica in (("Janela","window","Mostrar a captura independente para OBS"),("Salvar PNG","shot","Salvar o quadro original na pasta Imagens"),("Tela cheia","full","Expandir a captura. Esc restaura a janela.")):
            b=QPushButton(nome,objectName="btn")
            b.clicked.connect(lambda _,c=cmd:self.enviar(c))
            b.setToolTip(dica)
            barra.addWidget(b)
        p.add(self.ferramentas)
        self.ferramentas.setEnabled(False)
        self.palco=p.add(QStackedWidget())
        self.palco.setMinimumHeight(252)
        self.palco.setStyleSheet("QStackedWidget{background:#101114;border-radius:15px;}")
        espera=QWidget()
        centro=QVBoxLayout(espera)
        centro.addStretch()
        self.telefone=QLabel(alignment=Qt.AlignCenter)
        self.telefone.setFixedSize(68,122)
        self.telefone.setStyleSheet("color:#c1d2ec; border:2px solid #495262;border-radius:15px;background:#181b20;")
        centro.addWidget(self.telefone,0,Qt.AlignCenter)
        self.titulo=QLabel(alignment=Qt.AlignCenter)
        self.titulo.setStyleSheet("color:#f4f5fa;font-size:16px;font-weight:600;padding:6px;background:transparent")
        centro.addWidget(self.titulo)
        centro.addStretch()
        self.palco.addWidget(espera)
        self.video=QWidget()
        self.video.setAttribute(Qt.WA_NoSystemBackground)
        self.palco.addWidget(self.video)
        self.android=p.add(QWidget())
        h=QHBoxLayout(self.android)
        h.setContentsMargins(0,0,0,0)
        self.aparelho=QComboBox()
        self.aparelho.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.aparelho.setToolTip("Aparelhos autorizados pela depuração USB ou sem fio.")
        h.addWidget(self.aparelho,1)
        self.ip=QLineEdit()
        self.ip.setMaximumWidth(150)
        self.ip.setPlaceholderText("IP:porta")
        self.ip.setToolTip("Endereço da depuração sem fio de um Android já pareado com este PC.")
        h.addWidget(self.ip)
        b=QPushButton("Conectar por Wi-Fi",objectName="btn")
        b.setToolTip("Conecta ao endereço local informado usando ADB.")
        b.clicked.connect(self.conectar)
        h.addWidget(b)
        parear=QPushButton("Parear",objectName="btn")
        parear.setToolTip("Use o IP e a porta mostrados em Parear com código no Android. Depois use a porta de conexão.")
        parear.clicked.connect(self.parear)
        h.addWidget(parear)
        self.qualidade=Painel("Transmissão")
        p.add(self.qualidade)
        f=QFormLayout()
        self.qualidade.lay.addLayout(f)
        def combo(nome,itens,dica):
            c=QComboBox()
            c.addItems(itens)
            c.setToolTip(dica)
            f.addRow(nome,c)
            return c
        self.modo=combo("Modo",list(MODOS),"Aplica um perfil de resolução, taxa de quadros, bitrate e buffer.")
        self.res=combo("Resolução",["Automática","720p","1080p","1440p","Nativa"],"Limita o lado maior, mantendo a proporção e a orientação do celular.")
        self.fps=combo("FPS",["30","60","90","120"],"Taxa máxima solicitada. O celular pode entregar menos quadros.")
        self.codec=combo("Vídeo",["H.264","H.265"],"Selecione H.264 para maior compatibilidade.")
        self.hw=combo("Decodificação",["Automática","Direct3D 11","Software"],"Usa o decodificador disponível na GPU AMD, Intel ou NVIDIA.")
        self.taxa=QSpinBox()
        self.taxa.setRange(1,500)
        self.taxa.setSuffix(" Mbps")
        self.taxa.setToolTip("Taxa de bits solicitada ao codificador do Android.")
        f.addRow("Bitrate",self.taxa)
        self.opcoes={}
        h=QHBoxLayout()
        for k,n in [("window-borderless","Sem bordas"),("always-on-top","Sempre visível"),("fullscreen","Tela cheia"),("no-audio","Sem áudio")]:
            c=QCheckBox(n)
            c.setToolTip("Inicia a janela de captura com esta opção.")
            self.opcoes[k]=c
            h.addWidget(c)
        self.qualidade.lay.addLayout(h)
        self.ajustes=Painel("Projeção")
        self.ajustes.setFixedWidth(210)
        corpo.addWidget(self.ajustes)
        self.opcoes_ios=QWidget()
        cfg=QVBoxLayout(self.opcoes_ios)
        cfg.setContentsMargins(0,0,0,0)
        self.ajustes.add(self.opcoes_ios)
        self.receptor=QLineEdit("OpenPeriferic")
        self.receptor.setMaxLength(32)
        self.receptor.setToolTip("Nome anunciado no menu Espelhar a Tela do iPhone.")
        cfg.addWidget(self.receptor)
        self.protocolo=QComboBox()
        self.protocolo.addItems(["USB • Demo","USB • AirPlay"])
        self.protocolo.setToolTip("Demo mantém o modo USB anterior. AirPlay pelo cabo usa o protocolo alternativo do Mirract.")
        cfg.addWidget(self.protocolo)
        self.decoder=QComboBox()
        self.decoder.addItems(["Automático","Preferir GPU","Software"])
        self.decoder.setToolTip("Prefira a GPU para reduzir o uso de CPU ou software em caso de falhas de vídeo.")
        cfg.addWidget(rotulo("Decodificador"))
        cfg.addWidget(self.decoder)
        self.limite_ios=QComboBox()
        self.limite_ios.setToolTip("Máximo de FPS da renderização local. A taxa enviada depende do iPhone.")
        cfg.addWidget(rotulo("Limite local • FPS"))
        cfg.addWidget(self.limite_ios)
        self.res_ios=QComboBox()
        self.res_ios.addItems(["Nativa","720p","1080p","1440p"])
        self.res_ios.setToolTip("Limita o lado maior da imagem renderizada, sem alterar a captura PNG.")
        cfg.addWidget(rotulo("Resolução local"))
        cfg.addWidget(self.res_ios)
        self.separada=QCheckBox("Janela para OBS")
        self.separada.setToolTip("Abre a janela independente junto com a prévia.")
        self.separada.setChecked(True)
        cfg.addWidget(self.separada)
        self.vol=QSpinBox()
        self.vol.setRange(0,100)
        self.vol.setValue(100)
        self.vol.setSuffix("%")
        self.vol.setToolTip("Volume do áudio espelhado no Windows. Zero silencia.")
        self.ajustes.add(rotulo("Volume"))
        self.ajustes.add(self.vol)
        self.luz=QSpinBox()
        self.luz.setRange(-100,100)
        self.luz.setSuffix("%")
        self.luz.setToolTip("Ajuste local de brilho durante o espelhamento.")
        self.ajustes.add(rotulo("Brilho da prévia"))
        self.ajustes.add(self.luz)
        self.ajustes.lay.addStretch()
        self.vol.valueChanged.connect(lambda n:self.enviar(f"volume {n}"))
        self.luz.valueChanged.connect(lambda n:self.enviar(f"light {n}"))
        self.status=rotulo("","valor",True)
        self.status.setTextFormat(Qt.PlainText)
        p.add(self.status)
        self.metricas=rotulo("","meta",True)
        p.add(self.metricas)
        self.acao=QPushButton("Iniciar espelhamento",objectName="primario")
        self.acao.setToolTip("Inicia ou encerra a transmissão da fonte selecionada.")
        self.acao.clicked.connect(self.alternar)
        topo.addWidget(self.acao)
        v.addWidget(rotulo("OBS e TikTok LIVE Studio  •  Captura de janela  ›  "+TITULO+"     F11  Tela cheia     Esc  Voltar ou encerrar",wrap=True))
        self.modo.currentTextChanged.connect(self.perfil)
        self.perfil("Gamer")
        self.origem.currentIndexChanged.connect(self.configurar)
        self.configurar()

    def perfil(self,nome):
        _,fps,taxa,_=MODOS[nome]
        self.res.setCurrentIndex(0)
        self.fps.setCurrentText(str(fps))
        self.taxa.setValue(taxa)

    def selecionar(self,i):
        self.origem.setCurrentIndex(i)
        self.fontes[i].setChecked(True)

    def diagnostico(self):
        if self.alvo or self.j.modo_simulado or not self.verificar.isEnabled():
            return
        self.bloquear(True)
        self.acao.setEnabled(False)
        self.consultando=True
        self.status.setText("Consultando o iPhone e o filtro USB…")
        def fim(texto="Falha ao consultar o USB."):
            self.consultando=False
            self.bloquear(False)
            self.configurar()
            self.status.setText(texto)
        self.j.executar(iphone.diagnosticar,fim,fim)

    def bloquear(self,ativo):
        for w in (*self.fontes,self.origem,self.android,self.qualidade,self.opcoes_ios,self.verificar):
            w.setEnabled(not ativo)

    def configurar(self):
        i=self.origem.currentIndex()
        apple=bool(i)
        for k,b in enumerate(self.fontes):
            b.setChecked(k==i)
        self.ajustes.setVisible(apple)
        self.palco.setVisible(apple)
        self.ferramentas.setVisible(apple)
        self.receptor.setVisible(i==1)
        self.protocolo.setVisible(i==2)
        self.verificar.setVisible(i==2)
        self.verificar.setEnabled(i==2 and iphone.disponivel(True) and not self.j.modo_simulado)
        self.telefone.setText("USB" if i==2 else "AirPlay")
        self.titulo.setText(self.origem.currentText())
        self.metricas.setText("Resolução  —    FPS  —    Latência  —    Áudio  —" if apple else "")
        taxas=["24","30","60"]+(["90","120"] if i==2 else [])
        if self.limite_ios.count()!=len(taxas):
            self.limite_ios.clear()
            self.limite_ios.addItems(taxas)
            self.limite_ios.setCurrentText("60")
        self.android.setVisible(not apple)
        self.qualidade.setVisible(not apple)
        self.status.clear()
        usb=self.origem.currentIndex()==2
        if apple:
            self.info.setText("Feche o Mirract, conecte o cabo, desbloqueie o iPhone e toque em Confiar." if usb else
                "Na mesma rede Wi-Fi, inicie o receptor e escolha o receptor na Central de Controle → Espelhar a Tela. Use uma rede privada.")
            nativo=iphone.disponivel(usb)
            disponivel=nativo or (not usb and bool(self.ux))
            self.opcoes_ios.setEnabled(nativo)
            self.luz.setEnabled(nativo)
            self.vol.setEnabled(True)
            if not disponivel:
                self.status.setText("Instale o Mirract x64 (API 18) com os componentes Apple e .NET Framework 4.")
            elif nativo:
                self.status.setText("Componente local disponível • Aguardando início")
        else:
            self.info.setText("Ative a depuração no Android e autorize este PC. Para Wi-Fi, informe o endereço de conexão após o pareamento ADB.")
            disponivel=(PASTA/"scrcpy.exe").is_file()
        self.acao.setEnabled(not self.j.modo_simulado and disponivel)
        if not apple and not self.acao.isEnabled():
            self.status.setText("Simulação" if self.j.modo_simulado else "Pacote ausente. Execute python tools/preparar_mobile.py no projeto.")

    def showEvent(self,e):
        self.timer.start()
        self.detectar()

    def hideEvent(self,e):
        if not self.alvo:
            self.timer.stop()

    def consultar(self,args):
        self.adb.setWorkingDirectory(str(PASTA))
        self.adb.start(str(PASTA/"adb.exe"),args)
        self.limite.start(6500)

    def parear(self):
        from PySide6.QtWidgets import QInputDialog
        if self.j.modo_simulado or self.adb.state()!=QProcess.NotRunning:
            return
        try:
            destino=endereco(self.ip.text())
        except ValueError:
            return self.status.setText("Informe o IP e a porta de pareamento exibidos no Android.")
        codigo,ok=QInputDialog.getText(self,"Autorizar este PC",
            "Parear permite depuração neste PC. Digite o código de seis dígitos mostrado pelo seu Android.",QLineEdit.Password)
        if not ok:
            return
        if not re.fullmatch("[0-9]{6}",codigo):
            return self.status.setText("Código inválido.")
        self.consultar(["pair",destino])
        self.limite.start(30000)
        self.adb.write((codigo+"\n").encode("ascii"))
        self.adb.closeWriteChannel()

    def conectar(self):
        if self.adb.state()!=QProcess.NotRunning or self.j.modo_simulado:
            return
        try:
            self.consultar(["connect",endereco(self.ip.text())])
        except ValueError:
            self.status.setText("Informe o IPv4 local e a porta de conexão.")

    def detectar(self):
        if (not self.j.modo_simulado and not self.origem.currentIndex() and self.adb.state()==QProcess.NotRunning
                and self.proc.state()==QProcess.NotRunning and (PASTA/"adb.exe").exists()):
            self.consultar(["devices","-l"])

    def lista(self,*_):
        self.limite.stop()
        texto=bytes(self.adb.readAllStandardOutput()).decode(errors="replace")
        erro=bytes(self.adb.readAllStandardError()).decode(errors="replace")
        if self.origem.currentIndex() or self.parando or self.proc.state()!=QProcess.NotRunning:
            return
        if self.adb.arguments()[0] in ("connect","pair"):
            self.status.setText((texto or erro).strip()[:240] or "Sem resposta do ADB.")
            return
        itens=dispositivos(texto)
        antes=self.aparelho.currentData()
        self.aparelho.clear()
        for serial,nome in itens.items():
            self.aparelho.addItem(nome,serial)
        self.aparelho.setCurrentIndex(max(0,self.aparelho.findData(antes)))
        if not self.parando and self.alvo in itens and self.tentativas<3:
            self.tentativas+=1
            self.executar()
        elif not itens and not self.alvo:
            self.status.setText("Aguardando autorização no Android." if "unauthorized" in texto else "Nenhum Android autorizado detectado.")
        elif itens and not self.alvo and self.status.text().startswith(("Nenhum Android","Aguardando autorização")):
            self.status.setText("Dispositivo disponível.")

    def alternar(self):
        if self.j.modo_simulado or self.parando or not self.acao.isEnabled():
            return
        if self.alvo:
            return self.parar()
        self.tentativas=0
        if self.origem.currentIndex() and iphone.disponivel(self.origem.currentIndex()==2):
            usb=self.origem.currentIndex()==2
            self.alvo="ios-usb" if usb else "ios-airplay"
            self.status.setText("Preparando o componente de captura do iPhone…")
            self.geracao+=1
            token=self.geracao
            def pronto(resultado):
                temp,exe=resultado
                if token!=self.geracao:
                    temp.cleanup()
                    return
                self.ios_temp=temp
                self.comando=(str(exe),["usb" if usb else "airplay",str(self.vol.value()),
                    self.limite_ios.currentText(),str(int(self.video.winId())),str(int(self.separada.isChecked())),
                    ("0","1280","1920","2560")[self.res_ios.currentIndex()],
                    self.receptor.text().strip() or "OpenPeriferic",
                    str(self.protocolo.currentIndex() if usb else 0),str(self.decoder.currentIndex())])
                self.executar()
            def falhou():
                if token==self.geracao:
                    self.parar()
                    self.status.setText("Falha ao preparar a captura. Confira o iPhoneMirror e o .NET Framework.")
            self.j.executar(lambda:iphone.preparar(usb),pronto,falhou)
        elif self.origem.currentIndex()==2:
            self.configurar()
            return
        elif self.origem.currentIndex():
            pin=str(secrets.randbelow(9000)+1000)
            self.alvo="airplay"
            self.comando=(self.ux,["-n","OpenPeriferic","-pin",pin,"-vol",str(self.vol.value()/100)])
            self.status.setText("AirPlay · Escolha OpenPeriferic e informe o PIN "+pin)
        else:
            self.alvo=self.aparelho.currentData()
            if not self.alvo:
                return self.status.setText("Selecione um Android autorizado.")
            args=argumentos(self.alvo,self.modo.currentText(),self.res.currentText(),self.fps.currentText(),
                self.taxa.value(),self.codec.currentText().lower().replace(".",""),
                ["auto","d3d11va","disabled"][self.hw.currentIndex()],
                [k for k,v in self.opcoes.items() if v.isChecked()])
            self.comando=(str(PASTA/"scrcpy.exe"),args)
            self.status.setText("Iniciando captura…")
        self.timer.stop()
        self.bloquear(True)
        self.vol.setEnabled(False)
        self.luz.setEnabled(False)
        self.acao.setStyleSheet("QPushButton{background:#bd3745;color:white;border-radius:10px;padding:9px 16px;}")
        self.acao.setText("Parar espelhamento")
        if not self.ios_nativo():
            self.executar()

    def ios_nativo(self):
        return self.alvo in ("ios-usb","ios-airplay")

    def executar(self):
        exe,args=self.comando
        self.proc.setWorkingDirectory(str(Path(exe).parent))
        self.proc.start(exe,args)

    def enviar(self,cmd):
        if self.ios_nativo() and not self.parando and self.proc.state()==QProcess.Running:
            self.proc.write((cmd+"\n").encode("ascii"))

    def mensagem(self,linha):
        if linha=="STOPPING":
            self.aguardar()
        elif linha=="PANEL":
            if not self.parando:
                self.palco.setCurrentIndex(1)
        elif linha.startswith("STATS|"):
            if self.parando:
                return
            try:
                _,w,h,fps,ms,hz,c=linha.split("|")
                audio=f"{int(hz)/1000:g} kHz × {c}" if int(hz) else "—"
                atraso=ms+" ms" if float(ms)>0 else "—"
            except ValueError:
                return
            if not self.ferramentas.isEnabled():
                self.ferramentas.setEnabled(True)
                self.vol.setEnabled(True)
                self.luz.setEnabled(True)
                if self.luz.value():
                    self.enviar(f"light {self.luz.value()}")
                self.status.setText("Captura ativa" if self.palco.currentIndex() else "Captura ativa em janela separada")
            self.metricas.setText(f"{w} × {h}    •    {fps} FPS recebidos    •    Latência local {atraso}    •    Áudio {audio}")
        elif linha:
            self.status.setText(linha[:340])

    def ler(self):
        dados=bytes(self.proc.readAllStandardOutput())
        if not self.alvo:
            return
        if self.ios_nativo():
            *linhas,self.pendente=(self.pendente+dados).split(b"\n")
            for linha in linhas:
                self.mensagem(linha.decode(errors="replace").strip())
            return
        texto=dados.decode(errors="replace")
        fps=re.findall(r"(\d+) fps",texto,re.I)
        if fps:
            self.tentativas=0
            self.metricas.setText(f"{fps[-1]} FPS · Latência de ponta a ponta indisponível")
        if self.alvo!="airplay" and ("Texture:" in texto or fps):
            self.status.setText("Captura ativa · "+TITULO)
        if "ERROR:" in texto:
            self.status.setText(texto.split("ERROR:")[-1].strip()[:240])

    def erro(self,tipo):
        if tipo==QProcess.FailedToStart:
            self.finalizar()
            self.status.setText("Não foi possível iniciar o receptor. Confira a instalação.")

    def fim(self,codigo,*_):
        if not self.alvo:
            return
        if not self.parando and codigo==2 and not self.ios_nativo() and self.alvo!="airplay" and self.tentativas<3:
            self.status.setText("Conexão perdida. Aguardando o mesmo dispositivo…")
            self.metricas.clear()
            self.timer.start()
            return
        self.ler()
        msg=self.status.text()
        cancelado=self.parando and not self.ios_nativo()
        self.finalizar()
        if codigo and not cancelado:
            self.status.setText("Falha na captura. "+msg)
        elif "restaurar" in msg:
            self.status.setText(msg)

    def aguardar(self):
        if self.parando:
            return
        self.parando=True
        self.segundos=0
        self.timer.stop()
        self.acao.setEnabled(False)
        self.acao.setText("Encerrando…")
        self.ferramentas.setEnabled(False)
        self.palco.setCurrentIndex(0)
        self.metricas.clear()
        self.progresso()
        self.espera.start()

    def progresso(self):
        if self.alvo=="ios-usb":
            msg="Restaurando a conexão USB"
            if self.segundos>=12:
                msg+=" • Verifique se o Windows pediu confirmação"
        else:
            msg="Encerrando a captura"
        if "restaurar" not in self.status.text():
            self.status.setText(f"{msg}  ·  {self.segundos} s")
        self.segundos+=1
        if not self.ios_nativo() and self.segundos==3 and self.proc.state()!=QProcess.NotRunning:
            self.proc.kill()

    def parar(self):
        if self.parando:
            return
        self.geracao+=1
        if self.adb.state()!=QProcess.NotRunning:
            self.adb.kill()
        if self.proc.state()==QProcess.NotRunning:
            self.finalizar()
            return
        self.aguardar()
        if self.ios_nativo():
            self.proc.write(b"stop\n")
            self.proc.closeWriteChannel()
        else:
            self.proc.terminate()

    def finalizar(self):
        self.espera.stop()
        self.parando=False
        self.pendente=b""
        self.alvo=None
        if self.ios_temp:
            self.j.executar(self.ios_temp.cleanup)
            self.ios_temp=None
        if self.isVisible():
            self.timer.start()
        else:
            self.timer.stop()
        self.acao.setText("Iniciar espelhamento")
        self.acao.setStyleSheet("")
        self.ferramentas.setEnabled(False)
        self.palco.setCurrentIndex(0)
        self.bloquear(False)
        self.configurar()
        self.status.setText("Captura encerrada.")

    def encerrar(self):
        self.timer.stop()
        if self.consultando:
            return False
        if self.alvo:
            self.parar()
        if self.adb.state()!=QProcess.NotRunning:
            self.adb.kill()
            return False
        return self.proc.state()==QProcess.NotRunning
