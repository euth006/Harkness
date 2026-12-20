"""Ilustrações vetoriais locais do OpenPeriferic. AGPL-3.0."""
from PySide6.QtCore import Qt, QRectF, QVariantAnimation, QEasingCurve
from PySide6.QtGui import QPainter, QRadialGradient, QColor, QPainterPath
from .imagens import fotos
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QWidget


def mouse(claro):
    tons = ("#9ba0a7", "#fbfcff", "#d7dbe0", "#797f87") if claro else (
        "#141519", "#414349", "#292b30", "#090a0d")
    luz = "#89939e" if claro else "#ff5459"
    botoes = "" if claro else """
    <path d="M19 83 L66 108 M161 83 L114 108" stroke="#07080b" stroke-width="3"/>
    <rect x="80" y="84" width="20" height="34" rx="6" fill="#111216" stroke="#505156"/>
    <path d="M84 94h12M84 107h12" stroke="#98999d" stroke-width="2"/>
    <path d="M27 220 Q90 310 153 220" stroke="#ff515f" fill="none" stroke-width="2"/>
    """
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 180 280">
    <defs>
    <radialGradient id="shell" cx=".42" cy=".32" r=".74">
      <stop stop-color="{tons[1]}"/><stop offset=".6" stop-color="{tons[2]}"/>
      <stop offset=".9" stop-color="{tons[0]}"/><stop offset="1" stop-color="{tons[3]}"/>
    </radialGradient>
    <linearGradient id="keys"><stop stop-color="{tons[0]}"/><stop offset=".22" stop-color="{tons[1]}"/>
      <stop offset=".76" stop-color="{tons[2]}"/><stop offset="1" stop-color="{tons[0]}"/></linearGradient>
    </defs>
    <path d="M90 6 C155 6 170 23 164 97 C159 149 180 173 171 221 C159 288 21 288 9 221 C0 171 23 142 16 97 C10 23 25 6 90 6Z" fill="#090a0c" stroke="#4b4e53"/>
    <path d="M90 8 C153 8 165 25 160 96 C155 151 178 171 166 220 C149 283 31 283 14 220 C2 171 25 151 20 96 C15 25 27 8 90 8Z" fill="url(#shell)"/>
    <path d="M89 6 C28 6 13 17 18 88 Q47 113 81 105 L87 73 Z M91 6 C152 6 167 17 162 88 Q133 113 99 105 L93 73 Z" fill="url(#keys)" stroke="#111217" stroke-width="1.5"/>
    <path d="M13 99 l1 29 M13 135 l-4 27" stroke="#666a70" stroke-width="5" stroke-linecap="round"/>
    <rect x="76" y="20" width="28" height="58" rx="13" fill="#0c0d10"/>
    <rect x="81" y="25" width="18" height="42" rx="7" fill="#292c31" stroke="{luz}" stroke-width="2"/>
    <path d="M84 30h12 M84 35h12 M84 40h12 M84 45h12 M84 50h12 M84 55h12 M84 60h12" stroke="#08090c" stroke-width="2"/>
    {botoes}
    <path d="M77 206 L90 184 L103 206 L94 203 L90 195 L86 203 Z" fill="{luz}"/>
    </svg>"""


def x68_he():
    linhas = [
        [1]*13 + [2, 1],
        [1.5] + [1]*12 + [1.5, 1],
        [1.75] + [1]*11 + [2.25, 1],
        [2.25] + [1]*10 + [1.75, 1, 1],
        [1.25]*3 + [6.25] + [1]*6,
    ]
    teclas = []
    for y, linha in enumerate(linhas):
        x = 0
        for largura in linha:
            cor = "#58dac3" if (x,y) in ((0,0),(14,3)) or y == 4 and x >= 13 else (
                "#444c59" if largura > 1 or x == 15 else "#28303e")
            teclas.append(f'<rect x="{6+x*20}" y="{6+y*20}" width="{largura*20-2}" height="18" rx="3" fill="{cor}" stroke="#8896aa" stroke-width=".6"/>')
            x += largura
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 330 110">'
            '<rect width="330" height="110" rx="8" fill="#111622" stroke="#58dac3"/>'
            + "".join(teclas) + '</svg>')


def teclado():
    teclas = []
    for y in range(6):
        for x in range(15):
            if y == 5 and 3 < x < 10:
                continue
            largura = 137 if (x,y) == (3,5) else 17
            base = "#9867ca" if (x,y) in [(0,0),(14,3)] else "#383841" if y and x%14 else "#595263"
            teclas.append(f'<rect x="{7+20*x}" y="{7+20*y}" width="{largura}" height="17" rx="3" fill="{base}" stroke="#77717e" stroke-width=".5"/>')
    return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 311 131"><rect width="311" height="131" rx="8" fill="#101016" stroke="#635879"/>' + "".join(teclas) + '</svg>'


class Produto(QWidget):
    def __init__(self, id, mini=False, tipo="mouse", nome=""):
        super().__init__()
        self.mini = mini
        self.id,self.nome,self.tipo = id,nome.strip(),tipo
        self._foto()
        fotos().mudou.connect(self._foto)
        self.teclado = tipo == "teclado"
        from periferic.inventario import X68
        if self.teclado:
            desenho = x68_he() if X68.search(self.nome) else teclado()
        else:
            desenho = mouse(False)
        if id and not self.teclado:
            from .icones import TRACOS
            forma = TRACOS.get(tipo,TRACOS["outro"])
            if not forma.startswith("<"):
                forma = f'<path d="{forma}"/>'
            desenho = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="#aab0b7" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">{forma}</svg>'
        if not id:
            desenho = desenho.replace("#ff5459", "#7f9791").replace("#ff515f", "#aaa0df")
        self.svg = QSvgRenderer(desenho.encode(), self)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.zoom = 0
        self.anim = QVariantAnimation(self)
        self.anim.setDuration(230)
        self.anim.setEasingCurve(QEasingCurve.OutCubic)
        self.anim.valueChanged.connect(self._quadro)
        if mini:
            self.setFixedSize(34,34)
        else:
            self.setMinimumHeight(210)
            self.setToolTip(self.nome or "Adicionar dispositivo")

    def _foto(self,alterado=""):
        if not alterado or alterado==self.id:
            self.foto,self.recorte = fotos().carregar(self.id,self.nome,self.tipo)
            self.update()

    def iluminar(self, cor):
        if not self.id and cor and QColor.isValidColorName(cor):
            self.svg.load(mouse(False).replace("#ff5459", cor).replace("#ff515f", cor).encode())
            self.update()

    def _quadro(self, valor):
        self.zoom = valor
        self.update()

    def destacar(self, ativo):
        self.anim.stop()
        if not getattr(self.window(),"animacoes",True):
            self._quadro(float(ativo))
            return
        self.anim.setStartValue(float(self.zoom))
        self.anim.setEndValue(float(ativo))
        self.anim.start()

    def paintEvent(self, evento):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w,h = self.width(), self.height()
        if not self.foto.isNull():
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            origem = QRectF(216,55,381,700) if self.recorte else QRectF(self.foto.rect())
            k = min(w*.88/origem.width(),h*.90/origem.height(), (245 if self.recorte else 270)/origem.height())*(1+.025*self.zoom)
            p.translate((w-origem.width()*k)/2,(h-origem.height()*k)/2-4*self.zoom)
            p.scale(k,k)
            p.translate(-origem.left(),-origem.top())
            if self.recorte:
                # Máscara de exibição da foto original 800 x 800 do M719 branco.
                contorno = QPainterPath()
                contorno.moveTo(410,56)
                contorno.cubicTo(325,54,237,109,237,145)
                contorno.lineTo(230,213)
                for x,y in [(226,218),(224,282),(230,290),(228,323),(219,324),
                            (218,412),(225,414),(224,427),(219,430),(223,511),(231,514)]:
                    contorno.lineTo(x,y)
                contorno.cubicTo(245,635,270,754,409,754)
                contorno.cubicTo(578,753,598,541,596,410)
                contorno.cubicTo(595,310,587,217,581,146)
                contorno.cubicTo(577,100,480,54,410,56)
                p.setClipPath(contorno)
            p.drawPixmap(QRectF(self.foto.rect()),self.foto,QRectF(self.foto.rect()))
            p.end()
            return
        escala = min(w*(.94 if self.teclado else .58)/self.svg.defaultSize().width(),
                     h*.89/self.svg.defaultSize().height())*(1+.02*self.zoom)
        largura,altura = self.svg.defaultSize().width()*escala,self.svg.defaultSize().height()*escala
        if not self.mini:
            p.save()
            p.translate(w/2,h*.49+altura*.48)
            p.scale(1,.14)
            sombra = QRadialGradient(0,0,largura*.62)
            sombra.setColorAt(0,QColor(0,0,0,190))
            sombra.setColorAt(1,QColor(0,0,0,0))
            p.fillRect(QRectF(-largura,-largura,2*largura,2*largura),sombra)
            p.restore()
        self.svg.render(p,QRectF((w-largura)/2,(h-altura)/2-4*self.zoom,largura,altura))
        p.end()
