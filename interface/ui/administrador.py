"""Administrador opcional: a pergunta ao entrar no Exploder e a opção em Configurações."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout

import elevacao
from .halo import JanelaHalo
from .inicio import botao
from .widgets import Chave, Painel, rotulo

# Conferido no código do Exploder e do Harkness. O resto funciona com as permissões normais.
SEM_ADMINISTRADOR = (
    ("Sensores", "Temperatura, velocidade e consumo do processador"),
    ("Overlay", "Quadros por segundo dos jogos"),
    ("Discos", "Teste de superfície e parte dos dados de saúde"),
    ("Overclock", "Limites da placa de vídeo NVIDIA"),
    ("Otimização", "Ajustes que valem para todo o Windows e a limpeza completa da memória"),
    ("Inicialização", "Programas que abrem para todos os usuários"),
    ("Drivers e portas", "Cópia dos drivers, drivers seriais, portas COM presas e aparelhos antigos"),
    ("Armazenamento", "Pastas protegidas e temporários do Windows"),
    ("Mapeamentos e macros", "Dentro de programas abertos como administrador"),
)


def reabrir(janela, *extras):
    """Troca esta janela por outra elevada. False se nada mudou."""
    if janela.atualizador.instalando or not elevacao.pedir("--aguardar-reinicio", *extras):
        return False
    janela.sair()
    return True


class Pergunta(JanelaHalo):
    """Aparece ao entrar no Exploder. Só fecha com uma resposta, e Esc volta aos periféricos."""
    entrar = Signal()

    def __init__(self, janela):
        super().__init__(janela, "Harkness", 500)
        self.janela = janela
        self.v.addWidget(rotulo("Abrir o Exploder como administrador?", "h2", True))
        self.v.addWidget(rotulo("O Exploder mostra e ajusta partes do Windows que só um administrador acessa, como a temperatura do "
                                "processador e a inicialização. Sem isso ele abre, mas algumas funções ficam de fora.", "texto", True))
        self.v.addWidget(rotulo("O Harkness fecha e abre de novo, e o Windows pede a sua confirmação. "
                                "Dá para mudar depois em Configurações.", "meta", True))
        self.negado = rotulo("O Windows não liberou o administrador. Tente de novo ou entre sem ele.", "texto", True)
        self.negado.hide()
        self.v.addWidget(self.negado)
        self.v.addSpacing(6)
        h = QHBoxLayout()
        self.sem = botao("Entrar sem administrador", "btn", self._sem)
        self.vez = botao("Só desta vez", "btn", lambda: self._pedir(False))
        self.sempre = botao("Sempre", "primario", lambda: self._pedir(True))
        self.sem.setToolTip("Abre o Exploder com as permissões normais. A pergunta volta na próxima vez que o Harkness for aberto.")
        self.vez.setToolTip("Reabre o Harkness como administrador só até ele ser fechado.")
        self.sempre.setToolTip("Reabre agora e passa a pedir administrador sempre que o Harkness abrir.")
        h.addWidget(self.sem)
        h.addStretch()
        h.addWidget(self.vez)
        h.addWidget(self.sempre)
        self.v.addLayout(h)

    def _sem(self):
        self.entrar.emit()
        self.accept()

    def _pedir(self, sempre):
        if not reabrir(self.janela, "--exploder"):
            self.negado.show()
            return
        if sempre:
            elevacao.definir_sempre(True)
        self.accept()


class Lista(JanelaHalo):
    """O que deixa de funcionar sem administrador."""

    def __init__(self, pai):
        super().__init__(pai, "Harkness", 500)
        self.v.addWidget(rotulo("Sem administrador, isto não funciona", "h2", True))
        for parte, detalhe in SEM_ADMINISTRADOR:
            linha = QVBoxLayout()
            linha.setSpacing(1)
            linha.addWidget(rotulo(parte, "valor"))
            linha.addWidget(rotulo(detalhe, "meta", True))
            self.v.addLayout(linha)
        self.v.addWidget(rotulo("Periféricos, bateria, DPI, iluminação e áudio continuam funcionando.", "texto", True))
        h = QHBoxLayout()
        h.addStretch()
        h.addWidget(botao("Entendi", "primario", self.accept))
        self.v.addLayout(h)


class PainelAdministrador(Painel):
    def __init__(self, janela):
        super().__init__("Administrador")
        self.janela, self.lista = janela, None
        linha, texto = QHBoxLayout(), QVBoxLayout()
        texto.setSpacing(2)
        texto.addWidget(rotulo("Abrir como administrador", "valor"))
        texto.addWidget(rotulo("Só partes do Exploder precisam. O Windows pede a sua confirmação a cada abertura.", wrap=True))
        linha.addLayout(texto, 1)
        self.chave = Chave(not janela.modo_simulado and elevacao.sempre())
        self.chave.setAccessibleName("Abrir como administrador")
        self.chave.setToolTip("Pede administrador sempre que o Harkness abrir. Se você negar, ele abre sem.")
        self.chave.mudou.connect(self._mudar)
        linha.addWidget(self.chave, 0, Qt.AlignVCenter)
        self.lay.addLayout(linha)
        self.agora = self.add(rotulo("", "meta", True))
        acoes = QHBoxLayout()
        self.ver = botao("Ver o que não funciona sem", "btn", self.mostrar)
        self.reabrir = botao("Reabrir agora", "btn", self._reabrir)
        self.ver.setToolTip("Lista as funções que dependem de administrador.")
        self.reabrir.setToolTip("Fecha o Harkness e abre de novo como administrador.")
        acoes.addWidget(self.ver)
        acoes.addWidget(self.reabrir)
        acoes.addStretch()
        self.lay.addLayout(acoes)
        self.atualizar()

    def atualizar(self, negado=False):
        elevado = elevacao.elevado()
        self.agora.setText("O Windows não liberou o administrador." if negado else
                           "Agora o Harkness está como administrador." if elevado else "Agora o Harkness está sem administrador.")
        self.reabrir.setVisible(self.chave.ligado and not elevado)

    def _mudar(self, ligado):
        if not self.janela.modo_simulado:
            elevacao.definir_sempre(ligado)
        self.atualizar()
        if not ligado:
            self.mostrar()

    def mostrar(self):
        self.lista = Lista(self.window())
        self.lista.open()

    def _reabrir(self):
        if not reabrir(self.janela):
            self.atualizar(True)
