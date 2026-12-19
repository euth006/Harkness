"""Teste local limitado à área de interação."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QVBoxLayout, QHBoxLayout, QWidget, QPushButton
from .widgets import Painel, rotulo, Figura


class Area(QFrame):
    def __init__(self, contar):
        super().__init__(objectName="poco")
        self.contar = contar
        self.setMinimumHeight(175)
        self.setContextMenuPolicy(Qt.PreventContextMenu)
        self.texto = rotulo("Clique ou role a roda nesta área", "h2")
        self.texto.setAlignment(Qt.AlignCenter)
        self.texto.setAttribute(Qt.WA_TransparentForMouseEvents)
        QVBoxLayout(self).addWidget(self.texto)

    def mousePressEvent(self, event):
        self.contar(event.button())

    def mouseDoubleClickEvent(self, event):
        self.mousePressEvent(event)

    def wheelEvent(self, event):
        y = event.angleDelta().y()
        if y:
            self.contar("↑" if y > 0 else "↓")
        event.accept()


class TesteMouse(QWidget):
    def __init__(self,janela=None):
        super().__init__(objectName="transparente")
        v = QVBoxLayout(self)
        v.setContentsMargins(32, 28, 32, 28)
        v.setSpacing(16)
        v.addWidget(rotulo("Teste de hardware", "titulo"))
        v.addWidget(rotulo("Confira os eventos que o Windows entrega ao aplicativo."))
        self.j = janela
        self.relatorio = None
        if janela:
            botoes = QHBoxLayout()
            v.addLayout(botoes)
            self.iniciar = QPushButton("Iniciar teste",objectName="primario")
            self.iniciar.clicked.connect(self.testar)
            self.baixar = QPushButton("Baixar log",objectName="btn")
            self.baixar.clicked.connect(self.exportar)
            self.baixar.setEnabled(False)
            botoes.addStretch()
            botoes.addWidget(self.baixar)
            botoes.addWidget(self.iniciar)
            diag = Painel("Verificação dos periféricos")
            self.saida = diag.add(rotulo("Consulta identificação e leituras disponíveis sem alterar ajustes.",wrap=True))
            v.addWidget(diag)
        painel = Painel("Botões e roda do mouse")
        v.addWidget(painel)
        self.area = painel.add(Area(self.contar))
        self.nomes = {Qt.LeftButton:"Esquerdo", Qt.MiddleButton:"Central", Qt.RightButton:"Direito",
                      Qt.BackButton:"Voltar", Qt.ForwardButton:"Avançar", "↑":"Rolar ↑", "↓":"Rolar ↓"}
        linha = QHBoxLayout()
        painel.lay.addLayout(linha)
        self.campos = {}
        for k, nome in self.nomes.items():
            self.campos[k] = Figura(nome)
            linha.addWidget(self.campos[k])
        limpar = QPushButton("Zerar contadores", objectName="btn")
        limpar.clicked.connect(self.zerar)
        v.addWidget(limpar, 0, Qt.AlignRight)
        v.addStretch()
        self.zerar()

    def testar(self):
        self.iniciar.setEnabled(False)
        self.baixar.setEnabled(False)
        self.saida.setText("Consultando dispositivos…")
        self.j.executar(self.consultar,self.resultado,lambda:self.resultado(None))

    def consultar(self):
        from contrato import ErroDispositivo
        from datetime import datetime
        dados = []
        for i in self.j.backend.listar():
            d = dict(modelo=f"{i.marca} {i.nome}".strip(),id=i.id,tipo=i.tipo)
            dados.append(d)
            if not i.suportado:
                d["status"] = "Detectado · Sem consulta de hardware"
                continue
            try:
                e = self.j.backend.estado(i.id)
            except ErroDispositivo as exc:
                d.update(status="Falha",avisos=[str(exc)])
                continue
            d.update(status="Respondeu" if e.online else "Sem resposta",avisos=e.avisos,
                     bateria=e.bateria_percent,dpi=e.dpi,hz=e.polling_hz,estagios=e.dpi_estagios,
                     firmware=e.firmware,recursos=sorted(e.capacidades))
        return dict(data=datetime.now().astimezone().isoformat(),simulado=self.j.modo_simulado,dispositivos=dados)

    def resultado(self,dados):
        self.iniciar.setEnabled(True)
        self.baixar.setEnabled(bool(dados))
        self.relatorio = dados
        if not dados:
            self.saida.setText("Não foi possível concluir a leitura.")
            return
        linhas = []
        for d in dados["dispositivos"]:
            itens = [d["modelo"],d["id"].upper(),d["status"]]
            for chave,unidade in (("dpi"," DPI"),("hz"," Hz"),("bateria","%")):
                if d.get(chave) is not None:
                    itens.append(str(d[chave])+unidade)
            linhas.append("   ·   ".join(itens+d.get("avisos",[])))
        self.saida.setText("\n\n".join(linhas) or "Nenhum dispositivo detectado.")

    def exportar(self):
        from PySide6.QtWidgets import QFileDialog
        import json
        from pathlib import Path
        nome,_ = QFileDialog.getSaveFileName(self,"Salvar teste","teste-hardware.json","JSON (*.json)")
        if nome:
            try:
                dados = dict(self.relatorio,cliques={nome:self.valores[k] for k,nome in self.nomes.items()})
                Path(nome).write_text(json.dumps(dados,indent=2,ensure_ascii=False),"utf8")
            except OSError as exc:
                self.j.aviso(str(exc),erro=True)

    def zerar(self):
        self.area.texto.setText("Clique ou role a roda nesta área")
        self.valores = dict.fromkeys(self.nomes, 0)
        for campo in self.campos.values():
            campo.definir(0)

    def contar(self, chave):
        if chave in self.campos:
            self.valores[chave] += 1
            self.campos[chave].definir(self.valores[chave])
            self.area.texto.setText(self.nomes[chave])
