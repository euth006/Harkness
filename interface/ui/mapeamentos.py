"""Perfis de entrada do Windows e remapeamento pelo driver do mouse."""
import json
import re
from html import escape

from periferic.drivers import x68, rgb
from contrato import EstadoDispositivo
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QHBoxLayout, QLineEdit, QPushButton, QGridLayout,
                               QVBoxLayout, QWidget, QMessageBox)
from periferic.remapeamento import DESTINOS, MOUSE, Motor, validar_mouse
from periferic.macros import PREFIXO
from . import experimental, tema
from .inicio import topo
from .macros import Macros
from .mouse3d import luz_da_roda
from .regua import Selo, selo_compatibilidade
from .retorno import feito
from .widgets import Painel, rotulo, Segmentado

TRADUCAO = {"Left click":"Clique esquerdo","Right click":"Clique direito","Middle click":"Clique central",
            "Back":"Voltar","Forward":"Avançar","Three click":"Clique triplo","DPI up":"Aumentar DPI",
            "DPI down":"Reduzir DPI","Mute":"Silenciar","Volume up":"Aumentar volume","Volume down":"Reduzir volume",
            "Disabled":"Desativado","Profile switch":"Trocar perfil","Play/Pause":"Reproduzir ou pausar"}


def combo(nome):
    campo = QComboBox()
    campo.setAccessibleName(nome)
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
        from .mouse3d import Mouse3D
        self.guia = Mouse3D()
        self.guia.escolhido.connect(self.escolher_visual)
        self.guia.hide()
        self.guia.titulo.setText("Botões do mouse")
        v.addWidget(self.guia)
        # A edição fica junto do desenho: escolhe-se o botão em cima e a função logo abaixo.
        self.nativo = self.guia.add(Painel())
        self.nativo.lay.setContentsMargins(16,14,16,14)
        self.botao, self.acao = combo("Botão físico"), combo("Ação do driver")
        self.gravar = QPushButton("Aplicar no mouse",objectName="btn")
        self.gravar.clicked.connect(self.aplicar)
        self.legendas = rotulo("Botão"),rotulo("Função")
        h = QGridLayout()
        h.setHorizontalSpacing(12)
        h.setVerticalSpacing(6)
        self.nativo.lay.addLayout(h)
        for c,(legenda,campo) in enumerate(zip(self.legendas,(self.botao,self.acao))):
            legenda.setBuddy(campo)
            h.addWidget(legenda,0,c)
            h.addWidget(campo,1,c)
            h.setColumnStretch(c,c+1)
        h.addWidget(self.gravar,1,2)
        self.descricao = self.nativo.add(rotulo("",wrap=True))
        self.botao.currentIndexChanged.connect(self.carregar_acao)
        self.acao.currentIndexChanged.connect(self.habilitar)
        self.retorno = self.nativo.add(rotulo("",wrap=True))
        self.retorno.hide()
        self.macros = Macros(janela)
        self.macros.mudou.connect(self._macros_mudaram)
        v.addWidget(self.macros)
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
            self.campos[nome] = campo
            h.addWidget(campo,2)
            p.lay.addLayout(h)
            campo.currentIndexChanged.connect(self.salvar)
        self._preencher()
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

    def _preencher(self):
        macros = [PREFIXO+n for n in sorted(self.macros.macros,key=str.casefold)]
        for nome,campo in self.campos.items():
            campo.blockSignals(True)
            campo.clear()
            campo.addItem("Manter função original",None)
            for acao in (*macros,*([experimental.MUDO] if experimental.microfone_virtual else []),*DESTINOS):
                if acao != "Clique " + nome.lower():
                    campo.addItem(acao,acao)
            campo.setCurrentIndex(max(0,campo.findData(self.regras.get(nome))))
            campo.blockSignals(False)

    def _macros_mudaram(self):
        self._preencher()
        self.salvar()

    def prontas(self, regras):
        prontas = self.macros.prontas(regras)
        if experimental.microfone_virtual and experimental.MUDO in regras.values():
            prontas[experimental.MUDO] = experimental.microfone_virtual.AcaoMudo(lambda: self.janela.microfone.virtual.alternar_mudo())
        return prontas

    def aproveitar(self, regras):
        """Uma ação que não existe mais devolve só o botão dela à função original."""
        return {a:b for a,b in regras.items() if (b != experimental.MUDO or experimental.microfone_virtual) and (
                not str(b).startswith(PREFIXO) or str(b)[len(PREFIXO):] in self.macros.macros)}

    def selecionar(self, id):
        invader = bool(id and id.startswith("25a7:fa7e"))
        self.guia.setVisible(bool(id))
        self.guia.definir(id)
        for nome, label in self.numeros.items():
            numero = {"Avançar":4,"Voltar":5}.get(nome,MOUSE[nome]) if invader else MOUSE[nome]
            label.setText(f"{numero:02}   {nome}")
        if id != self.id:
            self.parar()
            if self.motor.hook:
                return
            self.id = id
            self.avisar("")
            perfil = next((i.perfil_id or i.id for i in self.janela.infos if i.id == id), id)
            self.chave = f"mouses/{perfil}/regras"
            self.regras = {}
            if not self.janela.modo_simulado and id:
                try:
                    regras = json.loads(self.janela._cfg.value(self.chave,"{}"))
                    if isinstance(regras,dict):
                        regras = self.aproveitar(regras)
                    validar_mouse(regras,self.prontas(regras) if isinstance(regras,dict) else None)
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
        self.descricao.setText("A função fica gravada no mouse e é conferida depois de aplicar."
                              if pronto else "Este mouse não informa os botões. Use o perfil do Windows, mais abaixo.")
        if e and e.luz.get("mode"):
            self.guia.iluminar(e.cor or "#ffffff",e.luz["mode"],e.luz.get("brightness") or 100)
            self.guia.iluminar_roda(luz_da_roda(e))
        self._etiquetas()
        for w in (*self.legendas,self.botao,self.acao,self.gravar):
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

    def _etiquetas(self):
        """Mostra no desenho a função gravada no mouse ou, sem leitura, a regra do Windows."""
        if self.estado:
            numero = lambda b: int(b.rpartition("(")[2].rstrip(")")) if re.search(r"\(\d+\)$",b) else 0
            funcoes = {numero(b):TRADUCAO.get(a,a) for b,a in self.estado.botoes.items()}
        else:
            funcoes = {n:self.regras[nome] for n,nome in self.guia.botoes.items() if nome in self.regras}
        self.guia.definir_funcoes(funcoes)

    def avisar(self,texto):
        self.retorno.setText(texto)
        self.retorno.setVisible(bool(texto))

    def escolher_visual(self,n):
        if self.estado and self.id and self.id.startswith(("25a7:fa7e","25a7:fab0")):
            for i in range(self.botao.count()):
                if re.search(r"\("+str(n)+r"\)$",self.botao.itemText(i)):
                    self.botao.setCurrentIndex(i)
                    return
        nome=self.guia.botoes.get(n)
        if nome in self.campos:
            self.campos[nome].setFocus()
            self.guia.nota.setText(f"{nome}: escolha a função no perfil do Windows, mais abaixo.")
        else:
            self.guia.nota.setText(f"{nome}: este botão ainda não pode ser alterado.")

    def carregar_acao(self):
        m=re.search(r"\((\d+)\)$",self.botao.currentText())
        if m and self.id and self.id.startswith(("25a7:fa7e","25a7:fab0")):
            self.guia.selecionar(int(m[1]))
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
        self.avisar("Aplicando e verificando…")
        def fim(estado=None):
            self.ocupado = False
            if estado:
                self.janela.estados[id] = estado
            if self.id == id:
                self.avisar(("Simulação concluída." if self.janela.modo_simulado else
                                      "Ação confirmada pelo dispositivo.") if estado else "Alteração não confirmada.")
                if estado:
                    feito(self.gravar)
            self.atualizar()
        self.janela.executar(lambda: backend.definir_botao(id,botao,acao,confirmado=True),fim,fim)

    def salvar(self):
        self.regras = {k:c.currentData() for k,c in self.campos.items() if c.currentData()}
        if self.id and not self.janela.modo_simulado:
            self.janela._cfg.setValue(self.chave,json.dumps(self.regras))
            self.janela._cfg.sync()
        self._etiquetas()
        self.habilitar()

    def restaurar(self):
        for campo in self.campos.values():
            campo.setCurrentIndex(0)

    def habilitar(self):
        ativo = bool(self.motor.hook)
        if self.estado and self.acao.currentData() and self.botao.currentText() in self.estado.botoes:
            atual=self.estado.botoes[self.botao.currentText()]
            nome=self.botao.currentText().rpartition(" (")[0]
            self.guia.nota.setText("Clique em um botão do mouse para mudar a função dele." if self.acao.currentData()==atual else
                                   f"{nome}: de {TRADUCAO.get(atual,atual)} para {self.acao.currentText()}. Falta aplicar.")
        self.pausa.setEnabled(ativo)
        self.macros.setEnabled(not ativo)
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
                self.motor.iniciar(self.regras,mouse=True,macros=self.prontas(self.regras))
                feito(self.limpar)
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
        cab,self.frase = topo("Mapeamentos","Remapeie teclas e botões pelo Windows.")
        self.titulo = cab.itemAt(0).layout().itemAt(0).widget()
        v.addLayout(cab)
        self.abas = Segmentado([("teclado","Teclado"),("mouse","Mouse")],"teclado")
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
        self.rgb.clicked.connect(self.verificar_luz)
        self.rgb.hide()
        v.addWidget(self.rgb, 0, Qt.AlignLeft)
        self.editor_luz = Luz(self, teclado=True)
        self.editor_luz.solicitado.connect(self.aplicar_luz)
        self.editor_luz.hide()
        self.luzes = {}
        self.gravando = set()
        self.luz_permitida = set()  # Teclados que a pessoa já liberou nesta sessão.
        v.addWidget(self.editor_luz)
        self.mouse = Mouse(janela,pausa)
        from .biblioteca import Biblioteca
        self.biblioteca = QWidget()
        layout = QVBoxLayout(self.biblioteca)
        layout.setContentsMargins(0,0,0,0)
        self.catalogo = Biblioteca(janela)
        layout.addWidget(self.catalogo)
        local = Painel("Dispositivos detectados")
        layout.addWidget(local)
        self.dispositivos = local.add(rotulo("", "valor", True))
        self.dispositivos.setTextFormat(Qt.RichText)
        self.atualizar = QPushButton("Atualizar dispositivos",objectName="btn")
        self.atualizar.clicked.connect(janela.buscar)
        local.lay.addWidget(self.atualizar,0,Qt.AlignLeft)
        self.paginas = {"mouse":self.mouse,"teclado":janela.teclado,"livro":self.biblioteca}
        for pagina in self.paginas.values():
            v.addWidget(pagina)
        v.addStretch()
        self.abas.mudou.connect(self.abrir)
        self.sincronizar()
        self.abrir("teclado")

    def abrir(self,tipo,id=None):
        self.tipo = tipo
        livro = tipo == "livro"
        self.abas.setHidden(livro)
        self.abas.definir(tipo)
        self.titulo.setText("Compatibilidade" if livro else "Mapeamentos")
        self.frase.setText("Veja o que funciona em cada modelo e confira os dispositivos deste PC." if livro
                           else "Remapeie teclas e botões pelo Windows.")
        for chave,pagina in self.paginas.items():
            pagina.setVisible(chave == tipo)
        for chave,caixa in self.caixas.items():
            caixa.setVisible(chave == tipo)
            if id and chave == tipo:
                caixa.setCurrentIndex(max(0,caixa.findData(id)))
        self.escolher()

    def verificar_luz(self, marcado):
        if marcado and self.editor_luz.previa:
            from .recursos import verificar
            uid = self.caixas["teclado"].currentData()
            info = next((i for i in self.janela.infos if i.id == uid), None)
            if info:
                verificar(self, info, self.janela.estados.get(uid), "iluminacao", "RGB do teclado")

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
        if not self.janela.modo_simulado and uid not in self.luz_permitida:
            msg = (f"{self.caixas['teclado'].currentText()}\n\nA iluminação pode permanecer no teclado após sair. "
                   "O Harkness não pergunta de novo para este teclado até ser fechado. Aplicar?")
            if QMessageBox.question(self, "Gravar no teclado", msg) != QMessageBox.Yes:
                return
            if uid != self.caixas["teclado"].currentData():
                return
            self.luz_permitida.add(uid)
        self.gravando.add(uid)
        self.editor_luz.setEnabled(False)
        def fim(valor=None):
            self.gravando.discard(uid)
            if valor and any(i.id == uid for i in self.janela.infos):
                self.luzes[uid] = valor
                self.janela.feito("Iluminação do teclado aplicada.",self.editor_luz)
            if self.caixas["teclado"].currentData() == uid:
                self.editor_luz.assinatura = None
                self.exibir_luz()
        self.janela.executar(lambda: self.janela.backend.definir_luz(uid, ajuste, confirmado=True), fim, fim)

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
        self.luzes = {i.id:self.luzes[i.id] for i in self.janela.infos
                      if i.id in self.luzes and i.driver == "x68" and not i.conflitos}
        linhas = []
        for info in self.janela.infos:
            recurso = {"mouse":"Botões pelo Windows", "teclado":"Teclas pelo Windows",
                       "headset":"Volume pelo Windows"}.get(info.tipo,"Somente identificação")
            e = self.janela.estados.get(info.id)
            if info.vid_pid == x68.PID and info.driver == "x68" and not info.conflitos:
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
            tipo,_,nivel,_ = selo_compatibilidade(info,e)
            cor = Selo.CORES[tipo]
            linhas.append(f'{escape(info.marca)} '
                          f'{escape(info.nome)}   {escape(info.id.upper())}<br><span style="color:{cor}">{nivel}</span><br><span style="color:{tema.TEXT3}">{escape(recurso.replace("  ·  ", ", "))}</span>')
        self.dispositivos.setText("<br><br>".join(linhas) or "Nenhum dispositivo HID detectado.")
        self.catalogo.sincronizar()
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
