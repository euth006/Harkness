"""Início: uma linha por periférico, com o que dá para saber dele agora.

Adaptação de DevicesHome.tsx e styles/home.css do OpenMouse. AGPL-3.0.
"""
from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (QAbstractButton, QFrame, QHBoxLayout, QPushButton,
                               QScrollArea, QSizePolicy, QVBoxLayout, QWidget)

from contrato import EstadoBateria, NOME_CONEXAO
from . import tema
from .icones import BotaoIcone, desenho
from .movimento import Transicao
from .produto import Produto
from .regua import MiniRegua, Selo, cor_carga, milhar, selo_compatibilidade, selo_conexao
from .vidro import pintar as vidro
from .widgets import rotulo


def botao(texto, nome, acao):
    b = QPushButton(texto)
    b.setObjectName(nome)
    b.setCursor(Qt.PointingHandCursor)
    b.clicked.connect(acao)
    return b


def topo(titulo, sub="", *acoes):
    """Cabeçalho de página: título, frase e ações à direita. Devolve (layout, rótulo da frase)."""
    h = QHBoxLayout()
    h.setSpacing(16)
    textos = QVBoxLayout()
    textos.setSpacing(5)
    textos.addWidget(rotulo(titulo, "titulo", True))
    frase = rotulo(sub, "texto", True)
    if not sub:  # Mostrar uma peça ainda sem dono abriria uma janela só para ela.
        frase.hide()
    textos.addWidget(frase)
    h.addLayout(textos, 1)
    for a in acoes:
        h.addWidget(a, 0, Qt.AlignTop)
    return h, frase


def detalhe(info, estado):
    """Segunda linha do número: o ajuste que a pessoa mais consulta, ou a tensão."""
    if not estado or not estado.online:
        return ""
    partes = [f"{milhar(estado.dpi)} DPI"] if estado.dpi else []
    if estado.polling_hz:
        partes.append(f"{milhar(estado.polling_hz)} Hz")
    return ", ".join(partes) or estado.tempo_carga or (f"{estado.bateria_mv} mV" if estado.bateria_mv else "")


def ligacoes(info):
    """Quem atende o aparelho: o driver em uso, a família do modelo e o que o HarknessU faz pelo Windows."""
    from periferic.indice import RECURSOS
    linhas = [("Driver", info.driver), ("Família do protocolo", info.familia or "Não informada")]
    if info.funcoes:
        linhas.append(("HarknessU", ", ".join(RECURSOS[f] for f in info.funcoes)))
    return linhas


