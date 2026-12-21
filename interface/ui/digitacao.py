"""O teste só recebe os eventos enviados pelo Qt ao campo em foco."""
from PySide6.QtCore import Qt,QEvent,QTimer,QVariantAnimation
from PySide6.QtGui import QPainter,QColor
from PySide6.QtWidgets import QLineEdit,QPushButton,QComboBox,QHBoxLayout,QVBoxLayout,QWidget
from periferic.layouts import FORMATOS, MIDIA, NOMES, ativo, detectar, filas, legenda
from periferic.remapeamento import CODIGOS
from .widgets import rotulo
from . import tema


class Tecla(QPushButton):
    def __init__(self,nome):
        super().__init__(nome,objectName="tecla")
        self.setAccessibleName(nome)
        self.setCheckable(True)
        self.setMinimumWidth(29)
        self.setEnabled(nome in CODIGOS)
        self.alpha = 0
        self.anim = QVariantAnimation(self)
        self.anim.valueChanged.connect(self.pintar)

    def pintar(self,valor):
        self.alpha = valor
        self.update()

    def ligar(self,valor):
        self.anim.stop()
        if not getattr(self.window(),"animacoes",True):
            self.pintar(110 if valor else 0)
            return
        self.anim.setStartValue(self.alpha)
        self.anim.setEndValue(110 if valor else 0)
        self.anim.setDuration(45 if valor else 190)
        self.anim.start()

    def paintEvent(self,e):
        super().paintEvent(e)
        if self.alpha:
            p = QPainter(self)
            c = QColor(tema.ACCENT)
            c.setAlpha(self.alpha)
            p.setBrush(c)
            p.setPen(QColor(tema.ACCENT))
            p.drawRoundedRect(self.rect().adjusted(1,1,-1,-1),6,6)
            p.end()


class Campo(QLineEdit):
    def event(self,e):
        if e.type()==QEvent.ShortcutOverride and self.hasFocus():
            e.accept()
            return True
        if e.type() in (QEvent.KeyPress,QEvent.KeyRelease) and self.hasFocus() and self.isVisible():
            if not e.isAutoRepeat():
                sc = e.nativeScanCode()
                nome = NOMES.get(0xe000|(sc&255) if sc&0xff00 else sc)
                if e.key()==Qt.Key_Pause:
                    nome="Pause"
                if nome:
                    self.teste.evento(nome,e.type()==QEvent.KeyPress)
            if e.key() in (Qt.Key_Tab,Qt.Key_Backtab,Qt.Key_Return,Qt.Key_Enter):
                return True
        return super().event(e)

    def focusOutEvent(self,e):
        self.teste.soltar()
        super().focusOutEvent(e)


