"""O que mostrar quando o modelo 3D não abre neste PC: avisa e pergunta uma vez por execução."""
from PySide6.QtCore import QTimer

from . import fechamento, mouse3d
from .imagens import fotos

MODOS = {
    "parada": ("Imagem parada do 3D", "armazem", "Mostra o modelo 3D sem movimento."),
    "2d": ("Versão 2D", "mouse", "Mostra o desenho 2D do aparelho."),
}
perguntou = False


class Pergunta(fechamento.Pergunta):
    MODOS = MODOS
    TITULO, TEXTO = "O 3D não abriu", "Este PC não conseguiu mostrar o modelo 3D. Escolha o que aparece no lugar."
    CANCELAR = "Decidir depois"

    def escolher(self, modo):
        self.accept()
        if self.lembrar.isChecked():
            caixa = self.parentWidget().preferencias.sem_3d
            caixa.setCurrentIndex(caixa.findData(modo))
        trocar(modo)


def trocar(modo):
    mouse3d.no_lugar = modo
    fotos().mudou.emit("")


def avisar(janela, uid):
    """Chamado quando o 3D falha. Até a resposta, vale o 2D."""
    global perguntou
    if perguntou or not hasattr(janela, "preferencias"):
        return
    perguntou = True
    modos = [m for m in MODOS if m != "parada" or mouse3d.imagem_parada(uid)]
    modo = janela.preferencias.sem_3d.currentData()
    if modo in modos or len(modos) == 1:
        modo = modo if modo in modos else modos[0]
        trocar(modo)
        janela.aviso(f"O 3D não abriu neste PC. No lugar: {MODOS[modo][0].lower().replace('3d', '3D').replace('2d', '2D')}.")
        return
    QTimer.singleShot(0, janela, lambda: Pergunta(janela, modos).open())
