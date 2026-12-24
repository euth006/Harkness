"""Editor de macros do mouse: grava teclas e cliques feitos dentro da própria área, nunca fora dela."""
import json
from time import monotonic

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtWidgets import (QComboBox, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton,
                               QSizePolicy, QSpinBox)

from periferic.layouts import NOMES, ativo, legenda
from periferic.macros import ESPERA, MODOS, PASSOS, PREFIXO, VEZES, Macro, validar
from . import tema
from .retorno import feito
from .widgets import Painel, rotulo

BOTOES = {Qt.LeftButton: "Clique esquerdo", Qt.RightButton: "Clique direito", Qt.MiddleButton: "Clique central",
          Qt.BackButton: "Clique voltar", Qt.ForwardButton: "Clique avançar"}
EXEMPLO = "Clique em Gravar e faça a sequência aqui."


def descrever(passos, limite=40, hkl=0):
    """"Ctrl ↓  C  Ctrl ↑": aperto e soltura seguidos viram só o nome."""
    partes, i = [], 0
    while i < len(passos):
        tecla, solta, espera = passos[i]
        nome = legenda(tecla, hkl)
        nome = nome.upper() if len(nome) == 1 else nome
        if espera and partes:
            partes.append(f"{espera} ms")
        if not solta and i+1 < len(passos) and passos[i+1][0] == tecla:
            partes.append(nome)
            i += 2
            continue
        partes.append(nome+(" ↑" if solta else " ↓"))
        i += 1
    return "   ".join(partes[:limite])+("   …" if len(partes) > limite else "")


class Gravador(QLabel):
    """Só recebe o que é feito com ela em foco."""
    mudou = Signal()
    parou = Signal()

    def __init__(self):
        super().__init__(EXEMPLO)
        self.passos, self.presas, self.gravando, self.quando = [], [], False, 0
        self.setWordWrap(True)
        self.setTextFormat(Qt.PlainText)
        self.setMinimumHeight(76)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
        self.setAccessibleName("Área de gravação da macro")
        self._pintar()

    def _pintar(self):
        self.setStyleSheet(f"padding: 12px; border-radius: 10px; color: {tema.TEXT1 if self.passos else tema.TEXT3};"
                           f"border: 1px solid {tema.OK if self.gravando else 'rgba(255,255,255,.1)'};"
                           "background: rgba(0,0,0,.25);")

    def definir(self, passos):
        self.passos = [list(p) for p in passos]
        self.mostrar()

    def mostrar(self):
        self.setText(descrever(self.passos, hkl=ativo()[0]) or ("Gravando. Use o teclado ou clique aqui dentro." if self.gravando else EXEMPLO))
        self._pintar()

    def iniciar(self):
        self.passos, self.presas, self.gravando = [], [], True
        self.setFocusPolicy(Qt.StrongFocus)
        self.setFocus()
        self.mostrar()

    def encerrar(self):
        if not self.gravando:
            return
        for tecla in reversed(list(self.presas)):  # A soltura que o Windows não entregou.
            self.registrar(tecla, True)
        self.gravando = False
        self.setFocusPolicy(Qt.NoFocus)
        self.clearFocus()
        self.mostrar()
        self.parou.emit()

    def registrar(self, tecla, solta):
        if not self.gravando or solta != (tecla in self.presas):
            return
        # Reserva espaço para soltar tudo o que já está apertado.
        if not solta and len(self.passos)+len(self.presas)+2 > PASSOS:
            return self.encerrar()
        agora = monotonic()
        espera = min(ESPERA, round((agora-self.quando)*1000)) if self.passos else 0
        self.quando = agora
        self.passos.append([tecla, solta, espera])
        self.presas.remove(tecla) if solta else self.presas.append(tecla)
        self.mostrar()
        self.mudou.emit()

    def event(self, e):
        if self.gravando:
            if e.type() == QEvent.ShortcutOverride:
                e.accept()
                return True
            if e.type() in (QEvent.KeyPress, QEvent.KeyRelease):
                sc = e.nativeScanCode()
                nome = NOMES.get(0xe000 | (sc & 255) if sc & 0xff00 else sc)
                if nome and not e.isAutoRepeat():
                    self.registrar(nome, e.type() == QEvent.KeyRelease)
                return True
            if e.type() in (QEvent.MouseButtonPress, QEvent.MouseButtonDblClick, QEvent.MouseButtonRelease):
                if e.button() in BOTOES:
                    self.registrar(BOTOES[e.button()], e.type() == QEvent.MouseButtonRelease)
                return True
        return super().event(e)

    def contextMenuEvent(self, e):
        e.accept()

    def focusOutEvent(self, e):
        super().focusOutEvent(e)
        self.encerrar()


