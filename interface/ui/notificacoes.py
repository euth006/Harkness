from PySide6.QtWidgets import QPushButton,QCheckBox,QComboBox,QSpinBox,QHBoxLayout
from .widgets import Painel,rotulo


class Notificacoes(Painel):
    def __init__(self,j):
        super().__init__("Notificações e sons")
        from .avisos_sonoros import ABERTURA, APLICADO, Sons
        self.sons = Sons(self)
        self.j = j
        self.cfg = j._cfg
        self.anteriores = None
        self.limites = {}
        from PySide6.QtCore import QTimer
        self.estabilizar = QTimer(self, singleShot=True, interval=650)
        self.estabilizar.timeout.connect(self.conexoes)
        self.opcoes = {}
        for chave,texto,padrao in [("geral","Permitir notificações",True),
                                   ("carga","Avisar ao iniciar e concluir o carregamento",True),
                                   ("conectar","Avisar ao conectar",False),
                                   ("desconectar","Avisar ao desconectar",False),
                                   ("somAbertura","Tocar o som de carregamento ao abrir o Harkness",True),
                                   ("somAplicado","Tocar um som quando uma função for aplicada",True),
                                   ("somEntrada","Ativar sons de conexão",True),
                                   ("somSaida","Ativar sons de desconexão",True),
                                   ("transmissao","Silenciar sons com OBS, Streamlabs ou TikTok LIVE Studio abertos",False),
                                   ("jogos","Silenciar no Modo Gamer ou em tela cheia",False)]:
            caixa = self.add(QCheckBox(texto))
            caixa.setChecked(self.cfg.value("avisosUI/"+chave,padrao,type=bool))
            caixa.toggled.connect(lambda valor,k=chave:self.gravar(k,valor))
            self.opcoes[chave] = caixa
        h = QHBoxLayout()
        self.lay.addLayout(h)
        self.volume = QSpinBox()
        self.volume.setRange(0,100)
        self.volume.setSuffix("%")
        self.volume.setPrefix("Volume dos efeitos  ")
        self.volume.setToolTip("Ajusta os sons de abertura, função aplicada, conexão e desconexão sem alterar o volume do Windows.")
        self.volume.setValue(self.cfg.value("avisosUI/volume",45,type=int))
        self.volume.valueChanged.connect(lambda v:self.gravar("volume",v))
        h.addWidget(self.volume)
        for i,n in ((0,"conexão"),(1,"desconexão"),(ABERTURA,"abertura"),(APLICADO,"função aplicada")):
            b = QPushButton("Testar "+n,objectName="btn")
            b.setToolTip("Reproduz o som de "+n+" com o volume escolhido.")
            b.clicked.connect(lambda _,i=i:self.sons.tocar(i))
            h.addWidget(b)
        h = QHBoxLayout()
        self.lay.addLayout(h)
        self.itens = QComboBox()
        self.itens.setToolTip('Escolha o periférico para personalizar seus avisos.')
        self.itens.currentIndexChanged.connect(self.mostrar)
        self.ocultar = QCheckBox("Silenciar dispositivo")
        self.ocultar.toggled.connect(lambda v:self.configurar("mudo",v))
        self.percentual = QSpinBox()
        self.percentual.setToolTip('Define o limite de bateria baixa deste dispositivo. Escolha Padrão para usar o limite geral.')
        self.percentual.setRange(0,100)
        self.percentual.setSuffix("%")
        self.percentual.setSpecialValueText("Padrão")
        self.percentual.valueChanged.connect(lambda v:self.configurar("limite",v))
        h.addWidget(self.itens,1)
        h.addWidget(self.ocultar)
        h.addWidget(rotulo("Bateria"))
        h.addWidget(self.percentual)
        self.mostrar()

    def gravar(self,chave,valor):
        if chave == "geral" and not valor:
            for popup in tuple(getattr(self.j, "popups_carga", ())):
                popup.close()
        if not self.j.modo_simulado:
            self.cfg.setValue("avisosUI/"+chave,valor)

    def configurar(self,k,v):
        id = self.itens.currentData()
        if id:
            if k=="limite":
                self.limites[id] = v
            self.gravar(id+"/"+k,v)
            self.j._avisados.discard(id)

    def mostrar(self):
        id = self.itens.currentData()
        for w in (self.ocultar,self.percentual):
            w.setEnabled(bool(id))
            w.blockSignals(True)
        self.ocultar.setChecked(bool(id and self.cfg.value(f"avisosUI/{id}/mudo",False,type=bool)))
        self.percentual.setValue(self.limites.get(id,self.cfg.value(f"avisosUI/{id}/limite",0,type=int)))
        for w in (self.ocultar,self.percentual):
            w.blockSignals(False)

    def limite(self,id):
        return self.limites.get(id,self.cfg.value(f"avisosUI/{id}/limite",0,type=int)) or self.j.limite

    def definir_limite(self,id,valor):
        self.limites[id] = valor
        self.gravar(id+"/limite",valor)
        self.j._avisados.discard(id)
        if self.itens.currentData()==id:
            self.percentual.blockSignals(True)
            self.percentual.setValue(valor)
            self.percentual.blockSignals(False)

    def permitido(self,id):
        if not self.opcoes["geral"].isChecked() or self.cfg.value(f"avisosUI/{id}/mudo",False,type=bool):
            return False
        return self.permitido_global()

    def permitido_global(self):
        if not self.opcoes["geral"].isChecked():
            return False
        if self.opcoes["jogos"].isChecked():
            if self.j.teclado.motor.gamer:
                return False
            import sys
            if sys.platform=="win32":
                import ctypes as c
                estado = c.c_int()
                if c.windll.shell32.SHQueryUserNotificationState(c.byref(estado))==0 and estado.value in (2,3,4):
                    return False
        return True

    def atualizar(self,infos):
        self.sons.atualizar(infos)
        novos = {i.id:f"{i.marca} {i.nome}".strip() for i in infos}
        atuais = {i.id:(novos[i.id],i.conexao) for i in infos}
        if atuais == getattr(self,"atuais",None):
            return
        self.atuais = atuais
        if self.anteriores is None or self.j.modo_simulado:
            self.anteriores = atuais
        else:
            self.estabilizar.start()
        anterior = self.itens.currentData()
        self.itens.clear()
        for id,nome in novos.items():
            self.itens.addItem(nome,id)
        self.itens.setCurrentIndex(max(0,self.itens.findData(anterior)))
    def conexoes(self):
        from contrato import NOME_CONEXAO
        antes, agora = self.anteriores, self.atuais
        self.anteriores = agora
        for uid in antes.keys() | agora.keys():
            if uid in antes and uid in agora and antes[uid][1] == agora[uid][1]:
                continue
            entrou = uid in agora
            if self.opcoes["conectar" if entrou else "desconectar"].isChecked() and self.permitido(uid):
                nome, modo = (agora if entrou else antes)[uid]
                titulo = "Conectado" if entrou else "Desconectado"
                popup_harkness(self.j, uid, titulo, nome + " · " + NOME_CONEXAO[modo])


