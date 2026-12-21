"""Adaptação de DevicesHome.tsx e styles/home.css do OpenMouse. AGPL-3.0."""
from PySide6.QtCore import Qt, Signal, QPropertyAnimation, QEasingCurve, QTimer
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QPushButton,
                               QScrollArea, QVBoxLayout, QWidget, QMenu)
from contrato import EstadoBateria, Conexao, NOME_CONEXAO
from .widgets import IconeBateria, rotulo, icone
from .produto import Produto


def botao(texto, nome, acao):
    b = QPushButton(texto)
    b.setObjectName(nome)
    b.setCursor(Qt.PointingHandCursor)
    b.clicked.connect(acao)
    return b


class BlocoDispositivo(QFrame):
    abrir = Signal(str)
    buscar = Signal()

    def __init__(self, info, estado, vazio, atalhos=False):
        super().__init__()
        self.info = info
        self.estado = estado
        self.ativo = bool(estado and estado.online)
        self.disponivel = not info or estado is not None or atalhos
        self.setObjectName("cartao")
        self.setProperty("ativo", self.ativo)
        if self.disponivel:
            self.setCursor(Qt.PointingHandCursor)
        v = QVBoxLayout(self)
        m = 22 if vazio else 16
        v.setContentsMargins(m,m,m,m-2)
        v.setSpacing(8)
        cab = QHBoxLayout()
        titulo = f"{info.marca} {info.nome}" if info else "Adicionar dispositivo"
        nome = QLabel(titulo)
        if info:
            nome.setText(nome.fontMetrics().elidedText(titulo,Qt.ElideRight,205))
        nome.setObjectName("titulo" if vazio else "marca")
        nome.setToolTip(titulo)
        cab.addWidget(nome,1)
        if info:
            menu = botao("•••","menuDispositivo",self._menu)
            menu.setAccessibleName("Opções de " + titulo)
            menu.setFixedSize(28,28)
            self.menu = menu
            cab.addWidget(menu)
        v.addLayout(cab)
        if info:
            modo = estado.conexao if estado else info.conexao
            status = "Conectado" if self.ativo else "Desconectado" if estado else "Detectado"
            if estado and not estado.online and not estado.capacidades:
                status = "Sem leitura"
            if (self.ativo or not estado or status == "Sem leitura") and modo != Conexao.DESCONHECIDA:
                status += " | " + NOME_CONEXAO[modo]
            v.addWidget(rotulo(status, "selo" if self.ativo else "meta"),0,Qt.AlignLeft)
            linha = QHBoxLayout()
            linha.setSpacing(6)
            if self.ativo:
                if modo == Conexao.SEM_FIO:
                    sinal = QLabel()
                    sinal.setPixmap(icone("wifi").pixmap(15,15))
                    linha.addWidget(sinal)
                carregando = estado.bateria_estado == EstadoBateria.CARREGANDO
                linha.addWidget(IconeBateria(estado.bateria_percent,carregando))
                pct = "Sem leitura" if estado.bateria_percent is None else f"{estado.bateria_percent}%"
                linha.addWidget(rotulo(pct,"valor"))
                if carregando:
                    linha.addWidget(rotulo("Carregando"))
                if estado.tempo_carga:
                    v.addWidget(rotulo(estado.tempo_carga, "meta", True))
                for valor,unidade in ([] if carregando else [(estado.dpi,"DPI"),(estado.polling_hz,"Hz")]):
                    if valor:
                        linha.addWidget(rotulo(f" ·  {valor} {unidade}"))
            else:
                linha.addWidget(rotulo("ACPI" if info.id=="acpi-teclado" else f"HID  ·  {info.vid_pid.upper()}"))
            linha.addStretch()
            v.addLayout(linha)
        else:
            v.addWidget(rotulo("Conecte o receptor USB e mova o mouse para iniciar a detecção.","valor" if vazio else "meta",True))
        self.arte = Produto(info.id if info else "", tipo=info.tipo if info else "mouse",nome=titulo)
        v.addWidget(self.arte,1)
        texto = "+   Adicionar dispositivo" if not info else "Abrir dispositivo" if self.disponivel else "Somente identificação"
        if info and atalhos and not estado:
            texto = {"controle":"Testar controle","teclado":"Remapear teclas", "headset":"Ajustar volume","mouse":"Mapear botões"}.get(info.tipo,"Ver identificação")
        self.acao = botao(texto,"primario" if vazio or self.ativo else "btn",self._acionar)
        self.acao.setEnabled(self.disponivel)
        self.acao.setFixedHeight(42 if vazio else 34)
        if vazio:
            self.acao.setStyleSheet("min-height:42px; font-size:14px;")
            self.arte.setMaximumHeight(218)
            v.insertStretch(2, 1)
            v.addStretch(1)
        v.addWidget(self.acao)

    def _menu(self):
        menu = QMenu(self)
        menu.setToolTipsVisible(True)
        if self.disponivel:
            menu.addAction("Visão geral",self._acionar)
        menu.addAction("Identificação",self.identificacao)
        menu.addAction("Atualizar dispositivos",self.buscar.emit)
        from .dicas import DICAS
        for acao in menu.actions():
            acao.setToolTip(DICAS[acao.text()])
        menu.exec(self.menu.mapToGlobal(self.menu.rect().bottomRight()))
        menu.deleteLater()

    def identificacao(self):
        from PySide6.QtWidgets import QMessageBox
        from periferic.dispositivos import MARCAS,suporte
        i,e = self.info,self.estado
        dados = [("Marca",i.marca or MARCAS.get(i.vid,"Não informada")),
                 ("Modelo",i.nome),("Categoria",i.tipo.capitalize()),("Identificador",i.vid_pid.upper()),
                 ("Suporte",suporte(i,e)), ("Confiança",i.confianca),
                 ("Identificação",i.criterio or "Sistema"), ("Driver",i.driver),
                 ("Estado",("Conectado" if e.online else "Sem resposta") if e else "Detectado")]
        dados.extend(("Conflito", motivo) for motivo in i.conflitos)
        if e:
            dados.extend([("Conexão",NOME_CONEXAO[e.conexao]),
                          ("Bateria",f"{e.bateria_percent}%" if e.bateria_percent is not None else "Sem leitura"),
                          ("Firmware",e.firmware or "Não informado")])
        if e and i.tipo in ("teclado", "mouse", "headset"):
            dados.append(("Fonte da bateria", e.fonte_bateria or "Sem leitura"))
            dados.extend(("Detalhes", aviso) for aviso in e.avisos)
        caixa = QMessageBox(self)
        caixa.setWindowTitle("Identificação")
        caixa.setTextFormat(Qt.PlainText)
        caixa.setText("\n".join(f"{k}    {v}" for k,v in dados))
        caixa.setIconPixmap(self.arte.grab().scaled(140,160,Qt.KeepAspectRatio,Qt.SmoothTransformation))
        caixa.exec()

    def _acionar(self):
        if self.info:
            if self.disponivel:
                self.abrir.emit(self.info.id)
        else:
            self.buscar.emit()

    def mouseReleaseEvent(self,e):
        if e.button() == Qt.LeftButton and self.rect().contains(e.pos()):
            self._acionar()

    def enterEvent(self,e):
        self.arte.destacar(self.disponivel)

    def leaveEvent(self,e):
        self.arte.destacar(False)


