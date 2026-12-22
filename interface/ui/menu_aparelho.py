"""Menu do aparelho: atalhos com o valor atual, aberto pelos três pontos ou pelo botão direito."""
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from contrato import NOME_CONEXAO
from . import tema
from .dicas import DICAS
from .halo import ARO, MARGEM, CartaoHalo, Faixa, Opcao
from .icones import desenho
from .produto import Produto
from .regua import Selo, milhar, selo_conexao
from .widgets import Chave, rotulo

SECOES = {"desempenho": "desempenho", "botoes": "botoes", "luz": "luz", "audio": "volume", "mic": "microfone",
          "eq": "ajustes", "bateria": "bateria"}


class LinhaAviso(QWidget):
    """Interruptor do aviso de bateria baixa. A linha inteira alterna."""
    def __init__(self, janela):
        super().__init__(objectName="transparente")
        self.setFixedHeight(42)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("Vale para todos os dispositivos.")
        h = QHBoxLayout(self)
        h.setContentsMargins(20, 0, 20, 0)
        h.setSpacing(0)
        sino = QLabel()
        sino.setPixmap(desenho("alerta", tema.TEXT2, 18))
        h.addWidget(sino)
        h.addSpacing(14)
        texto = rotulo("Avisar bateria baixa", "valor")
        texto.setStyleSheet("font-size: 15px;")
        h.addWidget(texto, 1)
        self.chave = Chave(janela.avisos_ligados)
        self.chave.setAccessibleName("Avisar bateria baixa")
        self.chave.mudou.connect(janela.definir_avisos)
        h.addWidget(self.chave)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.chave.alternar()


class MenuAparelho(CartaoHalo):
    def __init__(self, bloco):
        from .paginas import EFEITOS, abas_do
        super().__init__(Qt.Popup, 330, (ARO, 18, ARO, ARO+8))
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setAccessibleName("Opções de " + bloco.titulo)
        self.reserva = bloco.window()
        info, e, janela = bloco.info, bloco.estado, bloco.window()
        self.v.setSpacing(0)
        cab = QHBoxLayout()
        cab.setContentsMargins(18, 0, 16, 12)
        cab.setSpacing(12)
        foto = Produto(info.id, mini=True, tipo=info.tipo, nome=bloco.titulo)
        foto.setFixedSize(38, 42)
        cab.addWidget(foto)
        nomes = QVBoxLayout()
        nomes.setSpacing(1)
        nome = rotulo(info.nome, "h2")
        nomes.addWidget(nome)
        if e:
            nomes.addWidget(rotulo(NOME_CONEXAO[e.conexao], "pequeno"))
        cab.addLayout(nomes, 1)
        cab.addWidget(Selo(*selo_conexao(e)))
        self.v.addLayout(cab)
        self.opcoes = []
        if e and info.tipo in ("mouse", "headset"):
            valores = {"desempenho": f"{milhar(e.dpi)} DPI" if e.dpi else "", "luz": EFEITOS.get((e.luz or {}).get("mode"), ""),
                       "bateria": f"{e.bateria_percent}%" if e.bateria_percent is not None else ""}
            for aba, texto in abas_do(info):
                if aba in SECOES:
                    self.opcao(texto, SECOES[aba], lambda _=0, a=aba: bloco.secao.emit(info.id, a), valores.get(aba, ""), True)
        elif bloco.disponivel:
            self.opcao("Visão geral", "geral", bloco._acionar, seta=True)
        self.faixa()
        self.opcao("Identificação", "chip", bloco.identificacao)
        self.opcao("Atualizar dispositivos", "girar", bloco.buscar.emit)
        if hasattr(janela, "definir_avisos"):
            self.aviso = LinhaAviso(janela)
            self.v.addWidget(self.aviso)

    def faixa(self):
        self.v.addSpacing(8)
        self.v.addWidget(Faixa())
        self.v.addSpacing(8)

    def opcao(self, texto, simbolo, acao, valor="", seta=False):
        def escolher(*_):
            self.close()
            acao()
        o = Opcao(texto, simbolo, valor, seta, escolher)
        o.setToolTip(DICAS.get(texto, ""))
        self.v.addWidget(o)
        self.opcoes.append(o)

    def abrir(self, onde, direita=False):
        self.ajustar()
        tela = (QGuiApplication.screenAt(onde) or QGuiApplication.primaryScreen()).availableGeometry()
        w, h = self.width()-2*MARGEM, self.height()-2*MARGEM
        x = max(tela.left()+8, min(onde.x()-(w if direita else 0), tela.right()-w-8))
        y = max(tela.top()+8, min(onde.y()+4, tela.bottom()-h-8))
        self.move(QPoint(x-MARGEM, y-MARGEM))
        self.show()
