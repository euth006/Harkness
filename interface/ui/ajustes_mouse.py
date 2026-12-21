"""Editores nativos do painel do mouse, inspirados no OpenMouse."""
from PySide6.QtCore import Qt, Signal, QPointF,QTimer
from PySide6.QtWidgets import QCheckBox
from . import tema
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import (QColorDialog,QHBoxLayout,QLabel,QLineEdit,QPushButton,QMessageBox,
                               QSlider,QVBoxLayout,QWidget,QSpinBox,QSizePolicy)
from .widgets import Painel, rotulo, Segmentado
from .mapeamentos import combo, TRADUCAO


class Paleta(QWidget):
    terminou = Signal()

    def mouseReleaseEvent(self,e):
        self.terminou.emit()

    mudou = Signal(str)

    def __init__(self):
        super().__init__()
        self.setFixedSize(320,188)
        self.setCursor(Qt.CrossCursor)
        self.h,self.s,self.v = 0,0,1

    def pintar(self,cor):
        self.h,self.s,self.v,_ = QColor(cor).getHsvF()
        self.h = max(0,self.h)
        self.update()

    def paintEvent(self,evento):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        cor = QLinearGradient(0,0,self.width(),0)
        cor.setColorAt(0,Qt.white)
        cor.setColorAt(1,QColor.fromHsvF(self.h,1,1))
        p.fillRect(self.rect(),cor)
        preto = QLinearGradient(0,0,0,self.height())
        preto.setColorAt(0,QColor(0,0,0,0))
        preto.setColorAt(1,Qt.black)
        p.fillRect(self.rect(),preto)
        ponto = QPointF(self.width()*self.s,self.height()*(1-self.v))
        for c,r in [(Qt.black,6),(Qt.white,5)]:
            p.setPen(QPen(c,1.5))
            p.drawEllipse(ponto,r,r)
        p.end()

    def mousePressEvent(self,e):
        self.s = max(0,min(1,e.position().x()/self.width()))
        self.v = max(0,min(1,1-e.position().y()/self.height()))
        self.emitir()

    mouseMoveEvent = mousePressEvent

    def emitir(self):
        self.update()
        self.mudou.emit(QColor.fromHsvF(self.h,self.s,self.v).name())


