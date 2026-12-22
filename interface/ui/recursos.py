"""Decisões de apresentação baseadas no último estado local, sem consultas HID."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGraphicsBlurEffect, QPushButton
from .halo import JanelaHalo
from .widgets import rotulo
from .imagens import fotos

AUSENTE = "Este modelo não tem a função."
INDISPONIVEL = "A função não está disponível nesta conexão ou não tem adaptador."
SO_LEITURA = "O aparelho tem esta função. O Harkness já lê, mas ainda não altera neste modelo."
INCERTO = "O suporte ainda não foi confirmado."


def motivo(info, estado, recurso, ficha):
    if info.conflitos or estado is None or not estado.online:
        return INDISPONIVEL
    if recurso in info.funcoes:
        return None
    if recurso in estado.capacidades or (recurso == "firmware" and estado.firmware):
        return None
    if recurso in estado.detectados:
        return SO_LEITURA
    declarado = dict(ficha.recursos).get(recurso) if ficha else None
    if declarado == "ausente":
        return AUSENTE
    if declarado == "suportada" or (ficha and not ficha.adaptador):
        return INDISPONIVEL
    return INCERTO


def aviso(pai, titulo, mensagem):
    fundo = pai.window().centralWidget()
    if fundo.graphicsEffect() is not None:
        return
    blur = QGraphicsBlurEffect(fundo)
    blur.setBlurRadius(9)
    fundo.setGraphicsEffect(blur)
    caixa = JanelaHalo(pai, "Harkness", 400)
    caixa.setAttribute(Qt.WA_DeleteOnClose)
    layout = caixa.v
    layout.addWidget(rotulo(titulo, "h2"))
    layout.addWidget(rotulo(mensagem, "meta", True))
    ok = QPushButton("Entendi", objectName="primario")
    ok.clicked.connect(caixa.accept)
    layout.addWidget(ok, 0, Qt.AlignRight)
    caixa.finished.connect(lambda _: fundo.setGraphicsEffect(None))
    caixa.open()


def verificar(pai, info, estado, recurso, titulo):
    texto = motivo(info, estado, recurso, fotos().perfis.get(info.id))
    if texto:
        aviso(pai, titulo, texto)
        return False
    return True
