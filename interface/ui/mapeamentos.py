"""Perfis de entrada do Windows e remapeamento pelo driver do mouse."""
import json
from html import escape

from periferic.dispositivos import REFERENCIA, suporte
from periferic.drivers import x68, rgb
from contrato import EstadoDispositivo
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QHBoxLayout, QLineEdit, QPushButton, QGridLayout,
                               QVBoxLayout, QWidget, QMessageBox)
from periferic.remapeamento import DESTINOS, MOUSE, Motor, validar_mouse
from .widgets import Painel, rotulo, Segmentado

ESTILO = """
QComboBox,QLineEdit,QComboBox QAbstractItemView {background:#1b1e21; color:#eef0f2;
padding:6px; border:1px solid #303437; border-radius:6px; selection-background-color:#265439;}
QComboBox:disabled {color:#80868b;}
"""
TRADUCAO = {"Left click":"Clique esquerdo","Right click":"Clique direito","Middle click":"Clique central",
            "Back":"Voltar","Forward":"Avançar","Three click":"Clique triplo","DPI up":"Aumentar DPI",
            "DPI down":"Reduzir DPI","Mute":"Silenciar","Volume up":"Aumentar volume","Volume down":"Reduzir volume",
            "Disabled":"Desativado","Profile switch":"Trocar perfil","Play/Pause":"Reproduzir ou pausar"}


def combo(nome):
    campo = QComboBox()
    campo.setAccessibleName(nome)
    campo.setStyleSheet(ESTILO)
    campo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
    campo.setMaxVisibleItems(15)
    return campo


