"""Preferências locais e troca de perfis. Nenhum envio pela rede."""
import json
import base64
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QApplication,QPushButton,QHBoxLayout,QComboBox,
    QFileDialog,QMessageBox,QPlainTextEdit,QLabel)
from periferic.perfis import plano,perfil
from .fechamento import MODOS
from .widgets import Painel,rotulo,Chave


def codificar(e):
    dados=json.dumps(perfil(e),separators=(",",":")).encode()
    return "OP1."+base64.urlsafe_b64encode(dados).decode()


def decodificar(e,s):
    if len(s)>65536 or not s.startswith("OP1."):
        raise ValueError("Formato incompatível. Use uma chave OP1.")
    return plano(e,json.loads(base64.b64decode(s[4:],altchars=b"-_",validate=True)))


class Compartilhar(Painel):
    def __init__(self,j):
        super().__init__("Chave de perfil")
        self.j=j
        self.modelo=None

    def montar(self):
        """Só ao abrir as Configurações: os campos de texto pesam na abertura do aplicativo."""
        self.modelo=self.add(rotulo(""))
        self.chave=self.add(QPlainTextEdit())
        self.chave.setReadOnly(True)
        self.chave.setFixedHeight(65)
        self.copiar=self.add(QPushButton("Copiar chave",objectName="btn"))
        self.copiar.clicked.connect(lambda:QApplication.clipboard().setText(self.chave.toPlainText()))
        self.entrada=self.add(QPlainTextEdit())
        self.entrada.setToolTip('Cole a chave OP1 de um mouse do mesmo modelo para comparar os ajustes.')
        self.entrada.setPlaceholderText("Cole uma chave OP1 do mesmo modelo")
        self.entrada.setFixedHeight(65)
        self.importar=self.add(QPushButton("Visualizar alterações",objectName="btn"))
        self.importar.clicked.connect(self.revisar)

    def atualizar(self):
        if self.modelo is None:
            self.montar()
        self.e=next((e for e in self.j.estados.values() if e.online and e.dpi_opcoes and "dpi" in e.capacidades),None)
        self.modelo.setText("Configuração confirmada · "+self.e.id if self.e else "Conecte um mouse com leitura de perfil.")
        self.chave.setPlainText(codificar(self.e) if self.e else "")
        for b in (self.copiar,self.importar):
            b.setEnabled(bool(self.e))

    def revisar(self):
        self.atualizar()
        m=self.j.monitor
        if not self.e or m.ocupado or m.fila or m.pendentes:
            return self.j.aviso("Conecte o mouse e conclua as edições em andamento.")
        e=self.e
        try:
            passos=decodificar(e,self.entrada.toPlainText().strip())
        except (ValueError,TypeError,RecursionError,KeyError):
            return self.j.aviso("Chave inválida ou incompatível com este modelo e seus estágios.",True)
        if not passos:
            return self.j.aviso("As configurações já coincidem.")
        from .perfis import NOMES
        texto="\n".join(NOMES.get(op,op)+"   "+" · ".join(map(str,args)) for op,args in passos)
        if QMessageBox.question(self,"Adicionar à lista de alterações?",texto+"\n\nA gravação exige clicar em Aplicar alterações.")!=QMessageBox.Yes:
            return
        if self.j.estados.get(e.id)!=e:
            return self.j.aviso("O dispositivo mudou. Revise a chave novamente.")
        for op,args in passos:
            m.ajustar(e.id,getattr(self.j.backend,op),args,adiar=True)
        self.j.mostrar_dispositivo(e.id)


EN=dict(zip("Dispositivos|Mapeamentos|Teste de hardware|Jogos|Configurações|Seus dispositivos|Teclado|Controles|Outros periféricos|Visão geral|Desempenho|Botões|Iluminação|Avançado|Bateria|Configurar|Atualizar|Gravação instantânea|Animações|Idioma|Som|Editores avançados|Controles experimentais|Comportamento|Aparência|Chave de perfil|Copiar chave|Visualizar alterações|Descartar|Aplicar alterações|Notificações|Sobre|Microfone|Áudio|Equalizador|Diagnóstico|Sensibilidade|Estágios|Único|Remapear|Cor|Brilho|Efeito|Conectado|Desconectado".split("|"),
"Devices|Mappings|Hardware test|Games|Settings|Your devices|Keyboard|Controllers|Other devices|Overview|Performance|Buttons|Lighting|Advanced|Battery|Configure|Refresh|Instant write|Animations|Language|Sound|Advanced editors|Experimental controls|Behavior|Appearance|Profile key|Copy key|Preview changes|Discard|Apply changes|Notifications|About|Microphone|Audio|Equalizer|Diagnostics|Sensitivity|Stages|Single|Remap|Color|Brightness|Effect|Connected|Disconnected".split("|")))


EN["Ao fechar a janela"]="When closing the window"


