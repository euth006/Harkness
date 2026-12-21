"""Aparência e histórico local do painel."""
import json
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QButtonGroup, QGridLayout, QPushButton
from PySide6.QtGui import QColor, QPainter
from . import tema
from .widgets import Painel


class Amostra(QPushButton):
    def __init__(self,chave):
        super().__init__()
        self.cores = tema.TEMAS[chave]
        self.nome = {"oled":"OLED","nier-automata":"NieR Automata",
                     "catppuccin-frappe":"Catppuccin Frappé"}.get(chave,chave.replace("-"," ").title())
        self.setAccessibleName(self.nome)
        self.setToolTip(f"Aplica o tema {self.nome} às telas do aplicativo.")
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumWidth(90)
        self.setFixedHeight(102)
        self.setCheckable(True)

    def paintEvent(self,event):
        fundo,base,_,card,titulo,texto,_,_,cor,_ = self.cores
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w = self.width()
        def caixa(x,y,l,a,c,r=3):
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(c))
            p.drawRoundedRect(x,y,l,a,r,r)
        caixa(0,0,w,102,tema.ACCENT if self.isChecked() else tema.TEXT3 if self.underMouse() or self.hasFocus() else tema.SOLID2,10)
        caixa(2,2,w-4,98,base,8)
        caixa(7,7,w//5,60,fundo)
        x = w//5+14
        caixa(x,14,w//4,5,titulo)
        caixa(x,25,w//3,4,texto)
        caixa(x,37,w-x-12,21,card)
        caixa(x+5,44,w//7,7,cor)
        caixa(x+w//7+9,45,w//5,4,texto)
        p.setPen(QColor(titulo))
        f = p.font()
        f.setPixelSize(12)
        f.setBold(True)
        p.setFont(f)
        p.drawText(9,88,p.fontMetrics().elidedText(self.nome,Qt.ElideRight,w-16))
        p.end()


class Aparencia(Painel):
    def __init__(self,janela):
        super().__init__("Aparência")
        self.janela = janela
        grade = QGridLayout()
        self.lay.addLayout(grade)
        self.grupo = QButtonGroup(self)
        for i,k in enumerate(tema.TEMAS):
            b = Amostra(k)
            self.grupo.addButton(b)
            b.setChecked(k==janela.tema_atual)
            b.clicked.connect(lambda _,nome=k:self.trocar(nome))
            grade.addWidget(b,i//5,i%5)

    def trocar(self,nome):
        if nome == self.janela.tema_atual:
            return
        self.janela.tema_atual = nome
        tema.selecionar(nome)
        self.janela.aplicar_tema()
        if not self.janela.modo_simulado:
            self.janela._cfg.setValue("interface/tema",nome)


SEMANA = 7*86400


def historico(cfg,id,agora,nivel):
    chave = "historico/"+id.replace(":","-")
    try:
        dados = json.loads(cfg.value(chave,"[]")) if cfg is not None else []
        pontos = [(t,v) for t,v in dados if agora-SEMANA<=t<=agora and 0<=v<=100]
    except (TypeError,ValueError):
        pontos = []
    if nivel is not None and 0<=nivel<=100:
        if len(pontos)>1 and pontos[-1][0]//300==agora//300:
            pontos.pop()
        pontos.append((agora,nivel))
    if cfg is not None:
        cfg.setValue(chave,json.dumps(pontos,separators=(",",":")))
    return pontos
