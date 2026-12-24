"""Três versões do mouse no resumo: 2D realista, 2D ilustrado e 3D. Só aparece a versão que existe para o modelo."""
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from .imagens import fotos
from .mouse3d import Mouse3D, luz_da_roda, modelo_pronto
from .widgets import Segmentado

NOMES = {"realista": "2D realista", "ilustrado": "2D ilustrado", "3d": "3D"}
DICAS = {"realista": "Mostra o mouse com a cor e o volume de um modelo à venda.",
         "ilustrado": "Mostra o desenho do mouse em branco e cinza.",
         "3d": "Mostra o modelo 3D. Ele só se move quando você clica em uma caixa numerada."}
CHAVE = "interface/versao_mouse"


class Versoes(QWidget):
    def __init__(self, pagina, janela, info, cena):
        super().__init__(pagina, objectName="transparente")  # Sem dona, apareceria como janela solta.
        self.janela, self.info, self.cena = janela, info, cena
        self.nome = cena.produto.nome
        self.seletor = self.painel = self.estado = None
        self.lay = QHBoxLayout(self)
        self.lay.setContentsMargins(0, 0, 0, 0)
        self.lugar_3d = QWidget(pagina, objectName="transparente")
        QVBoxLayout(self.lugar_3d).setContentsMargins(0, 0, 0, 0)
        self.lugar_3d.hide()
        # A escolha vale para todos os mouses. Sem escolha, vale a primeira versão que existir.
        self.escolha = janela._cfg.value(CHAVE, "realista")
        self.conferir()
        fotos().mudou.connect(self.conferir)

    def opcoes(self):
        """Versões que existem para este mouse. A foto que a própria pessoa colocou continua valendo sozinha."""
        f = fotos()
        if f.pessoal(self.info.id, self.nome).is_file():
            return []
        planas = [v for v in ("realista", "ilustrado") if f.versao(self.info.id, self.nome, v)]
        if getattr(self.janela, "desenvolvimento", False) and modelo_pronto(self.info.id):
            return (planas or ["ilustrado"])+["3d"]
        return planas

    def conferir(self, _=""):
        """A ficha do aparelho chega depois da conexão e o Beta pode mudar: as opções acompanham."""
        opcoes = self.opcoes()
        if opcoes != (list(self.seletor.botoes) if self.seletor else []):
            if self.seletor:
                self.lay.removeWidget(self.seletor)
                self.seletor.hide()
                self.seletor.deleteLater()
                self.seletor = None
            if opcoes:
                self.seletor = Segmentado([(v, NOMES[v]) for v in opcoes])
                for v, b in self.seletor.botoes.items():
                    b.setToolTip(DICAS[v])
                self.seletor.mudou.connect(self.escolher)
                self.lay.addWidget(self.seletor)
        self.setVisible(len(opcoes) > 1)
        self.aplicar(self.escolha if self.escolha in opcoes else opcoes[0] if opcoes else None)

    def escolher(self, versao):
        self.escolha = versao
        if not self.janela.modo_simulado:
            self.janela._cfg.setValue(CHAVE, versao)
        self.aplicar(versao)

    def aplicar(self, versao):
        self.atual = versao
        if self.seletor and versao:
            self.seletor.definir(versao)
        tres = versao == "3d"
        if tres and not self.painel:
            self.painel = Mouse3D(self.info.id, embutido=True)
            self.lugar_3d.layout().addWidget(self.painel)
            self.iluminar(self.estado)
        if not tres:
            self.cena.produto.mostrar(versao)
        if tres != self.cena.em_faixa:
            self.cena.faixa(tres)
        self.lugar_3d.setVisible(tres)

    def iluminar(self, estado):
        """O 3D mostra a cor e o efeito lidos do mouse. Nada é enviado a ele."""
        self.estado = estado
        if self.painel and estado and estado.luz.get("mode"):
            self.painel.iluminar(estado.cor or "#ffffff", estado.luz["mode"], estado.luz.get("brightness") or 100)
            self.painel.iluminar_roda(luz_da_roda(estado))
