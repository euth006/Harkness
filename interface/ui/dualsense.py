from math import hypot
from PySide6.QtCore import Qt,QPointF,QRectF
from PySide6.QtGui import QColor,QPainter,QPainterPath,QPen
from PySide6.QtWidgets import QWidget
from . import tema


class DualSense(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumHeight(305)
        self.cor=None
        self.amostra=None
        self.hide()

    def mostrar(self,botoes,xy,g,contatos):
        dados=(botoes,xy,g,contatos,self.cor)
        if dados!=self.amostra:
            self.amostra=dados
            self.update()
        self.show()

    def paintEvent(self,event):
        if not self.amostra:
            return
        botoes,xy,g,toques,led=self.amostra
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        escala=min(self.width()/600,self.height()/305)
        p.translate((self.width()-600*escala)/2,0)
        p.scale(escala,escala)
        f=p.font()
        f.setPixelSize(12)
        p.setFont(f)
        ac=QColor(tema.ACCENT)
        base=QColor("#1d2229")
        claro=QColor("#ced6db")
        p.setPen(Qt.NoPen)
        corpo=QPainterPath(QPointF(125,54))
        corpo.cubicTo(46,57,4,325,88,262)
        corpo.lineTo(172,193)
        corpo.lineTo(428,193)
        corpo.lineTo(512,262)
        corpo.cubicTo(596,325,554,57,475,54)
        corpo.closeSubpath()
        p.fillPath(corpo,claro)
        p.setBrush(base)
        p.drawRoundedRect(152,85,296,136,55,55)

        def chave(x,y,k,w=28,h=28):
            r=QRectF(x-w/2,y-h/2,w,h)
            p.setPen(Qt.NoPen)
            p.setBrush(ac if k in botoes else base)
            p.drawRoundedRect(r,h/2,h/2)
            p.setPen(base if k in botoes else claro)
            p.drawText(r,Qt.AlignCenter,k)

        for i,(lado,x) in enumerate([("L",126),("R",474)]):
            chave(x,39,lado+"1",86,23)
            chave(x,13,lado+"2",86,21)
            p.fillRect(QRectF(x-41,20,82*g[i]/255,3),ac)
            for j,k in enumerate(("↑←↓→","△□×○")[i]):
                chave(x+[0,-31,0,31][j],[88,119,150,119][j],k)
            x=214+172*i
            a,b=xy[i*2:i*2+2]
            p.setPen(QPen(claro,1))
            p.setBrush(QColor("#101316"))
            p.drawEllipse(QPointF(x,180),34,34)
            chave(x+16*a,180-16*b,lado+"3",36,36)
            p.setPen(QColor(tema.TEXT1))
            p.drawText(QRectF(x-78,233,156,20),Qt.AlignCenter,f"X {a:+.3f}   Y {b:+.3f}")
            p.drawText(QRectF(x-78,253,156,20),Qt.AlignCenter,f"Desvio {hypot(a,b)*100:.1f}%")
        chave(188,86,"Criar",46,22)
        chave(412,86,"Opções",52,22)
        chave(300,98,"Touchpad",165,70)
        chave(300,166,"PS",32,32)
        chave(300,201,"Mudo",55,21)
        p.fillRect(235,135,130,3,QColor(led) if led else claro)
        p.setPen(QPen(base,1))
        p.setBrush(ac)
        for x,y in toques:
            p.drawEllipse(QPointF(226+148*x,70+55*y),6,6)
        p.setPen(QColor(tema.TEXT2))
        p.drawText(QRectF(0,279,600,22),Qt.AlignCenter,"Solte os analógicos. Desvio persistente acima da zona morta pode indicar drift.")
        p.end()