class Luz(Painel):
    solicitado = Signal(dict)

    def __init__(self,pagina,teclado=False):
        super().__init__("Iluminação do teclado" if teclado else "Iluminação do mouse")
        self.teclado = teclado
        self.previa = False
        self.pg = pagina
        self.assinatura = None
        self.modelo = None
        if not teclado and getattr(getattr(pagina,"info",None),"tipo",None)=="mouse":
            from .mouse3d import Mouse3D
            self.modelo = Mouse3D(pagina.info.id,iluminacao=True)
            self.lay.addWidget(self.modelo)
        self.efeitos = QVBoxLayout()
        self.lay.addLayout(self.efeitos)
        self.aviso = self.add(rotulo("Somente prévia. O driver deste dispositivo ainda não oferece controle RGB.", "meta", True))
        self.aviso.hide()
        self.paleta = self.add(Paleta())
        self.paleta.setToolTip('Clique ou arraste para ajustar a saturação e a luminosidade da cor.')
        self.matiz = self.add(QSlider(Qt.Horizontal))
        self.matiz.setToolTip('Escolha o tom da iluminação antes de ajustar a cor na paleta.')
        self.matiz.setFixedWidth(320)
        self.matiz.setRange(0,359)
        self.matiz.setStyleSheet("QSlider::groove:horizontal{height:12px;border-radius:4px;background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 red,stop:.167 yellow,stop:.333 lime,stop:.5 cyan,stop:.667 blue,stop:.833 magenta,stop:1 red);} QSlider::sub-page:horizontal{background:transparent;} QSlider::handle:horizontal{width:6px;border:2px solid white;background:transparent;margin:-3px 0;}")
        self.matiz.valueChanged.connect(self.tonalidade)
        self.paleta.mudou.connect(self.mostrar)
        h = QHBoxLayout()
        self.amostra = QLabel()
        self.amostra.setFixedSize(32,32)
        self.hex = QLineEdit()
        self.hex.setToolTip('Digite a cor em formato hexadecimal, por exemplo #00FF80.')
        self.hex.setMaxLength(7)
        self.hex.setFixedWidth(112)
        self.hex.setStyleSheet("background:#101114;color:white;border-radius:5px;padding:7px;")
        self.hex.editingFinished.connect(self.digitar)
        h.addWidget(self.amostra)
        h.addWidget(self.hex)
        h.addStretch()
        self.aplicar = QPushButton("Aplicar iluminação" if teclado else "Adicionar alteração",objectName="primario")
        self.aplicar.setVisible(not pagina.janela.instantaneo)
        self.paleta.terminou.connect(self.automatico)
        self.matiz.sliderReleased.connect(self.automatico)
        self.hex.editingFinished.connect(self.automatico)
        self.aplicar.clicked.connect(self.enviar)
        h.addWidget(self.aplicar)
        self.lay.addLayout(h)

    def automatico(self):
        if not self.previa and self.pg.janela.instantaneo and self.isEnabled() and self.isVisible():
            self.enviar()

    def mostrar(self,cor):
        self.hex.setText(cor)
        self.amostra.setStyleSheet(f"background:{cor};border-radius:6px;")
        self.cor = cor
        self.prever()

    def prever(self):
        if self.modelo and hasattr(self,"cor") and hasattr(self,"modo"):
            self.modelo.iluminar(self.cor,self.modo,getattr(self,"brilho",100))

    def digitar(self):
        cor = self.hex.text().strip()
        if len(cor)!=7 or not cor.startswith("#") or not QColor.isValidColorName(cor):
            self.mostrar(self.cor)
            return
        self.paleta.pintar(cor)
        self.matiz.blockSignals(True)
        self.matiz.setValue(round(359*self.paleta.h))
        self.matiz.blockSignals(False)
        self.mostrar(cor)

    def tonalidade(self,n):
        self.paleta.h = n/360
        self.paleta.emitir()

    def efeito(self,modo):
        self.modo = modo
        self.prever()
        self.br.setEnabled(modo!="Off")
        for w in (self.paleta,self.matiz,self.hex,self.amostra):
            w.setVisible(modo in self.coloridos)

    def atualizar(self,e,editar,previa=False):
        self.previa = previa
        self.aviso.setVisible(previa)
        self.aplicar.setVisible(not previa and not self.pg.janela.instantaneo)
        ok = bool(e.luz.get("modes") and e.luz.get("levels"))
        self.setVisible(ok)
        self.setEnabled(editar)
        self.setToolTip("O modelo não confirmou controle de iluminação." if previa else "")
        assinatura = (e.id,str(e.luz),e.cor,previa)
        if not ok or assinatura == self.assinatura:
            return
        self.assinatura = assinatura
        while self.efeitos.count():
            self.efeitos.takeAt(0).widget().deleteLater()
        nomes = {"Static":"Estático","Breathing single":"Respiração simples","Neon":"Neon","Off":"Desligado"}
        self.coloridos = e.luz.get("colors", [])
        self.somente_cor = e.luz.get("somente_cor", False)
        self.brilho = e.luz.get("brightness") or e.luz["levels"][-1]
        efeitos = Segmentado([(m,nomes.get(m,m)) for m in e.luz["modes"]],e.luz["mode"])
        self.seletor = efeitos
        efeitos.mudou.connect(self.efeito)
        self.br = Segmentado([(n,f"{n}%") for n in e.luz["levels"]],self.brilho)
        self.br.mudou.connect(lambda valor:setattr(self,"brilho",valor))
        self.br.mudou.connect(lambda _:self.prever())
        self.br.mudou.connect(self.automatico)
        efeitos.mudou.connect(self.automatico)
        for grupo in (efeitos,self.br):
            grupo.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Fixed)
            for i in range(grupo.layout().count()):
                grupo.layout().setStretch(i,1)
        for w in (rotulo("Efeito"),efeitos,rotulo("Brilho"),self.br):
            w.setStyleSheet("QPushButton#chave{padding:0 6px;}")
            self.efeitos.addWidget(w)
        self.mostrar(e.cor or "#ffffff")
        self.digitar()
        self.efeito(e.luz["mode"])

    def enviar(self):
        if self.previa or not self.isEnabled():
            return
        self.digitar()
        valor = {"mode":self.modo,"brightness":self.brilho if self.modo!="Off" else None,
                 "color":self.cor if self.modo in self.coloridos else None}
        if self.teclado:
            self.solicitado.emit(valor)
        elif self.somente_cor:
            canais = QColor(self.cor).getRgb()[:3]
            cor = QColor(*(round(c*self.brilho/100) for c in canais)).name()
            self.pg._ajustar(self.pg.janela.backend.definir_cor,cor,None)
        else:
            self.pg._ajustar(self.pg.janela.backend.definir_luz,valor)