class BlocoDispositivo(QAbstractButton):
    abrir = Signal(str)
    secao = Signal(str, str)
    buscar = Signal()

    def __init__(self, info, estado, atalhos=False):
        super().__init__()
        self.info, self.estado = info, estado
        self.ativo = bool(estado and estado.online)
        self.disponivel = estado is not None or atalhos
        self.titulo = f"{info.marca} {info.nome}".strip()
        self.setAccessibleName(self.titulo)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.TabFocus)
        self.clicked.connect(self._acionar)
        self.presenca = Transicao(self, lambda _: self.update(), ms=200)
        h = self.h = QHBoxLayout(self)
        h.setContentsMargins(13, 13, 18, 13)
        h.setSpacing(22)
        self.moldura = QFrame()
        self.moldura.setStyleSheet("QFrame{background:rgba(0,0,0,61);border-radius:14px;}")
        self.moldura.setAttribute(Qt.WA_TransparentForMouseEvents)
        m = QVBoxLayout(self.moldura)
        m.setContentsMargins(6, 6, 6, 6)
        self.arte = Produto(info.id, tipo=info.tipo, nome=self.titulo, maximo=116)
        self.arte.setMinimumHeight(60)
        m.addWidget(self.arte)
        h.addWidget(self.moldura)

        meio = QVBoxLayout()
        meio.setSpacing(10)
        meio.addStretch()
        self.nome = rotulo(self.titulo, "tituloPainel", True)
        meio.addWidget(self.nome)
        self.selos = QHBoxLayout()
        self.selos.setSpacing(8)
        for args in (selo_conexao(estado), selo_compatibilidade(info, estado)):
            self.selos.addWidget(Selo(*args))
        self.selos.addStretch()
        meio.addLayout(self.selos)
        self.curto = rotulo("", "meta", True)
        meio.addWidget(self.curto)
        meio.addStretch()
        h.addLayout(meio, 1)

        self.lado = QWidget(objectName="transparente")
        self.lado.setAttribute(Qt.WA_TransparentForMouseEvents)
        lado = QVBoxLayout(self.lado)
        lado.setContentsMargins(0, 0, 0, 0)
        lado.setSpacing(10)
        lado.addStretch()
        carga = estado.bateria_percent if self.ativo else None
        if carga is not None:
            linha = QHBoxLayout()
            linha.addWidget(rotulo(f"{carga}%", "cargaCartao"))
            linha.addStretch()
            linha.addWidget(rotulo(detalhe(info, estado)), 0, Qt.AlignBottom)
            lado.addLayout(linha)
            lado.addWidget(MiniRegua(carga, cor_carga(carga)))
            self.curto.setText(", ".join(filter(None, (f"{carga}%", detalhe(info, estado)))))
        else:
            texto = self._sem_bateria()
            lado.addWidget(rotulo(texto, "meta", True))
            self.curto.setText(texto)
        lado.addStretch()
        h.addWidget(self.lado)
        self.menu = BotaoIcone("", "mais", "redondo", acao=self._menu)
        self.menu.setAccessibleName("Opções de " + self.titulo)
        self.menu.setToolTip("Abre o menu de identificação, visão geral e atualização de dispositivos.")
        self.menu.setFixedSize(34, 34)
        h.addWidget(self.menu)
        h.addSpacing(22)
        self.adaptar(1000)

    def _sem_bateria(self):
        i, e = self.info, self.estado
        if e and any("Consultando" in a for a in e.avisos):
            return "Lendo as informações deste dispositivo."
        if e and not e.online:
            return "Ligue o dispositivo ou mova o mouse para retomar a leitura."
        faz = {"teclado": "O remapeamento de teclas está disponível.", "mouse": "O mapeamento de botões está disponível.",
               "headset": "O volume e o microfone estão disponíveis.", "controle": "O teste de botões e eixos está disponível.",
               "microfone": "O teste de voz está disponível."}.get(i.tipo, "")
        nome = {"teclado": "Este teclado", "mouse": "Este mouse", "headset": "Este headset", "controle": "Este controle",
                "microfone": "Este microfone"}.get(i.tipo, "Este dispositivo")
        return f"{nome} não informa a bateria. {faz}".strip()

    def sizeHint(self):
        return QSize(600, self.height())

    def adaptar(self, largura):
        estreito = largura < 760
        self.setFixedHeight(130 if estreito else 158)
        self.moldura.setFixedWidth(104 if estreito else 132)
        self.lado.setVisible(not estreito)
        self.lado.setFixedWidth(min(310, max(190, int(largura*.29))))
        self.curto.setVisible(estreito)

    def _menu(self):
        self.abrir_menu(self.menu.mapToGlobal(self.menu.rect().bottomRight()), True)

    def contextMenuEvent(self, e):
        self.abrir_menu(e.globalPos())

    def abrir_menu(self, onde, direita=False):
        from .menu_aparelho import MenuAparelho
        self.aberto = MenuAparelho(self)
        self.aberto.abrir(onde, direita)

    def identificacao(self):
        from PySide6.QtWidgets import QMessageBox
        from periferic.dispositivos import MARCAS,suporte
        i,e = self.info,self.estado
        dados = [("Marca",i.marca or MARCAS.get(i.vid,"Não informada")),
                 ("Modelo",i.nome),("Categoria",i.tipo.capitalize()),("Identificador",i.vid_pid.upper()),
                 ("Suporte",suporte(i,e)), ("Confiança",i.confianca),
                 ("Identificação",i.criterio or "Sistema"), *ligacoes(i),
                 ("Estado",("Conectado" if e.online else "Sem resposta") if e else "Detectado")]
        dados.extend(("Conflito", motivo) for motivo in i.conflitos)
        from .imagens import fotos
        ficha = fotos().perfis.get(i.id)
        if ficha:
            dados.append(("Catálogo", f"{ficha.modelo} · revisão {ficha.revisao}"))
            dados.append(("Adaptador do perfil", ficha.adaptador or "Sem correspondência local"))
            if ficha.credito:
                dados.append(("Imagem", ficha.credito))
            if e and e.online and ficha.adaptador:
                confirmadas = [k for k, valor in ficha.recursos
                               if valor == "suportada" and k in e.capacidades]
                if confirmadas:
                    from periferic.indice import RECURSOS
                    dados.append(("Recursos disponíveis", ", ".join(RECURSOS[k] for k in confirmadas)))
        if e:
            dados.extend([("Conexão",NOME_CONEXAO[e.conexao]),
                          ("Bateria",f"{e.bateria_percent}%" if e.bateria_percent is not None else "Sem leitura"),
                          ("Firmware",e.firmware or "Não informado")])
        if i.dado_usb:
            dados.append(i.dado_usb)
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
        if self.disponivel:
            self.abrir.emit(self.info.id)
        else:
            self.identificacao()

    def enterEvent(self, e):
        super().enterEvent(e)
        self.arte.destacar(True)
        self.presenca.ir(1)

    def leaveEvent(self, e):
        super().leaveEvent(e)
        self.arte.destacar(False)
        self.presenca.ir(0)

    def paintEvent(self, _):
        f = self.presenca.valor
        with QPainter(self) as p:
            p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
            vidro(p, self, realce=0 if self.isDown() else f, foco=self.hasFocus())
            p.drawPixmap(round(self.width()-38+4*f), self.height()//2-9, desenho("expandir", tema.misturar(tema.TEXT3, tema.TEXT1, f), 18))


class SemDispositivos(QWidget):
    """Nada conectado: diz o que fazer e dá o botão para fazer."""
    def __init__(self, buscar):
        super().__init__()
        self.setObjectName("transparente")
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 40, 0, 40)
        v.setSpacing(12)
        arte = Produto("", nome="Mouse")
        arte.setFixedHeight(210)
        v.addWidget(arte)
        for texto, nome in (("Nenhum periférico por aqui", "tituloPainel"),
                            ("Conecte o receptor USB e mova o mouse para iniciar a detecção.", "texto")):
            l = rotulo(texto, nome, True)
            l.setAlignment(Qt.AlignCenter)
            v.addWidget(l)
        v.addSpacing(8)
        self.acao = BotaoIcone("Procurar dispositivos", "girar", "primario", "volta", buscar)
        v.addWidget(self.acao, 0, Qt.AlignHCenter)


