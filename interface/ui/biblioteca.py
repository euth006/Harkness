"""Catálogo offline com virtualização de cartões e detalhe por variante."""
from functools import lru_cache
from time import monotonic

from PySide6.QtCore import (QAbstractListModel, QModelIndex, QRect, QRectF, QSize, Qt, QStringListModel,
                            QVariantAnimation)
from PySide6.QtGui import QColor, QFont, QFontMetrics, QIcon, QPainter, QPen
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QCompleter, QGridLayout,
    QHBoxLayout, QLabel, QLineEdit, QListView, QPushButton, QStyledItemDelegate,
    QVBoxLayout, QWidget, QSizePolicy)

from periferic import base, cobertura
from periferic.compatibilidade import somar
from periferic.dispositivos import CONFIRMADOS, REFERENCIA
from periferic.indice import (CATEGORIAS, CONEXOES, NIVEIS, RECURSOS, Indice, linha,
                              resumo, buscar, normal)
from . import tema
from .icones import com_folga, desenho as traco, icone
from .imagens import ilustracao
from .silhuetas import quadro
from .regua import COMPAT, Selo, compatibilidade
from .widgets import rotulo, Painel

STATUS = {"compativel": ("completa",), "parcial": ("parcial", "generica"), "incompativel": ("incompativel",),
          "verificando": ("experimental", "desconhecida")}


def selo(nivel):
    """Nível de um grupo de variantes → (tipo, símbolo, texto, dica)."""
    return ("neutro", "info", "Varia por identificador", "") if nivel == "varia" else compatibilidade(nivel)


def cor(nivel):
    return Selo.CORES[selo(nivel)[0]]


@lru_cache(maxsize=64)
def simbolo(nome,tam,paleta):
    return icone(nome,tam).pixmap(tam,tam)


def desenho(l):
    img = l.dados.get("imagem")
    if img:
        foto = ilustracao(l.pid,base.obter()["versao"])
        if not foto.isNull():
            return foto, "Layout VIA" if img["arquivo"].startswith("via-") else "Ilustração do modelo"
    return quadro(l.tipo,300), "Sem foto deste modelo"


def titulo(l):
    return l.marca+" "+l.nome


def nivel_grupo(g):
    return g[0].nivel if all(l.nivel==g[0].nivel for l in g) else "varia"


class Modelo(QAbstractListModel):
    grupos = ()

    def definir(self, grupos):
        self.beginResetModel()
        self.grupos = grupos
        self.endResetModel()

    def rowCount(self,parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.grupos)

    def data(self,index,role=Qt.DisplayRole):
        if index.isValid() and role in (Qt.DisplayRole,Qt.ToolTipRole,Qt.AccessibleTextRole):
            g = self.grupos[index.row()]
            if self.parent().marcas:
                return g[0].marca+" · Ver modelos"
            return titulo(g[0])+"   "+"  ".join(l.pid for l in g)


