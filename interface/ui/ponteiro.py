"""Preferências globais do mouse no Windows."""
import ctypes as c
import sys
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QPushButton, QSlider
from .retorno import feito
from .widgets import Painel, rotulo


def sistema(acao, valor=0, ponteiro=None, gravar=False):
    if not c.windll.user32.SystemParametersInfoW(acao, valor, ponteiro, 3 if gravar else 0):
        raise OSError("O Windows recusou o ajuste do mouse.")


def ler():
    velocidade, linhas = c.c_uint(), c.c_uint()
    aceleracao = (c.c_int * 3)()
    sistema(0x70, ponteiro=c.byref(velocidade))
    sistema(0x68, ponteiro=c.byref(linhas))
    sistema(3, ponteiro=aceleracao)
    return velocidade.value, linhas.value, c.windll.user32.GetDoubleClickTime(), tuple(aceleracao)


def aplicar(antes, valores):
    velocidade, linhas, duplo, acelerar = valores
    if velocidade != antes[0]:
        sistema(0x71, ponteiro=c.c_void_p(velocidade), gravar=True)
    if linhas != antes[1]:
        sistema(0x69, linhas, gravar=True)
    if duplo != antes[2]:
        sistema(0x20, duplo, gravar=True)
    if acelerar != bool(antes[3][2]):
        dados = (c.c_int * 3)(*antes[3][:2], int(acelerar))
        sistema(4, ponteiro=dados, gravar=True)


class Ponteiro(Painel):
    def __init__(self, simulado):
        super().__init__("Mouse no Windows")
        self.simulado = simulado
        self.add(rotulo("Estes ajustes afetam todos os mouses do Windows. O DPI do sensor permanece independente.", wrap=True))
        self.barras = []
        for nome, minimo, maximo, unidade in [
                ("Velocidade do ponteiro", 1, 20, ""),
                ("Rolagem por passo", 0, 100, " linhas"),
                ("Intervalo do clique duplo", 100, 900, " ms")]:
            linha = QHBoxLayout()
            linha.addWidget(rotulo(nome, "valor"))
            barra = QSlider(Qt.Horizontal)
            barra.setAccessibleName(nome)
            barra.setRange(minimo, maximo)
            valor = rotulo("")
            valor.setMinimumWidth(80)
            barra.valueChanged.connect(lambda n, v=valor, u=unidade: v.setText(str(n)+u))
            valor.setText(str(barra.value())+unidade)
            linha.addWidget(barra, 1)
            linha.addWidget(valor)
            self.lay.addLayout(linha)
            self.barras.append(barra)
        self.pagina = self.add(QCheckBox("Rolar uma página por vez"))
        self.pagina.toggled.connect(self.barras[1].setDisabled)
        self.acelerar = self.add(QCheckBox("Aceleração do ponteiro (aprimorar precisão)"))
        linha = QHBoxLayout()
        self.aviso = rotulo("", wrap=True)
        linha.addWidget(self.aviso, 1)
        for titulo, fn in [("Reverter edição", self.carregar), ("Aplicar no Windows", self.gravar)]:
            b = QPushButton(titulo, objectName="btn")
            b.clicked.connect(fn)
            linha.addWidget(b)
        self.lay.addLayout(linha)
        self.carregar()

    def carregar(self):
        if self.simulado or sys.platform != "win32":
            self.setDisabled(True)
            self.aviso.setText("Ajustes disponíveis no Windows fora da simulação.")
            return
        try:
            self.antes = ler()
        except OSError as exc:
            self.setDisabled(True)
            self.aviso.setText(str(exc))
            return
        v, n, d, a = self.antes
        self.pagina.setChecked(n == 0xffffffff)
        self.barras[1].setMaximum(max(100, n if n < 2147483647 else 100))
        self.barras[2].setRange(min(100,d), max(900,d))
        for barra, valor in zip(self.barras, (v, 3 if self.pagina.isChecked() else n, d)):
            barra.setValue(valor)
        self.acelerar.setChecked(bool(a[2]))
        self.aviso.setText("Intervalos menores exigem cliques mais rápidos.")

    def gravar(self):
        if self.simulado or not self.isEnabled():
            return
        v, n, d = [b.value() for b in self.barras]
        alvo = (v, 0xffffffff if self.pagina.isChecked() else n, d, self.acelerar.isChecked())
        try:
            if ler() != self.antes:
                self.carregar()
                self.aviso.setText("O Windows mudou os valores. Revise antes de aplicar.")
                return
            aplicar(self.antes, alvo)
            self.carregar()
            if self.antes[:3] + (bool(self.antes[3][2]),) != alvo:
                raise OSError("O Windows não confirmou todos os ajustes.")
            self.aviso.setText("Ajustes confirmados pelo Windows.")
            feito(self.aviso)
        except OSError as exc:
            self.carregar()
            self.aviso.setText(str(exc))
