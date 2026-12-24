"""Armazenamento: o que ocupa o disco, o que cresceu e o que pode sair. Nada é apagado sem confirmação."""
import os
import subprocess
import time

from PySide6.QtCore import QAbstractListModel, QEvent, QModelIndex, QRectF, QSize, QStorageInfo, Qt, Signal
from PySide6.QtGui import QColor, QFontMetricsF, QPainter, QPen
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QListView,
                               QMenu, QProgressBar, QPushButton, QStyledItemDelegate, QStyle, QVBoxLayout, QWidget)

from . import tema
from .analisador import Analisador
from .graficos import CORES, SERIE, Barras, Colunas, Fatias, Mapa, data, fonte, tamanho
from .halo import JanelaHalo
from .icones import desenho
from .inicio import botao, topo
from .regua import Selo, milhar
from .widgets import Figura, Painel, Segmentado, Vazio, rotulo

ABAS = [("resumo", "Resumo"), ("pastas", "Pastas"), ("arquivos", "Arquivos"), ("apps", "Aplicativos"), ("limpeza", "Limpeza"), ("ias", "IAs")]
SEM_ACESSO, LIVRE = "Sem acesso", "Livre"
GB = 1 << 30


def discos():
    """Discos internos e externos com letra. Fica fora o que é de rede."""
    if os.name != "nt":
        return []
    from ctypes import windll
    raizes = [v.rootPath().replace("/", "\\") for v in QStorageInfo.mountedVolumes() if v.isReady()]
    return sorted(r for r in raizes if len(r) == 3 and windll.kernel32.GetDriveTypeW(r) in (2, 3))


def quando(instante):
    return time.strftime("%d/%m/%Y", time.localtime(instante)) if instante and instante > 0 else ""


def quantos(n, um, varios):
    return f"{milhar(n)} {um if n == 1 else varios}"


def transparente(w):
    w.setObjectName("transparente")
    return w


# ---------- lista ----------
class _Modelo(QAbstractListModel):
    def __init__(self):
        super().__init__()
        self.itens, self.marcas = [], set()

    def rowCount(self, _=QModelIndex()):
        return len(self.itens)

    def data(self, i, papel=Qt.DisplayRole):
        if not i.isValid():
            return None
        d = self.itens[i.row()]
        if papel in (Qt.DisplayRole, Qt.AccessibleTextRole):
            return f"{d['nome']}, {tamanho(d['bytes'])}"
        if papel == Qt.ToolTipRole:
            return "\n".join(filter(None, (d.get("caminho", d["nome"]), d.get("protegido"))))
        if papel == Qt.CheckStateRole:
            return Qt.Checked if i.row() in self.marcas else Qt.Unchecked
        return None


class _Desenho(QStyledItemDelegate):
    ALTURA = 50

    def sizeHint(self, *_):
        return QSize(200, self.ALTURA)

    def paint(self, p, opcao, i):
        lista, d = self.parent(), i.model().itens[i.row()]
        r = QRectF(opcao.rect).adjusted(2, 1, -2, -1)
        marcado = i.row() in i.model().marcas
        sobre, foco = bool(opcao.state & QStyle.State_MouseOver), lista.hasFocus() and lista.currentIndex() == i
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        if marcado or sobre or foco:
            p.setPen(QPen(QColor(255, 255, 255, 90), 1) if foco else Qt.NoPen)
            p.setBrush(QColor(255, 255, 255, 26 if marcado else 13))
            p.drawRoundedRect(r, 10, 10)
        x, meio = r.x()+12, r.center().y()
        if lista.marcavel:
            if d.get("protegido"):
                p.drawPixmap(x, meio-8, desenho("cadeado", tema.TEXT3, 16))
            else:
                caixa = QRectF(x, meio-8.5, 17, 17)
                p.setPen(Qt.NoPen if marcado else QPen(QColor(255, 255, 255, 80), 1))
                p.setBrush(QColor(tema.ACCENT) if marcado else QColor(0, 0, 0, 70))
                p.drawRoundedRect(caixa, 5.5, 5.5)
                if marcado:
                    p.drawPixmap(caixa.topLeft()+QRectF(2, 2, 0, 0).topLeft(), desenho("certo", tema.ON_ACCENT, 13, 2.8))
            x += 30
        p.drawPixmap(x, meio-9, desenho(d.get("simbolo") or ("pasta" if d.get("pasta") else "arquivo"), tema.TEXT2, 18))
        x += 30
        # Direita: barra proporcional e tamanho.
        p.setFont(fonte(14, True))
        p.setPen(QColor(tema.TEXT1))
        p.drawText(QRectF(r.right()-92, r.y(), 82, r.height()), Qt.AlignRight | Qt.AlignVCenter,
                   ("+" if lista.diferenca and d["bytes"] > 0 else "")+tamanho(d["bytes"]) if d["bytes"] else "–")
        fim = r.right()-104
        if r.width() > 560:
            trilho = QRectF(fim-130, meio-3, 130, 6)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255, 22))
            p.drawRoundedRect(trilho, 3, 3)
            p.setBrush(QColor(SERIE))
            p.drawRoundedRect(QRectF(trilho.x(), trilho.y(), max(4, trilho.width()*abs(d["bytes"])/lista.maior), 6), 3, 3)
            fim -= 146
        nota = d.get("motivo") or d.get("nota") or quando(d.get("quando"))
        if r.width() > 700 and nota:
            p.setFont(fonte(12))
            p.setPen(QColor(tema.TEXT3))
            largo = 200 if d.get("motivo") else 120
            p.drawText(QRectF(fim-largo, r.y(), largo, r.height()), Qt.AlignRight | Qt.AlignVCenter,
                       QFontMetricsF(p.font()).elidedText(nota, Qt.ElideRight, largo))
            fim -= largo+14
        largo = fim-x-6
        baixo = d.get("detalhe") or d.get("caminho", "")
        p.setFont(fonte(14))
        p.setPen(QColor(tema.TEXT1))
        p.drawText(QRectF(x, r.y()+(5 if baixo else 0), largo, 21 if baixo else r.height()), Qt.AlignVCenter,
                   QFontMetricsF(p.font()).elidedText(d["nome"], Qt.ElideMiddle, largo))
        if baixo:
            p.setFont(fonte(12))
            p.setPen(QColor(tema.TEXT3))
            p.drawText(QRectF(x, r.y()+25, largo, 17), Qt.AlignVCenter, QFontMetricsF(p.font()).elidedText(baixo, Qt.ElideMiddle, largo))
        p.restore()

    def editorEvent(self, e, modelo, opcao, i):
        if e.type() == QEvent.MouseButtonRelease and e.button() == Qt.LeftButton and self.parent().marcavel \
                and e.position().x() < opcao.rect.x()+40:
            self.parent().alternar(i.row())
            return True
        return False