class Cartao(QStyledItemDelegate):
    def sizeHint(self,op,index):
        return self.parent().gridSize()

    def paint(self,p,op,index):
        v = self.parent()
        grupo = v.modelo.grupos[index.row()]
        l = grupo[0]
        r = op.rect.adjusted(4,4,-4,-4)
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        foco = v.currentIndex()==index and v.hasFocus()
        a = v.fator if v.alvo==index.row() else 0
        p.setPen(QPen(QColor(tema.ACCENT if foco else tema.misturar(tema.PAINEL,"#ffffff",.07+.09*a)),1))
        p.setBrush(QColor(255,255,255,round(14+14*a)))
        p.drawRoundedRect(r,16,16)
        p.translate(r.topLeft())
        w,h = r.width(),r.height()
        def texto(s,x,y,tam=12,c=None,forte=False,limite=None,centro=False):
            f = QFont(tema.FONTE_FORTE if forte else tema.FONTE)
            f.setPixelSize(tam)
            p.setFont(f)
            p.setPen(QColor(c or tema.TEXT1))
            largura = limite if limite is not None else w-x-12
            s = QFontMetrics(f).elidedText(s,Qt.ElideRight,max(0,largura))
            p.drawText(QRect(x,y,largura,tam+8), Qt.AlignCenter if centro else Qt.AlignVCenter|Qt.AlignLeft,s)
        if v.marcas:
            _,n,ok,_,_ = resumo(grupo)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(0,0,0,60))
            p.drawRoundedRect(13,13,40,40,10,10)
            texto(l.marca[:2].upper(),13,21,15,tema.TEXT1,True,40,True)
            texto(l.marca,64,11,15,forte=True)
            texto(f"{n} modelo"+("s" if n!=1 else ""),64,33,12,tema.TEXT2)
            texto(f"{ok} compatíveis" if ok!=1 else "1 compatível",182 if v.lista else 14,23 if v.lista else 63,12,tema.OK if ok else tema.TEXT3)
            for i,t in enumerate(sorted({d.tipo for d in grupo})):
                p.drawPixmap((294 if v.lista else 14)+i*22,23 if v.lista else 92,simbolo(t,16,tema.TEXT3))
            texto("Ver modelos   ›",w-116 if v.lista else 14,23 if v.lista else 117,13,tema.TEXT1,True)
        else:
            foto,legenda = desenho(l)
            if v.lista:
                box = QRect(12,12,76,56)
                x,y = 102,8
            else:
                box = QRect(16,12,w-32,82)
                x,y = 14,101
            tamanho = foto.size().scaled(box.size(),Qt.KeepAspectRatio)
            destino = QRect(0,0,tamanho.width(),tamanho.height())
            destino.moveCenter(box.center())
            p.drawPixmap(destino,foto)
            cat = CATEGORIAS[l.tipo] if l.pid else "Referência externa"
            if not v.lista:
                p.drawPixmap(w-30,102,simbolo(l.tipo,16,tema.TEXT3))
            texto(l.marca+", "+cat.lower()+(" · "+l.conexao if l.conexao else ""),x,y,12,tema.TEXT2,limite=w-x-34)
            texto(l.nome,x,y+20,14,forte=True)
            n = nivel_grupo(grupo)
            tom,sinal,status,_ = selo(n) if l.pid else ("neutro","info",l.dados["status"],"")
            tom = Selo.CORES[tom]
            ids = l.pid.upper() if len(grupo)==1 else f"{len(grupo)} IDs"
            p.drawPixmap(x,y+47,traco(sinal,tom,16,2))
            fonte = QFont(tema.FONTE)
            fonte.setPixelSize(11)
            fim = w-14-QFontMetrics(fonte).horizontalAdvance(ids)
            texto(status,x+22,y+45,12,tema.misturar(tom,"#ffffff",.12),limite=fim-x-30)
            texto(ids,fim,y+45,11,tema.TEXT3,limite=w-fim)
        p.restore()


