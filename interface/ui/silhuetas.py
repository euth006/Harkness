"""Silhuetas com "?" para dispositivos sem foto do modelo, uma por tipo de periférico."""
from functools import lru_cache

from PySide6.QtCore import Qt
from PySide6.QtGui import QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

# Cada forma: (largura, altura, centro x e y do "?", escala do "?", desenho).
# "corpo" é o preto da silhueta; "vinco" são detalhes quase apagados, só para reconhecer o tipo.
FORMAS = {
    "mouse": (132, 248, 66, 124, 1, """
        <path class="corpo" d="M66 4 C101 4 120 17 122 52 C124 84 119 104 120 132 C121 156 127 168 127 188
          C127 224 104 244 66 244 C28 244 5 224 5 188 C5 168 11 156 12 132 C13 104 8 84 10 52 C12 17 31 4 66 4Z"/>
        <path class="vinco" d="M66 5 V12"/>"""),
    "teclado": (330, 124, 165, 62, .95, """
        <rect class="corpo" x="3" y="3" width="324" height="118" rx="16"/>
        <path class="vinco" d="M18 26H128 M202 26H312 M18 50H128 M202 50H312 M18 74H128 M202 74H312 M18 98H128 M202 98H312"
          stroke-width="15" stroke-dasharray="17 5"/>"""),
    "microfone": (150, 248, 75, 78, 1, """
        <path class="corpo" d="M66 184 H84 V222 H112 C120 222 124 228 124 234 C124 240 120 244 114 244 H36
          C30 244 26 240 26 234 C26 228 30 222 38 222 H66Z"/>
        <path class="aro" d="M14 92 V116 C14 156 40 182 75 182 C110 182 136 156 136 116 V92" stroke-width="10"/>
        <rect class="corpo" x="31" y="4" width="88" height="156" rx="44"/>
        <path class="vinco" d="M32 116 H118"/>"""),
    "headset": (240, 226, 120, 132, 1.05, """
        <path class="aro" d="M34 132 V106 C34 50 70 15 120 15 C170 15 206 50 206 106 V132" stroke-width="17"/>
        <rect class="corpo" x="8" y="112" width="58" height="104" rx="27"/>
        <rect class="corpo" x="174" y="112" width="58" height="104" rx="27"/>"""),
    "controle": (264, 180, 132, 78, .95, """
        <path class="corpo" d="M76 8 H188 C222 8 238 30 246 68 L258 128 C264 158 250 174 232 174 C216 174 208 164 198 150
          L188 136 C184 130 178 128 172 128 H92 C86 128 80 130 76 136 L66 150 C56 164 48 174 32 174 C14 174 0 158 6 128
          L18 68 C26 30 42 8 76 8Z"/>
        <path class="vinco" d="M66 44 V76 M50 60 H82 M198 44 V46 M198 74 V76 M182 60 H184 M212 60 H214" stroke-width="9" stroke-linecap="round"/>"""),
    "outro": (180, 210, 90, 88, 1.05, """
        <path class="aro" d="M90 168 V206" stroke-width="10"/>
        <rect class="corpo" x="4" y="4" width="172" height="168" rx="40"/>"""),
}
PARENTES = {"fone": "headset", "receptor": "outro"}


@lru_cache(maxsize=32)
def silhueta(tipo, mini=False):
    """SVG da silhueta do tipo; em miniatura o "?" cresce e os vincos somem."""
    w, h, x, y, k, forma = FORMAS.get(PARENTES.get(tipo, tipo), FORMAS["outro"])
    borda = 5 if mini else 1.6
    estilos = {
        "corpo": f'fill="#040405" stroke="url(#luz)" stroke-width="{borda}"',
        "aro": f'fill="none" stroke="{"#8b8d96" if mini else "#33353c"}" stroke-linecap="round"',
        "vinco": 'fill="none" stroke="#fff" stroke-opacity="0"' if mini else 'fill="none" stroke="#fff" stroke-opacity=".07"',
    }
    for nome, estilo in estilos.items():
        forma = forma.replace(f'class="{nome}"', estilo)
    k *= 1.75 if mini else 1
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">
    <defs><linearGradient id="luz" x1="0" y1="0" x2="0" y2="1">
      <stop stop-color="#fff" stop-opacity="{.75 if mini else .42}"/>
      <stop offset="1" stop-color="#fff" stop-opacity="{.45 if mini else .12}"/></linearGradient></defs>
    {forma}
    <g transform="translate({x} {y}) scale({k})">
      <path d="M-15 -12 C-15 -23 -8 -28 0.5 -28 C10 -28 16 -22.5 16 -14.5 C16 -3 1 -3 1 10" fill="none" stroke="#fff" stroke-width="10.5"/>
      <rect x="-4.5" y="16.5" width="11" height="11" fill="#fff"/>
    </g></svg>"""


@lru_cache(maxsize=32)
def quadro(tipo, lado):
    """Silhueta pronta para pintar, com o maior lado em `lado` pixels."""
    svg = QSvgRenderer(silhueta(tipo).encode())
    foto = QPixmap(svg.defaultSize().scaled(lado, lado, Qt.KeepAspectRatio))
    foto.fill(Qt.transparent)
    with QPainter(foto) as p:
        p.setRenderHint(QPainter.Antialiasing)
        svg.render(p)
    return foto