class Lista(QListView):
    """Itens do disco com tamanho em barra. Espaço marca, Enter ou clique duplo abre a pasta."""
    abrir = Signal(dict)
    mudou = Signal()
    VISIVEIS = 10

    def __init__(self, marcavel=False, diferenca=False):
        super().__init__()
        self.marcavel, self.diferenca, self.maior = marcavel, diferenca, 1
        self.setModel(_Modelo())
        self.setItemDelegate(_Desenho(self))
        self.setMouseTracking(True)
        self.setFrameShape(QFrame.NoFrame)
        self.setStyleSheet("QListView { background: transparent; border: none; }")
        self.setVerticalScrollMode(QListView.ScrollPerPixel)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setUniformItemSizes(True)
        self.doubleClicked.connect(lambda i: self.abrir.emit(self.model().itens[i.row()]))
        self.setContextMenuPolicy(Qt.CustomContextMenu)

    def definir(self, itens):
        m = self.model()
        m.beginResetModel()
        m.itens, m.marcas = list(itens), set()
        m.endResetModel()
        self.maior = max((abs(i["bytes"]) for i in m.itens), default=0) or 1
        self.setFixedHeight(min(self.VISIVEIS, max(1, len(m.itens)))*_Desenho.ALTURA+4)
        self.mudou.emit()

    def marcar(self, linhas):
        m = self.model()
        m.marcas = {n for n in linhas if not m.itens[n].get("protegido")}
        self.viewport().update()
        self.mudou.emit()

    def alternar(self, n):
        self.marcar(self.model().marcas ^ {n})

    def marcados(self):
        m = self.model()
        return [m.itens[n] for n in sorted(m.marcas)]

    def keyPressEvent(self, e):
        i = self.currentIndex()
        if i.isValid() and e.key() == Qt.Key_Space and self.marcavel:
            self.alternar(i.row())
        elif i.isValid() and e.key() in (Qt.Key_Return, Qt.Key_Enter):
            self.abrir.emit(self.model().itens[i.row()])
        else:
            super().keyPressEvent(e)