class PaginaHome(QWidget):
    abrir = Signal(str)
    secao = Signal(str, str)
    buscar = Signal()

    def __init__(self, atalhos=False):
        super().__init__()
        self.atalhos = atalhos
        self.setObjectName("transparente")
        self.blocos = []
        fora = QVBoxLayout(self)
        fora.setContentsMargins(0, 0, 0, 0)
        self.area = QScrollArea()
        self.area.setFrameShape(QFrame.NoFrame)
        self.area.setWidgetResizable(True)
        self.area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        fora.addWidget(self.area)
        corpo = QWidget(objectName="transparente")
        self.area.setWidget(corpo)
        h = QHBoxLayout(corpo)
        h.setContentsMargins(0, 0, 0, 0)
        self.coluna = QWidget(objectName="transparente")
        self.coluna.setMaximumWidth(1304)
        h.addWidget(self.coluna)
        self.v = v = QVBoxLayout(self.coluna)
        v.setSpacing(14)
        self.procurar = BotaoIcone("Procurar dispositivos", "girar", "btn", "volta", self.buscar.emit)
        cab, self.sub = topo("Meus periféricos", "Procurando receptores…", self.procurar)
        v.addLayout(cab)
        v.addSpacing(6)
        self.linhas = QVBoxLayout()
        self.linhas.setSpacing(14)
        v.addLayout(self.linhas)
        self.vazio = SemDispositivos(self.buscar.emit)
        self.vazio.hide()
        v.addWidget(self.vazio)
        v.addStretch()

    @staticmethod
    def frase(infos, estados):
        """Uma frase com o dado que mais importa agora: quem está com menos carga."""
        if not infos:
            return "Quando você conectar um dispositivo, ele aparece aqui."
        com = [(estados[i.id].bateria_percent, i, estados[i.id]) for i in infos
               if i.id in estados and estados[i.id].online and estados[i.id].bateria_percent is not None]
        if not com:
            return "1 periférico conectado." if len(infos) == 1 else f"{len(infos)} periféricos conectados."
        carga, info, estado = min(com, key=lambda c: c[0])
        nome = f"{info.marca} {info.nome}".strip()
        fim = ", e ele já está carregando." if estado.bateria_estado == EstadoBateria.CARREGANDO else "."
        return f"A menor carga é a do {nome}, {carga}%{fim}" if len(com) > 1 else f"O {nome} está com {carga}% de carga{fim}"

    def definir(self, infos, estados):
        self.sub.setText(self.frase(infos, estados))
        for b in self.blocos:
            self.linhas.removeWidget(b)
            b.hide()
            b.deleteLater()
        self.blocos.clear()
        for info in infos:
            bloco = BlocoDispositivo(info, estados.get(info.id), self.atalhos)
            bloco.abrir.connect(self.abrir)
            bloco.secao.connect(self.secao)
            bloco.buscar.connect(self.buscar)
            self.linhas.addWidget(bloco)
            self.blocos.append(bloco)
        self.vazio.setVisible(not infos)
        self.procurar.setVisible(bool(infos))
        self._ajustar()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._ajustar()

    def _ajustar(self):
        largura = min(self.width(), 1304)
        estreito = largura < 820
        self.v.setContentsMargins(*((20, 22, 20, 22) if estreito else (32, 28, 32, 32)))
        for b in self.blocos:
            b.adaptar(largura-(40 if estreito else 64))
