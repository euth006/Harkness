"""Imagem parada de cada modelo 3D, para os cartões e ícones do app. Precisa de tela e de placa de vídeo.

Uso: python tools/paradas_3d.py [id ...]. Sem id, faz só as que faltam. Grava <id>.webp ao lado do GLB.
É o próprio visualizador do app, na posição inicial, sem fundo, sem etiquetas e com a luz apagada.
"""
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("QSG_RHI_BACKEND", "vulkan")  # No Direct3D 11 a imagem sai vazia.
RAIZ = Path(__file__).parents[1]
sys.path.insert(0, str(RAIZ/"interface"))

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap, QRegion
from PySide6.QtQuickWidgets import QQuickWidget
from PySide6.QtWidgets import QApplication

from ui.imagens import MARGEM_REALISTA
from ui.mouse3d import MODELOS, manifesto

LADO, ALTURA = 1100, 512


def corte(img):
    """Retângulo do que não é transparente."""
    return QRegion(QPixmap.fromImage(img).mask()).boundingRect()


def parada(app, glb):
    q = QQuickWidget()
    q.setAttribute(Qt.WA_TranslucentBackground)
    q.setClearColor(QColor(Qt.transparent))
    q.setResizeMode(QQuickWidget.SizeRootObjectToView)
    q.setGeometry(-4000, 100, LADO, LADO)
    q.setSource(QUrl.fromLocalFile(str(RAIZ/"interface/ui/MouseView.qml")))
    r = q.rootObject()
    for item in r.childItems():
        if not item.inherits("QQuick3DViewport"):
            item.setProperty("visible", False)
    r.setProperty("labels", False)
    r.setProperty("whiteShell", glb.name.startswith("redragon-m719rgb-pro"))
    r.setProperty("manifest", manifesto(glb))
    r.setProperty("modelFile", QUrl.fromLocalFile(str(glb)))
    q.show()
    fim = time.monotonic()+20
    while not (r.property("bound") and r.property("settled")) and time.monotonic() < fim:
        app.processEvents()
        time.sleep(.01)
    fim = time.monotonic()+1
    while time.monotonic() < fim:
        app.processEvents()
        time.sleep(.01)
    img = q.grabFramebuffer().convertToFormat(QImage.Format_ARGB32_Premultiplied)
    q.close()
    q.deleteLater()
    if not r.property("bound"):
        raise SystemExit(f"{glb.stem}: o 3D não abriu.")
    img = img.copy(corte(img))
    if img.isNull():
        raise SystemExit(f"{glb.stem}: a imagem saiu vazia.")
    m = MARGEM_REALISTA
    img = img.scaled(ALTURA, ALTURA, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    tela = QImage(img.width()+2*m, img.height()+2*m, QImage.Format_ARGB32_Premultiplied)
    tela.fill(Qt.transparent)
    with QPainter(tela) as p:
        p.drawImage(m, m, img)
    return tela


if __name__ == "__main__":
    app = QApplication([])
    pedidos = sys.argv[1:]
    for glb in sorted(MODELOS.glob("*.glb")):
        destino = glb.with_suffix(".webp")
        if glb.stem in pedidos or not pedidos and not destino.exists():
            img = parada(app, glb)
            if not img.save(str(destino), "WEBP", 90):
                raise SystemExit(f"{destino.name}: não foi possível gravar.")
            print(destino.name, img.width(), img.height(), destino.stat().st_size, flush=True)