# ---------- apagar ----------
class Confirmar(JanelaHalo):
    """Mostra o que vai sair antes de sair. `modo` recebe "lixeira" ou "vez"."""
    escolhido = Signal(str)

    def __init__(self, pai, itens, acao, frase=""):
        super().__init__(pai, "Harkness", 480)
        self.setAttribute(Qt.WA_DeleteOnClose)
        total = sum(i["bytes"] for i in itens)
        titulo = {"apagar": "Apagar", "limpar": "Limpar", "esvaziar": "Esvaziar"}[acao]
        n = quantos(len(itens), "item", "itens")
        self.v.addWidget(rotulo(f"{titulo} {n}, {tamanho(total)}?" if acao != "esvaziar" else f"Esvaziar a Lixeira, {tamanho(total)}?", "h2", True))
        for i in itens[:5]:
            linha = QHBoxLayout()
            nome = rotulo(QFontMetricsF(fonte(13)).elidedText(i["nome"], Qt.ElideMiddle, 290), "texto")
            nome.setToolTip(i.get("caminho", i["nome"]))
            linha.addWidget(nome, 1)
            linha.addWidget(rotulo(tamanho(i["bytes"])))
            self.v.addLayout(linha)
            if i.get("caminho"):
                onde = rotulo(QFontMetricsF(fonte(12)).elidedText(i["caminho"], Qt.ElideMiddle, 400), "pequeno")
                onde.setToolTip(i["caminho"])
                self.v.addWidget(onde)
        if len(itens) > 5:
            self.v.addWidget(rotulo(f"e mais {len(itens)-5}"))
        if any(i.get("programa") for i in itens):
            self.v.addWidget(rotulo("Parte disto pertence a um programa. Ele pode perder ajustes ou parar de abrir.", "texto", True))
        if frase:
            self.v.addWidget(rotulo(frase, "meta", True))
        if acao == "apagar":
            self.v.addWidget(rotulo("Na Lixeira dá para recuperar, mas o espaço só volta quando ela for esvaziada. "
                                    "Apagar de vez libera na hora e não tem volta.", "meta", True))
        elif acao == "esvaziar":
            self.v.addWidget(rotulo("Vale para a Lixeira de todos os discos. Não dá para recuperar depois.", "meta", True))
        else:
            self.v.addWidget(rotulo("O que estiver em uso fica. Não dá para recuperar depois.", "meta", True))
        self.v.addSpacing(6)
        h = QHBoxLayout()
        h.addStretch()
        h.addWidget(botao("Cancelar", "btn", self.reject))
        self.vez = botao({"apagar": "Apagar de vez", "limpar": "Limpar agora", "esvaziar": "Esvaziar"}[acao], "perigo", lambda: self._escolher("vez"))
        h.addWidget(self.vez)
        self.lixeira = None
        if acao == "apagar":
            self.lixeira = botao("Mover para a Lixeira", "primario", lambda: self._escolher("lixeira"))
            h.addWidget(self.lixeira)
        self.v.addLayout(h)

    def texto(self):
        return " ".join(l.text() for l in self.findChildren(QLabel))

    def _escolher(self, modo):
        self.escolhido.emit(modo)
        self.accept()


class Acoes(QWidget):
    """Barra de uma lista: o que está marcado e o que dá para fazer."""

    def __init__(self, pagina, lista):
        super().__init__()
        transparente(self)
        self.pagina, self.lista = pagina, lista
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        self.texto = rotulo("", "meta")
        h.addWidget(self.texto, 1)
        self.local = botao("Mostrar na pasta", "btn", lambda: pagina.mostrar(lista.marcados()[0]))
        self.mover = botao("Mover para…", "btn", lambda: pagina.mover(lista.marcados()))
        self.apagar = botao("Apagar…", "perigo", lambda: pagina.apagar(lista.marcados()))
        for b in (self.local, self.mover, self.apagar):
            h.addWidget(b)
        lista.mudou.connect(self.atualizar)
        lista.customContextMenuRequested.connect(self._menu)
        self.atualizar()

    def atualizar(self):
        m = self.lista.marcados()
        self.texto.setText(f"{quantos(len(m), 'item marcado', 'itens marcados')}, {tamanho(sum(i['bytes'] for i in m))}" if m
                           else "Marque itens para mover ou apagar.")
        pode = bool(m) and self.pagina.pode_mudar()
        self.local.setEnabled(len(m) == 1)
        self.mover.setEnabled(pode)
        self.apagar.setEnabled(pode)

    def _menu(self, onde):
        i = self.lista.indexAt(onde)
        if not i.isValid():
            return
        d = self.lista.model().itens[i.row()]
        menu = QMenu(self)
        if d.get("pasta"):
            menu.addAction("Abrir aqui", lambda: self.pagina.ver_pasta(d["caminho"]))
        menu.addAction("Mostrar na pasta", lambda: self.pagina.mostrar(d))
        menu.addAction("Copiar caminho", lambda: QApplication.clipboard().setText(d["caminho"]))
        menu.addSeparator()
        pode = self.pagina.pode_mudar() and not d.get("protegido")
        menu.addAction("Mover para…", lambda: self.pagina.mover([d])).setEnabled(pode)
        menu.addAction("Apagar…", lambda: self.pagina.apagar([d])).setEnabled(pode)
        menu.exec(self.lista.viewport().mapToGlobal(onde))
        menu.deleteLater()


