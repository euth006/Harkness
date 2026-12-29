"""Captura em janela separada. ADB lista apenas aparelhos já autorizados."""
from functools import cached_property
from pathlib import Path
import ipaddress
import re
import shutil
import secrets
from time import monotonic
from periferic import externos,iphone
from PySide6.QtCore import QSettings, QProcess, QTimer, Qt
from PySide6.QtWidgets import (QWidget,QVBoxLayout,QHBoxLayout,QFormLayout,QComboBox,
                               QPushButton,QCheckBox,QSpinBox,QLineEdit,QStackedWidget,QLabel)
from .widgets import Painel,rotulo

TITULO = "Harkness • Captura"
CHAVE_BORDAS = "espelhamento/iosSemBordas"
# Dê ao USB tempo para restaurar a conexão sem prender a interface.
PARADA_MS = 350
PARADA_USB_MS = 1500
RESTAURACAO_USB_MS = 25000
# Segundos antes de cada nova tentativa. O iPhone leva uns 6 s para voltar ao modo normal.
ESPERAS = (3,6,12)
VIDEO_ESTAVEL = 60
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
        self.forcado=False
        self.pendente=b""
        self.consultando=False
        self.espera=QTimer(self,singleShot=True)
        self.espera.timeout.connect(self.forcar_parada)
        self.inicio_receptor=QTimer(self,singleShot=True,interval=12000)
        self.inicio_receptor.timeout.connect(self.receptor_travado)
        self.inicio_expirou=False
        self.alvo=None
        self.comando=None
        self.tentativas=0
        self.ios_temp=None
        self.geracao=0
        self.tentar_uxplay=False
        self.motor=None
        self.modelo_ios=("iPhone",None)
        self.perfil_externo=None
        self.montando=False
        self.cfg=None
        self.rede_lenta=False
        self.adb=QProcess(self)
        self.limite=QTimer(self,singleShot=True,interval=6500)
        self.limite.timeout.connect(self.adb.kill)
        self.adb.finished.connect(self.lista)
        self.adb.errorOccurred.connect(lambda *_:self.status.setText("ADB indisponível. Confira o pacote Android."))
        self.proc=QProcess(self)
        self.proc.setProcessChannelMode(QProcess.MergedChannels)
        self.proc.started.connect(self.ao_iniciar)
        self.proc.readyReadStandardOutput.connect(self.ler)
        self.proc.finished.connect(self.fim)
        self.proc.errorOccurred.connect(self.erro)
        self.timer=QTimer(self,interval=4000)
        self.timer.timeout.connect(self.detectar)
        v=QVBoxLayout(self)
        v.setContentsMargins(0,0,0,0)
        v.setSpacing(16)
        topo=QHBoxLayout()
        topo.addWidget(rotulo("Espelhamento","titulo"),1)
        self.sem_bordas_ios=QCheckBox("Sem bordas")
        self.sem_bordas_ios.setToolTip("Remove o contorno da prévia e da janela de captura. Em tela cheia, a moldura fica sempre oculta.")
        cfg_janela=getattr(j,"_cfg",None)
        self.sem_bordas_ios.setChecked(cfg_janela.value(CHAVE_BORDAS,True,type=bool) if cfg_janela else True)
        self.sem_bordas_ios.toggled.connect(self.alterar_bordas)
        topo.addWidget(self.sem_bordas_ios)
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
            b.setMinimumHeight(40)
            b.setStyleSheet("text-align:left;")
            b.setToolTip(("Android via USB ou depuração Wi-Fi","Receber pela rede local","Usar o cabo de dados Apple")[i])
            b.clicked.connect(lambda _,k=i:self.selecionar(k))
            self.fontes.append(b)
        self.rotulo_motor=fontes.add(rotulo("Receptor AirPlay"))
        self.motor_airplay=fontes.add(QComboBox())
        for nome,chave in (("Automático","auto"),("Harkness","harkness"),("Padrão","padrao"),
                           ("UxPlay integrado","uxplay"),("UxPlay externo","externo")):
            self.motor_airplay.addItem(nome,chave)
        self.motor_airplay.setToolTip("Automático usa o receptor do Harkness. Sem ele, tenta o padrão e depois o UxPlay integrado. O UxPlay externo usa sua própria janela.")
        self.religar=QTimer(self,singleShot=True)
        self.religar.timeout.connect(self.reconectar)
        self.esquecer_quedas()
        self.auto=fontes.add(QCheckBox("Reconectar se cair"))
        self.auto.setChecked(True)
        self.auto.setToolTip("Reinicia a captura até 3 vezes quando a conexão cai sozinha.")
        self.externo=fontes.add(rotulo("",wrap=True))
        self.externo.setOpenExternalLinks(True)
        self.info=fontes.add(rotulo("",wrap=True))
        self.info.setMinimumHeight(112)
        fontes.lay.addStretch()
        self.verificar=fontes.add(QPushButton("Verificar USB",objectName="btn"))
        self.verificar.clicked.connect(self.diagnostico)
        self.painel_video=p=Painel()
        corpo.addWidget(p,1)
        self.ferramentas=QWidget()
        barra=QHBoxLayout(self.ferramentas)
        barra.setContentsMargins(0,0,0,0)
        for nome,cmd,dica in (("Janela","window","Mostrar a captura independente para OBS"),("Salvar PNG","shot","Salvar o quadro original na pasta Imagens"),("Tela cheia","full","Expandir a captura. Esc restaura a janela.")):
            b=QPushButton(nome,objectName="btn")
            b.clicked.connect(lambda _,c=cmd:self.enviar(c))
            b.setToolTip(dica)
            barra.addWidget(b)
        self.ocultar=QCheckBox("Ocultar prévia")
        self.ocultar.setToolTip("Desanexa apenas a prévia interna. Mantenha a janela do OBS aberta.")
        self.ocultar.toggled.connect(self.sincronizar_previa)
        barra.addWidget(self.ocultar)
        p.add(self.ferramentas)
        self.ferramentas.setEnabled(False)
        self.palco=p.add(QStackedWidget())
        self.palco.setMinimumHeight(252)
        espera=QWidget()
        centro=QVBoxLayout(espera)
        centro.addStretch()
        self.telefone=QLabel(alignment=Qt.AlignCenter)
        self.telefone.setFixedSize(68,122)
        self.telefone.setStyleSheet("color:#abadb9; border:2px solid rgba(255,255,255,46);border-radius:15px;background:rgba(0,0,0,71);")
        centro.addWidget(self.telefone,0,Qt.AlignCenter)
        self.titulo=QLabel(alignment=Qt.AlignCenter)
        self.titulo.setStyleSheet("color:#f5f5f5;font-size:16px;padding:6px;background:transparent")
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
        self.opcoes["window-borderless"].setChecked(True)
        self.qualidade.lay.addLayout(h)
        self.ajustes=Painel("Projeção")
        self.ajustes.setFixedWidth(210)
        corpo.addWidget(self.ajustes)
        self.opcoes_ios=QWidget()
        cfg=QVBoxLayout(self.opcoes_ios)
        cfg.setContentsMargins(0,0,0,0)
        self.ajustes.add(self.opcoes_ios)
        self.receptor=QLineEdit("Harkness")
        self.receptor.setMaxLength(32)
        self.receptor.setToolTip("Nome anunciado no menu Espelhar a Tela do iPhone.")
        cfg.addWidget(self.receptor)
        self.protocolo=QComboBox()
        self.protocolo.addItems(["USB • Demo","USB • AirPlay"])
        self.protocolo.setCurrentIndex(1)
        self.protocolo.setToolTip("AirPlay usa o cabo USB, sem Wi-Fi. Se o aparelho não exibir vídeo, tente Demo.")
        cfg.addWidget(self.protocolo)
        self.decoder=QComboBox()
        self.decoder.addItems(["Automático","Preferir GPU","Software"])
        self.decoder.activated.connect(lambda i:self.enviar(f"decoder {i}"))
        self.ajustes.add(rotulo("Decodificador"))
        self.ajustes.add(self.decoder)
        self.limite_ios=QComboBox()
        self.limite_ios.setToolTip("Máximo de FPS da renderização local. A taxa enviada depende do iPhone.")
        self.rotulo_fps=rotulo("Limite local • FPS")
        cfg.addWidget(self.rotulo_fps)
        cfg.addWidget(self.limite_ios)
        self.res_ios=QComboBox()
        self.res_ios.addItems(["Nativa","720p","1080p","1440p"])
        self.res_ios.setToolTip("Limita o lado maior da imagem renderizada, sem alterar a captura PNG.")
        self.rotulo_res=rotulo("Resolução local")
        cfg.addWidget(self.rotulo_res)
        cfg.addWidget(self.res_ios)
        self.res_airplay=QComboBox()
        self.res_airplay.setToolTip("Resolução solicitada ao conectar. O iPhone decide a resolução e o bitrate efetivos.")
        cfg.addWidget(self.res_airplay)
        self.rotulo_bitrate=rotulo("Taxa de bits • teste")
        self.bitrate=QComboBox()
        for mbps in (0,5,10,20,40,80):
            self.bitrate.addItem(f"Até {mbps} Mbps" if mbps else "Automática",mbps)
        self.bitrate.setToolTip("O AirPlay não permite escolher a taxa de bits. O limite freia a recepção para o iPhone comprimir mais; se a imagem atrasar, volte para Automática.")
        self.bitrate.activated.connect(lambda _:self.enviar(f"bitrate {self.bitrate.currentData()}"))
        cfg.addWidget(self.rotulo_bitrate)
        cfg.addWidget(self.bitrate)
        self.cheia_ios=QCheckBox("Iniciar em tela cheia")
        self.cheia_ios.setToolTip("Abre a captura em tela cheia. Use F11 ou clique duas vezes para voltar.")
        cfg.addWidget(self.cheia_ios)
        self.separada=QCheckBox("Janela para OBS")
        self.separada.setToolTip("Abre a janela independente junto com a prévia.")
        self.separada.setChecked(True)
        cfg.addWidget(self.separada)
        self.stream=QCheckBox("Modo Stream · OBS")
        self.stream.setToolTip("Mantém uma saída independente. Minimize só o aplicativo principal.")
        self.stream.toggled.connect(self.separada.setDisabled)
        cfg.addWidget(self.stream)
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
        self.cores=[self.luz]
        self.formulario=QWidget()
        campos=QFormLayout(self.formulario)
        campos.setContentsMargins(0,0,0,0)
        for nome, minimo in (("Contraste",0),("Saturação",0),("Gama",50)):
            c=QSpinBox()
            c.setRange(minimo,200)
            c.setValue(100)
            c.setSuffix("%")
            c.setToolTip(nome+" da imagem espelhada. O ajuste padrão é 100%.")
            campos.addRow(nome,c)
            self.cores.append(c)
        restaurar=QPushButton("Restaurar cores",objectName="btn")
        restaurar.clicked.connect(self.restaurar_cores)
        campos.addRow(restaurar)
        self.ajustes.add(self.formulario)
        self.ajustes.lay.addStretch()
        self.vol.valueChanged.connect(lambda n:self.enviar(f"volume {n}"))
        for c in self.cores:
            c.valueChanged.connect(self.aplicar_cores)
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
        self.motor_airplay.currentIndexChanged.connect(self.configurar)
        self.lembrar()

    def lembrar(self):
        """Devolve as opções da última vez e grava cada mudança na hora."""
        cfg=getattr(self.j,"_cfg",None)
        self.cfg=cfg if isinstance(cfg,QSettings) and not self.j.modo_simulado else None
        # O modo vem antes: ele altera resolução, FPS e taxa.
        guardar={k:getattr(self,k) for k in ("modo","res","fps","codec","hw","taxa","motor_airplay","receptor","protocolo",
                 "decoder","res_ios","bitrate","auto","cheia_ios","separada","stream","vol","origem")}
        guardar.update({"android-"+k:c for k,c in self.opcoes.items()})
        guardar.update(zip(("brilho","contraste","saturacao","gama"),self.cores))
        for nome,w in guardar.items():
            self.devolver(nome,w)
        self.configurar()
        for nome,w in guardar.items():
            sinal=next(getattr(w,x) for x in ("currentIndexChanged","valueChanged","toggled","textChanged") if hasattr(w,x))
            sinal.connect(lambda _,n=nome,w=w:self.gravar(n,w))
        for nome in ("limite_ios","res_airplay"):
            w=getattr(self,nome)
            w.currentIndexChanged.connect(lambda _,n=nome,w=w:self.gravar(self.por_fonte(n),w))

    def por_fonte(self,nome):
        """FPS e perfil têm listas diferentes no cabo e em cada receptor."""
        return f"{nome}-{'usb' if self.origem.currentIndex()==2 else self.perfil_externo}"

    @staticmethod
    def chave(w,i):
        return str(w.itemText(i) if w.itemData(i) is None else w.itemData(i))

    def gravar(self,nome,w):
        if self.cfg is None or self.montando:
            return
        self.cfg.setValue("espelhamento/"+nome,self.chave(w,w.currentIndex()) if isinstance(w,QComboBox) else
                          w.isChecked() if isinstance(w,QCheckBox) else w.value() if isinstance(w,QSpinBox) else w.text())

    def devolver(self,nome,w):
        valor=self.cfg.value("espelhamento/"+nome) if self.cfg is not None else None
        if valor is None:
            return
        if isinstance(w,QComboBox):
            i=next((i for i in range(w.count()) if self.chave(w,i)==str(valor)),-1)
            if i>=0:
                w.setCurrentIndex(i)
        elif isinstance(w,QCheckBox):
            w.setChecked(str(valor).lower()=="true")
        elif isinstance(w,QSpinBox):
            try:
                w.setValue(int(valor))
            except ValueError:
                pass
        else:
            w.setText(str(valor))

    @cached_property
    def ux(self):
        """Só o AirPlay usa; procurar no PATH inteiro leva quase 0,1 s."""
        return shutil.which("uxplay.exe")

    def alterar_bordas(self,sem_bordas):
        cfg=getattr(self.j,"_cfg",None)
        if cfg is not None:
            cfg.setValue(CHAVE_BORDAS,sem_bordas)
        self.moldura_previa()
        self.enviar("borderless "+str(int(sem_bordas)))

    def moldura_previa(self):
        i=self.origem.currentIndex()
        ocultar=self.sem_bordas_ios.isChecked() and (i==2 or (i==1 and self.motor in ("harkness","padrao","uxplay")))
        self.painel_video.setStyleSheet("QFrame#painel {border:none; border-radius:0; background:transparent;}" if ocultar else "")
        margem=0 if ocultar else 16
        self.painel_video.lay.setContentsMargins(margem,margem,margem,margem)
        self.palco.setStyleSheet("QStackedWidget{background:black;border:none;border-radius:0;}" if ocultar else
                                 "QStackedWidget{background:#0f0f0f;border-radius:15px;}")

    def aplicar_cores(self):
        self.enviar("color "+" ".join(str(c.value()) for c in self.cores))

    def restaurar_cores(self):
        for c,n in zip(self.cores,(0,100,100,100)):
            c.blockSignals(True)
            c.setValue(n)
            c.blockSignals(False)
        for nome,c in zip(("brilho","contraste","saturacao","gama"),self.cores):
            self.gravar(nome,c)
        self.aplicar_cores()

    def sincronizar_previa(self):
        if self.ios_nativo() and (self.stream.isChecked() or self.separada.isChecked()):
            mostrar = not self.ocultar.isChecked() and self.isVisible() and not self.window().isMinimized()
            self.enviar("panel "+str(int(mostrar)))
            self.palco.setVisible(not self.ocultar.isChecked())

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
        usb=self.origem.currentIndex()==2
        self.status.setText("Consultando o iPhone e o filtro USB…" if usb else "Verificando receptores e portas locais…")
        def fim(texto="Não foi possível concluir a verificação."):
            self.consultando=False
            self.bloquear(False)
            self.configurar()
            self.status.setText(texto)
        self.j.executar(iphone.diagnosticar if usb else iphone.diagnosticar_airplay,fim,fim)

    def bloquear(self,ativo):
        for w in (*self.fontes,self.origem,self.android,self.qualidade,self.opcoes_ios,self.verificar,self.motor_airplay):
            w.setEnabled(not ativo)

    def configurar_airplay(self):
        motores={"harkness":bool(iphone.proprio()),
                 "padrao":iphone.disponivel(False),
                 "uxplay":iphone.disponivel(False,uxplay=True),
                 "externo":bool(self.ux)}
        for chave,instalado in motores.items():
            idx=self.motor_airplay.findData(chave)
            self.motor_airplay.model().item(idx).setEnabled(instalado)
        escolha=self.motor_airplay.currentData()
        if escolha=="auto":
            escolha=next((k for k,ok in motores.items() if ok),None)
        self.motor=escolha if motores.get(escolha) else None
        externo=self.motor=="externo"
        perfil=self.motor if self.motor in ("harkness","externo") else "integrado"
        if self.perfil_externo!=perfil:
            anterior=self.res_airplay.currentData() or (2880 if perfil=="harkness" else 1920)
            self.perfil_externo=perfil
            self.res_airplay.clear()
            if perfil=="harkness":
                for w,_,nome in iphone.RESOLUCOES_ESPELHO:
                    self.res_airplay.addItem(f"{nome} · até {w} px",w)
            elif externo:
                for w in (1280,1920,2560,3840):
                    self.res_airplay.addItem(f"{w} × {w*9//16}",w)
            else:
                for w,h,fps in iphone.PERFIS_AIRPLAY:
                    self.res_airplay.addItem(f"{w} × {h} · {fps} FPS",w)
            idx=self.res_airplay.findData(anterior)
            self.res_airplay.setCurrentIndex(idx if idx>=0 else self.res_airplay.findData(1920))

    def configurar(self):
        self.montando=True
        try:
            self.montar()
        finally:
            self.montando=False

    def montar(self):
        i=self.origem.currentIndex()
        apple=bool(i)
        self.rotulo_motor.setVisible(i==1)
        self.motor_airplay.setVisible(i==1)
        if i==1:
            self.configurar_airplay()
        externo=i==1 and self.motor=="externo"
        proprio=i==1 and self.motor=="harkness"
        for w in (self.rotulo_bitrate,self.bitrate):
            w.setVisible(proprio)
        self.auto.setVisible(not externo)
        self.externo.setText(externos.aviso("ios-usb" if i==2 else f"ios-{self.motor or self.motor_airplay.currentData()}" if i==1 else "android"))
        self.externo.setVisible(bool(self.externo.text()))
        self.moldura_previa()
        for k,b in enumerate(self.fontes):
            b.setChecked(k==i)
        self.ajustes.setVisible(apple)
        self.sem_bordas_ios.setVisible(apple)
        self.palco.setVisible(apple)
        self.ferramentas.setVisible(apple and not externo)
        self.receptor.setVisible(i==1)
        self.protocolo.setVisible(i==2)
        self.res_ios.setVisible(i==2)
        self.res_airplay.setVisible(i==1)
        self.rotulo_res.setText("Perfil AirPlay" if i==1 else "Resolução local")
        self.rotulo_fps.setVisible(i!=1 or externo or proprio)
        self.limite_ios.setVisible(i!=1 or externo or proprio)
        self.rotulo_fps.setText("FPS AirPlay" if i==1 else "Limite local • FPS")
        self.limite_ios.setToolTip("Máximo pedido ao iPhone. 120 só em modelos com tela de 120 Hz, e o iPhone pode enviar menos." if proprio else "FPS solicitados ao iPhone e limite de renderização local." if i==1 else "Limite de renderização local, sem alterar a taxa enviada pelo iPhone.")
        self.verificar.setVisible(apple)
        self.verificar.setText("Verificar USB" if i==2 else "Verificar AirPlay")
        self.verificar.setToolTip("Consulta o aparelho e o filtro USB sem alterar drivers." if i==2 else
                                  "Testa os dois receptores integrados e verifica portas TCP locais sem iniciar o espelhamento.")
        self.verificar.setEnabled(not self.j.modo_simulado and (i==1 or (i==2 and iphone.disponivel(True))))
        self.telefone.setText("USB" if i==2 else "AirPlay")
        self.titulo.setText(self.origem.currentText())
        self.metricas.setText("Resolução  —    FPS  —    Latência  —    Áudio  —" if apple else "")
        taxas=list(iphone.FPS_ESPELHO) if proprio else ["24","30","60"]+(["90","120"] if i==2 else [])
        if [self.limite_ios.itemText(k) for k in range(self.limite_ios.count())]!=taxas:
            self.limite_ios.clear()
            self.limite_ios.addItems(taxas)
            self.limite_ios.setCurrentText("60")
        for nome in ("limite_ios","res_airplay"):
            self.devolver(self.por_fonte(nome),getattr(self,nome))
        self.android.setVisible(not apple)
        self.qualidade.setVisible(not apple)
        self.status.clear()
        usb=self.origem.currentIndex()==2
        if apple:
            self.info.setText("Feche outros espelhadores, conecte o cabo, desbloqueie o iPhone e toque em Confiar." if usb else
                "Na mesma rede Wi-Fi, inicie o receptor e escolha o receptor na Central de Controle → Espelhar a Tela. Use uma rede privada.")
            if usb and iphone.driver_trocado():
                self.info.setText("O driver da Apple deste iPhone foi trocado pelo libusb-win32 (Zadig), e o vídeo pode ficar preto. "
                                  "Restaure o driver da Apple no Gerenciador de Dispositivos e reconecte o cabo.")
            nativo=iphone.disponivel(True) if usb else self.motor in ("harkness","padrao","uxplay")
            disponivel=nativo or externo
            self.opcoes_ios.setEnabled(disponivel)
            self.sem_bordas_ios.setEnabled(nativo)
            self.decoder.setEnabled(disponivel)
            self.decoder.setItemText(1,"Direct3D 11" if externo else "Preferir GPU")
            self.decoder.setToolTip("Plugins do UxPlay externo: Direct3D 11 para GPU, Software para libav. Se faltar um plugin, use Automático." if externo else
                                    "Pode ser alterado durante a captura em receptores compatíveis. Tente Software em caso de falhas de vídeo.")
            self.separada.setEnabled(nativo and not self.stream.isChecked())
            self.luz.setEnabled(nativo)
            self.formulario.setEnabled(nativo)
            self.stream.setEnabled(nativo)
            self.vol.setEnabled(True)
            if not disponivel:
                self.status.setText("Instale o receptor x64 com API 18, o suporte Apple e o .NET Framework 4. Consulte Sobre → Créditos e licenças.")
            elif externo:
                self.status.setText("UxPlay externo • Prévia, bordas e cores controladas pela janela externa.")
            elif not usb:
                nome={"harkness":"Receptor do Harkness","uxplay":"UxPlay integrado"}.get(self.motor,"Receptor padrão")
                self.status.setText(nome+" • Aguardando início")
            else:
                self.status.setText("Componente local disponível • Aguardando início")
        else:
            self.info.setText("Ative a depuração no Android e autorize este PC. Para Wi-Fi, informe o endereço de conexão após o pareamento ADB.")
            disponivel=(PASTA/"scrcpy.exe").is_file()
        self.acao.setEnabled(not self.j.modo_simulado and disponivel)
        if not apple and not self.acao.isEnabled():
            self.status.setText("Simulação" if self.j.modo_simulado else "Pacote ausente. Execute python tools/preparar_mobile.py no projeto.")

    def showEvent(self,e):
        self.sincronizar_previa()
        self.timer.start()
        self.detectar()

    def hideEvent(self,e):
        if self.ios_nativo() and (self.stream.isChecked() or self.separada.isChecked()):
            self.enviar("panel 0")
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
        if not self.parando and self.alvo in itens and self.tentativas<3 and self.auto.isChecked():
            self.tentativas+=1
            self.executar()
        elif not itens and not self.alvo:
            self.status.setText("Aguardando autorização no Android." if "unauthorized" in texto else "Nenhum Android autorizado detectado.")
        elif itens and not self.alvo and self.status.text().startswith(("Nenhum Android","Aguardando autorização")):
            self.status.setText("Dispositivo disponível.")

    def alternar(self):
        if self.j.modo_simulado or not self.acao.isEnabled():
            return
        if self.parando:
            return self.forcar_parada()
        if self.alvo:
            return self.parar()
        self.tentativas=0
        self.esquecer_quedas()
        usb=self.origem.currentIndex()==2
        if usb and iphone.driver_trocado():
            # Sem o driver da Apple nenhum quadro chega; só abriria uma tela preta.
            self.status.setText("O cabo precisa do driver da Apple. Restaure-o e reconecte o iPhone.")
            return
        if usb or (self.origem.currentIndex()==1 and self.motor in ("harkness","padrao","uxplay")):
            self.modelo_ios=("iPhone",None)
            self.rede_lenta=False
            proprio=not usb and self.motor=="harkness"
            uxplay=not usb and self.motor=="uxplay"
            self.tentar_uxplay=(not usb and not uxplay and not proprio and self.motor_airplay.currentData()=="auto"
                                 and iphone.disponivel(False,uxplay=True))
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
                if usb:
                    modo="usb"
                    largura=(0,1280,1920,2560)[self.res_ios.currentIndex()]
                    parametro=self.protocolo.currentIndex()
                    fps=self.limite_ios.currentText()
                else:
                    modo="airplay-uxplay" if uxplay else "airplay"
                    if proprio:
                        largura,parametro,_=iphone.RESOLUCOES_ESPELHO[self.res_airplay.currentIndex()]
                        fps=self.limite_ios.currentText()
                    else:
                        largura,parametro,fps=iphone.PERFIS_AIRPLAY[self.res_airplay.currentIndex()]
                self.comando=(str(exe),[modo,str(self.vol.value()),
                    str(fps),str(int(self.video.winId())),"2" if self.stream.isChecked() else str(int(self.separada.isChecked())),
                    str(largura),
                    self.receptor.text().strip() or "Harkness",
                    str(parametro),str(self.decoder.currentIndex()),
                    str(int(self.sem_bordas_ios.isChecked()))])
                self.executar()
            def falhou():
                if token==self.geracao:
                    self.parar()
                    self.status.setText("Falha ao preparar a captura. Confira o receptor local e o .NET Framework.")
            self.j.executar(lambda:iphone.preparar(usb,uxplay,proprio) if proprio else iphone.preparar(usb,uxplay),pronto,falhou)
        elif self.origem.currentIndex() and self.motor!="externo":
            self.configurar()
            return
        elif self.origem.currentIndex():
            pin=str(secrets.randbelow(9000)+1000)
            self.alvo="airplay"
            nome=self.receptor.text().strip() or "Harkness"
            largura=self.res_airplay.currentData()
            args=["-n",nome,"-nh","-pin",pin,"-vol",str(self.vol.value()/100),
                  *iphone.PLUGINS_UXPLAY[self.decoder.currentIndex()],
                  "-fps",self.limite_ios.currentText(),"-s",f"{largura}x{largura*9//16}"]
            if self.cheia_ios.isChecked():
                args.append("-fs")
            self.comando=(self.ux,args)
            self.status.setText(f"AirPlay · Escolha {nome} e informe o PIN {pin}")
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
        self.decoder.setEnabled(False)
        self.vol.setEnabled(False)
        self.luz.setEnabled(False)
        self.acao.setStyleSheet("QPushButton{background:#c4362d;color:white;border-radius:10px;padding:9px 16px;}")
        self.acao.setText("Parar espelhamento")
        if not self.ios_nativo():
            self.executar()

    def ios_nativo(self):
        return self.alvo in ("ios-usb","ios-airplay")

    def executar(self):
        exe,args=self.comando
        self.proc.setWorkingDirectory(str(Path(exe).parent))
        if self.alvo=="ios-airplay":
            self.inicio_expirou=False
            self.inicio_receptor.start()
        self.proc.start(exe,args)

    def esquecer_quedas(self):
        self.inicio_video=None
        self.teve_video=False
        self.sem_volta=False
        self.quedas=0

    def vai_voltar(self,codigo):
        """Marca nova tentativa se a captura caiu sozinha depois de já ter mostrado vídeo."""
        if self.inicio_video is not None and monotonic()-self.inicio_video>=VIDEO_ESTAVEL:
            self.quedas=0
        self.inicio_video=None
        if (not codigo or self.parando or self.sem_volta or self.inicio_expirou or not self.teve_video
                or not self.ios_nativo() or not self.auto.isChecked() or self.quedas>=len(ESPERAS)):
            return False
        espera=ESPERAS[self.quedas]
        self.quedas+=1
        self.palco.setCurrentIndex(0)
        self.metricas.clear()
        for w in (self.ferramentas,self.decoder,self.vol,self.luz):
            w.setEnabled(False)
        self.status.setText(f"A conexão caiu. Reconectando em {espera} s (tentativa {self.quedas} de {len(ESPERAS)})…")
        self.religar.start(espera*1000)
        return True

    def reconectar(self):
        if not self.alvo or self.parando or self.proc.state()!=QProcess.NotRunning:
            return
        exe,args=self.comando
        self.comando=(exe,[args[0],str(self.vol.value()),*args[2:]])
        self.pendente=b""
        self.executar()

    def receptor_travado(self):
        # O timeout interno não cobre bloqueios dentro da DLL (start/stop).
        # Nunca conta o tempo que o usuário leva para conectar o iPhone.
        if self.alvo=="ios-airplay" and not self.parando and self.proc.state()==QProcess.Running:
            self.inicio_expirou=True
            self.status.setText("O receptor AirPlay não respondeu ao iniciar.")
            self.proc.kill()

    def ao_iniciar(self):
        # No estado Starting o processo ainda pode não ter um PID para kill().
        if self.parando:
            self.forcar_parada()

    def enviar(self,cmd):
        if self.ios_nativo() and not self.parando and self.proc.state()==QProcess.Running:
            self.proc.write((cmd+"\n").encode("ascii"))

    def mensagem(self,linha):
        if linha=="USB_RESTORE" and self.alvo=="ios-usb":
            if self.parando and not self.forcado:
                self.espera.start(RESTAURACAO_USB_MS)
                self.status.setText("Vídeo encerrado. Restaurando a conexão USB do iPhone…")
            return
        if self.parando and "restaurar" not in linha:
            return
        if linha=="STOPPING":
            self.aguardar()
        elif linha=="USB_RETRY" and self.alvo=="ios-usb":
            self.palco.setCurrentIndex(0)
            self.metricas.clear()
            self.ferramentas.setEnabled(False)
            self.decoder.setEnabled(False)
            self.vol.setEnabled(False)
            self.luz.setEnabled(False)
            self.status.setText("Conexão USB interrompida. Restaurando a conexão com o mesmo iPhone…")
        elif linha.startswith("READY|"):
            self.inicio_receptor.stop()
            self.status.setText(linha[6:][:340])
        elif linha=="PANEL":
            self.palco.setCurrentIndex(1)
        elif linha.startswith(("PORTAS|","VIDEO|")):
            return
        elif linha.startswith("APARELHO|"):
            self.modelo_ios=iphone.modelo(linha.split("|")[1])
        elif linha.startswith("REDE|"):
            self.rede_lenta=linha=="REDE|wifi|1"
        elif linha.startswith("ESPERA|"):
            self.palco.setCurrentIndex(0)
            self.metricas.clear()
            for w in (self.ferramentas,self.decoder,self.vol,self.luz):
                w.setEnabled(False)
            self.status.setText(linha[7:][:340])
        elif linha.startswith("STATS|"):
            try:
                _,w,h,fps,ms,hz,c,*mbps=linha.split("|")
                audio=f"{int(hz)/1000:g} kHz × {c}" if int(hz) else "—"
                total=float(mbps[1]) if len(mbps)>1 else -1
                atraso=(f"Atraso total ~{total:.0f} ms (PC {ms} ms)" if total>=0 else
                        "Latência local "+(ms+" ms" if float(ms)>0 else "—"))
            except ValueError:
                return
            if self.inicio_video is None:
                self.inicio_video=monotonic()
                self.teve_video=True
            if not self.ferramentas.isEnabled():
                self.ferramentas.setEnabled(True)
                self.decoder.setEnabled(True)
                if self.cheia_ios.isChecked():
                    self.enviar("full")
                self.vol.setEnabled(True)
                self.luz.setEnabled(True)
                self.ocultar.setEnabled(self.separada.isChecked() or self.stream.isChecked())
                if self.stream.isChecked() or self.ocultar.isChecked():
                    self.sincronizar_previa()
                if [c.value() for c in self.cores] != [0,100,100,100]:
                    self.aplicar_cores()
                if self.motor=="harkness" and self.bitrate.currentData():
                    self.enviar(f"bitrate {self.bitrate.currentData()}")
                nome,rapido=self.modelo_ios
                self.status.setText(("Captura ativa" if self.palco.currentIndex() else "Captura ativa em janela separada")
                    +(f" • {nome}" if self.motor=="harkness" and self.alvo=="ios-airplay" else "")
                    +(" • Este modelo envia até 60 FPS" if rapido is False and self.motor=="harkness" and self.limite_ios.currentText()=="120" else "")
                    +(" • O vídeo chega pelo Wi-Fi do PC. Desligue o Wi-Fi do Windows para usar o cabo de rede e reduzir o atraso." if self.rede_lenta else ""))
            self.metricas.setText(f"{w} × {h}    •    {fps} FPS recebidos    •    {atraso}    •    Áudio {audio}"+(f"    •    {mbps[0]} Mbps" if mbps else ""))
        elif "erro -2105" in linha:
            self.sem_volta=True
            self.status.setText("O cabo conectou, mas o iPhone não enviou imagem. Desbloqueie o iPhone, deixe a tela acesa e inicie de novo.")
        elif linha.endswith(("erro -2104.","erro -116.")):
            self.sem_volta=True
            self.status.setText("O iPhone parou de responder pelo cabo. Reinicie o iPhone, reconecte o cabo e inicie de novo.")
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
        if self.parando:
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
            cancelado=self.parando
            self.finalizar()
            if not cancelado:
                self.status.setText("Não foi possível iniciar o receptor. Confira a instalação.")

    def fim(self,codigo,*_):
        if not self.alvo:
            return
        self.inicio_receptor.stop()
        if not self.parando and codigo==2 and not self.ios_nativo() and self.alvo!="airplay" and self.tentativas<3 and self.auto.isChecked():
            self.status.setText("Conexão perdida. Aguardando o mesmo dispositivo…")
            self.metricas.clear()
            self.timer.start()
            return
        self.ler()
        if (codigo==3 or self.inicio_expirou) and self.alvo=="ios-airplay" and self.tentar_uxplay and not self.parando:
            self.tentar_uxplay=False
            self.pendente=b""
            exe,args=self.comando
            self.comando=(exe,["airplay-uxplay",*args[1:-1],str(int(self.sem_bordas_ios.isChecked()))])
            self.status.setText("O receptor padrão não iniciou. Tentando UxPlay integrado…")
            self.executar()
            return
        if self.vai_voltar(codigo):
            return
        msg=self.status.text()
        cancelado=self.parando
        forcado=self.forcado
        usb=self.alvo=="ios-usb"
        self.finalizar()
        if forcado:
            self.status.setText("Captura encerrada à força."+
                (" Se o iPhone não reaparecer no Windows, reconecte o cabo USB." if usb else ""))
        elif codigo and not cancelado:
            self.status.setText("Falha na captura. "+msg)
        elif "restaurar" in msg:
            self.status.setText(msg)

    def aguardar(self,solicitar=False):
        if self.parando or not self.alvo:
            return
        self.parando=True
        self.inicio_receptor.stop()
        self.timer.stop()
        usb=self.alvo=="ios-usb"
        self.espera.start(PARADA_USB_MS if usb else PARADA_MS)
        # Avise o adaptador antes de ocultar o HWND usado pelo renderizador:
        # mesmo se a janela bloquear, o temporizador nativo já pode atuar.
        if solicitar and self.proc.state()==QProcess.Running:
            if self.ios_nativo():
                self.proc.write(b"stop\n")
                self.proc.closeWriteChannel()
            else:
                self.proc.terminate()
        self.acao.setText("Forçar encerramento")
        self.acao.setToolTip("Encerra agora o processo desta captura, sem aguardar a liberação normal.")
        self.status.setText("Restaurando a conexão USB…" if usb else "Encerrando a captura…")
        self.ferramentas.setEnabled(False)
        self.sem_bordas_ios.setEnabled(False)
        self.decoder.setEnabled(False)
        self.vol.setEnabled(False)
        self.luz.setEnabled(False)
        self.palco.setCurrentIndex(0)
        self.metricas.clear()

    def forcar_parada(self):
        if not self.parando or self.proc.state()!=QProcess.Running:
            return
        self.espera.stop()
        self.forcado=True
        # O job do adaptador encerra os hosts AirPlay. Não mate por nome:
        # o serviço ADB e o auxiliar de restauração USB são independentes.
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
        self.aguardar(solicitar=True)

    def finalizar(self):
        self.religar.stop()
        self.espera.stop()
        self.inicio_receptor.stop()
        self.inicio_expirou=False
        self.tentar_uxplay=False
        self.comando=None
        self.parando=False
        self.forcado=False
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
        self.acao.setToolTip("Inicia ou encerra a transmissão da fonte selecionada.")
        self.acao.setStyleSheet("")
        self.ferramentas.setEnabled(False)
        self.palco.setCurrentIndex(0)
        self.ocultar.setChecked(False)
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
