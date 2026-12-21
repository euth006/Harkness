"""Adaptação vetorial para Qt dos símbolos do painel OpenMouse (Lucide)."""
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from . import tema

TRACOS = {
    "jogos":"M6 12h4M8 10v4M15 13h.01M18 11h.01M6 5h12c2 0 3 3 3.6 7l.4 4c.3 3-2 4-4 2l-2-2H8l-2 2c-2 2-4.3 1-4-2l.4-4C3 8 4 5 6 5Z",
    "novidades":"M3 8h5l12-5v14L8 13H3a1 1 0 0 1-1-1V9a1 1 0 0 1 1-1ZM8 8v5M5 13l2 7a2 2 0 0 0 4-1l-2-5",
    "grade": '<rect width="7" height="7" x="3" y="3" rx="1"/><rect width="7" height="7" x="14" y="3" rx="1"/><rect width="7" height="7" x="14" y="14" rx="1"/><rect width="7" height="7" x="3" y="14" rx="1"/>',
    "pulso": "M2 12h3.8a1 1 0 0 0 .96-.72L9.3 2.7a.5.5 0 0 1 .96 0l4.1 18.6a.5.5 0 0 0 .97 0l2.14-8.54a1 1 0 0 1 .97-.76H22",
    "ajustes": '<circle cx="12" cy="12" r="3"/><path d="M9.7 4.2a2.3 2.3 0 0 1 4.6 0 2.3 2.3 0 0 0 3.3 1.9 2.3 2.3 0 0 1 2.3 4 2.3 2.3 0 0 0 0 3.8 2.3 2.3 0 0 1-2.3 4 2.3 2.3 0 0 0-3.3 1.9 2.3 2.3 0 0 1-4.6 0 2.3 2.3 0 0 0-3.3-1.9 2.3 2.3 0 0 1-2.3-4 2.3 2.3 0 0 0 0-3.8 2.3 2.3 0 0 1 2.3-4 2.3 2.3 0 0 0 3.3-1.9Z"/>',
    "barra":"m15 18-6-6 6-6", "expandir":"m9 18 6-6-6-6",
    "info":'<circle cx="12" cy="12" r="10"/><path d="M12 16v-4M12 8h.01"/>',
    "livro":"M12 7Q10 4 2 4v15q8 0 10 3 2-3 10-3V4q-8 0-10 3v15",
    "teclado":'<rect x="2" y="5" width="20" height="14" rx="2"/><path d="M6 9h.01M10 9h.01M14 9h.01M18 9h.01M6 12h.01M10 12h.01M14 12h.01M18 12h.01M8 15h8"/>',
    "mouse":'<rect x="5" y="2" width="14" height="20" rx="7"/><path d="M12 6v4"/>',
    "volume":"M11 4 5 9H2v6h3l6 5Z M15 9a4 4 0 0 1 0 6 M18 5a9 9 0 0 1 0 14",
    "mudo":"M11 4 5 9H2v6h3l6 5Z M16 9l6 6m0-6-6 6",
    "headset":"M3 14v-2a9 9 0 0 1 18 0v6a4 4 0 0 1-4 4h-5 M3 13h3a1 1 0 0 1 1 1v4a1 1 0 0 1-1 1H5a2 2 0 0 1-2-2Z M21 13h-3a1 1 0 0 0-1 1v4a1 1 0 0 0 1 1h3",
    "outro":'<circle cx="12" cy="12" r="10"/><path d="M9 9a3 3 0 1 1 5 2.2Q12 12.5 12 14M12 17h.01"/>',
    "geral":"m12 14 4-4 M3.3 19a10 10 0 1 1 17.4 0",
    "desempenho":"M3 3v16a2 2 0 0 0 2 2h16M8 17v-5m5 5V5m5 12V9",
    "luz":"M9 18c0-5-4-4-4-9a7 7 0 0 1 14 0c0 5-4 4-4 9M9 18h6m-5 4h4",
    "bateria":'<rect x="2" y="7" width="16" height="10" rx="2"/><path d="M22 11v2"/>',
    "wifi":"M2 8a16 16 0 0 1 20 0 M5 12a11 11 0 0 1 14 0 M8.5 15.5a5 5 0 0 1 7 0 M12 19h.01",
    "botoes":"M4 4l2 2M10 2v3M2 10h3M15 4l-1 2M4 15l2-1M9 9l12 4-5 2 5 5-1 1-5-5-2 5Z",
    "avancado":'<path d="M3 6h4m4 0h10M3 18h10m4 0h4"/><circle cx="9" cy="6" r="2"/><circle cx="15" cy="18" r="2"/>',
}


TRACOS["microfone"] = "M9 5a3 3 0 0 1 6 0v7a3 3 0 0 1-6 0Z M5 10v2a7 7 0 0 0 14 0v-2 M12 19v3 M9 22h6"
TRACOS["controle"] = TRACOS["jogos"]
TRACOS["atualizacoes"] = "M12 3v12m-5-5 5 5 5-5 M4 15v5h16v-5"


TRACOS["fone"] = TRACOS["headset"]
TRACOS["receptor"] = "M7 10h10v11H7zM9 10V3h6v7m-4-4v1m2-1v1M10 17h4"


def icone(nome, tam=17):
    if nome == "marca":
        return QIcon(str(Path(__file__).with_name("marca.svg")))
    desenho = TRACOS[nome]
    if not desenho.startswith("<"):
        desenho = f'<path d="{desenho}"/>'
    ic = QIcon()
    for estado, cor in ((QIcon.Off, tema.TEXT3), (QIcon.On, tema.ACCENT)):
        svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{cor}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">{desenho}</svg>'
        pm = QPixmap(2*tam, 2*tam)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        QSvgRenderer(svg.encode()).render(p)
        p.end()
        pm.setDevicePixelRatio(2)
        for modo in (QIcon.Normal, QIcon.Active):
            ic.addPixmap(pm, modo, estado)
    return ic