class Mouse(QWidget):
    def __init__(self, janela, pausa):
        super().__init__(objectName="transparente")
        self.janela, self.pausa = janela, pausa
        self.motor = Motor()
        self.id = None
        self.estado = None
        self.regras = {}
        self.ocupado = False
        v = QVBoxLayout(self)
        v.setContentsMargins(0,0,0,0)
        v.setSpacing(14)
        self.guia = Painel("Posição dos botões · Invader Pro")
        grade = QGridLayout()
        self.guia.lay.addLayout(grade)
        for n, nome in enumerate(("Esquerdo", "Direito", "Clique da roda", "Avançar", "Voltar", "Fire", "DPI +", "DPI −"),1):
            grade.addWidget(rotulo(f"{n:02}   {nome}", "valor"), (n-1)%4, (n-1)//4)
        self.guia.hide()
        v.addWidget(self.guia)
        self.nativo = Painel("Botões na memória do mouse")
        v.addWidget(self.nativo)
        self.descricao = self.nativo.add(rotulo("",wrap=True))
        self.botao, self.acao = combo("Botão físico"), combo("Ação do driver")
        self.gravar = QPushButton("Aplicar no mouse",objectName="btn")
        self.gravar.clicked.connect(self.aplicar)
        h = QHBoxLayout()
        self.nativo.lay.addLayout(h)
        h.addWidget(self.botao,1)
        h.addWidget(self.acao,2)
        h.addWidget(self.gravar)
        self.botao.currentIndexChanged.connect(self.carregar_acao)
        self.acao.currentIndexChanged.connect(self.habilitar)
        self.retorno = self.nativo.add(rotulo("",wrap=True))
        p = Painel("Perfil do Windows")
        v.addWidget(p)
        p.add(rotulo("As regras ficam salvas por modelo. Quando ativas, afetam todos os mouses "
                     "até você pausar ou sair do aplicativo. O clique esquerdo fica protegido.",wrap=True))
        self.campos = {}
        self.numeros = {}
        for nome in MOUSE:
            h = QHBoxLayout()
            self.numeros[nome] = rotulo(nome,"valor")
            h.addWidget(self.numeros[nome],1)
            campo = combo(nome)
            campo.addItem("Manter função original",None)
            for acao in DESTINOS:
                if acao != "Clique " + nome.lower():
                    campo.addItem(acao,acao)
            self.campos[nome] = campo
            h.addWidget(campo,2)
            p.lay.addLayout(h)
            campo.currentIndexChanged.connect(self.salvar)
        h = QHBoxLayout()
        self.status = rotulo("",wrap=True)
        h.addWidget(self.status,1)
        self.limpar = QPushButton("Restaurar padrão",objectName="btn")
        self.limpar.clicked.connect(self.restaurar)
        h.addWidget(self.limpar)
        self.ativar = QPushButton("Ativar perfil",objectName="primario")
        self.ativar.clicked.connect(self.alternar)
        h.addWidget(self.ativar)
        p.lay.addLayout(h)
        self.pausa.triggered.connect(self.parar)
        self.pausa.setEnabled(False)
        v.addStretch()

    def selecionar(self, id):
        invader = bool(id and id.startswith("25a7:fa7e"))
        self.guia.setVisible(invader)
        for nome, label in self.numeros.items():
            numero = {"Avançar":4,"Voltar":5}.get(nome,MOUSE[nome]) if invader else MOUSE[nome]
            label.setText(f"{numero:02}   {nome}")
        if id != self.id:
            self.parar()
            if self.motor.hook:
                return
            self.id = id
            self.retorno.clear()
            self.chave = f"mouses/{id}/regras"
            self.regras = {}
            if not self.janela.modo_simulado and id:
                try:
                    regras = json.loads(self.janela._cfg.value(self.chave,"{}"))
                    validar_mouse(regras)
                    self.regras = regras
                except (ValueError,TypeError):
                    self.janela.aviso("Não foi possível ler o perfil do mouse.",erro=True)
            for nome,campo in self.campos.items():
                campo.blockSignals(True)
                campo.setCurrentIndex(max(0,campo.findData(self.regras.get(nome))))
                campo.blockSignals(False)
        self.atualizar()

    def atualizar(self):
        e = self.janela.estados.get(self.id)
        self.estado = e if e and e.online and e.botoes and e.acoes else None
        pronto = bool(self.estado)
        self.descricao.setText("O driver leu os botões. Cada alteração exige confirmação e uma nova leitura."
                              if pronto else "Sem leitura de botões pelo driver. Use o perfil do Windows abaixo.")
        for w in (self.botao,self.acao,self.gravar):
            w.setVisible(pronto)
        assinatura = (self.id,tuple(e.botoes.items()),tuple(e.acoes),tuple(e.fixos)) if pronto else None
        if assinatura != getattr(self,"assinatura",None):
            self.assinatura = assinatura
            anterior = self.botao.currentText()
            self.botao.blockSignals(True)
            self.botao.clear()
            if pronto:
                esquerdos = list(e.botoes.values()).count("Left click")
                self.botao.addItems([b for b,a in e.botoes.items() if b not in e.fixos and
                                     b != "Left (1)" and (a != "Left click" or esquerdos > 1)])
                self.botao.setCurrentText(anterior)
            self.botao.blockSignals(False)
            self.carregar_acao()
        self.habilitar()

    def carregar_acao(self):
        self.acao.clear()
        if self.estado and self.botao.currentText():
            atual = self.estado.botoes[self.botao.currentText()]
            for a in self.estado.acoes:
                self.acao.addItem(TRADUCAO.get(a,a),a)
            self.acao.setCurrentIndex(self.acao.findData(atual))
            self.acao.setPlaceholderText(str(atual))
        self.habilitar()

    def aplicar(self):
        id, botao, acao = self.id,self.botao.currentText(),self.acao.currentData()
        if not self.estado or not acao:
            return
        backend = self.janela.backend
        if not self.janela.modo_simulado:
            msg = f"{botao}  →  {self.acao.currentText()}\n\nA mudança pode permanecer no mouse após sair. Aplicar?"
            if QMessageBox.question(self,"Gravar no mouse",msg) != QMessageBox.Yes:
                return
            if id != self.id or not self.estado:
                return
        self.ocupado = True
        self.habilitar()
        self.retorno.setText("Aplicando e verificando…")
        def fim(estado=None):
            self.ocupado = False
            if estado:
                self.janela.estados[id] = estado
            if self.id == id:
                self.retorno.setText(("Simulação concluída." if self.janela.modo_simulado else
                                      "Ação confirmada pelo dispositivo.") if estado else "Alteração não confirmada.")
            self.atualizar()
        self.janela.executar(lambda: backend.definir_botao(id,botao,acao,confirmado=True),fim,fim)

    def salvar(self):
        self.regras = {k:c.currentData() for k,c in self.campos.items() if c.currentData()}
        if self.id and not self.janela.modo_simulado:
            self.janela._cfg.setValue(self.chave,json.dumps(self.regras))
            self.janela._cfg.sync()
        self.habilitar()

    def restaurar(self):
        for campo in self.campos.values():
            campo.setCurrentIndex(0)

    def habilitar(self):
        ativo = bool(self.motor.hook)
        self.pausa.setEnabled(ativo)
        self.nativo.setEnabled(not ativo and not self.ocupado)
        self.gravar.setEnabled(bool(self.estado and self.acao.currentData() and
            self.acao.currentData() != self.estado.botoes.get(self.botao.currentText())))
        for campo in self.campos.values():
            campo.setEnabled(bool(self.id) and not ativo)
        self.limpar.setEnabled(bool(self.regras) and not ativo)
        self.ativar.setText("Pausar perfil" if ativo else "Ativar perfil")
        self.ativar.setEnabled(not self.janela.modo_simulado and bool(self.id and self.regras) and not self.ocupado)
        self.status.setText("Ativo em todos os mouses" if ativo else "Simulação" if self.janela.modo_simulado
                            else "Perfil inativo  ·  " + str(len(self.regras)) + " regra(s)")

    def alternar(self):
        if self.motor.hook:
            return self.parar()
        if self.id and not self.janela.modo_simulado:
            try:
                self.motor.iniciar(self.regras,mouse=True)
            except (ValueError,OSError) as exc:
                self.janela.aviso(str(exc),erro=True)
            self.habilitar()

    def parar(self):
        try:
            self.motor.parar()
        except OSError as exc:
            self.janela.aviso(str(exc),erro=True)
        self.habilitar()


class Mapeamentos(QWidget):
    def __init__(self, janela, pausa):
        super().__init__()
        self.janela = janela
        v = QVBoxLayout(self)
        v.setContentsMargins(0,0,0,0)
        v.setSpacing(14)
        v.addWidget(rotulo("Mapeamentos","titulo"))
        self.abas = Segmentado([("teclado","Teclado"),("mouse","Mouse"),("livro","Biblioteca de drivers")],"teclado")
        v.addWidget(self.abas,0,Qt.AlignLeft)
        self.tipo = "teclado"
        self.caixas = {}
        for tipo in ("teclado","mouse"):
            caixa = combo("Dispositivo de " + tipo)
            self.caixas[tipo] = caixa
            v.addWidget(caixa)
            caixa.currentIndexChanged.connect(self.escolher)
        from .ajustes_mouse import Luz
        self.rgb = QPushButton("Iluminação do teclado", objectName="btn")
        self.rgb.setCheckable(True)
        self.rgb.toggled.connect(self.exibir_luz)
        self.rgb.hide()
        v.addWidget(self.rgb, 0, Qt.AlignLeft)
        self.editor_luz = Luz(self, teclado=True)
        self.editor_luz.solicitado.connect(self.aplicar_luz)
        self.editor_luz.hide()
        self.luzes = {}
        self.gravando = set()
        v.addWidget(self.editor_luz)
        self.mouse = Mouse(janela,pausa)
        self.biblioteca = Painel("Compatibilidade local")
        self.dispositivos = self.biblioteca.add(rotulo("", "valor", True))
        self.dispositivos.setTextFormat(Qt.RichText)
        self.biblioteca.add(rotulo("O catálogo indica famílias de protocolos. Uma marca listada não garante "
                                    "acesso à memória, à bateria ou ao RGB de todos os modelos.",wrap=True))
        self.filtro = QLineEdit()
        self.filtro.setStyleSheet(ESTILO)
        self.filtro.setPlaceholderText("Pesquisar marca ou modelo do OpenMouse")
        self.filtro.textChanged.connect(self.filtrar)
        self.biblioteca.add(self.filtro)
        self.total = self.biblioteca.add(rotulo("", "h2"))
        from PySide6.QtWidgets import QListWidget
        self.biblioteca.add(rotulo("Referência do OpenMouse · o status abaixo pertence ao projeto original.",wrap=True))
        self.modelos = self.biblioteca.add(QListWidget())
        self.modelos.setStyleSheet("background:#141618;color:#eef0f2;border:none;padding:6px;")
        self.modelos.setFixedHeight(192)
        self.busca_anterior = None
        self.grade = QGridLayout()
        self.grade.setSpacing(6)
        self.biblioteca.lay.addLayout(self.grade)
        self.ultima_grade = None
        self.atualizar = QPushButton("Atualizar dispositivos",objectName="btn")
        self.atualizar.clicked.connect(janela.buscar)
        self.biblioteca.lay.addWidget(self.atualizar,0,Qt.AlignLeft)
        self.paginas = {"mouse":self.mouse,"teclado":janela.teclado,"livro":self.biblioteca}
        for pagina in self.paginas.values():
            v.addWidget(pagina)
        v.addStretch()
        self.abas.mudou.connect(self.abrir)
        self.sincronizar()
        self.abrir("teclado")

    def abrir(self,tipo,id=None):
        self.tipo = tipo
        self.abas.definir(tipo)
        for chave,pagina in self.paginas.items():
            pagina.setVisible(chave == tipo)
        for chave,caixa in self.caixas.items():
            caixa.setVisible(chave == tipo)
            if id and chave == tipo:
                caixa.setCurrentIndex(max(0,caixa.findData(id)))
        self.escolher()

    def exibir_luz(self):
        uid = self.caixas["teclado"].currentData()
        if not uid or self.tipo != "teclado" or not self.rgb.isChecked():
            self.editor_luz.hide()
            return
        estado = self.janela.estados.get(uid)
        if not estado or not estado.luz:
            estado = self.luzes.get(uid)
        if not estado:
            estado = EstadoDispositivo(uid, luz=rgb.painel())
            self.editor_luz.atualizar(estado, True, previa=True)
        else:
            self.editor_luz.atualizar(estado, uid not in self.gravando)

    def aplicar_luz(self, ajuste):
        uid = self.caixas["teclado"].currentData()
        if not uid or uid in self.gravando or self.editor_luz.previa:
            return
        self.gravando.add(uid)
        self.editor_luz.setEnabled(False)
        def fim(valor=None):
            self.gravando.discard(uid)
            if valor and any(i.id == uid for i in self.janela.infos):
                self.luzes[uid] = valor
                self.janela.aviso("Iluminação do teclado aplicada.")
            if self.caixas["teclado"].currentData() == uid:
                self.editor_luz.assinatura = None
                self.exibir_luz()
        self.janela.executar(lambda: self.janela.backend.definir_luz(uid, ajuste), fim, fim)

    def escolher(self):
        uid = self.caixas["teclado"].currentData()
        self.rgb.setVisible(self.tipo == "teclado" and bool(uid))
        self.exibir_luz()
        if self.tipo == "mouse":
            self.mouse.selecionar(self.caixas["mouse"].currentData())
        elif self.tipo == "teclado":
            id = self.caixas["teclado"].currentData()
            self.janela.teclado.selecionar(next((i for i in self.janela.infos if i.id == id),None))

    def sincronizar(self):
        catalogo = getattr(self.janela.backend,"biblioteca",{})
        self.luzes = {i.id:self.luzes[i.id] for i in self.janela.infos if i.id in self.luzes}
        linhas = []
        for info in self.janela.infos:
            recurso = {"mouse":"Botões pelo Windows", "teclado":"Teclas pelo Windows",
                       "headset":"Volume pelo Windows"}.get(info.tipo,"Somente identificação")
            e = self.janela.estados.get(info.id)
            if info.vid_pid == x68.PID:
                recurso += "  ·  Iluminação RGB por USB (experimental)"
                self.luzes.setdefault(info.id, EstadoDispositivo(info.id, luz=rgb.painel(x68.NIVEIS)))
            if e and "dpi" in e.capacidades:
                recurso += "  ·  DPI"
            if e and "iluminacao" in e.capacidades:
                recurso += "  ·  RGB"
            if e and e.bateria_percent is not None:
                recurso += "  ·  Bateria"
            if e and e.botoes:
                recurso += "  ·  Botões na memória"
            candidatos = catalogo.get("encontrados",{}).get(info.id,[])
            if candidatos and info.tipo != "headset":
                recurso += "  ·  Possível driver: " + ", ".join(candidatos)
            nivel = suporte(info).split(" ",1)[-1]
            cor = {"Parcial":"#ffbb45","Experimental":"#67baff","Completo":"#5dde89"}.get(nivel,"#ff7676")
            linhas.append(f'<b style="color:{cor}">{nivel}</b>   ·   {escape(info.marca)} '
                          f'{escape(info.nome)}   ·   {escape(info.id.upper())}<br>{escape(recurso)}')
        self.dispositivos.setText("<br><br>".join(linhas) or "Nenhum dispositivo HID detectado.")
        self.filtrar()
        for tipo,caixa in self.caixas.items():
            itens = [(f"{i.marca} {i.nome}   ·   {i.id.upper()}",i.id) for i in self.janela.infos if i.tipo==tipo]
            if itens != [(caixa.itemText(i),caixa.itemData(i)) for i in range(caixa.count())]:
                antes = caixa.currentData()
                caixa.blockSignals(True)
                caixa.clear()
                for nome,id in itens:
                    caixa.addItem(nome,id)
                caixa.setCurrentIndex(max(0,caixa.findData(antes)))
                caixa.blockSignals(False)
                if antes and antes not in [id for _,id in itens]:
                    if tipo == "mouse":
                        self.mouse.selecionar(None)
                    else:
                        self.janela.teclado.parar()
            caixa.setPlaceholderText("Nenhum dispositivo deste tipo conectado")
            caixa.setEnabled(bool(itens))
        self.mouse.atualizar()
        self.escolher()

    def filtrar(self):
        dados = getattr(self.janela.backend,"biblioteca",{})
        marcas = dados.get("marcas",{})
        self.total.setText(dados.get("erro") or (f"{sum(marcas.values())} entradas  ·  {len(marcas)} marcas"
                           if marcas else "Drivers em simulação · referência disponível" if self.janela.modo_simulado else "Consultando catálogo…"))
        filtro = self.filtro.text().casefold().strip()
        if self.busca_anterior!=filtro:
            self.busca_anterior = filtro
            self.modelos.clear()
            self.modelos.addItems([f"{x['brand']}   {x['model']}     ·     OpenMouse {x['status']}"
                                   for x in REFERENCIA if filtro in (x['brand']+" "+x['model']).casefold()])
        visiveis = [(m,marcas[m]) for m in sorted(marcas,key=str.casefold) if filtro in m.casefold()]
        if self.ultima_grade == (visiveis,bool(marcas)):
            return
        self.ultima_grade = visiveis,bool(marcas)
        while self.grade.count():
            item = self.grade.takeAt(0).widget()
            item.hide()
            item.deleteLater()
        if marcas and not visiveis:
            self.grade.addWidget(rotulo("Nenhuma marca encontrada."),0,0)
        for i,(marca,n) in enumerate(visiveis):
            item = rotulo(f"{marca}  ·  {n}", "valor")
            item.setStyleSheet("background:#101214; border:1px solid #26292b; border-radius:6px; padding:8px;")
            self.grade.addWidget(item,i//4,i%4)