class Comportamento(Painel):
    def __init__(self,j):
        super().__init__("Comportamento")
        self.j=j
        self.add(rotulo("Idioma","valor"))
        idioma=self.add(QComboBox())
        idioma.setToolTip('Altera o idioma dos menus e títulos do aplicativo.')
        idioma.addItems(["Português (Brasil)","English · menus e títulos"])
        idioma.setCurrentIndex(int(j._cfg.value("interface/ingles",False,type=bool)))
        self.idioma=idioma
        idioma.currentIndexChanged.connect(lambda i:self.traduzir(True))
        self.add(rotulo("Ao fechar a janela","valor"))
        self.fechar=self.add(QComboBox())
        self.fechar.setAccessibleName("Ao fechar a janela")
        self.fechar.setToolTip('Escolha o que acontece ao clicar no X da janela.')
        self.fechar.addItem("Perguntar","perguntar")
        for modo,(nome,_,descricao) in MODOS.items():
            self.fechar.addItem(nome,modo)
            self.fechar.setItemData(self.fechar.count()-1,descricao,Qt.ToolTipRole)
        self.fechar.setCurrentIndex(max(0,self.fechar.findData(j._cfg.value("interface/ao_fechar","perguntar"))))
        j.ao_fechar=self.fechar.currentData()
        self.fechar.currentIndexChanged.connect(lambda _:self.salvar("ao_fechar",self.fechar.currentData()))
        from . import mouse3d, sem_3d
        self.add(rotulo("Se o 3D não abrir","valor"))
        self.sem_3d=self.add(QComboBox())
        self.sem_3d.setAccessibleName("Se o 3D não abrir")
        self.sem_3d.setToolTip("Escolha o que aparece no lugar do modelo 3D quando este PC não consegue mostrá-lo.")
        self.sem_3d.addItem("Perguntar","perguntar")
        for modo,(nome,_,descricao) in sem_3d.MODOS.items():
            self.sem_3d.addItem(nome,modo)
            self.sem_3d.setItemData(self.sem_3d.count()-1,descricao,Qt.ToolTipRole)
        self.sem_3d.setCurrentIndex(max(0,self.sem_3d.findData(j._cfg.value("interface/sem_3d","perguntar"))))
        def mudar_sem_3d(_):
            modo=self.sem_3d.currentData()
            self.salvar("sem_3d",modo)
            if mouse3d._falhas and modo in sem_3d.MODOS:
                sem_3d.trocar(modo)
        self.sem_3d.currentIndexChanged.connect(mudar_sem_3d)
        from .dicas import PREFERENCIAS
        for k,n,padrao in [("categorizar","Agrupar periféricos por categoria na barra lateral",True),
                             ("animacoes","Animações",True),
                             ("sons","Sons de carga, bateria e erros",False),("avancados","Editores avançados",False),
                             ("experimentais","Controles experimentais",True)]:
            v=j._cfg.value("interface/"+k,padrao,type=bool)
            setattr(j,k,v)
            h=QHBoxLayout()
            titulo=rotulo(n,"valor")
            titulo.setToolTip(PREFERENCIAS[k])
            h.addWidget(titulo,1)
            c=Chave(v)
            c.setAccessibleName(n)
            c.setToolTip(PREFERENCIAS[k])
            c.mudou.connect(lambda x,key=k:self.salvar(key,x))
            h.addWidget(c)
            self.lay.addLayout(h)
        self.add(rotulo("Sons locais · selecione o evento e escolha um arquivo WAV. Sem arquivo, será usado o som do Windows.",wrap=True))
        h=QHBoxLayout()
        self.evento=QComboBox()
        self.evento.setToolTip('Escolha o evento cujo som deseja personalizar ou ouvir.')
        self.evento.addItems(["Conexão","Desconexão","Início da carga","Carga completa","Bateria baixa","Erro de comunicação","Abertura do Harkness","Função aplicada"])
        h.addWidget(self.evento)
        for texto,fn in [("Escolher WAV",self.escolher),("Padrão",lambda:self.som("")),("Ouvir",lambda:self.tocar(self.evento.currentIndex(),True))]:
            b=QPushButton(texto,objectName="btn")
            b.clicked.connect(fn)
            h.addWidget(b)
        self.lay.addLayout(h)
        self.arquivos=[j._cfg.value(f"sons/{i}","") for i in range(8)]
        self.add(rotulo("Diagnósticos locais. O aplicativo não transmite relatórios automaticamente.",wrap=True))

    def salvar(self,k,v):
        setattr(self.j,k,v)
        if k == "categorizar":
            self.j._refazer_lateral()
        if k == "animacoes":
            self.j.fundo.luzes.conferir()
        if not self.j.modo_simulado:
            self.j._cfg.setValue("interface/"+k,v)

    def traduzir(self,salvar=False):
        ingles=bool(self.idioma.currentIndex())
        if salvar:
            self.salvar("ingles",ingles)
        elif not ingles:
            return
        d=EN if ingles else {v:k for k,v in EN.items()}
        for tipo in (QLabel,QPushButton):
            for w in self.j.findChildren(tipo):
                t=w.text().strip()
                if t in d:
                    w.setText(w.text().replace(t,d[t]))

    def pagina(self):
        # Trocar de página é frequente: a resposta é imediata, sem transição.
        self.traduzir()

    def escolher(self):
        nome,_=QFileDialog.getOpenFileName(self,"Som do evento","","WAV (*.wav)")
        if nome:
            self.som(nome)

    def som(self,nome):
        i=self.evento.currentIndex()
        self.arquivos[i]=nome
        if not self.j.modo_simulado:
            self.j._cfg.setValue(f"sons/{i}",nome)

    def tocar(self,i,teste=False):
        if i in (0,1,6,7) and hasattr(self.j,"notificacoes"):
            return self.j.notificacoes.sons.tocar(i)
        if not teste and (not self.j.sons or self.j.modo_simulado):
            return
        try:
            import winsound as w
            arquivo=self.arquivos[i]
            w.PlaySound(arquivo or "SystemNotification",w.SND_ASYNC|(w.SND_FILENAME if arquivo else w.SND_ALIAS))
        except (ImportError,RuntimeError,OSError):
            if teste:
                self.j.aviso("Som indisponível.")
