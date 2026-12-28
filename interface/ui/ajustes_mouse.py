"""Editores nativos do painel do mouse, inspirados no OpenMouse."""
from PySide6.QtCore import QEvent, QPointF, QRectF, QSignalBlocker, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QAbstractButton, QBoxLayout, QColorDialog, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
                               QPushButton, QSizePolicy, QSlider, QSpinBox, QVBoxLayout, QWidget)

from . import tema
from .cena import MapaBotoes, PreviaLuz
from .icones import BotaoIcone
from .mapeamentos import combo, TRADUCAO
from .regua import Regua, Selo, milhar
from .widgets import Painel, Segmentado, rotulo


class Colunas(QWidget):
    """Duas colunas que viram uma quando falta largura."""
    def __init__(self, esquerda, direita, corte=760):
        super().__init__()
        self.setObjectName("transparente")
        self.corte = corte
        self.caixa = QBoxLayout(QBoxLayout.LeftToRight, self)
        self.caixa.setContentsMargins(0, 0, 0, 0)
        self.caixa.setSpacing(20)
        self.caixa.addWidget(esquerda, 9)
        self.caixa.addWidget(direita, 11, Qt.AlignTop)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        lado = QBoxLayout.TopToBottom if self.width() < self.corte else QBoxLayout.LeftToRight
        if self.caixa.direction() != lado:
            self.caixa.setDirection(lado)


class Paleta(QWidget):
    terminou = Signal()

    def mouseReleaseEvent(self,e):
        self.terminou.emit()

    mudou = Signal(str)

    def __init__(self):
        super().__init__()
        self.setFixedHeight(132)
        self.setMinimumWidth(200)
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
        corte = QPainterPath()
        corte.addRoundedRect(self.rect(),12,12)
        p.setClipPath(corte)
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


AMOSTRAS = ("#5dde89", "#67d8ff", "#a488ff", "#ff5459", "#ffbb45", "#ffffff")
EFEITOS = {"Static":"Estático","Breathing single":"Respiração","Neon":"Neon","Off":"Desligado"}


class Amostra(QAbstractButton):
    def __init__(self, cor):
        super().__init__()
        self.cor = cor
        self.setCheckable(True)
        self.setFixedSize(36, 36)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(f"Usa a cor {cor}.")
        self.setAccessibleName(f"Cor {cor}")

    def nextCheckState(self):
        pass

    def paintEvent(self, _):
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            forte = self.isChecked() or self.hasFocus()
            p.setPen(QPen(QColor(tema.TEXT1), 2) if forte else Qt.NoPen)
            c = QColor(self.cor)
            c.setAlphaF(1 if self.isEnabled() else .35)
            p.setBrush(c)
            f = 4 if forte or self.isDown() else 1
            r = QRectF(self.rect())
            if forte:
                p.setBrush(Qt.NoBrush)
                p.drawRoundedRect(r.adjusted(1, 1, -1, -1), 12, 12)
                p.setPen(Qt.NoPen)
                p.setBrush(c)
            p.drawRoundedRect(r.adjusted(f, f, -f, -f), 12-f/2, 12-f/2)