class CampoDpi(QSpinBox):
    def __init__(self,opcoes):
        super().__init__()
        self.opcoes = sorted(set(opcoes))
        self.setRange(self.opcoes[0],self.opcoes[-1])

    def stepBy(self,passos):
        from bisect import bisect_left,bisect_right
        i = (bisect_right(self.opcoes,self.value())-1 if passos>0
             else bisect_left(self.opcoes,self.value()))
        self.setValue(self.opcoes[max(0,min(len(self.opcoes)-1,i+passos))])


class Estagios(Painel):
    def __init__(self,pg):
        super().__init__("Sensibilidade")
        self.pg = pg
        self.quantidade = QHBoxLayout()
        self.lay.addLayout(self.quantidade)
        self.resumo = self.add(rotulo(""))
        self.linhas = QVBoxLayout()
        self.lay.addLayout(self.linhas)
        self.assinatura = None

    def atualizar(self,e,editar):
        self.setEnabled(editar)
        valor=f"{e.dpi:,}".replace(",",".") if e.dpi else "—"
        self.resumo.setText(f"{valor} DPI     ·     Clique no número para ativar o estágio.")
        if "estagio" not in e.capacidades:
            self.resumo.setText(f"{valor} DPI   ·   Sensibilidade atual")
        assinatura = (e.max_estagios,tuple(e.dpi_estagios),tuple(e.dpi_opcoes),tuple(e.cores_dpi),tuple(sorted(e.capacidades)))
        if assinatura == self.assinatura:
            for n,(linha,numero) in enumerate(self.controle_estagios,1):
                if numero.isChecked()!=(n==e.estagio_ativo):
                    self.realcar(linha,numero,n==e.estagio_ativo)
            return
        self.controle_estagios=[]
        self.assinatura = assinatura
        while self.quantidade.count():
            antigo = self.quantidade.takeAt(0).widget()
            antigo.hide()
            antigo.deleteLater()
        if e.max_estagios and e.dpi_estagios:
            atual = len(e.dpi_estagios)
            self.quantidade.addWidget(rotulo(f"Estágios em uso   {atual} / {e.max_estagios}"),1)
            self.seletor = Segmentado([(1,"Único")]+[(n,str(n)) for n in range(2,e.max_estagios+1)],atual)
            self.quantidade.addWidget(self.seletor)
            for quantidade, item in self.seletor.botoes.items():
                item.setToolTip(f"Define a quantidade de estágios no ciclo de DPI para {quantidade}.")
            self.seletor.mudou.connect(self.alterar_quantidade)
        while self.linhas.count():
            w = self.linhas.takeAt(0).widget()
            w.hide()
            w.deleteLater()
        for n,dpi in enumerate(e.dpi_estagios,1):
            self.linha(e,n,dpi)
        for n in range(len(e.dpi_estagios)+1,e.max_estagios+1):
            b = QCheckBox(f"Estágio {n} · fora do ciclo")
            b.setEnabled(n==len(e.dpi_estagios)+1)
            b.clicked.connect(lambda _,n=n:self.alterar_quantidade(n))
            self.linhas.addWidget(b)

    def alterar_quantidade(self,n):
        atual = len(self.pg.estado.dpi_estagios)
        if n==atual:
            return
        self.pg._ajustar(self.pg.janela.backend.definir_quantidade,n)

    def realcar(self,w,b,ativo):
        b.setChecked(ativo)
        w.setObjectName("estagioAtivo" if ativo else "estagioNormal")
        w.setAttribute(Qt.WA_StyledBackground)
        w.style().unpolish(w)
        w.style().polish(w)
        w.update()

    def linha(self,e,n,dpi):
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(10,7,10,7)
        self.linhas.addWidget(w)
        if e.max_estagios:
            incluir = QCheckBox()
            incluir.setChecked(True)
            incluir.setEnabled(n==len(e.dpi_estagios) and n>1)
            incluir.setToolTip("O M719 permite retirar o último estágio do ciclo.")
            incluir.clicked.connect(lambda:self.alterar_quantidade(n-1))
            h.addWidget(incluir)
        cor = e.cores_dpi[n-1] if n<=len(e.cores_dpi) else None
        amostra = QPushButton()
        amostra.setFixedSize(16,16)
        amostra.setToolTip(f"Escolha a cor que identifica o estágio {n} de DPI.")
        amostra.setStyleSheet(f"border-radius:8px;background:{cor or '#676b70'};")
        amostra.setEnabled(bool(cor and "cor_estagio" in e.capacidades))
        def escolher():
            nova = QColorDialog.getColor(QColor(cor),self,"Cor do estágio")
            if nova.isValid():
                self.pg._ajustar(self.pg.janela.backend.definir_cor,nova.name(),n)
        amostra.clicked.connect(escolher)
        h.addWidget(amostra)
        numero = QPushButton(str(n),objectName="ficha")
        numero.setToolTip(f"Ativa o estágio {n} de sensibilidade do mouse.")
        numero.setCheckable(True)
        self.controle_estagios.append((w,numero))
        self.realcar(w,numero,n==e.estagio_ativo)
        numero.setEnabled("estagio" in e.capacidades)
        def ativar():
            ativo=self.pg.estado.estagio_ativo
            numero.setChecked(n==ativo)
            if n!=ativo:
                self.pg._estagio(n)
        numero.clicked.connect(ativar)
        h.addWidget(numero)
        opcoes = e.dpi_opcoes or [dpi]
        campo = CampoDpi(opcoes)
        campo.setToolTip(f"Digite o DPI do estágio {n} ou use as setas para percorrer os valores suportados.")
        campo.setAlignment(Qt.AlignCenter)
        campo.setValue(dpi)
        campo.setFixedWidth(92)
        h.addWidget(campo)
        barra = QSlider(Qt.Horizontal)
        barra.setToolTip(f"Ajusta a sensibilidade do estágio {n}. Um DPI maior move o cursor mais longe para o mesmo movimento.")
        barra.setRange(0,len(opcoes)-1)
        barra.setValue(min(range(len(opcoes)),key=lambda i:abs(opcoes[i]-dpi)))
        h.addWidget(barra,1)
        intervalo = QTimer(w,singleShot=True)
        def concluir():
            intervalo.stop()
            if not w.isVisible() or barra.isSliderDown():
                return
            valor = opcoes[barra.value()]
            campo.setValue(valor)
            if valor!=dpi:
                self.pg._ajustar(self.pg.janela.backend.definir_dpi,valor,n)
        intervalo.timeout.connect(concluir)
        barra.sliderReleased.connect(concluir)
        campo.editingFinished.connect(concluir)
        campo.setEnabled(bool(e.dpi_opcoes))
        barra.setEnabled(bool(e.dpi_opcoes))
        def ajustar(valor):
            if not campo.hasFocus() and not barra.isSliderDown():
                intervalo.start(220)
            barra.blockSignals(True)
            barra.setValue(min(range(len(opcoes)),key=lambda i:abs(opcoes[i]-valor)))
            barra.blockSignals(False)
            campo.setToolTip("Valor não suportado" if valor not in opcoes else f"Ajusta o DPI do estágio {n}.")
        campo.valueChanged.connect(ajustar)
        barra.valueChanged.connect(lambda i:campo.setValue(opcoes[i]))
        campo.setKeyboardTracking(False)


