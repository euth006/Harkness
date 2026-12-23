from dataclasses import asdict
import json
from PySide6.QtWidgets import QApplication,QPushButton,QPlainTextEdit,QHBoxLayout
from .icones import icone
from .widgets import Painel,rotulo


def escrever(campo,texto,seguir=False):
    """Troca o texto sem tirar o leitor do lugar. Com `seguir`, quem está no fim continua no fim."""
    if texto==campo.toPlainText() or campo.textCursor().hasSelection():
        return
    v,h=campo.verticalScrollBar(),campo.horizontalScrollBar()
    linha,coluna,fim=v.value(),h.value(),v.value()>=v.maximum()
    campo.setPlainText(texto)
    v.setValue(v.maximum() if seguir and fim else linha)
    h.setValue(coluna)


class Tecnico(Painel):
    def __init__(self,pg):
        super().__init__()
        self.pg=pg
        self.m=pg.janela.monitor
        self.ultimo=self.add(rotulo("",wrap=True))
        self.log=self.bloco("Leituras e comandos")
        self.bruto=self.bloco("Dados completos da leitura")
        h=QHBoxLayout()
        self.lay.addLayout(h)
        for t,fn in [("Copiar",self.copiar),("Limpar leituras",self.limpar),
                     ("Atualizar",pg.janela.buscar),("Exportar JSON",pg._exportar)]:
            b=QPushButton(t,objectName="btn")
            b.clicked.connect(fn)
            h.addWidget(b)
        h.addStretch()
        self.registros()

    def bloco(self,nome):
        b=self.add(QPushButton(nome,objectName="ligacao",checkable=True))
        b.setIcon(icone("expandir",16))
        b.toggled.connect(lambda v:b.setIcon(icone("baixo" if v else "expandir",16)))
        campo=self.add(QPlainTextEdit())
        campo.setReadOnly(True)
        campo.setFixedHeight(190)
        b.toggled.connect(campo.setVisible)
        b.toggled.connect(self.registros)
        campo.hide()
        b.setChecked(self.pg.janela.avancados)
        return campo

    def linhas(self):
        return [x for x in self.m.logs if "  "+self.pg.info.id+"  " in x]

    def dados(self):
        i=self.pg.info
        e=self.pg.janela.estados.get(i.id)
        from periferic.diagnostico import analisar
        itens = getattr(self.pg.janela.backend,"_rotas",{}).get(i.id,(None,()))[1]
        dados={"modelo":f"{i.marca} {i.nome}","vid_pid":i.vid_pid,"simulado":self.pg.janela.modo_simulado,
                "diagnostico":analisar(i,e,itens,self.pg.janela.modo_simulado),
                "leitura":asdict(e) if e else None,"registros":self.linhas(),
                "informacoes":[d._asdict() for d in self.pg.informacoes.dados]}
        if not self.pg.janela.modo_simulado:
            backend=self.pg.janela.backend
            rota=getattr(backend,"_rotas",{}).get(i.id)
            if rota:
                dados["interfaces"]=sorted({f"0x{d.get('usage_page',0):04X} / 0x{d.get('usage',0):04X}" for d in rota[1]})
            if i.id=="25a7:fa7e" and getattr(backend,"_sessao",None):
                from periferic.controle import MODULO
                try:
                    dados["protocolo"]="Protocolo HID "+json.loads((MODULO/"package.json").read_text("utf8"))["version"]
                except (OSError,KeyError,ValueError):
                    pass
        return dados

    def copiar(self):
        QApplication.clipboard().setText(json.dumps(self.dados(),ensure_ascii=False,indent=2,default=sorted))

    def limpar(self):
        linhas=self.linhas()
        for x in linhas:
            self.m.logs.remove(x)
        self.m.ultimo.pop(self.pg.info.id,None)
        self.registros()

    def registros(self):
        if not hasattr(self,"bruto"):
            return
        i=self.pg.info
        self.ultimo.setText(f"{i.vid_pid}   ·   "+self.m.ultimo.get(i.id,"Sem comandos recentes"))
        if not self.log.isHidden():
            escrever(self.log,"\n".join(self.linhas()),seguir=True)
        if not self.bruto.isHidden():
            escrever(self.bruto,json.dumps(self.dados(),ensure_ascii=False,indent=2,default=sorted))