class Luz(QWidget):
    solicitado = Signal(dict)

    def __init__(self,pagina,teclado=False):
        super().__init__()
        self.setObjectName("transparente")
        self.teclado = teclado
        self.previa = False
        self.pg = pagina
        self.assinatura = self.estrutura = None
        self.modo, self.brilho, self.cor = "Off", 100, "#ffffff"
        self.chave = ""
        self.zona, self.luzes = "principal", {"principal":("#ffffff","Off",100),"roda":None}
        self.coloridos, self.somente_cor = [], False
        p = Painel()
        p.lay.setSpacing(14)
        self.aviso = p.add(rotulo("Somente prévia. O driver deste dispositivo ainda não oferece controle RGB.", "meta", True))
        self.aviso.hide()
        p.add(rotulo("Efeito","h2"))
        self.efeitos = QVBoxLayout()
        p.lay.addLayout(self.efeitos)
        self.titulo_cor = p.add(rotulo("Cor","h2"))
        self.linha_cor = p.add(QWidget(objectName="transparente"))
        h = QHBoxLayout(self.linha_cor)
        h.setContentsMargins(0,0,0,0)
        h.setSpacing(8)
        self.amostras = [Amostra(c) for c in AMOSTRAS]
        for a in self.amostras:
            a.clicked.connect(lambda _=False,c=a.cor: self.usar(c))
            h.addWidget(a)
        self.hex = QLineEdit()
        self.hex.setAccessibleName("Cor em hexadecimal")
        self.hex.setToolTip('Digite a cor em formato hexadecimal, por exemplo #00FF80.')
        self.hex.setMaxLength(7)
        self.hex.setFixedWidth(104)
        self.hex.editingFinished.connect(self.digitar)
        self.hex.editingFinished.connect(self.automatico)
        h.addWidget(self.hex)
        h.addStretch()
        self.paleta = p.add(Paleta())
        self.paleta.setToolTip('Clique ou arraste para ajustar a saturação e a luminosidade da cor.')
        self.paleta.mudou.connect(self.mostrar)
        self.paleta.terminou.connect(self.automatico)
        self.matiz = p.add(QSlider(Qt.Horizontal))
        self.matiz.setAccessibleName("Tom da cor")
        self.matiz.setToolTip('Escolha o tom da iluminação antes de ajustar a cor na paleta.')
        self.matiz.setRange(0,359)
        self.matiz.setStyleSheet("QSlider::groove:horizontal{height:12px;border-radius:6px;background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 red,stop:.167 yellow,stop:.333 lime,stop:.5 cyan,stop:.667 blue,stop:.833 magenta,stop:1 red);} QSlider::sub-page:horizontal{background:transparent;} QSlider::handle:horizontal{width:8px;border:2px solid white;border-radius:6px;background:transparent;margin:-3px 0;}")
        self.matiz.valueChanged.connect(self.tonalidade)
        self.matiz.sliderReleased.connect(self.automatico)
        self.titulo_brilho = p.add(rotulo("Brilho","h2"))
        self.br = p.add(Regua((25,50,75,100),100,"Brilho",lambda v:f"{v}%",lambda v:self.cor if self.modo in self.coloridos else tema.OK,tracos=46))
        self.br.escolhido.connect(self._brilho)
        self.espera = QTimer(self,singleShot=True,interval=140)
        self.espera.timeout.connect(self.automatico)
        self.aplicar = QPushButton("Aplicar iluminação",objectName="primario")
        if not teclado:
            self.aplicar.hide()
        self.aplicar.clicked.connect(self.enviar)
        p.lay.addWidget(self.aplicar,0,Qt.AlignLeft)
        v = QVBoxLayout(self)
        v.setContentsMargins(0,0,0,0)
        v.setSpacing(20)
        self.modelo = self.modelo3d = None
        info = getattr(pagina,"info",None)
        if not teclado and getattr(info,"tipo",None)=="mouse":
            self.modelo = PreviaLuz(info)
            v.addWidget(Colunas(self.modelo,p))
            from .imagens import fotos
            from .mouse3d import Mouse3D
            self.modelo3d = Mouse3D(info.id,iluminacao=True)
            v.insertWidget(0,self.modelo3d)
            self.conferir()
            fotos().mudou.connect(self.conferir)
        else:
            v.addWidget(p)

    def showEvent(self,e):
        super().showEvent(e)
        if self.modelo3d:
            self.prever()

    def conferir(self,_=""):
        """Quem tem modelo 3D não mostra a prévia 2D, e quem não tem não mostra o painel do 3D."""
        from .mouse3d import tem_3d
        tres = bool(tem_3d(self.modelo3d.uid))
        self.modelo.setVisible(not tres)
        self.modelo3d.setVisible(tres)

    def automatico(self):
        """No mouse, a mudança entra na lista de alterações e só é gravada quando a pessoa confirmar."""
        if not self.teclado and not self.previa and self.isEnabled() and self.isVisible():
            self.enviar()

    def usar(self,cor):
        self.hex.setText(cor)
        self.digitar()
        self.automatico()

    def mostrar(self,cor):
        if not self.hex.hasFocus() or self.hex.text()!=cor:
            self.hex.setText(cor)
        self.cor = cor
        for a in self.amostras:
            a.setChecked(a.cor==cor.lower())
        self.prever()

    def prever(self):
        self.br.update()
        # As duas luzes aparecem sempre; o editor muda só a da zona escolhida.
        self.luzes[self.zona] = (self.cor,self.modo or "Off",self.brilho)
        for m in (self.modelo,self.modelo3d):
            if m:
                m.iluminar(*self.luzes["principal"])
                m.iluminar_roda(self.luzes["roda"] and self.luzes["roda"][:2])

    def digitar(self):
        cor = self.hex.text().strip()
        if len(cor)!=7 or not cor.startswith("#") or not QColor.isValidColorName(cor):
            self.mostrar(self.cor)
            return
        self.paleta.pintar(cor)
        with QSignalBlocker(self.matiz):
            self.matiz.setValue(round(359*self.paleta.h))
        self.mostrar(cor)

    def tonalidade(self,n):
        self.paleta.h = n/360
        self.paleta.emitir()
        if not self.matiz.isSliderDown():
            self.espera.start()

    def _brilho(self,valor):
        self.brilho = valor
        self.prever()
        self.espera.start()

    def efeito(self,modo):
        self.modo = modo
        self.prever()
        self.br.setEnabled(modo!="Off")
        for w in (self.titulo_cor,self.linha_cor,self.paleta,self.matiz):
            w.setVisible(modo in self.coloridos)

    def atualizar(self,e,editar,previa=False,zona="principal",outra=None,chave=""):
        """zona é a luz em edição; outra é a (cor, efeito, brilho) da que fica só na prévia.
        chave separa as zonas que a biblioteca conhece e que aparecem no mesmo lugar da prévia."""
        if (zona,chave) != (self.zona,self.chave) and self.espera.isActive():
            # Trocou de zona logo depois de mexer: a mudança vai para a luz certa antes da troca.
            self.espera.stop()
            self.automatico()
        self.previa = previa
        self.aviso.setVisible(previa)
        self.aplicar.setVisible(self.teclado and not previa)
        ok = bool(e.luz.get("modes") and e.luz.get("levels"))
        self.setVisible(ok)
        self.setEnabled(editar)
        self.setToolTip("O modelo não confirmou controle de iluminação." if previa else "")
        assinatura = (e.id,str(e.luz),e.cor,previa,zona,outra,chave)
        if not ok or assinatura == self.assinatura or self.espera.isActive() or self.matiz.isSliderDown():
            return
        self.assinatura = assinatura
        self.zona, self.chave = zona, chave
        self.luzes["roda" if zona=="principal" else "principal"] = outra or (None if zona=="principal" else ("#ffffff","Off",100))
        self.coloridos = e.luz.get("colors", [])
        self.somente_cor = e.luz.get("somente_cor", False)
        self.brilho = e.luz.get("brightness") or e.luz["levels"][-1]
        if self.estrutura != tuple(e.luz["modes"]):
            self.estrutura = tuple(e.luz["modes"])
            while self.efeitos.count():
                antigo = self.efeitos.takeAt(0).widget()
                antigo.hide()
                antigo.deleteLater()
            self.seletor = Segmentado([(m,EFEITOS.get(m,m)) for m in e.luz["modes"]],e.luz["mode"])
            self.seletor.mudou.connect(self.efeito)
            self.seletor.mudou.connect(self.automatico)
            self.efeitos.addWidget(self.seletor,0,Qt.AlignLeft)
        else:
            self.seletor.definir(e.luz["mode"])
        niveis = sorted(e.luz["levels"])
        unico = len(niveis) < 2
        for w in (self.titulo_brilho,self.br):
            w.setHidden(unico)
        if self.br.valores != niveis and not unico:
            self.br.definir_valores(niveis,self.brilho)
        self.br.definir(self.brilho)
        self.hex.setText(e.cor or "#ffffff")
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
        elif self.zona == "roda":
            e = self.pg.estado
            if self.modo and self.modo!=e.indicador.get("mode") and e.indicador.get("modes"):
                self.pg._ajustar(self.pg.janela.backend.definir_indicador,self.modo)
            if self.modo in self.coloridos and self.cor.lower()!=(e.cor_estagio or "").lower():
                self.pg._ajustar(self.pg.janela.backend.definir_cor,self.cor.lower(),e.estagio_ativo)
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