class Digitacao(QWidget):
    def __init__(self,editor):
        super().__init__()
        self.editor = editor
        self.id = None
        self.auto = None
        self.pressionadas = []
        self.layout_atual = None
        self.teclas = {}
        v = QVBoxLayout(self)
        v.setContentsMargins(0,0,0,0)
        linha = QHBoxLayout()
        self.formato = QComboBox()
        self.formato.setToolTip('Muda o tamanho e a disposição do teclado virtual para o teste.')
        self.formato.addItems(["Automático",*FORMATOS])
        self.formato.currentIndexChanged.connect(self.escolher)
        self.idioma = rotulo("")
        linha.addWidget(self.formato)
        linha.addWidget(self.idioma,1)
        v.addLayout(linha)
        h = QHBoxLayout()
        self.campo = Campo()
        self.campo.setToolTip('Digite aqui para conferir as teclas e as combinações reconhecidas pelo Windows.')
        self.campo.teste = self
        self.campo.setPlaceholderText("Clique aqui e digite para testar as teclas e os atalhos")
        self.campo.setMaxLength(2048)
        self.campo.setStyleSheet("background:#16191c;color:#eef0f2;border-radius:6px;padding:10px;")
        h.addWidget(self.campo,1)
        b = QPushButton("Limpar",objectName="btn")
        b.clicked.connect(self.limpar)
        h.addWidget(b)
        v.addLayout(h)
        self.combo = rotulo("Somente com o campo em foco. Fn depende do firmware.")
        v.addWidget(self.combo)
        self.grade = QVBoxLayout()
        v.addLayout(self.grade)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.verificar)
        self.verificar()

    def selecionar(self,info):
        id = (info.perfil_id or info.id) if info else None
        if self.id==id:
            return
        self.id = id
        self.auto = detectar(info)
        self.formato.blockSignals(True)
        self.formato.setCurrentIndex(0)
        self.formato.setCurrentText(self.editor.cfg.value("formatos/"+str(id),"Automático"))
        self.formato.blockSignals(False)
        self.verificar(True)

    def escolher(self):
        if self.id and not self.editor.simulado:
            self.editor.cfg.setValue("formatos/"+self.id,self.formato.currentText())
        self.verificar(True)

    def verificar(self,forcar=False):
        atual = ativo()
        if atual==self.layout_atual and not forcar:
            return
        self.soltar()
        self.layout_atual = atual
        hkl,klid = atual
        f = self.formato.currentText() if self.formato.currentIndex()>0 else self.auto
        nome = {"00000416":"ABNT","00010416":"ABNT2","00000409":"EUA","00020409":"EUA Internacional",
                "00000809":"Reino Unido","00000407":"Alemão","0000040C":"Francês",
                "00000411":"Japonês","00000412":"Coreano","00000419":"Russo","00000C0A":"Espanhol"}
        self.idioma.setText((f or "65% sugerido · selecione o formato")+"   ·   Windows   "+nome.get(klid.upper(),klid))
        while self.grade.count():
            w = self.grade.takeAt(0).widget()
            w.hide()
            w.deleteLater()
        self.teclas.clear()
        corpo = filas(f or "65%",(hkl&65535) if self.id else 0)
        for fila in [*corpo,MIDIA]:
            w = QWidget()
            h = QHBoxLayout(w)
            h.setContentsMargins(0,0,0,0)
            h.setSpacing(3)
            self.grade.addWidget(w)
            for k in fila:
                if not k:
                    h.addStretch(2)
                    continue
                t = Tecla(k)
                t.clicked.connect(lambda _,n=k:self.editor.origem.setCurrentText(n))
                self.teclas[k]=t
                h.addWidget(t,{"Espaço":11,"Backspace":4,"Enter":4,"Caps":3,"ShiftE":4,"ShiftD":4,"Num0":4}.get(k,2))
        self.editor.teclas = {k:v for k,v in self.teclas.items() if k not in MIDIA}
        if hasattr(self.editor,"origem"):
            self.editor.atualizar()
        self.rotular()

    def rotular(self):
        shift = any(k in self.pressionadas for k in ("ShiftE","ShiftD"))
        altgr = "AltD" in self.pressionadas
        for k,t in self.teclas.items():
            s = legenda(k,self.layout_atual[0],shift,altgr)
            if k.startswith("Num") and len(k)>3:
                s = k[3:]
            t.setText(s.replace("&","&&"))

    def evento(self,nome,down):
        if down and nome not in self.pressionadas:
            self.pressionadas.append(nome)
        elif not down and nome in self.pressionadas:
            self.pressionadas.remove(nome)
        if nome in self.teclas:
            self.teclas[nome].ligar(down)
        if self.pressionadas:
            nomes = [self.teclas[k].text().replace("&&","&") if k in self.teclas else k for k in self.pressionadas]
            self.combo.setText(" + ".join(nomes))
        if nome in ("ShiftE","ShiftD","AltD"):
            self.rotular()

    def soltar(self):
        for k in self.pressionadas[:]:
            self.evento(k,False)

    def limpar(self):
        self.campo.clear()
        self.combo.setText("Pressione uma tecla")
        self.soltar()
        self.campo.setFocus()

    def showEvent(self,e):
        self.verificar()
        self.timer.start(180)

    def hideEvent(self,e):
        self.timer.stop()
        self.campo.clear()
        self.combo.clear()
        self.soltar()