class Vitrine(QListView):
    marcas = lista = False
    alvo = -1
    fator = 0

    def __init__(self):
        super().__init__()
        self.setViewMode(QListView.IconMode)
        self.setMovement(QListView.Static)
        self.setResizeMode(QListView.Adjust)
        self.setUniformItemSizes(True)
        self.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOn)
        self.setMouseTracking(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setStyleSheet("QListView{border:0;background:transparent;}")
        self.setFixedHeight(403)
        self.modelo = Modelo(self)
        self.setModel(self.modelo)
        self.setItemDelegate(Cartao(self))
        self.anim = QVariantAnimation(self)
        self.anim.setDuration(145)
        self.anim.setStartValue(0.)
        self.anim.setEndValue(1.)
        self.anim.valueChanged.connect(self.animar)
        self.entered.connect(self.sobre)
        self.viewportEntered.connect(self.sair)

    def sobre(self,i):
        self.anim.stop()
        self.alvo = i.row()
        self.anim.start()

    def animar(self,valor):
        self.fator = valor
        self.viewport().update()

    def sair(self):
        self.alvo = -1
        self.viewport().update()

    def keyPressEvent(self,e):
        if e.key() in (Qt.Key_Return,Qt.Key_Enter) and self.currentIndex().isValid():
            self.clicked.emit(self.currentIndex())
            return
        super().keyPressEvent(e)

    def leaveEvent(self,e):
        self.sair()
        super().leaveEvent(e)

    def ajustar(self):
        w = max(100,self.viewport().width()-2)
        col = 1 if self.lista else max(1,w//250)
        self.setGridSize(QSize(w//col,(76 if self.marcas else 90) if self.lista else 156 if self.marcas else 190))

    def resizeEvent(self,e):
        super().resizeEvent(e)
        self.ajustar()


def botao(texto,fn):
    b = QPushButton(texto,objectName="btn")
    b.clicked.connect(fn)
    return b


def opcoes(titulo,pares):
    c = QComboBox()
    c.setAccessibleName(titulo)
    c.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
    c.setMinimumContentsLength(6)
    c.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Fixed)
    for k,v in pares.items():
        c.addItem(v,k)
    return c


def limpar(layout):
    while layout.count():
        item = layout.takeAt(0)
        if item.widget():
            item.widget().hide()
            item.widget().deleteLater()


def bloco(layout,nome,valor,linha,coluna,indicador=None):
    w = QWidget()
    v = QVBoxLayout(w)
    v.setContentsMargins(4,4,4,4)
    v.setSpacing(2)
    v.addWidget(rotulo(nome,"meta"))
    lab = rotulo(valor,"valor",True)
    lab.setTextFormat(Qt.PlainText)
    lab.setTextInteractionFlags(Qt.TextSelectableByMouse)
    if indicador:
        faixa = QHBoxLayout()
        ponto = QLabel()
        ponto.setFixedSize(8,8)
        ponto.setStyleSheet(f"background:{indicador};border-radius:4px;")
        faixa.addWidget(ponto)
        faixa.addWidget(lab,1)
        v.addLayout(faixa)
    else:
        v.addWidget(lab)
    layout.addWidget(w,linha,coluna)


class Anel(QWidget):
    """Círculo pequeno que preenche conforme a porcentagem."""
    def __init__(self):
        super().__init__()
        self.setFixedSize(44,44)
        self.valor = 0.
        self.anim = QVariantAnimation(self)
        self.anim.setDuration(450)
        self.anim.valueChanged.connect(self.girar)

    def girar(self,valor):
        self.valor = valor
        self.update()

    def ir(self,valor):
        self.anim.stop()
        self.anim.setStartValue(self.valor)
        self.anim.setEndValue(float(valor))
        self.anim.start()

    def paintEvent(self,_):
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            r = QRectF(4,4,36,36)
            p.setPen(QPen(QColor(255,255,255,34),5))
            p.drawEllipse(r)
            if self.valor>0:
                p.setPen(QPen(QColor(tema.OK),5,Qt.SolidLine,Qt.RoundCap))
                p.drawArc(r,90*16,-round(self.valor*57.6))


class Compatibilidade(QWidget):
    """Porcentagem de modelos atendidos pelo aplicativo e pela HarknessHIDLib juntos."""
    def __init__(self):
        super().__init__()
        self.resultado = None
        h = QHBoxLayout(self)
        h.setContentsMargins(4,0,4,0)
        h.setSpacing(12)
        self.anel = Anel()
        h.addWidget(self.anel)
        self.numero = rotulo("—","h2")
        h.addWidget(self.numero)
        self.texto = rotulo("","meta",True)
        h.addWidget(self.texto,1)
        self.setToolTip("Um modelo conta quando todos os identificadores dele têm um driver no aplicativo e uma ficha "
                        "reconhecível na HarknessHIDLib. O driver pode ser só de leitura.")

    def mostrar(self,r):
        if r==self.resultado:
            return
        self.resultado = r
        valor = r.porcentagem
        self.numero.setText("—" if valor is None else f"{valor:.1f}%".replace(".",","))
        if valor is None:
            self.texto.setText("Compatibilidade com a HarknessHIDLib. A biblioteca ainda não foi carregada.")
        else:
            validados = "Nenhum" if not r.validados else str(r.validados)
            self.texto.setText(f"{r.prontos} de {r.total} modelos têm driver no aplicativo e ficha na HarknessHIDLib.\n"
                               f"Só ficha: {r.com_ficha-r.prontos}. {validados} com todos os recursos validados em aparelho real.")
        self.setAccessibleName(f"Compatibilidade {self.numero.text()}. {self.texto.text()}")
        self.anel.ir(valor or 0)


class Biblioteca(QWidget):
    def __init__(self,janela):
        super().__init__()
        self.janela = janela
        self.indice = self.atual = self.anterior = self.versao = None
        self.marca = ""
        self.refs = [linha("",dict(marca=r["brand"],modelo=r["model"],tipo="mouse",
                        status=r["status"],pids=r.get("pids",[]))) for r in REFERENCIA]
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0,0,0,0)
        self.painel = QWidget()
        raiz.addWidget(self.painel)
        v = QVBoxLayout(self.painel)
        v.setContentsMargins(0,0,0,0)
        v.setSpacing(10)
        self.cobertura = Compatibilidade()
        self.medida = None
        self.consulta = 0
        v.addWidget(self.cobertura)
        self.stats = QGridLayout()
        v.addLayout(self.stats)
        self.busca = QLineEdit()
        self.busca.setClearButtonEnabled(True)
        self.busca.setPlaceholderText("Buscar modelo, marca, VID/PID, categoria, conexão, protocolo ou driver")
        self.busca.setAccessibleName("Pesquisar na biblioteca")
        v.addWidget(self.busca)
        self.sugestoes = QStringListModel(self)
        self.completar = QCompleter(self.sugestoes,self)
        self.completar.setCompletionMode(QCompleter.UnfilteredPopupCompletion)
        self.completar.setMaxVisibleItems(6)
        self.busca.setCompleter(self.completar)
        topo = QHBoxLayout()
        v.addLayout(topo)
        self.modo = opcoes("Visualização",dict(modelos="Modelos",marcas="Fabricantes",
                              ids="Base local de identificadores",refs="Referências externas"))
        self.modo.setMinimumWidth(202)
        topo.addWidget(self.modo,2)
        self.ordem = opcoes("Ordenar por",{"arte":"Com imagem primeiro","":"Nome A–Z","marca":"Fabricante","tipo":"Categoria","nivel":"Compatibilidade"})
        self.ordem.setMinimumWidth(192)
        topo.addWidget(self.ordem)
        self.lista = botao("Lista",self.filtrar)
        self.lista.setCheckable(True)
        topo.addWidget(self.lista)
        topo.addWidget(botao("Limpar filtros",self.limpar))
        filtros = QHBoxLayout()
        v.addLayout(filtros)
        self.tipo = opcoes("Categoria",{"":"Todas as categorias",**CATEGORIAS})
        self.link = opcoes("Conexão",{"":"Todas as conexões",**CONEXOES,"multi":"Multiconexão"})
        self.nivel = opcoes("Suporte",{"":"Nível de suporte",**NIVEIS})
        for c in (self.tipo,self.link,self.nivel):
            filtros.addWidget(c)
            c.currentIndexChanged.connect(self.filtrar)
        self.chips = {}
        faixa = QHBoxLayout()
        faixa.setSpacing(8)
        for k,(tom,sinal,texto) in COMPAT.items():
            b = QPushButton(texto,objectName="chip",checkable=True)
            b.setIcon(QIcon(com_folga(traco(sinal,Selo.CORES[tom],16,2),4)))
            b.setIconSize(QSize(20,16))
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda on,k=k:self.marcar(k if on else None))
            self.chips[k] = b
            faixa.addWidget(b)
        faixa.addStretch()
        v.addLayout(faixa)
        self.status = None
        linha_status = QHBoxLayout()
        self.voltar = botao("‹  Fabricantes",self.voltar_marca)
        linha_status.addWidget(self.voltar)
        self.contador = rotulo("","h2",True)
        linha_status.addWidget(self.contador,1)
        v.addLayout(linha_status)
        self.vitrine = Vitrine()
        v.addWidget(self.vitrine)
        self.nota = rotulo("","meta",True)
        v.addWidget(self.nota)
        self.vitrine.clicked.connect(self.abrir)
        self.ordem.currentIndexChanged.connect(self.filtrar)
        self.modo.currentIndexChanged.connect(self.trocar)
        self.busca.textChanged.connect(self.filtrar)
        self.ficha = Painel()
        raiz.addWidget(self.ficha)
        self.ficha.hide()
        self.ficha.lay.addWidget(botao("‹  Voltar aos resultados", self.fechar),0,Qt.AlignLeft)
        self.variantes = opcoes("Identificador",{})
        self.ficha.add(self.variantes)
        self.variantes.currentIndexChanged.connect(self.detalhes)
        self.grade = QGridLayout()
        self.grade.setColumnStretch(0,1)
        self.grade.setColumnStretch(1,1)
        self.ficha.lay.addLayout(self.grade)
        self.aplicar_tema()

    def aplicar_tema(self):
        self.vitrine.viewport().update()
        if self.atual:
            self.detalhes()

    def showEvent(self,event):
        super().showEvent(event)
        self.sincronizar()

    def sincronizar(self):
        if not self.isVisible():
            return
        pacote = base.obter()
        if not self.indice or pacote is not self.indice.pacote:
            self.fechar()
            ilustracao.cache_clear()
            self.indice = Indice(pacote)
            limpar(self.stats)
            self.numeros = []
            valores = (*self.indice.resumo,"—", ".".join(reversed(self.indice.data.split("-"))))
            for i,(nome,n) in enumerate(zip(("Marcas","Modelos","Compatíveis","Drivers","Imagens","Versão","Atualização"),valores)):
                w = Painel()
                w.lay.setContentsMargins(7,7,7,7)
                w.lay.setSpacing(1)
                for texto,estilo in ((str(n),"h2" if i!=6 else "valor"),(nome,"pequeno")):
                    lab = w.add(rotulo(texto,estilo))
                    lab.setAlignment(Qt.AlignCenter)
                    if estilo!="pequeno":
                        self.numeros.append(lab)
                w.setToolTip("Compatíveis inclui modelos com suporte completo ou parcial. Imagens conta arquivos distintos.")
                self.stats.addWidget(w,0,i)
            self.mostrar_versao()
            self.filtrar()
        elif self.atual:
            self.detalhes()
        self.medir()
        catalogo = getattr(self.janela,"catalogo_perfis",None)
        if catalogo and monotonic()>=self.consulta:
            self.consulta = monotonic()+60
            def buscar():
                catalogo.atualizar()
                return somar(catalogo),catalogo.versao_local()
            def pronto(resultado):
                self.versao = resultado[1]
                self.sincronizar() if resultado[0] else self.medir()
                self.mostrar_versao()
            self.janela.executar(buscar,pronto)

    def mostrar_versao(self):
        """Versão e data da HarknessHIDLib deste computador; sem cópia, vale a lista que vem com o app."""
        numero,data = self.versao or ("—","")
        self.numeros[5].setText(numero.replace("revisão ","rev. "))
        if data:
            self.numeros[6].setText(f"{data[8:10]}.{data[5:7]}.{data[:4]}")

    def medir(self,*_):
        """Refaz a conta só quando a base local ou o índice publicado mudam."""
        if not self.indice:
            return
        tabela = getattr(getattr(self.janela,"catalogo_perfis",None),"tabela",None)
        atual = self.indice.pacote,tabela
        if self.medida and all(a is b for a,b in zip(atual,self.medida)):
            return
        self.medida = atual
        self.cobertura.mostrar(cobertura.calcular(self.indice.pacote["dispositivos"],tabela))

    def limpar(self):
        self.marca = ""
        self.status = None
        for c in (self.tipo,self.link,self.nivel,self.ordem):
            c.setCurrentIndex(0)
        self.busca.clear()
        self.filtrar()

    def marcar(self,status):
        self.status = status
        self.filtrar()

    def contar(self,grupos):
        """Quantos resultados da busca atual existem em cada estado."""
        for k,b in self.chips.items():
            n = sum(any(l.nivel in STATUS[k] for l in g) for g in grupos)
            b.setText(f"{COMPAT[k][2]}  {n}")
            b.setChecked(k==self.status)
        return [g for g in grupos if any(l.nivel in STATUS[self.status] for l in g)] if self.status else grupos

    def trocar(self):
        self.marca = ""
        self.filtrar()

    def voltar_marca(self):
        self.modo.setCurrentIndex(1)

    def filtrar(self,*_):
        if not self.indice:
            return
        modo = self.modo.currentData()
        texto = self.busca.text()
        v = self.vitrine
        v.marcas = modo=="marcas"
        v.lista = self.lista.isChecked()
        self.lista.setText("Grade" if v.lista else "Lista")
        self.voltar.setVisible(bool(self.marca))
        self.ordem.setEnabled(modo not in ("marcas","refs"))
        for c in (self.tipo,self.link,self.nivel):
            c.setEnabled(modo!="refs")
        if modo=="refs":
            termo = buscar(texto)
            grupos = [[r] for r in self.refs if r.aceita(termo)]
            self.nota.setText("Os dados externos não confirmam compatibilidade com o Harkness.")
        else:
            grupos = self.indice.consultar(modo,texto,self.tipo.currentData(),self.link.currentData(),
                                           self.nivel.currentData(),self.ordem.currentData(),self.marca)
            self.nota.setText("O total de compatíveis inclui suporte completo ou parcial. A silhueta com “?” indica modelo sem foto. "
                              "Os desenhos de teclado mostram o layout padrão VIA em cores neutras.")
            if modo!="marcas":
                grupos = self.contar(grupos)
        for b in self.chips.values():
            b.setVisible(modo not in ("marcas","refs"))
        nome = {"marcas":"fabricantes","ids":"identificadores","refs":"referências","modelos":"modelos"}[modo]
        if len(grupos)==1:
            nome = {"marcas":"fabricante","ids":"identificador","refs":"referência","modelos":"modelo"}[modo]
        self.contador.setText((self.marca+"   /   " if self.marca else "")+
                              (f"{len(grupos)} {nome}" if grupos else "Nenhum resultado. Revise a pesquisa ou os filtros."))
        v.sair()
        v.modelo.definir(grupos)
        v.ajustar()
        v.scrollToTop()
        v.setVisible(bool(grupos))
        sugestoes = list(dict.fromkeys(g[0].marca if v.marcas else titulo(g[0]) for g in grupos[:25]))
        self.sugestoes.setStringList(sugestoes[:6] if texto.strip() else [])
        if not self.sugestoes.rowCount():
            self.completar.popup().hide()

    def abrir(self,i):
        if not i.isValid() or self.atual:
            return
        g = self.vitrine.modelo.grupos[i.row()]
        if self.vitrine.marcas:
            self.modo.setCurrentIndex(0)
            self.limpar()
            self.marca = g[0].marca
            self.ordem.setCurrentIndex(3)
            self.filtrar()
            return
        self.atual = g
        self.anterior = None
        self.variantes.blockSignals(True)
        self.variantes.clear()
        for l in g:
            self.variantes.addItem(l.pid.upper()+"    "+l.dados.get("protocolo",""))
        self.variantes.blockSignals(False)
        self.variantes.setVisible(len(g)>1)
        self.painel.hide()
        self.ficha.show()
        self.detalhes()
        scroll = getattr(self.janela,"pag_teclado",None)
        if scroll:
            scroll.verticalScrollBar().setValue(0)

    def fechar(self):
        self.atual = None
        self.ficha.hide()
        self.painel.show()

    def detalhes(self,*_):
        if not self.atual:
            return
        l = self.atual[self.variantes.currentIndex()]
        d = l.dados
        infos = [i for i in self.janela.infos if i.vid_pid==l.pid]
        validos = [i for i in infos if not i.conflitos and i.tipo==l.tipo
                   and (i.criterio in CONFIRMADOS or
                        normal(i.nome) in (normal(l.nome),normal(titulo(l)),normal(d["modelo"])))]
        info = validos[0] if len(validos)==1 else None
        e = self.janela.estados.get(info.id) if info else None
        if e and (not e.online or e.conexao!=info.conexao):
            e = None
        caps = set(e.capacidades) if e else set()
        if not e or e.bateria_percent is None:
            caps.discard("bateria")
        if e and e.firmware:
            caps.add("firmware")
        chave = (l.pid,tema.TEXT1,bool(infos),info and info.rota_atual,info and info.driver,
                 frozenset(caps),info and info.funcoes,e and frozenset(e.detectados),e and e.bateria_percent,e and e.firmware,
                 e and tuple(e.tecnicos.items()),info and info.dado_usb)
        if self.anterior==chave:
            return
        self.anterior = chave
        limpar(self.grade)
        foto,legenda = desenho(l)
        imagem = QLabel()
        imagem.setAlignment(Qt.AlignCenter)
        imagem.setPixmap(foto.scaled(360,150,Qt.KeepAspectRatio,Qt.SmoothTransformation))
        self.grade.addWidget(imagem,0,0,1,2)
        def faixa(s,row,estilo="h2"):
            lab = rotulo(s,estilo,True)
            lab.setTextFormat(Qt.PlainText)
            self.grade.addWidget(lab,row,0,1,2)
        faixa(legenda,1,"meta")
        faixa(titulo(l),2,"titulo")
        if not l.pid:
            faixa("Referência externa · "+d["status"],3)
            faixa("PIDs de referência   "+(", ".join(f"{p:04X}" for p in d["pids"]) or "Não informados"),4,"valor")
            faixa("O suporte desta referência no Harkness não foi confirmado.",5,"meta")
            return
        desconhecido = "Não informado"
        def itens(k):
            return ", ".join(d.get(k,[])) or desconhecido
        estado = "Detectado no Windows" if info else ("ID detectado, modelo incerto" if infos else "Não detectado")
        if info:
            from contrato import NOME_CONEXAO
            estado += " · "+NOME_CONEXAO[info.conexao]
        sub = d.get("subcategoria") or ("Magnético" if l.pid=="3151:502d" else d.get("layout"))
        campos = [("Fabricante",l.marca),("Categoria",CATEGORIAS[l.tipo]+(" · "+sub if sub else "")),
                  ("Conexões do modelo",l.conexao or desconhecido),("Conexão atual",estado),
                  ("Suporte cadastrado",NIVEIS[l.nivel]),("Driver da base",d["driver"]),
                  ("VID",l.pid[:4].upper()),("PID",l.pid[5:].upper()),
                  ("Protocolo de referência",d["protocolo"]),("Última definição",d["atualizado"]),
                  ("Firmware compatível",itens("firmware")),("Revisão de hardware",itens("hardware"))]
        if info:
            campos.extend([("Driver em uso",info.driver),("Firmware lido",e.firmware if e and e.firmware else desconhecido),
                           *([info.dado_usb] if info.dado_usb else ()),*(e.tecnicos.items() if e else ())])
        for i,(k,s) in enumerate(campos):
            bloco(self.grade,k,s,3+i//2,i%2)
        row = 3+(len(campos)+1)//2
        faixa("Funcionalidades",row)
        chaves = {"mouse":["dpi","polling","botoes","remapeamento","iluminacao","memoria"],
                  "teclado":["remapeamento","iluminacao","memoria"],
                  "controle":["vibracao","iluminacao"],"headset":["volume","microfone"],
                  "microfone":["microfone"],"fone":["volume"]}.get(l.tipo,[])
        recursos = list(dict.fromkeys(chaves+["bateria","atualizar_firmware"]+d["recursos"]+sorted(caps)))
        for i,k in enumerate(recursos):
            status = "Sem confirmação"
            indicador = tema.TEXT3
            if k in caps:
                status = "Detectado nesta sessão"
                indicador = tema.OK
                if k=="bateria":
                    status += f" · {e.bateria_percent}%"
            elif e and k in e.detectados:
                status = "O aparelho informa, somente leitura"
                indicador = tema.OK
            elif info and k in info.funcoes:
                status = "Disponível pelo HarknessU"
                indicador = tema.OK
            elif k in d["recursos"]:
                status = NIVEIS[l.nivel]
                indicador = cor(l.nivel)
            bloco(self.grade,RECURSOS.get(k,k),status,row+1+i//2,i%2,indicador)
        row += 1+(len(recursos)+1)//2
        faixa("Fonte da definição · "+d["origem"],row,"meta")
        if d.get("imagem"):
            img = d["imagem"]
            faixa(" · ".join(["Imagem",*(img[k] for k in ("autor","origem","licenca") if img.get(k))]),row+1,"meta")