def faixa(opcoes):
    """Frase com o que o sensor aceita, a partir dos valores que o driver informou."""
    passos = {b-a for a,b in zip(opcoes,opcoes[1:])}
    passo = f", de {milhar(passos.pop())} em {{}}" if len(passos)==1 else ""
    texto = f"O sensor aceita de {milhar(opcoes[0])} a {milhar(opcoes[-1])} DPI"
    return texto+(passo.format(milhar(opcoes[1]-opcoes[0])) if passo else "")+"."


class Estagios(Painel):
    """DPI exato: régua, número digitável e a diferença para o que está gravado no mouse."""

    def __init__(self,pg):
        super().__init__()
        self.pg = pg
        self.lay.setContentsMargins(26,24,26,22)
        self.lay.setSpacing(10)
        self.gravado = self.rascunho = 0
        self.n, self.total, self.e = 1, 0, None
        self.controle_estagios = []
        self.gravando = False
        linha = QHBoxLayout()
        linha.setSpacing(12)
        self.numero = QLineEdit(objectName="numero")
        self.numero.setAccessibleName("DPI exato")
        self.numero.setToolTip("Digite o DPI e pressione Enter.")
        self.numero.setMaxLength(7)
        self.numero.setFixedWidth(172)
        self.numero.editingFinished.connect(self.digitar)
        self.numero.installEventFilter(self)
        linha.addWidget(self.numero)
        self.onde = rotulo("","meta",True)
        linha.addWidget(self.onde,1,Qt.AlignVCenter)
        self.selo = Selo()
        linha.addWidget(self.selo,0,Qt.AlignVCenter)
        self.lay.addLayout(linha)
        self.reguas = []
        self.regua = self.add(self.nova_regua())
        pe = QHBoxLayout()
        pe.setSpacing(12)
        self.frase = rotulo("","texto",True)
        pe.addWidget(self.frase,1)
        self.ver = QPushButton(objectName="btn")
        self.ver.clicked.connect(pg.mostrar_pendentes)
        self.descartar = QPushButton("Descartar",objectName="btn")
        self.descartar.clicked.connect(self._descartar)
        self.gravar = BotaoIcone("Gravar no mouse","atualizacoes","primario",acao=self._gravar)
        for b in (self.ver,self.descartar,self.gravar):
            pe.addWidget(b)
        self.lay.addLayout(pe)
        self.ciclo = self.add(QWidget(objectName="transparente"))
        c = QHBoxLayout(self.ciclo)
        c.setContentsMargins(0,10,0,0)
        c.setSpacing(12)
        self.quantos = rotulo("Estágios no ciclo")
        c.addWidget(self.quantos)
        self.quantidade = QHBoxLayout()
        c.addLayout(self.quantidade)
        c.addStretch()
        self.cor = QPushButton("Cor do estágio",objectName="btn")
        self.cor.clicked.connect(self._cor)
        c.addWidget(self.cor)
        self.seletor = None
        self.espera = QTimer(self,singleShot=True,interval=90)
        self.espera.timeout.connect(self._enviar)
        self.fim = QTimer(self,singleShot=True,interval=1400)
        self.fim.timeout.connect(self._repouso)

    def nova_regua(self):
        r = Regua((0,1),0,"DPI",lambda v:milhar(v)+" DPI",lambda v:tema.OK if v==self.gravado else tema.WARN,milhar)
        r.escolhido.connect(self.mexer)
        r.estagio.connect(self.pg._estagio)
        self.reguas.append(r)
        return r

    # ---------- edição ----------
    def mexer(self,valor):
        """Resposta imediata na tela; a alteração entra na lista quando a mão para."""
        self.rascunho = valor
        for r in self.reguas:
            if r.valor != valor:
                r.definir(valor,animar=False)
        self._dizer()
        self.espera.start()

    def _enviar(self):
        if not self.e:
            return
        if "dpi" in self.e.capacidades:
            self.pg._ajustar(self.pg.janela.backend.definir_dpi,self.rascunho,self.n)
        elif self.rascunho in self.e.dpi_estagios:
            self.pg._estagio(self.e.dpi_estagios.index(self.rascunho)+1)

    def digitar(self):
        texto = "".join(c for c in self.numero.text() if c.isdigit())
        opcoes = self.regua.valores
        valor = int(texto or 0)
        if valor==self.rascunho:
            return self._dizer()
        if not opcoes[0]<=valor<=opcoes[-1]:
            self.selo.definir("ruim","incompativel","Fora da faixa")
            self.frase.setText(faixa(opcoes))
            return
        aceito = opcoes[self.regua.indice(valor)]
        self.mexer(aceito)
        if aceito!=valor:
            self.frase.setText(f"Ajustado para {milhar(aceito)}, o valor aceito mais próximo. {faixa(opcoes)}")

    def eventFilter(self,alvo,e):
        if alvo is self.numero and e.type()==QEvent.FocusIn:
            QTimer.singleShot(0,self.numero,self.numero.selectAll)
        elif alvo is self.numero and e.type()==QEvent.KeyPress and e.key()==Qt.Key_Escape:
            self._dizer()
            return True
        elif alvo is self.numero and e.type()==QEvent.KeyPress and e.key() in (Qt.Key_Up,Qt.Key_Down):
            i = self.regua.value()+(1 if e.key()==Qt.Key_Up else -1)
            self.mexer(self.regua.valores[max(0,min(self.regua.maximum(),i))])
            return True
        return False

    def _gravar(self):
        if self.espera.isActive():
            self.espera.stop()
            self._enviar()
        self.pg.janela.monitor.aplicar()

    def _descartar(self):
        self.espera.stop()
        self.pg.janela.monitor.descartar()

    # ---------- leitura ----------
    def diferenca(self):
        d = self.rascunho-self.gravado
        return f"{milhar(abs(d))} DPI {'acima' if d>0 else 'abaixo'} do valor gravado, {milhar(self.gravado)}." if d else ""

    def _dizer(self):
        with QSignalBlocker(self.numero):
            self.numero.setText(milhar(self.rascunho))
        m = self.pg.janela.monitor
        meus = len(m.pendentes) if m.id==self.pg.info.id else 0
        real = self.pg.janela.estados.get(self.pg.info.id)
        outro = real and real.estagio_ativo and self.n!=real.estagio_ativo
        mudou = self.rascunho!=self.gravado
        if mudou:
            self.selo.definir("atencao","relogio","Não gravado")
            self.frase.setText(self.diferenca())
        elif outro:
            self.selo.definir("atencao","relogio","Não gravado")
            self.frase.setText(f"O estágio {self.n} passa a valer quando você gravar.")
        else:
            self.selo.definir("ok","certo","Gravado no mouse")
            self.frase.setText("O mouse está usando este valor.")
        if not self.isEnabled():
            self.frase.setText("Marque a permissão no topo da página para alterar." if self.e and self.e.online
                               else "O mouse está desconectado. Este é o último valor lido.")
        resta = meus-(1 if mudou and meus else 0)-(1 if outro and meus else 0)
        self.ver.setVisible(resta>0)
        self.ver.setText(f"Ver alterações ({meus})")
        for b in (self.descartar,self.gravar):
            b.setVisible(self.isEnabled())
        if not self.gravando and not self.fim.isActive():
            self.gravar.setEnabled(bool(mudou or meus))
        self.descartar.setEnabled(bool(mudou or meus) and not self.gravando)
        self.pg.dpi_mudou()

    def _andamento(self):
        m = self.pg.janela.monitor
        ocupado = m.id==self.pg.info.id and bool(m.ocupado or m.fila)
        if ocupado and not self.gravando:
            self.gravando = True
            self.fim.stop()
            self.gravar.setEnabled(False)
            self.gravar.trocar("girar")
            self.gravar.setText("Gravando")
            self.gravar.ocupar(True)
        elif self.gravando and not ocupado:
            self.gravando = False
            self.gravar.ocupar(False)
            if "falhou" in m.ultimo.get(self.pg.info.id,""):
                return self._repouso()
            self.gravar.trocar("certo",tracar=True)
            self.gravar.setText("Gravado")
            self.fim.start()

    def _repouso(self):
        self.gravar.trocar("atualizacoes")
        self.gravar.setText("Gravar no mouse")
        self._dizer()

    def atualizar(self,e,editar):
        self.setEnabled(editar)
        self.e = e
        real = self.pg.janela.estados.get(e.id,e)
        n = e.estagio_ativo or 1
        self.total = len(e.dpi_estagios)
        antes = real.dpi_estagios[n-1] if n<=len(real.dpi_estagios) else real.dpi
        self._andamento()
        if self.espera.isActive() and n==self.n:
            return
        self.n = n
        self.gravado = antes or e.dpi or 0
        self.rascunho = e.dpi or self.gravado
        opcoes = sorted(set(e.dpi_opcoes)) if "dpi" in e.capacidades and e.dpi_opcoes else sorted(set(e.dpi_estagios) or {self.rascunho})
        # Um valor lido fora da lista do driver continua aparecendo como ele é.
        if self.rascunho and self.rascunho not in opcoes:
            opcoes = sorted({*opcoes,self.rascunho})
        marcos = [(i,v,i==e.estagio_ativo or self.total==1,f"Usa o estágio {i}, {milhar(v)} DPI.") for i,v in enumerate(e.dpi_estagios,1)]
        for r in self.reguas:
            if len(opcoes)>1 and r.valores!=opcoes:
                r.definir_valores(opcoes,self.rascunho)
            if r.marcos!=marcos:
                r.definir_marcos(marcos)
            r.definir(self.rascunho)
            r.setEnabled(editar and len(opcoes)>1)
        if len(self.controle_estagios)!=len(self.regua.botoes):
            self.controle_estagios = [(self.regua,b) for b in self.regua.botoes]
        self.numero.setReadOnly("dpi" not in e.capacidades)
        self.onde.setText(f"DPI no estágio {n} de {self.total}" if self.total>1 else "DPI")
        self._ciclo(e)
        self._dizer()

    def _ciclo(self,e):
        cor = e.cores_dpi[self.n-1] if self.n<=len(e.cores_dpi) else None
        self.cor.setVisible(bool(cor and "cor_estagio" in e.capacidades))
        if cor:
            from PySide6.QtGui import QIcon,QPixmap
            pm = QPixmap(28,28)
            pm.setDevicePixelRatio(2)
            pm.fill(Qt.transparent)
            with QPainter(pm) as p:
                p.setRenderHint(QPainter.Antialiasing)
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(cor))
                p.drawEllipse(QRectF(0,0,14,14))
            self.cor.setIcon(QIcon(pm))
            self.cor.setToolTip(f"Escolha a cor que identifica o estágio {self.n} de DPI.")
        tem = bool(e.max_estagios and e.dpi_estagios)
        self.ciclo.setVisible(tem)
        if not tem:
            return
        if self.seletor is None or len(self.seletor.botoes)!=e.max_estagios:
            if self.seletor:
                self.seletor.deleteLater()
            self.seletor = Segmentado([(1,"Único")]+[(n,str(n)) for n in range(2,e.max_estagios+1)],self.total)
            self.quantidade.addWidget(self.seletor)
            for quantidade,item in self.seletor.botoes.items():
                item.setToolTip(f"Define a quantidade de estágios no ciclo de DPI para {quantidade}.")
            self.seletor.mudou.connect(self.alterar_quantidade)
        pendente = self.pg.janela.monitor.pendentes.get(("definir_quantidade",None))
        self.seletor.definir(pendente[1][0] if pendente else self.total)

    def _cor(self):
        nova = QColorDialog.getColor(QColor(self.e.cores_dpi[self.n-1]),self,"Cor do estágio")
        if nova.isValid():
            self.pg._ajustar(self.pg.janela.backend.definir_cor,nova.name(),self.n)

    def alterar_quantidade(self,n):
        self.pg._ajustar(self.pg.janela.backend.definir_quantidade,n)