def exibir_carga(janela, titulo, nome, e):
    if e.bateria_percent is not None:
        popup_harkness(janela, e.id, titulo, nome, e.bateria_percent,
                       e.bateria_percent < 100, e.tempo_carga)


def popup_harkness(janela, uid, titulo, nome, percentual=None, carregando=False, tempo=None):
    from PySide6.QtCore import Qt, QTimer
    from PySide6.QtWidgets import QApplication, QVBoxLayout
    from . import tema
    from .halo import MARGEM, CartaoHalo
    from .produto import Produto
    from .regua import MiniRegua, cor_carga
    from .widgets import IconeBateria

    ativos = janela.popups_carga
    if any(w.chave == (uid,titulo) and w.isVisible() for w in ativos):
        return
    popup = CartaoHalo(Qt.Tool | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus, 320, (18, 16, 18, 16))
    popup.chave = (uid,titulo)
    popup.setAttribute(Qt.WA_QuitOnClose,False)
    popup.setAttribute(Qt.WA_ShowWithoutActivating)
    popup.setAttribute(Qt.WA_DeleteOnClose)
    popup.setStyleSheet(tema.ESTILO)
    v = popup.v
    v.setSpacing(10)
    h = QHBoxLayout()
    h.setSpacing(12)
    info = next((i for i in getattr(janela, "infos", ()) if i.id == uid), None)
    foto = Produto(uid, mini=True, tipo=info.tipo if info else "mouse", nome=nome)
    foto.setFixedSize(38, 38)
    h.addWidget(foto)
    textos = QVBoxLayout()
    textos.setSpacing(1)
    textos.addWidget(rotulo(titulo, "h2"))
    detalhe = rotulo(nome.replace(" · ", ", "), "pequeno", True)
    detalhe.setTextFormat(Qt.PlainText)
    textos.addWidget(detalhe)
    h.addLayout(textos, 1)
    if percentual is not None:
        if carregando:
            h.addWidget(IconeBateria(percentual, True))
        h.addWidget(rotulo(f"{percentual}%", "h2"))
    v.addLayout(h)
    if percentual is not None:
        v.addWidget(MiniRegua(percentual, tema.INFO if carregando else cor_carga(percentual), 14, onda=False))
    if tempo:
        v.addWidget(rotulo(tempo, "pequeno", True))
    popup.ajustar()
    area = QApplication.primaryScreen().availableGeometry()
    y = min((w.y()+MARGEM for w in ativos if w.isVisible()), default=area.bottom()) - 12 + MARGEM
    if y-popup.height() < area.top():
        for w in tuple(ativos):
            w.close()
        y = area.bottom()-12+MARGEM
    popup.move(area.right() - popup.width() - 14 + MARGEM, y - popup.height())
    ativos.append(popup)
    popup.destroyed.connect(lambda: ativos.remove(popup) if popup in ativos else None)
    popup.show()
    QTimer.singleShot(7500, popup.close)
