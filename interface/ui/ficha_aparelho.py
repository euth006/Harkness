"""Mostra a ficha técnica inteira antes de salvar. Ela só vira arquivo se a pessoa quiser."""
from pathlib import Path

from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QPlainTextEdit

from periferic import ficha_aparelho
from .halo import JanelaHalo
from .inicio import botao
from .widgets import rotulo


class Ficha(JanelaHalo):
    def __init__(self, pai, dados):
        super().__init__(pai, "Harkness", 620)
        self.dados = dados
        self.v.addWidget(rotulo("Ficha técnica do aparelho", "h2", True))
        self.v.addWidget(rotulo("Ajuda a criar suporte para este modelo. Não tem seu nome, número de série nem o que você digita.",
                                "texto", True))
        self.campo = QPlainTextEdit(ficha_aparelho.texto(dados))
        self.campo.setReadOnly(True)
        self.campo.setFixedHeight(300)
        self.campo.setAccessibleName("Conteúdo da ficha")
        self.v.addWidget(self.campo)
        self.recado = rotulo("O Harkness não envia a ficha. Ela fica só no arquivo que você salvar.", "meta", True)
        self.v.addWidget(self.recado)
        h = QHBoxLayout()
        h.addWidget(botao("Fechar", "btn", self.reject))
        h.addStretch()
        self.salvar = botao("Salvar arquivo", "primario", self._salvar)
        h.addWidget(self.salvar)
        self.v.addLayout(h)

    def _salvar(self):
        nome = "harkness-ficha-" + str(self.dados.get("vid_pid", "")).replace(":", "-") + ".json"
        caminho, _ = QFileDialog.getSaveFileName(self, "Salvar ficha técnica", nome, "JSON (*.json)")
        if not caminho:
            return
        try:
            Path(caminho).write_text(ficha_aparelho.texto(self.dados), encoding="utf8")
        except OSError:
            self.recado.setText("Não foi possível salvar. Escolha outra pasta.")
        else:
            self.recado.setText("Ficha salva em " + str(Path(caminho)))