class LinhaBotao(QWidget):
    apontou = Signal(int)

    def __init__(self,n,numero,nome,campo):
        super().__init__()
        self.n = n
        self.aceso = False
        h = QHBoxLayout(self)
        h.setContentsMargins(10,6,10,6)
        h.setSpacing(12)
        self.numero = rotulo(str(numero),"meta")
        self.numero.setFixedWidth(20)
        h.addWidget(self.numero)
        h.addWidget(rotulo(nome,"valor"),1)
        self.campo = campo
        campo.installEventFilter(self)
        h.addWidget(campo,1)

    def acender(self,sim):
        if sim!=self.aceso:
            self.aceso = sim
            self.numero.setObjectName("valor" if sim else "meta")
            self.numero.style().polish(self.numero)
            self.update()

    def eventFilter(self,_,e):
        if e.type() in (QEvent.FocusIn,QEvent.FocusOut):
            self.apontou.emit(self.n if e.type()==QEvent.FocusIn else 0)
        return False

    def enterEvent(self,_):
        self.apontou.emit(self.n)

    def leaveEvent(self,_):
        self.apontou.emit(0)

    def paintEvent(self,_):
        if self.aceso:
            with QPainter(self) as p:
                p.setRenderHint(QPainter.Antialiasing)
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(255,255,255,26))
                p.drawRoundedRect(self.rect(),12,12)