# ---------- página ----------
class Armazenamento(QWidget):
    def __init__(self, janela):
        super().__init__()
        transparente(self)
        self.janela, self.dialogo = janela, None
        self.dados, self.lendo, self.ocupado, self.escolhas = None, False, False, {}
        self.motor = Analisador(getattr(janela, "modo_simulado", False), self)
        self.motor.recebido.connect(self.receber)
        self.motor.caiu.connect(self.caiu)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(16)
        self.disco = QComboBox()
        self.disco.setAccessibleName("Disco")
        self.disco.setMinimumWidth(96)
        for d in discos():
            self.disco.addItem(f"Disco {d[0]}", d)
        self.disco.setCurrentIndex(max(0, self.disco.findData((os.environ.get("SystemDrive") or "C:")+"\\")))
        self.b_analisar = botao("Analisar disco", "primario", self.analisar)
        v.addLayout(topo("Armazenamento", "Veja o que ocupa o disco, o que cresceu e o que pode sair.", self.disco, self.b_analisar)[0])
        self.andamento = transparente(QWidget())
        a = QVBoxLayout(self.andamento)
        a.setContentsMargins(0, 0, 0, 0)
        self.texto_andamento = rotulo("", "texto")
        self.barra = QProgressBar()
        self.barra.setRange(0, 1000)
        self.barra.setTextVisible(False)
        self.barra.setFixedHeight(6)
        a.addWidget(self.texto_andamento)
        a.addWidget(self.barra)
        v.addWidget(self.andamento)
        self.recado = rotulo("", "aviso", True)
        self.recado.hide()
        v.addWidget(self.recado)
        self.abas = Segmentado(ABAS, "resumo")
        self.abas.mudou.connect(self.abrir)
        v.addWidget(self.abas)
        self.vazio = Vazio("disco", "Nenhuma análise ainda", "A leitura leva cerca de um minuto e não altera nada no disco.")
        v.addWidget(self.vazio)
        self.telas = {}
        for nome, _ in ABAS:
            t = self.telas[nome] = transparente(QWidget())
            lay = QVBoxLayout(t)
            lay.setContentsMargins(0, 0, 0, 0)
            lay.setSpacing(16)
            getattr(self, "_montar_"+nome)(lay)
            v.addWidget(t)
        v.addStretch()
        self.aba = "resumo"
        self._visibilidade()

    # ---------- montagem ----------
    def _montar_resumo(self, v):
        uso = Painel("Uso do disco")
        self.figuras = {n: Figura(t) for n, t in (("livre", "Livre"), ("usado", "Usado"), ("limpar", "Dá para limpar"), ("novo", "Criado em 7 dias"))}
        h = QHBoxLayout()
        for f in self.figuras.values():
            h.addWidget(f, 1)
        uso.lay.addLayout(h)
        self.fatias = uso.add(Fatias())
        self.legenda = QGridLayout()
        self.legenda.setHorizontalSpacing(22)
        self.legenda.setVerticalSpacing(8)
        uso.lay.addLayout(self.legenda)
        self.leitura = uso.add(rotulo("", "pequeno", True))
        v.addWidget(uso)
        dias = Painel("Criado por dia")
        dias.add(rotulo("Arquivos que ainda estão no disco, pelo dia em que foram criados. Clique num dia para ver quais são.", "meta", True))
        self.colunas = dias.add(Colunas())
        self.colunas.escolhido.connect(lambda d: self.ver_arquivos(dia=d))
        v.addWidget(dias)
        self.p_mudou = Painel("O que mudou")
        self.texto_mudou = self.p_mudou.add(rotulo("", "meta", True))
        self.lista_mudou = self.p_mudou.add(Lista(diferenca=True))
        self.lista_mudou.abrir.connect(self._abrir_item)
        v.addWidget(self.p_mudou)
        maiores = Painel("O que mais ocupa")
        self.lista_maiores = maiores.add(Lista())
        self.lista_maiores.abrir.connect(self._abrir_item)
        maiores.add(rotulo("Clique duplo abre a pasta.", "pequeno"))
        v.addWidget(maiores)

    def _montar_pastas(self, v):
        p = Painel()
        self.trilha = QHBoxLayout()
        self.trilha.setSpacing(2)
        p.lay.addLayout(self.trilha)
        self.mapa = p.add(Mapa())
        self.mapa.escolhido.connect(self._abrir_item)
        v.addWidget(p)
        p = Painel()
        self.lista_pastas = Lista(marcavel=True)
        self.acoes_pastas = p.add(Acoes(self, self.lista_pastas))
        p.add(self.lista_pastas)
        self.sobra = p.add(rotulo("", "pequeno"))
        self.lista_pastas.abrir.connect(self._abrir_item)
        v.addWidget(p)

    def _montar_arquivos(self, v):
        p = Painel("Tipos de arquivo")
        self.barras = p.add(Barras())
        self.barras.escolhido.connect(lambda t: self.ver_arquivos(tipo=t))
        v.addWidget(p)
        p = Painel()
        h = QHBoxLayout()
        self.titulo_arquivos = rotulo("Maiores arquivos", "h2")
        h.addWidget(self.titulo_arquivos, 1)
        self.b_todos = botao("Mostrar todos", "ficha", lambda: self.ver_arquivos())
        h.addWidget(self.b_todos)
        p.lay.addLayout(h)
        self.lista_arquivos = Lista(marcavel=True)
        self.acoes_arquivos = p.add(Acoes(self, self.lista_arquivos))
        p.add(self.lista_arquivos)
        self.sem_arquivos = p.add(rotulo("Nenhum arquivo com 1 MB ou mais aqui.", "meta"))
        self.lista_arquivos.abrir.connect(self._abrir_item)
        v.addWidget(p)

    def _montar_apps(self, v):
        p = Painel("Programas instalados")
        p.add(rotulo("Só os deste disco. Os marcados com “estimado” usam o tamanho informado pelo próprio programa.", "meta", True))
        self.lista_apps = p.add(Lista())
        self.lista_apps.abrir.connect(lambda d: d.get("caminho") and self.ver_pasta(d["caminho"]))
        p.lay.addWidget(botao("Desinstalar pelo Windows", "btn", lambda: os.startfile("ms-settings:appsfeatures")), 0, Qt.AlignLeft)
        v.addWidget(p)

    def _montar_limpeza(self, v):
        p = Painel("Pode limpar")
        p.add(rotulo("Os programas refazem estes arquivos quando precisam.", "meta", True))
        self.itens_limpeza = QVBoxLayout()
        self.itens_limpeza.setSpacing(10)
        p.lay.addLayout(self.itens_limpeza)
        h = QHBoxLayout()
        self.b_limpar = botao("Limpar", "primario", self.limpar)
        self.b_lixeira = botao("Esvaziar Lixeira", "btn", self.esvaziar)
        h.addWidget(self.b_limpar)
        h.addWidget(self.b_lixeira)
        h.addStretch()
        p.lay.addLayout(h)
        v.addWidget(p)
        p = Painel("Confira antes de apagar")
        p.add(rotulo("Downloads esquecidos e restos de programas removidos. Podem ser lixo, mas só você sabe dizer.", "meta", True))
        self.lista_conferir = Lista(marcavel=True)
        self.acoes_conferir = p.add(Acoes(self, self.lista_conferir))
        p.add(self.lista_conferir)
        self.sem_conferir = p.add(rotulo("Nada suspeito neste disco.", "meta"))
        self.lista_conferir.abrir.connect(self._abrir_item)
        v.addWidget(p)
        self.p_memoria = Painel("Memória do Windows")
        self.texto_memoria = self.p_memoria.add(rotulo("", "texto", True))
        v.addWidget(self.p_memoria)

    def _montar_ias(self, v):
        p = Painel("IAs instaladas")
        self.barras_ias = p.add(Barras(clicavel=False))
        self.sem_ias = p.add(rotulo("Nenhuma IA conhecida neste disco.", "meta"))
        self.selos = QHBoxLayout()
        p.lay.addLayout(self.selos)
        v.addWidget(p)
        p = Painel("Onde elas guardam")
        self.lista_ias = Lista(marcavel=True)
        self.acoes_ias = p.add(Acoes(self, self.lista_ias))
        p.add(self.lista_ias)
        self.lista_ias.abrir.connect(self._abrir_item)
        v.addWidget(p)

    # ---------- estado ----------
    def pode_mudar(self):
        return bool(self.dados) and not (self.dados["so_leitura"] or self.lendo or self.ocupado)

    def _visibilidade(self):
        self.abas.setVisible(bool(self.dados))
        self.vazio.setVisible(not self.dados and not self.lendo)
        self.andamento.setVisible(self.lendo or self.ocupado)
        for nome, t in self.telas.items():
            t.setVisible(bool(self.dados) and nome == self.aba)
        self.b_analisar.setText("Cancelar" if self.lendo else "Analisar de novo" if self.dados else "Analisar disco")
        self.b_analisar.setEnabled(not self.ocupado)
        self.disco.setEnabled(not self.lendo and not self.ocupado)
        for a in (self.acoes_pastas, self.acoes_arquivos, self.acoes_conferir, self.acoes_ias):
            a.atualizar()
        self._somar_limpeza()

    def avisar(self, texto, erro=False):
        self.recado.setProperty("erro", "true" if erro else "false")
        self.recado.style().unpolish(self.recado)
        self.recado.style().polish(self.recado)
        self.recado.setText(texto)
        self.recado.setVisible(bool(texto))

    def abrir(self, aba):
        self.aba = aba
        self.abas.definir(aba)
        self._visibilidade()

    def analisar(self):
        if self.lendo:
            self.motor.pedir({"cmd": "cancelar"})
            return
        self.avisar("")
        self.lendo = True
        self.barra.setValue(0)
        self.texto_andamento.setText("Começando a leitura…")
        self._visibilidade()
        self.motor.pedir({"cmd": "analisar", "raiz": self.disco.currentData()})

    def caiu(self):
        self.dados, self.lendo, self.ocupado = None, False, False
        self.avisar("A análise foi interrompida. Tente de novo.", True)
        self._visibilidade()

    def receber(self, m):
        for chave, dados in m.items():
            getattr(self, "_ao_"+chave)(dados)

    def _ao_progresso(self, d):
        self.barra.setValue(round(1000*d["parte"]))
        self.texto_andamento.setText(f"{milhar(d['arquivos'])} arquivos lidos, {tamanho(d['bytes'])}")

    def _ao_cancelado(self, _):
        self.lendo, self.dados = False, None
        self._visibilidade()

    def _ao_erro(self, texto):
        self.lendo = self.ocupado = False
        self.avisar(texto, True)
        self._visibilidade()

    def _ao_andamento(self, d):
        self.ocupado = True
        self.barra.setValue(round(1000*d["n"]/max(1, d["total"])))
        self.texto_andamento.setText(f"Item {d['n']+1} de {d['total']}…")
        self._visibilidade()

    def _ao_feito(self, d):
        self.ocupado = False
        n = d["apagados"]
        frase = {"apagar": "Nada foi apagado." if not n else quantos(n, "item apagado", "itens apagados")+".",
                 "mover": "Nada foi movido." if not n else quantos(n, "item movido", "itens movidos")+".",
                 "limpar": f"Limpeza concluída: {tamanho(d['bytes'])}.", "esvaziar": f"Lixeira esvaziada: {tamanho(d['bytes'])}."}[d["acao"]]
        if d["acao"] == "esvaziar" and not n:
            frase = ""
        if d["n_falhas"]:
            f = d["falhas"][0]
            nome = os.path.basename(f["caminho"].rstrip("\\")) or f["caminho"]
            frase += f" {quantos(d['n_falhas'], 'item ficou', 'itens ficaram')}. {nome}: {f['motivo']}"
        self.avisar(f"{frase.strip()} Livre agora: {tamanho(d['livre'])}.", erro=bool(d["n_falhas"]) and d["acao"] != "limpar")
        self._visibilidade()

    def _ao_resumo(self, d):
        primeira, self.dados, self.lendo = self.lendo or not self.dados, d, False
        novo, limpar = sum(b for _, b in d["dias"][-7:]), sum(i["bytes"] for i in d["limpeza"])
        self.figuras["livre"].definir(*tamanho(d["livre"]).split(), f"de {tamanho(d['total'])}")
        self.figuras["usado"].definir(f"{100*d['usado']/max(1, d['total']):.0f}", "%", tamanho(d["usado"]))
        self.figuras["limpar"].definir(*tamanho(limpar).split(), "caches e temporários")
        self.figuras["novo"].definir(*tamanho(novo).split(), "e ainda no disco")
        fatias = [(n, b, CORES[n]) for n, b in d["categorias"]]
        fatias += [(SEM_ACESSO, max(0, d["usado"]-d["lido"]), tema.TRACO), (LIVRE, d["livre"], tema.SOLID2)]
        self.fatias.definir(fatias)
        self._limpar_layout(self.legenda)
        for n, (nome, b, cor) in enumerate(f for f in fatias if f[1] > 0):
            caixa = QHBoxLayout()
            caixa.setSpacing(8)
            ponto = QLabel()
            ponto.setFixedSize(10, 10)
            ponto.setStyleSheet(f"background: {cor}; border-radius: 3px;")
            caixa.addWidget(ponto)
            caixa.addWidget(rotulo(nome, "texto"))
            caixa.addStretch()
            caixa.addWidget(rotulo(tamanho(b), "valor"))
            self.legenda.addLayout(caixa, n//3, n % 3)
        for c in range(3):
            self.legenda.setColumnStretch(c, 1)
        negadas = f" O Windows não deixou ler {quantos(d['negadas'], 'pasta', 'pastas')}." if d["negadas"] else ""
        self.leitura.setText(f"{milhar(d['arquivos'])} arquivos em {milhar(d['pastas'])} pastas, lidos em {d['segundos']:.0f} s.{negadas}")
        self.colunas.definir(d["dias"])
        self.lista_maiores.definir(d["principais"])
        self._mudancas(d["mudancas"])
        self.barras.definir([(t, b, quantos(n, "arquivo", "arquivos")) for t, b, n in d["tipos"][:12]])
        self.lista_apps.definir([{**a, "simbolo": "apps", "caminho": a["pasta"], "nota": "" if a["medido"] else "estimado",
                                  "detalhe": ", ".join(filter(None, (a["versao"] and "versão "+a["versao"], a["data"] and "instalado em "+"/".join(reversed(a["data"].split("-"))))))}
                                 for a in d["apps"]])
        self._limpeza(d)
        self._ias(d["ias"])
        self._visibilidade()
        if primeira:
            self.ver_pasta(d["raiz"], mostrar=False)
            self.ver_arquivos(mostrar=False)
        else:
            self.motor.pedir({"cmd": "pasta", "caminho": self.pasta_atual})
            self.motor.pedir({"cmd": "arquivos", **self.filtro})

    def _mudancas(self, m):
        self.p_mudou.setVisible(bool(m))
        if not m:
            return
        dif, desde = self.dados["livre"]-m["livre"], time.strftime("%d/%m às %H:%M", time.localtime(m["quando"]))
        self.texto_mudou.setText(f"Desde {desde}, o espaço livre {'aumentou' if dif > 0 else 'diminuiu'} {tamanho(abs(dif))}."
                                 +("" if m["itens"] else " Nenhuma pasta mudou mais de 100 MB."))
        self.lista_mudou.definir(m["itens"])
        self.lista_mudou.setVisible(bool(m["itens"]))

    def _limpeza(self, d):
        antes = {k: c.isChecked() for k, c in self.escolhas.items()}
        self._limpar_layout(self.itens_limpeza)
        self.escolhas = {}
        for i in d["limpeza"]:
            linha = QHBoxLayout()
            caixa = QCheckBox(i["nome"])
            caixa.setChecked(antes.get(i["id"], i["marcado"]))
            caixa.setToolTip("\n".join(i["caminhos"][:12]))
            caixa.toggled.connect(self._somar_limpeza)
            self.escolhas[i["id"]] = caixa
            textos = QVBoxLayout()
            textos.setSpacing(2)
            textos.addWidget(caixa)
            frase = rotulo(i["texto"], "pequeno", True)
            frase.setContentsMargins(27, 0, 0, 0)
            textos.addWidget(frase)
            linha.addLayout(textos, 1)
            linha.addWidget(rotulo(tamanho(i["bytes"]), "valor"))
            self.itens_limpeza.addLayout(linha)
        if not d["limpeza"]:
            self.itens_limpeza.addWidget(rotulo("Nada para limpar.", "texto"))
        self.lista_conferir.definir(d["conferir"])
        for w in (self.lista_conferir, self.acoes_conferir):
            w.setVisible(bool(d["conferir"]))
        self.sem_conferir.setVisible(not d["conferir"])
        memoria = {i["nome"].lower(): i["bytes"] for i in d["principais"] if i["nome"].lower() in ("hiberfil.sys", "pagefile.sys")}
        frases = []
        if "pagefile.sys" in memoria:
            frases.append(f"Memória virtual: {tamanho(memoria['pagefile.sys'])}. Cresce quando a RAM não basta, comum com IA local e jogos. "
                          "Reiniciar o computador costuma reduzir.")
        if "hiberfil.sys" in memoria:
            frases.append(f"Hibernação: {tamanho(memoria['hiberfil.sys'])}. Quem não usa pode desligar com “powercfg /h off” no Terminal como "
                          "administrador. A Inicialização rápida também desliga.")
        self.texto_memoria.setText("\n\n".join(frases))
        self.p_memoria.setVisible(bool(frases))

    def _somar_limpeza(self):
        itens = [i for i in (self.dados or {"limpeza": []})["limpeza"] if i["id"] in self.escolhas and self.escolhas[i["id"]].isChecked()]
        self.b_limpar.setText(f"Limpar {tamanho(sum(i['bytes'] for i in itens))}" if itens else "Limpar")
        self.b_limpar.setEnabled(bool(itens) and self.pode_mudar())
        lixo = self.dados["lixeira"] if self.dados else {"bytes": 0, "itens": 0}
        self.b_lixeira.setText(f"Esvaziar Lixeira ({tamanho(lixo['bytes'])})" if lixo["itens"] else "Lixeira vazia")
        self.b_lixeira.setEnabled(bool(lixo["itens"]) and self.pode_mudar())
        return itens

    def _ias(self, ias):
        self.barras_ias.definir([(i["nome"], i["bytes"], f"Modelos e dados: {tamanho(i['dados'])}") for i in ias])
        self.barras_ias.setVisible(bool(ias))
        self.sem_ias.setVisible(not ias)
        self._limpar_layout(self.selos)
        for i in ias:
            if i["aberta"]:
                self.selos.addWidget(Selo("ok", "pulso", f"{i['nome']} aberta"))
        self.selos.addStretch()
        self.lista_ias.definir(sorted(({**x, "nome": f"{i['nome']}, {'modelos e dados' if x['dados'] else 'programa'}", "simbolo": "faisca", "programa": True}
                                       for i in ias for x in i["itens"]), key=lambda x: -x["bytes"]))

    @staticmethod
    def _limpar_layout(lay):
        while lay.count():
            i = lay.takeAt(0)
            if i.layout():
                Armazenamento._limpar_layout(i.layout())
                i.layout().deleteLater()
            elif i.widget():
                i.widget().hide()
                i.widget().deleteLater()

    # ---------- pastas e arquivos ----------
    pasta_atual, filtro = "C:\\", {"tipo": None, "dia": None}

    def _abrir_item(self, d):
        if d.get("pasta"):
            self.ver_pasta(d["caminho"])
        elif d.get("caminho"):
            self.mostrar(d)

    def ver_pasta(self, caminho, mostrar=True):
        self.pasta_atual = caminho
        self.motor.pedir({"cmd": "pasta", "caminho": caminho})
        if mostrar:
            self.abrir("pastas")

    def ver_arquivos(self, tipo=None, dia=None, mostrar=True):
        self.filtro = {"tipo": tipo, "dia": dia}
        self.motor.pedir({"cmd": "arquivos", **self.filtro})
        if mostrar:
            self.abrir("arquivos")

    def _ao_pasta(self, d):
        self.pasta_atual = d["caminho"]
        self._limpar_layout(self.trilha)
        partes, base = [p for p in d["caminho"].split("\\") if p], ""
        for n, parte in enumerate(partes):
            base = base+parte+"\\"
            b = botao(parte, "chave", lambda _=False, c=base: self.ver_pasta(c if len(c) == 3 else c[:-1]))
            b.setEnabled(n < len(partes)-1)
            self.trilha.addWidget(b)
            if n < len(partes)-1:
                seta = QLabel()
                seta.setPixmap(desenho("expandir", tema.TEXT4, 12))
                self.trilha.addWidget(seta)
        self.trilha.addStretch()
        self.trilha.addWidget(rotulo(f"{tamanho(d['bytes'])} em {quantos(d['arquivos'], 'arquivo', 'arquivos')}", "meta"))
        self.mapa.definir(d["itens"])
        self.lista_pastas.definir([{**i, "detalhe": quantos(i["arquivos"], "arquivo", "arquivos") if i["pasta"] else i.get("tipo", "")} for i in d["itens"]])
        self.sobra.setText(f"Mais {milhar(d['sobra'])} itens pequenos não aparecem." if d["sobra"] else "")
        self.sobra.setVisible(bool(d["sobra"]))

    def _ao_arquivos(self, d):
        titulo = "Maiores arquivos"
        if d.get("tipo"):
            titulo += f": {d['tipo']}"
        if d.get("dia"):
            titulo += f", criados em {data(d['dia'])}"
        self.titulo_arquivos.setText(titulo)
        self.b_todos.setVisible(bool(d.get("tipo") or d.get("dia")))
        self.lista_arquivos.definir(d["itens"])
        for w in (self.lista_arquivos, self.acoes_arquivos):
            w.setVisible(bool(d["itens"]))
        self.sem_arquivos.setVisible(not d["itens"])

    # ---------- ações ----------
    def mostrar(self, d):
        """Abre o Explorador com o item marcado. Nunca executa o arquivo: o Harkness pode estar como administrador."""
        subprocess.Popen(f'explorer.exe /select,"{d["caminho"]}"')

    def _confirmar(self, itens, acao, seguir, frase=""):
        self.dialogo = Confirmar(self.window(), itens, acao, frase)
        self.dialogo.escolhido.connect(seguir)
        self.dialogo.open()

    def _mandar(self, pedido):
        self.avisar("")
        self.ocupado = True
        self.barra.setValue(0)
        self.texto_andamento.setText("Trabalhando…")
        self._visibilidade()
        self.motor.pedir(pedido)

    def apagar(self, itens):
        if itens and self.pode_mudar():
            self._confirmar(itens, "apagar", lambda modo: self._mandar({"cmd": "apagar", "caminhos": [i["caminho"] for i in itens], "modo": modo}))

    def mover(self, itens):
        if not itens or not self.pode_mudar():
            return
        destino = QFileDialog.getExistingDirectory(self.window(), f"Mover {quantos(len(itens), 'item', 'itens')} para")
        if destino:
            self._mandar({"cmd": "mover", "caminhos": [i["caminho"] for i in itens], "destino": os.path.normpath(destino)})

    def limpar(self):
        itens = self._somar_limpeza()
        if itens and self.pode_mudar():
            self._confirmar(itens, "limpar", lambda _: self._mandar({"cmd": "limpar", "itens": [i["id"] for i in itens]}))

    def esvaziar(self):
        if self.pode_mudar():
            lixo = self.dados["lixeira"]
            self._confirmar([{"nome": quantos(lixo["itens"], "item", "itens"), "bytes": lixo["bytes"]}], "esvaziar", lambda _: self._mandar({"cmd": "esvaziar"}))
