"""Controle de volume por saída do Windows."""
import json
from PySide6.QtWidgets import QInputDialog, QListWidget
from PySide6.QtCore import QTimer, Qt, Signal
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QPushButton, QSlider, QVBoxLayout, QWidget

from periferic import audio
from .icones import BotaoIcone
from .inicio import topo
from .retorno import feito
from .widgets import Painel, Vazio, rotulo


class Som(QWidget):
    mudou = Signal()

    def __init__(self, simulado):
        super().__init__(objectName="transparente")
        self.simulado = simulado
        self.saidas = []
        self.niveis = {"demo": (65, False)}
        self.mudo = False
        v = QVBoxLayout(self)
        v.setContentsMargins(32,28,32,28)
        v.setSpacing(16)
        p = Painel("Saída de áudio")
        p.add(rotulo("Ajuste uma saída sem mudar a saída padrão do Windows.", wrap=True))
        v.addWidget(p)
        self.destino = None
        self.combo = QComboBox()
        self.combo.setPlaceholderText("Selecione uma saída")
        self.combo.setAccessibleName("Saída de áudio")
        self.combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        p.add(self.combo)
        h = QHBoxLayout()
        self.silenciar = BotaoIcone("Silenciar", "volume", acao=lambda: self.aplicar(mudo=not self.mudo))
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setAccessibleName("Volume em porcentagem")
        self.slider.setRange(0,100)
        self.percentual = rotulo("", "h2")
        self.percentual.setFixedWidth(56)
        h.addWidget(self.silenciar)
        h.addWidget(self.slider, 1)
        h.addWidget(self.percentual)
        p.lay.addLayout(h)
        self.balanco=QSlider(Qt.Horizontal)
        self.balanco.setRange(-100,100)
        self.balanco.setToolTip("Equilibra os canais esquerdo e direito no Windows. O centro mantém o mesmo nível.")
        self.balanco.sliderReleased.connect(lambda:self.canais(self.balanco.value()))
        self.rotulo_balanco=p.add(QWidget(objectName="transparente"))
        h=QHBoxLayout(self.rotulo_balanco)
        h.setContentsMargins(0,0,0,0)
        for i,nome in enumerate(("Esquerdo","Balanço","Direito")):
            if i:
                h.addStretch()
            h.addWidget(rotulo(nome))
        p.add(self.balanco)
        h=QHBoxLayout()
        p.lay.addLayout(h)
        self.teste=QPushButton("Teste estéreo",objectName="btn")
        self.teste.setToolTip("Toca um sinal curto à esquerda e depois à direita na saída escolhida.")
        self.teste.clicked.connect(self.estereo)
        h.addWidget(self.teste)
        padrao=QPushButton("Saída padrão no Windows",objectName="btn")
        padrao.setToolTip("Abre as configurações de som para você escolher a saída padrão do Windows.")
        padrao.setEnabled(not simulado)
        padrao.clicked.connect(self.padrao)
        h.addWidget(padrao)
        self.recarregar = BotaoIcone("Atualizar saídas", "girar", "btn", "volta", self.atualizar)
        h.addWidget(self.recarregar)
        h.addStretch()
        self.status = p.add(rotulo("", wrap=True))
        v.addStretch()
        self.combo.currentIndexChanged.connect(self._escolher)
        self.slider.valueChanged.connect(self.ajustar)
        self.timer = QTimer(self)
        self.timer.setInterval(5000)
        self.timer.timeout.connect(self.atualizar)
        self.timer.start()
        self.atualizar()

    def padrao(self):
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices
        QDesktopServices.openUrl(QUrl("ms-settings:sound"))

    def canais(self,valor=None):
        uid=self.combo.currentData()
        ok=bool(uid and not self.simulado)
        if ok:
            try:
                pos=audio.balanco(uid,valor)
                if pos is not None and not self.balanco.isSliderDown():
                    self.balanco.setValue(pos)
            except OSError:
                ok=False
        for w in (self.balanco,self.rotulo_balanco):
            w.setVisible(ok)
        self.teste.setEnabled(ok)

    def estereo(self):
        from PySide6.QtMultimedia import QMediaDevices,QAudioFormat,QAudioSink
        from PySide6.QtCore import QBuffer,QIODevice
        from math import sin,pi
        from array import array
        dev=next((d for d in QMediaDevices.audioOutputs() if bytes(d.id()).decode(errors="replace")==self.combo.currentData()),None)
        fmt=QAudioFormat()
        fmt.setSampleRate(48000)
        fmt.setChannelCount(2)
        fmt.setSampleFormat(QAudioFormat.Int16)
        if not dev or not dev.isFormatSupported(fmt):
            return self.status.setText("Teste estéreo indisponível nesta saída.")
        if hasattr(self,"sink"):
            self.sink.stop()
            self.sink.deleteLater()
        self.sink=QAudioSink(dev,fmt,self)
        self.buffer=QBuffer(self.sink)
        pcm=array("h")
        for canal in (0,1):
            for i in range(24000):
                x=int(3200*sin(2*pi*520*i/48000)*sin(pi*i/16000)**2) if i<16000 else 0
                pcm.extend((0,x) if canal else (x,0))
        self.buffer.setData(pcm.tobytes())
        self.buffer.open(QIODevice.ReadOnly)
        self.sink.start(self.buffer)

    def showEvent(self, event):
        self.atualizar()
        self.timer.setInterval(1400)
        self.timer.start()

    def hideEvent(self, event):
        self.timer.setInterval(5000)
        self.timer.start()

    def atualizar(self):
        if self.slider.isSliderDown() or self.combo.view().isVisible():
            return
        try:
            itens = [audio.Saida("demo","ATK N9 PRO (simulado)",True,True)] if self.simulado else audio.listar()
        except OSError:
            itens = []
        mudou = itens != self.saidas
        if mudou:
            if self.destino is None and itens:
                self.destino = itens[0].id
            self.saidas = list(itens)
            self.combo.blockSignals(True)
            self.combo.clear()
            for item in itens:
                self.combo.addItem(item.nome + ("  ·  Padrão" if item.padrao else ""), item.id)
            self.combo.setCurrentIndex(self.combo.findData(self.destino))
            self.combo.blockSignals(False)
            self.mudou.emit()
        if mudou or self.isVisible() or not self.combo.currentData() or self.simulado:
            self.ler()

    def _escolher(self):
        self.destino = self.combo.currentData()
        self.ler()

    def selecionar(self, uid):
        self.destino = uid or ""
        self.combo.blockSignals(True)
        self.combo.setCurrentIndex(self.combo.findData(self.destino))
        self.combo.blockSignals(False)
        self.ler()

    def ler(self):
        self.aplicar()
        self.canais()

    def ajustar(self, nivel):
        self.aplicar(nivel=nivel)

    def aplicar(self, nivel=None, mudo=None):
        uid = self.combo.currentData()
        try:
            if not uid:
                raise OSError()
            if self.simulado:
                n, m = self.niveis[uid]
                self.niveis[uid] = (n if nivel is None else nivel, m if mudo is None else mudo)
                valor, self.mudo = self.niveis[uid]
            else:
                valor, self.mudo = audio.volume(uid, nivel, mudo)
        except OSError:
            self.slider.setEnabled(False)
            self.silenciar.setEnabled(False)
            self.percentual.setText("—")
            self.status.setText("Saída indisponível. Verifique a conexão ou selecione outra saída.")
            return
        self.slider.setEnabled(True)
        self.silenciar.setEnabled(True)
        self.slider.blockSignals(True)
        self.slider.setValue(valor)
        self.slider.blockSignals(False)
        self.percentual.setText(f"{valor}%")
        self.silenciar.trocar("mudo" if self.mudo else "volume")
        self.silenciar.setText("Ativar som" if self.mudo else "Silenciar")
        self.status.setText("Simulação sem alterar o volume do Windows." if self.simulado else
                            "Som silenciado" if self.mudo else "Volume da saída selecionada")