class Macros(Painel):
    mudou = Signal()

    def __init__(self, janela):
        super().__init__("Macros")
        self.janela, self.macros = janela, {}
        self.add(rotulo("Grave teclas e cliques e use a sequência em um botão, no perfil abaixo. O Windows executa a macro com o "
                        "Harkness aberto, em qualquer mouse. Não grave senhas: a macro fica salva neste computador.", wrap=True))
        g = QGridLayout()
        g.setHorizontalSpacing(12)
        g.setVerticalSpacing(10)
        self.lay.addLayout(g)
        self.lista, self.modo = QComboBox(), QComboBox()
        self.nome = QLineEdit()
        self.nome.setMaxLength(32)
        self.nome.setPlaceholderText("Nome da macro")
        for texto, valor in MODOS.items():
            self.modo.addItem(valor, texto)
        self.vezes, self.intervalo = QSpinBox(), QSpinBox()
        self.vezes.setRange(1, VEZES)
        self.vezes.setSuffix("×")
        self.intervalo.setRange(0, 1000)
        self.intervalo.setSuffix(" ms")
        self.intervalo.setSpecialValueText("Tempos gravados")
        self.gravar = QPushButton("Gravar", objectName="btn", checkable=True)
        self.salvar, self.excluir = QPushButton("Salvar macro", objectName="primario"), QPushButton("Excluir", objectName="btn")
        for i, (nome, campo) in enumerate((("Macro", self.lista), ("Nome", self.nome), ("Execução", self.modo),
                                           ("Repetições", self.vezes), ("Intervalo entre passos", self.intervalo))):
            campo.setAccessibleName(nome)
            g.addWidget(rotulo(nome, "valor"), i, 0)
            g.addWidget(campo, i, 1)
        g.setColumnStretch(1, 1)
        self.l_vezes = g.itemAtPosition(3, 0).widget()
        self.area = self.add(Gravador())
        h = QHBoxLayout()
        self.lay.addLayout(h)
        self.status = rotulo("", wrap=True)
        h.addWidget(self.status, 1)
        for b in (self.gravar, self.excluir, self.salvar):
            h.addWidget(b)
        self._ler()
        self.lista.currentIndexChanged.connect(self.carregar)
        self.modo.currentIndexChanged.connect(self.habilitar)
        self.nome.textChanged.connect(self.habilitar)
        self.area.mudou.connect(self.habilitar)
        self.area.parou.connect(self._parou)
        self.gravar.toggled.connect(self._gravar)
        self.salvar.clicked.connect(self._salvar)
        self.excluir.clicked.connect(self._excluir)
        self._listar()

    def _ler(self):
        if self.janela.modo_simulado:
            return
        try:
            for nome, dado in json.loads(self.janela._cfg.value("macros", "{}")).items():
                try:
                    self.macros[nome] = validar(dado)
                except ValueError:
                    self.janela.aviso(f"A macro {nome} não pôde ser lida.", erro=True)
        except (ValueError, TypeError, AttributeError):
            self.janela.aviso("Não foi possível ler as macros.", erro=True)

    def _guardar(self):
        if not self.janela.modo_simulado:
            self.janela._cfg.setValue("macros", json.dumps(self.macros))
            self.janela._cfg.sync()

    def _listar(self, nome=None):
        self.lista.blockSignals(True)
        self.lista.clear()
        self.lista.addItem("Nova macro", None)
        for n in sorted(self.macros, key=str.casefold):
            self.lista.addItem(n, n)
        self.lista.setCurrentIndex(max(0, self.lista.findData(nome)))
        self.lista.blockSignals(False)
        self.carregar()

    def carregar(self):
        self.area.encerrar()
        nome = self.lista.currentData()
        dado = self.macros.get(nome) or {"passos": [], "modo": "vezes", "vezes": 1}
        self.nome.setText(nome or "")
        self.nome.setEnabled(not nome)  # As regras de cada mouse apontam para o nome.
        self.modo.setCurrentIndex(self.modo.findData(dado["modo"]))
        self.vezes.setValue(dado["vezes"])
        self.intervalo.setValue(0)
        self.area.definir(dado["passos"])
        self.status.clear()
        self.habilitar()

    def habilitar(self, *_):
        vezes = self.modo.currentData() == "vezes"
        self.vezes.setVisible(vezes)
        self.l_vezes.setVisible(vezes)
        self.excluir.setVisible(bool(self.lista.currentData()))
        self.salvar.setEnabled(bool(self.nome.text().strip() and self.area.passos and not self.area.gravando))

    def _gravar(self, sim):
        self.gravar.setText("Parar gravação" if sim else "Gravar")
        self.area.iniciar() if sim else self.area.encerrar()
        self.habilitar()

    def _parou(self):
        self.gravar.setChecked(False)
        self.habilitar()

    def _salvar(self):
        nome, fixo = self.nome.text().strip(), self.intervalo.value()
        if not self.lista.currentData() and nome in self.macros:
            self.status.setText("Já existe uma macro com esse nome.")
            return
        passos = [[t, s, fixo if fixo and i else e] for i, (t, s, e) in enumerate(self.area.passos)]
        self.macros[nome] = validar({"passos": passos, "modo": self.modo.currentData(), "vezes": self.vezes.value()})
        self._guardar()
        self._listar(nome)
        self.status.setText("Macro salva. Escolha um botão no perfil abaixo e ative o perfil.")
        feito(self.status)
        self.mudou.emit()

    def _excluir(self):
        nome = self.lista.currentData()
        if not self.janela.modo_simulado and QMessageBox.question(
                self, "Excluir macro", f"Excluir a macro {nome}? Os botões que a usam voltam à função original.") != QMessageBox.Yes:
            return
        self.macros.pop(nome, None)
        self._guardar()
        self._listar()
        self.mudou.emit()

    def prontas(self, regras):
        """As macros usadas nas regras, prontas para o motor."""
        return {r: Macro(self.macros[r[len(PREFIXO):]]) for r in dict.fromkeys(regras.values())
                if r.startswith(PREFIXO) and r[len(PREFIXO):] in self.macros}
