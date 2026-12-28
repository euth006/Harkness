"""Imagem do mouse no resumo: o 3D de quem tem modelo próprio, ou o desenho 2D dos demais. Uma só, sem seletor.

Se o 3D falhar, vale o que a pessoa escolheu em ui/sem_3d.py."""
from PySide6.QtWidgets import QVBoxLayout, QWidget

from .imagens import fotos
from .mouse3d import Mouse3D, falhou, luz_da_roda, tem_3d


class Versoes(QWidget):
    def __init__(self, pagina, info, cena):
        super().__init__(pagina, objectName="transparente")  # Sem dona, apareceria como janela solta.
        self.info, self.cena = info, cena
        self.painel = self.estado = self.atual = None
        QVBoxLayout(self).setContentsMargins(0, 0, 0, 0)
        self.hide()
        self.conferir()
        fotos().mudou.connect(self.conferir)

    def plana(self):
        """O realista vem primeiro; o ilustrado só cobre quem não tem realista. A foto da própria pessoa vale mais."""
        f, nome = fotos(), self.cena.produto.nome
        if f.pessoal(self.info.id, nome).is_file():
            return None
        if falhou(self.info.id) and f.parada(self.info.id, nome, True):
            return "parada"
        return next((v for v in ("realista", "ilustrado") if f.versao(self.info.id, nome, v)), None)

    def conferir(self, _=""):
        """A ficha do aparelho chega depois da conexão, e o 3D pode falhar neste PC: a imagem acompanha."""
        tres = bool(tem_3d(self.info.id))
        self.atual = "3d" if tres else self.plana()
        if tres and not self.painel:
            self.painel = Mouse3D(self.info.id)
            self.layout().addWidget(self.painel)
            self.iluminar(self.estado)
        if not tres:
            self.cena.produto.mostrar(self.atual)
        if tres != self.cena.em_faixa:
            self.cena.faixa(tres)
        self.setVisible(tres)

    def iluminar(self, estado):
        """O 3D mostra a cor e o efeito lidos do mouse. Nada é enviado a ele."""
        self.estado = estado
        if self.painel and estado and estado.luz.get("mode"):
            self.painel.iluminar(estado.cor or "#ffffff", estado.luz["mode"], estado.luz.get("brightness") or 100)
            self.painel.iluminar_roda(luz_da_roda(estado))