class Botoes(QWidget):
    M719 = ("Esquerdo","Direito","Central","Avançar","Voltar","Fire","DPI +","DPI −")

    def __init__(self,pg):
        super().__init__()
        self.setObjectName("transparente")
        self.pg = pg
        self.assinatura = None
        self.iniciais = {}
        self.itens = {}
        self.lista = Painel()
        self.lista.lay.setContentsMargins(12,14,12,14)
        self.lista.lay.setSpacing(2)
        self.linhas = self.lista.lay
        v = QVBoxLayout(self)
        v.setContentsMargins(0,0,0,0)
        # Só o M719 tem a posição de cada botão confirmada pelo driver.
        self.mapa = MapaBotoes(pg.info,self.M719) if pg.info.id=="25a7:fa7e" else None
        self.guia = None
        if self.mapa:
            from .imagens import fotos
            from .mouse3d import Mouse3D
            self.guia = Mouse3D(pg.info.id)
            lado = QWidget(objectName="transparente")
            caixa = QVBoxLayout(lado)
            caixa.setContentsMargins(0,0,0,0)
            for w in (self.guia,self.mapa):
                caixa.addWidget(w)
                w.apontou.connect(self.realcar)
            v.addWidget(Colunas(lado,self.lista))
            self.guia.titulo.setText("Botões do mouse")
            self.guia.escolhido.connect(self.focar)
            self.mapa.escolheu.connect(self.focar)
            self.conferir()
            fotos().mudou.connect(self.conferir)
        else:
            v.addWidget(self.lista)
        self.reverter = BotaoIcone("Restaurar","girar","btn","volta",self.restaurar)
        self.reverter.setToolTip("Recupera as funções dos botões lidas quando este painel foi aberto.")

    def conferir(self,_=""):
        """Com o 3D, o mapa de botões é o próprio modelo; a foto numerada só fica se ele não abrir."""
        from .mouse3d import tem_3d
        tres = bool(tem_3d(self.guia.uid))
        self.mapa.setVisible(not tres)
        self.guia.setVisible(tres)

    def focar(self,n):
        if n in self.itens:
            self.itens[n].campo.setFocus()

    def realcar(self,n):
        for k,linha in self.itens.items():
            linha.acender(k==n)
        if self.mapa:
            self.mapa.realcar(n)
            self.guia.prop("selected",n)

    def restaurar(self):
        e=self.pg.estado
        for nome,valor in self.iniciais.items():
            if nome in e.botoes and nome!="Left (1)" and nome not in e.fixos and valor in e.acoes and e.botoes[nome]!=valor:
                self.pg._ajustar(self.pg.janela.backend.definir_botao,nome,valor)

    def atualizar(self,e,editar):
        if not self.iniciais and e.botoes:
            self.iniciais=dict(self.pg.janela.estados[e.id].botoes)
        self.lista.setEnabled(editar)
        self.setVisible(bool(e.botoes))
        self.reverter.setVisible(bool(e.botoes))
        self.reverter.setEnabled(editar and e.botoes!=self.iniciais)
        assinatura = (tuple(e.botoes.items()),tuple(e.acoes),tuple(e.fixos))
        if assinatura == self.assinatura:
            return
        self.assinatura = assinatura
        self.itens = {}
        while self.linhas.count():
            w = self.linhas.takeAt(0).widget()
            w.hide()
            w.deleteLater()
        for n,(nome,atual) in enumerate(e.botoes.items(),1):
            self.linha(n,nome,atual,e)

    def linha(self,n,nome,atual,e):
        c = combo(nome)
        for acao in e.acoes:
            c.addItem(TRADUCAO.get(acao,acao.replace("Key ","Tecla ")),acao)
        c.setCurrentIndex(c.findData(atual))
        c.setPlaceholderText(TRADUCAO.get(atual,atual))
        c.setEnabled(nome not in e.fixos and nome!="Left (1)" and
                     (atual!="Left click" or list(e.botoes.values()).count(atual)>1))
        def aplicar():
            if c.currentData()!=atual:
                self.pg._ajustar(self.pg.janela.backend.definir_botao,nome,c.currentData())
        c.activated.connect(aplicar)
        w = LinhaBotao(n,n,self.M719[n-1] if self.mapa and n<=8 else nome,c)
        w.apontou.connect(self.realcar)
        self.itens[n] = w
        self.linhas.addWidget(w)