class Botoes(Painel):
    def __init__(self,pg):
        super().__init__("Remapear")
        self.pg = pg
        self.linhas = QVBoxLayout()
        self.lay.addLayout(self.linhas)
        self.assinatura = None
        self.iniciais={}
        self.reverter=self.add(QPushButton("Restaurar botões da abertura do painel",objectName="btn"))
        self.reverter.clicked.connect(self.restaurar)

    def restaurar(self):
        e=self.pg.estado
        for nome,valor in self.iniciais.items():
            if nome in e.botoes and nome!="Left (1)" and nome not in e.fixos and valor in e.acoes and e.botoes[nome]!=valor:
                self.pg._ajustar(self.pg.janela.backend.definir_botao,nome,valor)

    def atualizar(self,e,editar):
        if not self.iniciais and e.botoes:
            self.iniciais=dict(self.pg.janela.estados[e.id].botoes)
        self.setEnabled(editar)
        self.setVisible(bool(e.botoes))
        self.reverter.setEnabled(e.botoes!=self.iniciais)
        assinatura = (tuple(e.botoes.items()),tuple(e.acoes),tuple(e.fixos))
        if assinatura == self.assinatura:
            return
        self.assinatura = assinatura
        while self.linhas.count():
            w = self.linhas.takeAt(0).widget()
            w.hide()
            w.deleteLater()
        for n,(nome,atual) in enumerate(e.botoes.items(),1):
            self.linha(n,nome,atual,e)

    def linha(self,n,nome,atual,e):
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0,2,0,2)
        h.addWidget(rotulo(f"{n:02d}"))
        nomes = ["Clique esquerdo","Clique direito","Clique central","Avançar","Voltar","Fire","Aumentar DPI","Diminuir DPI"]
        h.addWidget(rotulo(nomes[n-1] if self.pg.info.id=="25a7:fa7e" and n<=8 else nome,"valor"),1)
        c = combo(nome)
        for acao in e.acoes:
            c.addItem(TRADUCAO.get(acao,acao.replace("Key ","Tecla ")),acao)
        c.setCurrentIndex(c.findData(atual))
        c.setPlaceholderText(atual)
        c.setEnabled(nome not in e.fixos and nome!="Left (1)" and
                     (atual!="Left click" or list(e.botoes.values()).count(atual)>1))
        h.addWidget(c,2)
        def aplicar():
            if c.currentData()!=atual:
                self.pg._ajustar(self.pg.janela.backend.definir_botao,nome,c.currentData())
        c.activated.connect(aplicar)
        self.linhas.addWidget(w)


class Frequencias(Segmentado):
    def __init__(self,opcoes,atual):
        super().__init__(opcoes,atual,altura=76)
        for i,(hz,b) in enumerate(self.botoes.items()):
            b.setText(f"{hz//1000}K" if hz%1000==0 else str(hz))
            b.setToolTip(f"Define até {hz} envios de posição por segundo. Frequências mais altas podem consumir mais bateria.")
            b.setFixedSize(76,66)
            b.setStyleSheet("QPushButton#chave{padding:30px 2px 0;}")
            faixa = QLabel(b)
            faixa.setAttribute(Qt.WA_TransparentForMouseEvents)
            faixa.setGeometry(22,28-4*i,32,9+4*i)
            b.faixa = faixa
        self.definir(atual)

    def definir(self,valor):
        super().definir(valor)
        for hz,b in self.botoes.items():
            cor = tema.ACCENT if hz==valor else tema.misturar(tema.PAINEL,tema.ACCENT,.38) if valor and hz<valor else tema.SOLID2
            b.faixa.setStyleSheet(f"background:{cor};border-radius:3px;")