class PaginaHome(QWidget):
    abrir = Signal(str)
    buscar = Signal()

    def __init__(self, atalhos=False):
        super().__init__()
        self.atalhos = atalhos
        self.setObjectName("transparente")
        self.blocos = []
        v = QVBoxLayout(self)
        v.setContentsMargins(32,28,32,48)
        topo = QHBoxLayout()
        textos = QVBoxLayout()
        textos.setSpacing(3)
        textos.addWidget(rotulo("Dispositivos","titulo"))
        self.sub = rotulo("Procurando receptores…")
        textos.addWidget(self.sub)
        topo.addLayout(textos,1)
        self.anterior = botao("‹","seta",lambda: self.passo(-1))
        self.proximo = botao("›","seta",lambda: self.passo(1))
        for b,t in [(self.anterior,"Anterior"),(self.proximo,"Próximo")]:
            b.setAccessibleName(t)
            b.setFixedSize(34,34)
            topo.addWidget(b)
            b.hide()
        v.addLayout(topo)
        v.addStretch()
        self.area = QScrollArea()
        self.area.setFrameShape(QFrame.NoFrame)
        self.area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.area.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.corpo = QWidget()
        self.corpo.setObjectName("transparente")
        self.faixa = QHBoxLayout(self.corpo)
        self.faixa.setContentsMargins(0,0,0,0)
        self.faixa.setSpacing(16)
        self.area.setWidget(self.corpo)
        v.addWidget(self.area)
        self.barra = self.area.horizontalScrollBar()
        self.anim = QPropertyAnimation(self.barra,b"value",self)
        self.anim.setDuration(270)
        self.anim.setEasingCurve(QEasingCurve.OutCubic)
        self.barra.valueChanged.connect(self._indicadores)
        self.pontos = QHBoxLayout()
        self.pontos.setSpacing(8)
        v.addLayout(self.pontos)
        v.addStretch()

    def definir(self, infos, estados):
        self.sub.setText("Selecione um dispositivo para ver a bateria e as configurações." if infos else "Conecte seu dispositivo.")
        for b in self.blocos:
            self.faixa.removeWidget(b)
            b.hide()
            b.deleteLater()
        self.blocos.clear()
        for info in [*infos,None]:
            bloco = BlocoDispositivo(info, estados.get(info.id) if info else None, not infos, self.atalhos)
            bloco.abrir.connect(self.abrir)
            bloco.buscar.connect(self.buscar)
            self.faixa.addWidget(bloco)
            self.blocos.append(bloco)
        self._ajustar()

    def resizeEvent(self,e):
        super().resizeEvent(e)
        QTimer.singleShot(0,self._ajustar)

    def _ajustar(self):
        if not self.blocos:
            return
        n = len(self.blocos)
        w = self.width()-64
        col = max(1,min(n,(w+16)//296))
        largura = min(420 if n==1 else 330,(w-16*(col-1))//col)
        altura = min(max(380,int(self.height()*(.68 if n==1 else .58))),self.height()-150 if self.height()>530 else 380,560)
        self.area.setFixedWidth(col*(largura+16)-16)
        self.layout().setAlignment(self.area,Qt.AlignHCenter)
        w = self.area.width()
        self.area.setFixedHeight(altura)
        for b in self.blocos:
            b.setFixedSize(largura,altura)
        self.corpo.setFixedSize(max(w,(largura+16)*n-16),altura)
        self.area.setAlignment(Qt.AlignCenter)
        self.faixa.setAlignment(Qt.AlignCenter)
        self.distancia = largura+16
        self.paradas = [i*self.distancia for i in range(n-col)] + [max(0,self.corpo.width()-w)]
        for b in (self.anterior,self.proximo):
            b.setVisible(n>col)
        while self.pontos.count():
            item = self.pontos.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.pontos.addStretch()
        self.dots = []
        if n>col:
            for i,x in enumerate(self.paradas):
                b = botao("","ponto",lambda checked=False,x=x:self._ir(x))
                b.setAccessibleName(f"Posição {i+1}")
                b.setCheckable(True)
                self.pontos.addWidget(b)
                self.dots.append(b)
        self.pontos.addStretch()
        self._indicadores()
        self.barra.setValue(self.paradas[self.indice])

    def _indicadores(self):
        if not hasattr(self,"paradas"):
            return
        self.indice = min(range(len(self.paradas)),key=lambda i:abs(self.paradas[i]-self.barra.value()))
        self.anterior.setEnabled(self.indice>0)
        self.proximo.setEnabled(self.indice<len(self.paradas)-1)
        for i,b in enumerate(self.dots):
            b.setChecked(i==self.indice)
            b.setFixedSize(16 if b.isChecked() else 6,6)

    def passo(self,delta):
        self._ir(self.paradas[max(0,min(len(self.paradas)-1,self.indice+delta))])

    def _ir(self,x):
        self.anim.stop()
        if not getattr(self.window(),"animacoes",True):
            self.barra.setValue(x)
            return
        self.anim.setStartValue(self.barra.value())
        self.anim.setEndValue(x)
        self.anim.start()