class Jogos(QWidget):
    def __init__(self, janela):
        super().__init__(objectName="transparente")
        self.janela = janela
        self.som = janela.som
        v = QVBoxLayout(self)
        v.setContentsMargins(32,28,32,28)
        v.setSpacing(16)
        v.addLayout(topo("Jogos e apps", "Salve o volume de uma saída para cada jogo. Ao aplicar, o volume muda "
                         "para todos os aplicativos que usam essa saída.")[0])
        painel = Painel("Perfis de volume")
        self.vazio = painel.add(Vazio("apps", "Nenhum perfil salvo", "Ajuste o volume de uma saída e use Salvar como para guardar o nível com o nome do jogo."))
        self.lista = painel.add(QListWidget())
        barra = QHBoxLayout()
        painel.lay.addLayout(barra)
        self.dependem = []
        for nome, fn in [("Ajustar volume",janela.abrir_som), ("Salvar como…",self.salvar),
                         ("Remover",self.remover), ("Aplicar volume",self.aplicar)]:
            b = QPushButton(nome,objectName="primario" if nome=="Aplicar volume" else "btn")
            b.clicked.connect(fn)
            barra.addWidget(b)
            if nome in ("Remover","Aplicar volume"):
                self.dependem.append(b)
        barra.addStretch()
        v.addWidget(painel)
        v.addStretch()
        self.perfis = [] if janela.modo_simulado else json.loads(janela._cfg.value("audio/jogos","[]"))
        self.exibir()

    def exibir(self):
        self.lista.clear()
        for nome,uid,saida,nivel in self.perfis:
            self.lista.addItem(f"{nome}, {nivel}% em {saida}")
        self.lista.setVisible(bool(self.perfis))
        self.vazio.setHidden(bool(self.perfis))
        for b in self.dependem:
            b.setEnabled(bool(self.perfis))
        if self.perfis:
            self.lista.setCurrentRow(0)

    def gravar(self):
        if not self.janela.modo_simulado:
            self.janela._cfg.setValue("audio/jogos",json.dumps(self.perfis))
        self.exibir()

    def salvar(self):
        nome, ok = QInputDialog.getText(self, "Salvar volume", "Nome do jogo ou aplicativo")
        if not ok or not nome.strip():
            return
        self.som.atualizar()
        if not self.som.slider.isEnabled():
            return self.janela.aviso("Nenhuma saída de áudio disponível.", erro=True)
        saida = self.som.saidas[self.som.combo.currentIndex()]
        self.perfis.insert(0,[nome.strip(),saida.id,saida.nome,self.som.slider.value()])
        self.gravar()
        feito(self.lista,"Volume salvo.")

    def remover(self):
        i = self.lista.currentRow()
        if i >= 0:
            self.perfis.pop(i)
            self.gravar()

    def aplicar(self):
        i = self.lista.currentRow()
        if i < 0:
            return
        _,uid,saida,nivel = self.perfis[i]
        self.som.atualizar()
        if self.som.combo.findData(uid) < 0:
            return self.janela.aviso("A saída salva está desconectada.",erro=True)
        self.janela.abrir_som(uid)
        if self.som.combo.currentData() == uid:
            self.som.aplicar(nivel=nivel)
            if self.som.slider.isEnabled():
                feito(self.som.slider)
