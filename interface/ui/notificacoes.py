from PySide6.QtWidgets import QPushButton,QCheckBox,QComboBox,QSpinBox,QHBoxLayout
from .widgets import Painel,rotulo


class Notificacoes(Painel):
    def __init__(self,j):
        super().__init__("Notificações e sons")
        from .avisos_sonoros import Sons
        self.sons = Sons(self)
        self.j = j
        self.cfg = j._cfg
        self.anteriores = None
        self.opcoes = {}
        for chave,texto,padrao in [("geral","Permitir notificações",True),
                                   ("carga","Avisar ao iniciar e concluir o carregamento",True),
                                   ("conectar","Avisar ao conectar",False),
                                   ("desconectar","Avisar ao desconectar",False),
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
        self.volume.setToolTip("Ajusta os sons de conexão e desconexão sem alterar o volume do Windows.")
        self.volume.setValue(self.cfg.value("avisosUI/volume",45,type=int))
        self.volume.valueChanged.connect(lambda v:self.gravar("volume",v))
        h.addWidget(self.volume)
        for i,n in enumerate(("conexão","desconexão")):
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
        for w in (self.itens,self.percentual):
            w.setStyleSheet("background:#191c20;color:#eef0f2;padding:6px;")
        self.mostrar()

    def gravar(self,chave,valor):
        if not self.j.modo_simulado:
            self.cfg.setValue("avisosUI/"+chave,valor)

    def configurar(self,k,v):
        id = self.itens.currentData()
        if id:
            self.gravar(id+"/"+k,v)
            self.j._avisados.discard(id)

    def mostrar(self):
        id = self.itens.currentData()
        for w in (self.ocultar,self.percentual):
            w.setEnabled(bool(id))
            w.blockSignals(True)
        self.ocultar.setChecked(bool(id and self.cfg.value(f"avisosUI/{id}/mudo",False,type=bool)))
        self.percentual.setValue(self.cfg.value(f"avisosUI/{id}/limite",0,type=int))
        for w in (self.ocultar,self.percentual):
            w.blockSignals(False)

    def limite(self,id):
        return self.cfg.value(f"avisosUI/{id}/limite",0,type=int) or self.j.limite

    def permitido(self,id):
        if not self.opcoes["geral"].isChecked() or self.cfg.value(f"avisosUI/{id}/mudo",False,type=bool):
            return False
        return self.permitido_global()

    def permitido_global(self):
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
        if novos==self.anteriores:
            return
        anterior = self.itens.currentData()
        self.itens.clear()
        for id,nome in novos.items():
            self.itens.addItem(nome,id)
        self.itens.setCurrentIndex(max(0,self.itens.findData(anterior)))
        if self.anteriores is not None and not self.j.modo_simulado:
            for id in novos.keys() ^ self.anteriores.keys():
                entrou = id in novos
                chave = "conectar" if entrou else "desconectar"
                if self.opcoes[chave].isChecked() and self.permitido(id):
                    self.j.bandeja.showMessage("Conectado" if entrou else "Desconectado",
                                               (novos if entrou else self.anteriores)[id])
        self.anteriores = novos


def exibir_carga(janela, titulo, nome, e):
    from PySide6.QtCore import Qt, QTimer
    from PySide6.QtWidgets import QApplication, QFrame, QVBoxLayout
    from .widgets import IconeBateria
    from . import tema

    popup = QFrame(janela, Qt.ToolTip | Qt.FramelessWindowHint | Qt.WindowDoesNotAcceptFocus)
    popup.setAttribute(Qt.WA_ShowWithoutActivating)
    popup.setAttribute(Qt.WA_DeleteOnClose)
    popup.setObjectName("popupCarga")
    popup.setStyleSheet(f"#popupCarga {{background:#191c20; border:1px solid {tema.ACCENT}; border-radius:10px;}}")
    popup.setFixedWidth(335)
    v = QVBoxLayout(popup)
    v.setContentsMargins(18,14,18,14)
    h = QHBoxLayout()
    h.addWidget(IconeBateria(e.bateria_percent, e.bateria_percent < 100))
    h.addWidget(rotulo(titulo,"valor"),1)
    v.addLayout(h)
    v.addWidget(rotulo(f"{nome} · {e.bateria_percent}%", "meta", True))
    if e.tempo_carga:
        v.addWidget(rotulo(e.tempo_carga, "meta", True))
    popup.adjustSize()
    area = QApplication.primaryScreen().availableGeometry()
    ativos = janela.popups_carga
    y = min((w.y() for w in ativos), default=area.bottom()) - 12
    popup.move(area.right() - popup.width() - 14, y - popup.height())
    ativos.append(popup)
    popup.destroyed.connect(lambda: ativos.remove(popup))
    popup.show()
    QTimer.singleShot(7500, popup.close)
