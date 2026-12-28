"""Ilustrações vetoriais locais do OpenPeriferic. AGPL-3.0."""
from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QPainter, QRadialGradient, QColor, QPainterPath
from .imagens import LOCAIS, MARGEM_REALISTA, fotos
from .movimento import Transicao
from .silhuetas import silhueta
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QWidget


def mouse(claro):
    tons = ("#9ba0a7", "#fbfcff", "#d7dbe0", "#797f87") if claro else (
        "#141519", "#414349", "#292b30", "#090a0d")
    luz = "#89939e" if claro else "#8c8c8c"
    botoes = "" if claro else """
    <path d="M19 83 L66 108 M161 83 L114 108" stroke="#07080b" stroke-width="3"/>
    <rect x="80" y="84" width="20" height="34" rx="6" fill="#111216" stroke="#505156"/>
    <path d="M84 94h12M84 107h12" stroke="#98999d" stroke-width="2"/>
    <path d="M27 220 Q90 310 153 220" stroke="#6f6f6f" fill="none" stroke-width="2"/>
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
            cor = "#1fc878" if (x,y) in ((0,0),(14,3)) or y == 4 and x >= 13 else (
                "#3a3a3e" if largura > 1 or x == 15 else "#29292c")
            teclas.append(f'<rect x="{6+x*20}" y="{6+y*20}" width="{largura*20-2}" height="18" rx="3" fill="{cor}" stroke="#5e5b59" stroke-width=".6"/>')
            x += largura
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 330 110">'
            '<rect width="330" height="110" rx="8" fill="#0f0f11" stroke="#3a3a3e"/>'
            + "".join(teclas) + '</svg>')


class Produto(QWidget):
    def __init__(self, id, mini=False, tipo="mouse", nome="", maximo=None):
        super().__init__()
        self.mini, self.maximo = mini, maximo
        self.id,self.nome,self.tipo = id,nome.strip(),tipo
        self.versao = None  # "realista", "ilustrado" ou "parada" (imagem do 3D); None segue a ordem normal.
        self._foto()
        fotos().mudou.connect(self._foto)
        self.teclado = tipo == "teclado"
        from periferic.inventario import X68
        self.silhueta = bool(id) and not (self.teclado and X68.search(self.nome))
        if self.silhueta:
            desenho = silhueta(tipo, mini)
        elif id:
            desenho = x68_he()
        else:
            desenho = mouse(False).replace("#8c8c8c", "#8a8683").replace("#6f6f6f", "#bcb9b7")
        self.svg = QSvgRenderer(desenho.encode(), self)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.zoom = 0
        self.anim = Transicao(self, self._quadro, ms=260)
        if mini:
            self.setFixedSize(34,34)
        else:
            self.setMinimumHeight(210)
            self.setToolTip(self.nome or "Adicionar dispositivo")

    def _foto(self,alterado=""):
        if not alterado or alterado==self.id:
            # A imagem que já vinha no app tem recorte próprio: segue pelo caminho de sempre.
            normal = self.versao in (None,"parada") or self.versao=="realista" and self.id.split("-")[0] in LOCAIS
            parada = fotos().parada(self.id,self.nome,bool(self.versao)) if self.tipo=="mouse" and self.versao in (None,"parada") else None
            foto = parada or (None if normal else fotos().versao(self.id,self.nome,self.versao))
            self.realista = bool(foto) and (bool(parada) or self.versao=="realista")
            self.foto,self.recorte = (foto,False) if foto else fotos().carregar(self.id,self.nome,self.tipo)
            self.update()

    def mostrar(self, versao):
        if versao != self.versao:
            self.versao = versao
            self._foto()

    def iluminar(self, cor):
        if not self.id and cor and QColor.isValidColorName(cor):
            self.svg.load(mouse(False).replace("#8c8c8c", cor).replace("#6f6f6f", cor).encode())
            self.update()

    def _quadro(self, valor):
        self.zoom = valor
        self.update()

    def destacar(self, ativo):
        self.anim.ir(ativo)

    def imagem(self):
        """Retângulo ocupado pelo periférico dentro do widget, sem o destaque do ponteiro."""
        w, h = self.width(), self.height()
        if not self.foto.isNull():
            origem = self._origem()
            k = min(w*.88/origem.width(), h*.90/origem.height(), (self.maximo or (245 if self.recorte else 270))/origem.height())
            largura, altura = origem.width()*k, origem.height()*k
        else:
            tam = self.svg.defaultSize()
            k = min(w*(.94 if self.teclado else .8 if self.silhueta else .58)/tam.width(), h*.89/tam.height())
            if self.maximo:
                k = min(k, self.maximo/tam.height())
            largura, altura = tam.width()*k, tam.height()*k
        return QRectF((w-largura)/2, (h-altura)/2, largura, altura)

    def _origem(self):
        m = MARGEM_REALISTA if self.realista else 0
        return QRectF(216,55,381,700) if self.recorte else QRectF(self.foto.rect()).adjusted(m,m,-m,-m)

    def _luz_atras(self, p, r):
        """O preto da silhueta e dos mouses realistas sumiria no vidro escuro."""
        luz = QRadialGradient(0, 0, 1)
        luz.setColorAt(0, QColor(255, 255, 255, 96 if self.realista else 34))
        luz.setColorAt(1, QColor(255, 255, 255, 0))
        p.save()
        p.translate(r.center())
        p.scale(min(r.width()*(1.25 if self.realista else .85), self.width()/2), min(r.height()*.72, self.height()/2))
        p.fillRect(QRectF(-1, -1, 2, 2), luz)
        p.restore()

    def paintEvent(self, evento):
        r = self.imagem()
        k = 1+(.05 if self.maximo else .025)*self.zoom
        subida = 0 if self.maximo else 4*self.zoom
        r = QRectF(r.center().x()-r.width()*k/2, r.center().y()-r.height()*k/2-subida, r.width()*k, r.height()*k)
        with QPainter(self) as p:
            p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
            if self.realista or self.silhueta and self.foto.isNull() and not self.mini:
                self._luz_atras(p, r)
            if not self.foto.isNull():
                origem = self._origem()
                escala = r.width()/origem.width()
                p.translate(r.topLeft())
                p.scale(escala, escala)
                p.translate(-origem.left(), -origem.top())
                if self.recorte:
                    # Máscara de exibição da foto original 800 x 800 do M719 branco.
                    p.setClipPath(contorno_m719())
                p.drawPixmap(QRectF(self.foto.rect()), self.foto, QRectF(self.foto.rect()))
                return
            if not self.silhueta and not self.mini:
                p.save()
                p.translate(r.center().x(), r.bottom())
                p.scale(1, .14)
                sombra = QRadialGradient(0, 0, r.width()*.62)
                sombra.setColorAt(0, QColor(0, 0, 0, 190))
                sombra.setColorAt(1, QColor(0, 0, 0, 0))
                p.fillRect(QRectF(-r.width(), -r.width(), 2*r.width(), 2*r.width()), sombra)
                p.restore()
            self.svg.render(p, r)


def contorno_m719():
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
    return contorno
