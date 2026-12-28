"""Painel com tudo o que o aparelho informa e a origem de cada dado."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QPushButton

from contrato import Conexao
from shiboken6 import isValid

from .widgets import Painel, rotulo


def dica(info, estado, dados):
    """O que falta e o que a pessoa pode fazer. Vazia quando o firmware foi lido."""
    if estado is not None and not estado.online:
        return "O aparelho não respondeu. Ligue-o, use-o por um instante e leia de novo."
    if any(d.nome == "Firmware" for d in dados):
        return ""
    partes = ["O aparelho não informou o firmware."]
    if info.versao_usb and info.conexao == Conexao.SEM_FIO:
        partes.append("A versão USB é do receptor, não do aparelho.")
    if info.conexao in (Conexao.SEM_FIO, Conexao.BLUETOOTH):
        partes.append("Se ele tiver cabo USB, ligue-o: a versão pode aparecer.")
    return " ".join(partes)


class Informacoes(Painel):
    def __init__(self, pg):
        super().__init__()
        self.pg, self.rota, self.dados = pg, None, []
        linha = QHBoxLayout()
        linha.addWidget(rotulo("Informações do aparelho", "h2"), 1)
        self.botao = QPushButton("Ler informações", objectName="btn")
        self.botao.clicked.connect(lambda: self.ler(True))
        self.b_ficha = QPushButton("Criar ficha técnica", objectName="btn")
        self.b_ficha.setToolTip("Junta os dados técnicos deste modelo para criar suporte. Você vê tudo antes de salvar.")
        self.b_ficha.clicked.connect(self.criar_ficha)
        self.b_ficha.setVisible(not pg.info.suportado and not pg.janela.modo_simulado)
        linha.addWidget(self.b_ficha)
        linha.addWidget(self.botao)
        self.lay.addLayout(linha)
        self.grade = QGridLayout()
        self.grade.setHorizontalSpacing(24)
        self.grade.setVerticalSpacing(8)
        self.lay.addLayout(self.grade)
        self.l_dica = self.add(rotulo("", "meta", True))
        self.l_dica.hide()

    def conferir(self):
        """Lê uma vez por conexão, e só com a aba aberta."""
        if self.pg.aba == "avancado" and self.rota != self.pg.info.rota_atual and self.botao.isEnabled():
            self.ler()

    def ler(self, de_novo=False):
        pg, janela, id = self.pg, self.pg.janela, self.pg.info.id
        rota = self.rota = pg.info.rota_atual
        self.botao.setEnabled(False)
        self.botao.setText("Lendo…")

        def fim(lido=None):
            estado, dados = lido or (None, [])
            atual = janela.estados.get(id)
            firmware = next((d.valor for d in dados if d.nome == "Firmware"), None)
            if firmware and atual:
                atual.firmware = firmware
            if not isValid(self):  # A página pode ter fechado durante a leitura.
                return
            self.botao.setEnabled(True)
            self.botao.setText("Ler informações")
            if rota == pg.info.rota_atual:
                self.mostrar(estado, dados, lido is None)
            pg.atualizar(atual)  # Se a conexão mudou durante a leitura, começa outra.
        janela.executar(lambda: janela.backend.informacoes(id, de_novo=de_novo), fim, fim)

    def criar_ficha(self):
        from periferic import ficha_aparelho
        pg, janela, info = self.pg, self.pg.janela, self.pg.info
        itens = getattr(janela.backend, "_rotas", {}).get(info.id, ("", ()))[1]
        firmware = next((d.valor for d in self.dados if d.nome == "Firmware"), "")
        self.b_ficha.setEnabled(False)

        def fim(ficha=None):
            if not isValid(self):
                return
            self.b_ficha.setEnabled(True)
            if janela.pagina_disp is not pg:
                return
            if not isinstance(ficha, dict):
                janela.aviso("Não foi possível ler o aparelho. Reconecte-o e tente de novo.")
                return
            from .ficha_aparelho import Ficha
            self.ficha = Ficha(self.window(), ficha)
            self.ficha.open()
        janela.executar(lambda: ficha_aparelho.montar(info, itens, firmware), fim, fim)

    def mostrar(self, estado, dados, falhou):
        from .biblioteca import bloco, limpar
        self.dados = dados
        limpar(self.grade)
        for i, d in enumerate(dados):
            bloco(self.grade, f"{d.nome} · {d.origem}", d.valor, i // 2, i % 2)
        texto = "O aparelho não respondeu. Reconecte-o e leia de novo." if falhou else dica(self.pg.info, estado, dados)
        self.l_dica.setText(texto)
        self.l_dica.setVisible(bool(texto))
        self.l_dica.setTextFormat(Qt.PlainText)
