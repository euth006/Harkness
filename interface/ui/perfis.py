"""Exportação local e revisão das gravações de perfil do mouse."""
import json
from pathlib import Path
from PySide6.QtWidgets import QFileDialog,QPushButton,QHBoxLayout,QMessageBox
from periferic.perfis import perfil,plano
from contrato import ErroDispositivo
from .widgets import Painel,rotulo

NOMES = {"definir_dpi":"DPI e estágio","definir_cor":"Cor e estágio","definir_luz":"Iluminação",
         "definir_botao":"Botão","definir_estagio_ativo":"Estágio ativo","definir_polling":"Hz"}


class Perfis(Painel):
    def __init__(self,pg):
        super().__init__("Perfil do mouse")
        self.pg = pg
        self.arquivo = None
        self.add(rotulo("Formato local do OpenPeriferic. Importe para revisar as alterações antes de gravar.",wrap=True))
        h = QHBoxLayout()
        self.lay.addLayout(h)
        for t,fn in [("Exportar",self.exportar),("Importar",self.importar),("Descartar",self.descartar),
                     ("Aplicar",self.aplicar)]:
            b = QPushButton(t,objectName="primario" if t=="Aplicar" else "btn")
            h.addWidget(b)
            b.clicked.connect(fn)
        self.gravar = b
        self.resumo = self.add(rotulo("",wrap=True))
        self.descartar()

    def exportar(self):
        nome,_ = QFileDialog.getSaveFileName(self,"Salvar perfil","perfil-mouse.json","JSON (*.json)")
        if nome:
            try:
                Path(nome).write_text(json.dumps(perfil(self.pg.estado),ensure_ascii=False,indent=2),"utf8")
            except OSError as erro:
                QMessageBox.warning(self,"Perfil",str(erro))

    def descartar(self):
        self.arquivo = None
        self.resumo.clear()
        self.gravar.setEnabled(False)

    def importar(self):
        nome,_ = QFileDialog.getOpenFileName(self,"Abrir perfil","","JSON (*.json)")
        if nome:
            self.descartar()
            try:
                with open(nome,"rb") as arq:
                    bruto = arq.read(65537)
                if len(bruto)>65536:
                    raise ValueError("O perfil ultrapassa 64 KiB.")
                dados = json.loads(bruto)
                passos = plano(self.pg.estado,dados)
                self.arquivo = dados
                self.resumo.setText(self.descricao(passos) or "O mouse já tem estes ajustes.")
                self.gravar.setEnabled(bool(passos))
            except (OSError,ValueError,RecursionError) as exc:
                QMessageBox.warning(self,"Perfil",str(exc))

    def descricao(self,passos):
        return "\n".join(NOMES[op]+"    "+" · ".join(map(str,args)) for op,args in passos)

    def aplicar(self):
        j = self.pg.janela
        id = self.pg.info.id
        if not j.modo_simulado and not self.pg.desbloquear.isChecked():
            return j.aviso("Habilite as alterações no mouse para aplicar o perfil.",erro=True)
        try:
            passos = plano(self.pg.estado,self.arquivo)
        except ValueError as erro:
            return j.aviso(str(erro),erro=True)
        if not passos:
            return self.descartar()
        if QMessageBox.question(self,"Aplicar perfil",self.descricao(passos)+
                "\n\nGravar em sequência? Se houver falha, os ajustes já confirmados serão mantidos.",
                QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:
            return
        def executar(id):
            for i,(op,args) in enumerate(passos):
                try:
                    resultado = getattr(j.backend,op)(id,*args)
                except ErroDispositivo as exc:
                    raise ErroDispositivo(f"{i} de {len(passos)} ajustes confirmados. {exc}") from exc
            return resultado
        self.descartar()
        self.pg._ajustar(executar)
