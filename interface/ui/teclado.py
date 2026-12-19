"""Editor do perfil compacto GB68."""
import json
from PySide6.QtCore import Signal

from PySide6.QtWidgets import (QComboBox, QHBoxLayout, QPushButton,
                               QVBoxLayout, QWidget)

from contrato import recursos_teclado
from .widgets import Painel, rotulo
from . import tema


CODIGOS, FILAS, Motor, validar = recursos_teclado()


class Teclado(QWidget):
    desconectado = Signal(str)

    def __init__(self, cfg, pausa, simulado):
        super().__init__()
        self.cfg, self.pausa, self.simulado = cfg, pausa, simulado
        self.motor = Motor()
        self.dispositivo = None
        self.regras = {}
        self.chave = "gb68/regras"
        self.teclas = {}
        self.setStyleSheet(f"""
            QComboBox, QComboBox QAbstractItemView {{
                background: {tema.SOLID2}; color: {tema.TEXT1};
                padding: 6px; border: 1px solid {tema.LINHA3}; border-radius: 5px;
                selection-background-color: #28583b;
            }}
            QPushButton#tecla {{background: {tema.SOLID2}; border: 1px solid {tema.LINHA2};
                border-radius: 6px; min-height: 46px; font-size: 12px;}}
            QPushButton#tecla[alterada="true"] {{color: {tema.ACCENT}; background: #183124;}}
            QPushButton#tecla:hover, QPushButton#tecla:checked {{border: 1px solid {tema.ACCENT};}}
        """)
        col = QVBoxLayout(self)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(14)
        self.titulo = rotulo("Teclado  /  GB68", "titulo")
        col.addWidget(self.titulo)
        col.addWidget(rotulo("O perfil vale para todos os teclados no Windows enquanto o "
                             "OpenPeriferic estiver ativo, inclusive na bandeja.", "valor", True))
        gamer = Painel("Modo Gamer · GB68")
        self.gamer = gamer
        gamer.add(rotulo("Segure Caps Lock e use 1 a 0, − ou = para enviar F1 a F12. "
                         "Enquanto ativo, Caps Lock deixa de alternar maiúsculas em todos os teclados.",
                         "valor", True))
        gamer.add(rotulo("A troca de conexão por Fn continua disponível no teclado. "
                         "Se o dispositivo desaparecer do Windows, o app pausa o modo e mostra "
                         "o atalho escolhido. Um receptor ainda conectado pode impedir o aviso.", wrap=True))
        opcoes = QHBoxLayout()
        gamer.lay.addLayout(opcoes)
        opcoes.addWidget(rotulo("Atalho para voltar"))
        self.conexao = QComboBox()
        self.conexao.setAccessibleName("Conexão preferida do GB68")
        for tecla, nome in zip("QWERT", ("Bluetooth 1","Bluetooth 2","Bluetooth 3","2,4 GHz","USB com cabo")):
            self.conexao.addItem(f"{nome}  ·  Fn + {tecla}", tecla)
        pos = self.conexao.findData(cfg.value("gb68/conexao","R"))
        self.conexao.setCurrentIndex(pos if pos >= 0 else 3)
        if not simulado:
            self.conexao.currentIndexChanged.connect(
                lambda: cfg.setValue("gb68/conexao",self.conexao.currentData()))
        opcoes.addWidget(self.conexao,1)
        self.botao_gamer = QPushButton("Ativar Modo Gamer",objectName="primario")
        self.botao_gamer.setStyleSheet("QPushButton#primario:disabled {background:#25292c;color:#8b939b;}")
        self.botao_gamer.clicked.connect(self.alternar_gamer)
        opcoes.addWidget(self.botao_gamer)
        self.status_gamer = gamer.add(rotulo("",wrap=True))
        painel = Painel("Escolha uma tecla para remapear")
        col.addWidget(painel)
        from .digitacao import Digitacao
        self.teste = painel.add(Digitacao(self))
        linha = QHBoxLayout()
        painel.lay.addLayout(linha)
        self.origem = QComboBox()
        self.destino = QComboBox()
        self.origem.addItems(list(CODIGOS))
        self.destino.addItems(list(CODIGOS))
        linha.addWidget(self.origem, 1)
        linha.addWidget(rotulo("→", "h2"))
        linha.addWidget(self.destino, 1)
        self.salvar = QPushButton("Salvar tecla", objectName="btn")
        self.salvar.clicked.connect(self.gravar)
        linha.addWidget(self.salvar)
        self.remover = QPushButton("Restaurar tecla", objectName="btn")
        self.remover.clicked.connect(lambda: self.gravar(True))
        linha.addWidget(self.remover)
        self.resumo = painel.add(rotulo("", "valor", True))
        barra = QHBoxLayout()
        col.addLayout(barra)
        self.estado = rotulo("", "h2")
        barra.addWidget(self.estado, 1)
        self.ativar = QPushButton("Ativar perfil", objectName="primario")
        self.ativar.clicked.connect(self.alternar)
        barra.addWidget(self.ativar)
        self.aviso = rotulo("", wrap=True)
        col.addWidget(self.aviso)
        col.addWidget(gamer)
        self.pausa.triggered.connect(self.parar)
        if simulado:
            self.aviso.setText("Simulação sem gravação ou alteração das teclas do Windows.")
        else:
            try:
                regras = json.loads(cfg.value("gb68/regras", "{}"))
                validar(regras)
                self.regras = regras
            except (TypeError, ValueError):
                self.aviso.setText("Perfil inválido. Salve uma nova regra para substituí-lo.")
        self.origem.currentTextChanged.connect(self.atualizar)
        self.origem.setCurrentText("Caps")
        self.destino.currentTextChanged.connect(self.habilitar)
        self.atualizar()

    def selecionar(self, info):
        self.teste.selecionar(info)
        self.dispositivo = info.id if info else None
        chave = "gb68/regras" if not info or info.id == "25a7:fa70" else f"teclados/{info.id}/regras"
        self.titulo.setText("Teclado  /  " + (f"{info.marca} {info.nome}".strip() if info else "GB68"))
        if chave == self.chave:
            self.atualizar_gamer()
            return
        if self.motor.hook:
            self.parar()
            if self.motor.hook:
                return
        self.chave = chave
        self.regras = {}
        if not self.simulado:
            try:
                regras = json.loads(self.cfg.value(chave, "{}"))
                validar(regras)
                self.regras = regras
                self.aviso.clear()
            except (TypeError,ValueError):
                self.aviso.setText("Perfil inválido.")
        self.atualizar()

    def verificar_conexao(self, infos):
        if self.motor.gamer and self.dispositivo and not any(
                i.id == self.dispositivo and i.tipo == "teclado" for i in infos):
            self.dispositivo = None
            self.parar()
            self.desconectado.emit(f"Para voltar, use {self.conexao.currentText()}.")

    def alternar_gamer(self):
        if self.motor.gamer:
            return self.parar()
        if self.simulado or not self.dispositivo or self.motor.hook:
            return
        try:
            self.motor.iniciar({},gamer=True)
        except (ValueError,OSError) as erro:
            self.status_gamer.setText(f"Falha ao ativar o Modo Gamer. {erro}")
            return
        self.aviso.clear()
        self.atualizar()

    def atualizar_gamer(self):
        ligado = self.motor.gamer
        self.botao_gamer.setText("Pausar Modo Gamer" if ligado else "Ativar Modo Gamer")
        self.botao_gamer.setEnabled(ligado or bool(self.dispositivo and not self.simulado and not self.motor.hook))
        self.status_gamer.setText(
            "Ativo · Pause aqui ou na bandeja para restaurar Caps Lock." if ligado else
            "Indisponível na simulação." if self.simulado else
            "Pause o perfil de remapeamento para ativar." if self.motor.hook else
            "Selecione um teclado conectado." if not self.dispositivo else "Modo Gamer desativado.")

    def habilitar(self):
        a, b = self.origem.currentText(), self.destino.currentText()
        self.salvar.setEnabled(not self.motor.hook and a != b and self.regras.get(a) != b)
        self.remover.setEnabled(not self.motor.hook and a in self.regras)

    def atualizar(self):
        atual = self.origem.currentText()
        self.destino.setCurrentText(self.regras.get(atual, atual))
        for nome, tecla in self.teste.teclas.items():
            tecla.setChecked(atual == nome)
            tecla.setProperty("alterada", nome in self.regras)
            tecla.style().unpolish(tecla)
            tecla.style().polish(tecla)
            tecla.setToolTip(self.regras.get(nome, nome))
        self.resumo.setText("     •     ".join(f"{a} → {b}" for a,b in self.regras.items())
                            or "Nenhuma alteração salva. Experimente Caps → Esc.")
        ativo = bool(self.motor.hook)
        self.atualizar_gamer()
        self.pausa.setText("Pausar Modo Gamer" if self.motor.gamer else "Pausar remapeamento do teclado")
        self.pausa.setEnabled(ativo)
        perfil = ativo and not self.motor.gamer
        self.estado.setText("Ativo em todos os teclados" if perfil else "Perfil inativo")
        self.ativar.setText("Pausar perfil" if perfil else "Ativar perfil")
        self.ativar.setEnabled(bool(self.regras) and not self.simulado and not self.motor.gamer)
        self.destino.setEnabled(not ativo)
        self.habilitar()

    def gravar(self, remover=False):
        origem = self.origem.currentText()
        if remover:
            self.regras.pop(origem, None)
        else:
            self.regras[origem] = self.destino.currentText()
        if not self.simulado:
            self.cfg.setValue(self.chave, json.dumps(self.regras))
            self.cfg.sync()
            self.aviso.setText("Regras salvas. Ative o perfil para aplicar." if
                               self.cfg.status() == self.cfg.Status.NoError else
                               "Falha ao salvar. As alterações valem apenas nesta sessão.")
        self.atualizar()

    def alternar(self):
        if self.motor.hook:
            return self.parar()
        if self.simulado:
            return
        try:
            self.motor.iniciar(self.regras)
            self.aviso.setText("Pause para editar. Você também pode pausar pelo ícone na bandeja.")
        except (OSError, ValueError) as erro:
            self.aviso.setText(f"Falha ao ativar o perfil. {erro}")
        self.atualizar()

    def parar(self):
        try:
            self.motor.parar()
            self.aviso.setText("Teclas originais restauradas. Suas regras continuam salvas.")
        except OSError as erro:
            self.aviso.setText(f"Falha ao pausar. Saia do aplicativo. {erro}")
        self.atualizar()