class CartaoHz(QAbstractButton):
    """Os traços mostram a frequência: quanto mais juntos, mais envios por segundo."""
    def __init__(self,hz):
        super().__init__()
        self.hz = hz
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumWidth(96)
        self.setFixedHeight(88)
        self.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Fixed)
        self.setAccessibleName(f"{hz} Hz")
        self.setToolTip(f"Define até {hz} envios de posição por segundo. Frequências mais altas podem consumir mais bateria.")

    def nextCheckState(self):
        pass

    def sizeHint(self):
        return QSize(150,88)

    def enterEvent(self,e):
        super().enterEvent(e)
        self.update()

    def leaveEvent(self,e):
        super().leaveEvent(e)
        self.update()

    def paintEvent(self,_):
        on, vivo = self.isChecked(), self.isEnabled()
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(QPen(QColor(tema.TEXT2) if self.hasFocus() else QColor(255,255,255,36 if on else 19),1.4 if self.hasFocus() else 1))
            p.setBrush(QColor(255,255,255,28) if on else QColor(255,255,255,16) if vivo and self.underMouse() else QColor(0,0,0,56))
            p.drawRoundedRect(QRectF(self.rect()).adjusted(.7,.7,-.7,-.7),14,14)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(tema.OK if on and vivo else tema.TRACO))
            x, passo = 16., max(2.6,2750/self.hz+1.5)
            while x<self.width()-16:
                p.drawRoundedRect(QRectF(x,14,2 if self.hz<4000 else 1.4,22),1,1)
                x += passo
            f = QFont(tema.FONTE_FORTE)
            f.setPixelSize(20)
            p.setFont(f)
            p.setPen(QColor(tema.TEXT1 if vivo else tema.TEXT4))
            texto = milhar(self.hz)
            r = QRectF(16,44,self.width()-20,32)
            p.drawText(r,Qt.AlignLeft|Qt.AlignVCenter,texto)
            larg = p.fontMetrics().horizontalAdvance(texto)
            f = QFont(tema.FONTE)
            f.setPixelSize(13)
            p.setFont(f)
            p.setPen(QColor(tema.TEXT3 if vivo else tema.TEXT4))
            p.drawText(r.adjusted(larg+6,2,0,2),Qt.AlignLeft|Qt.AlignVCenter,"Hz")


class Frequencias(QWidget):
    mudou = Signal(object)

    def __init__(self,opcoes,atual):
        super().__init__()
        self.setObjectName("transparente")
        self.grade = QGridLayout(self)
        self.grade.setContentsMargins(0,2,0,0)
        self.grade.setSpacing(12)
        self.botoes = {}
        for hz in opcoes:
            b = self.botoes[hz] = CartaoHz(hz)
            b.clicked.connect(lambda _=False,hz=hz:self.mudou.emit(hz) if not self.botoes[hz].isChecked() else None)
        self.colunas = 0
        self.definir(atual)
        self._arrumar(4)

    def _arrumar(self,colunas):
        if colunas==self.colunas:
            return
        self.colunas = colunas
        for i,b in enumerate(self.botoes.values()):
            self.grade.addWidget(b,i//colunas,i%colunas)
        for c in range(4):
            self.grade.setColumnStretch(c,int(c<colunas))

    def resizeEvent(self,e):
        super().resizeEvent(e)
        self._arrumar(4 if self.width()>=440 else 2)

    def definir(self,valor):
        for hz,b in self.botoes.items():
            b.setChecked(hz==valor)
