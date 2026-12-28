"""Resolução baseada em OpenMouse src/shared/device-images.ts (AGPL-3.0)."""
from functools import lru_cache
from pathlib import Path
import json
import re
from hashlib import sha256
import base64
from xml.etree import ElementTree
from periferic import base
from periferic.dispositivos import corresponde, normalizar

from PySide6.QtCore import QObject, QStandardPaths, Qt, QUrl, Signal, QSaveFile, QIODevice
from PySide6.QtGui import QPainter, QPixmap, QRegion
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkRequest, QNetworkReply
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox

PASTA = Path(__file__).with_name("fotos")
REGRAS = [(re.compile(rx, re.I), nome) for rx,nome in json.loads(
    (PASTA/"openmouse.json").read_text(encoding="utf8"))]
MARGEM_REALISTA = 42  # Folga transparente que tools/realista.py deixa em volta do mouse.
LOCAIS = {"25a7:fa7e":"m719.webp", "373b:11cb":"n9.png"}


def sem_legendas(svg):
    """O Piper liga cada botão a um texto por linhas que aqui não têm uso."""
    raiz = ElementTree.fromstring(svg)
    for pai in list(raiz.iter()):
        for filho in list(pai):
            if re.fullmatch(r"(?:button|led)\d+-(?:path|leader)", filho.get("id") or ""):
                pai.remove(filho)
    return ElementTree.tostring(raiz)


def desenhar(svg):
    render = QSvgRenderer(svg)
    if not render.isValid():
        return QPixmap()
    # A folga evita perder nitidez quando a margem é cortada.
    tela = QPixmap(render.defaultSize().scaled(1024,1024,Qt.KeepAspectRatio))
    tela.fill(Qt.transparent)
    with QPainter(tela) as p:
        render.render(p)
    return tela


@lru_cache(maxsize=64)
def ilustracao(id, versao):
    registro = base.registro(id)
    imagem = registro and registro["imagem"]
    if not imagem:
        return QPixmap()
    try:
        bruto = (base64.b64decode(imagem["dados"], validate=True) if "dados" in imagem
                 else (PASTA/"database"/imagem["arquivo"]).read_bytes())
    except (OSError, ValueError):
        return QPixmap()
    if sha256(bruto).hexdigest() != imagem["sha256"]:
        return QPixmap()
    formato = "PNG" if "dados" in imagem else Path(imagem["arquivo"]).suffix[1:].upper()
    if formato == "SVG":
        foto = desenhar(sem_legendas(bruto) if imagem["origem"].startswith("piper:") else bruto)
    else:
        foto = QPixmap()
        foto.loadFromData(bruto, formato)
        if max(foto.width(), foto.height()) <= 512:
            return foto
    if foto.isNull():
        return foto
    if foto.hasAlphaChannel():
        foto = foto.copy(QRegion(foto.mask()).boundingRect())
    return foto.scaled(512,512,Qt.KeepAspectRatio,Qt.SmoothTransformation)


@lru_cache(maxsize=16)
def realista(arquivo):
    """Versão realista, sem fundo, do desenho próprio com este nome. Vazia se não houver."""
    return QPixmap(str(PASTA/"realistas"/arquivo.removeprefix("harkness-").replace(".svg",".webp")))


@lru_cache(maxsize=16)
def _foto_do_3d(caminho):
    return QPixmap(caminho)


def candidatos(nome):
    nome = nome.strip()
    arquivos = []
    for rx,arquivo in REGRAS:
        if rx.search(nome):
            if not arquivo.startswith("unknown-"):
                arquivos.append(arquivo)
            break
    # Não consultar nomes de dispositivos personalizados ou números de série.
    return arquivos


def chave(id,nome):
    return sha256((id+"|"+nome.strip().casefold()).encode()).hexdigest()[:24]


def salvar(destino,dados):
    destino.parent.mkdir(parents=True,exist_ok=True)
    arquivo = QSaveFile(str(destino))
    if not arquivo.open(QIODevice.WriteOnly) or arquivo.write(dados)!=len(dados) or not arquivo.commit():
        raise OSError("Não foi possível salvar a foto.")


class Fotos(QObject):
    mudou = Signal(str)

    def __init__(self):
        super().__init__(QApplication.instance())
        self.rede = QNetworkAccessManager(self)
        self.cache = Path(QStandardPaths.writableLocation(QStandardPaths.CacheLocation))/"OpenPeriferic"/"fotos"
        self.personalizadas = Path(QStandardPaths.writableLocation(QStandardPaths.AppLocalDataLocation))/"OpenPeriferic"/"fotos"
        self.pendentes = set()
        self.falhas = set()
        self.modelos = {}
        self.perfis = {}
        self.miniaturas = {}

    def definir_perfis(self, perfis):
        if perfis == self.perfis:
            return
        self.perfis = perfis
        self.miniaturas.clear()
        for uid, ficha in perfis.items():
            if ficha.foto:
                pix = QPixmap()
                if pix.loadFromData(ficha.foto, "PNG"):
                    self.miniaturas[uid] = pix.scaled(512, 512, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.mudou.emit("")

    def identificar(self,biblioteca):
        # Receptores compartilhados podem corresponder a mais de um modelo.
        novos = {id:nomes[0] for id,nomes in biblioteca.get("encontrados",{}).items()
                 if len(nomes)==1}
        if novos != self.modelos:
            self.modelos = novos
            self.mudou.emit("")

    def pessoal(self,id,nome):
        return self.personalizadas/(chave(id,nome)+".img")

    def versao(self,id,nome,qual):
        """Imagem "realista" ou "ilustrado" do mouse. Vazia se não existir ou se o cadastro for de outro modelo."""
        pid = id.split("-")[0]
        cadastro, ficha = base.registro(pid), self.perfis.get(id)
        # O receptor do M719 é de um fabricante de chips: o nome no Windows não ajuda, mas a ficha sim.
        certo = cadastro and cadastro["tipo"]=="mouse" and cadastro.get("imagem") and (
            corresponde(cadastro,nome) or pid in LOCAIS and (not ficha or "M719" in ficha.modelo.upper()))
        if not certo:
            return QPixmap()
        if qual=="realista" and pid in LOCAIS:
            return QPixmap(str(PASTA/LOCAIS[pid]))  # O M719 fica com a imagem que sempre teve.
        return realista(cadastro["imagem"]["arquivo"]) if qual=="realista" else ilustracao(pid,base.obter()["versao"])

    def parada(self,id,nome,pedida=False):
        """Imagem do modelo 3D, para os ícones de quem tem 3D. Vazia se ele não tem ou se a pessoa preferiu o 2D."""
        from . import mouse3d
        arquivo = mouse3d.imagem_parada(id)
        if not arquivo or self.pessoal(id,nome).is_file():
            return QPixmap()
        if mouse3d.falhou(id) and mouse3d.no_lugar!="parada" or mouse3d.m719(id) and not pedida:
            return QPixmap()  # O ícone do M719 é a imagem que ele sempre teve.
        return _foto_do_3d(str(arquivo))

    def carregar(self,id,nome,tipo=None):
        pessoal = self.pessoal(id,nome)
        if pessoal.is_file():
            foto = QPixmap()
            if foto.load(str(pessoal)):
                return foto,False
        # A imagem local vem antes do desenho da ficha, porque os botões numerados são alinhados a ela.
        completo, id = id, id.split("-")[0]
        if tipo in (None, "headset") and re.search(r"\batk\s+n9\s*pro\b",nome,re.I):
            return QPixmap(str(PASTA/"n9.png")),False
        if id in LOCAIS and tipo in (None, "mouse" if id=="25a7:fa7e" else "headset"):
            local = QPixmap(str(PASTA/LOCAIS[id]))
            if not local.isNull():
                return local,id=="25a7:fa7e"
        if completo in self.miniaturas:
            return self.miniaturas[completo],False
        cadastro = base.registro(id)
        if cadastro and cadastro.get("imagem"):
            if tipo not in (None,cadastro["tipo"]) or not corresponde(cadastro,nome):
                return QPixmap(),False
            return ilustracao(id,base.obter()["versao"]),False
        if id and nome and tipo in (None, "mouse"):
            modelo = nome.strip()
            if modelo.casefold() in ("mouse","usb mouse","hid mouse",""):
                modelo = self.modelos.get(id,"")
            for arquivo in candidatos(modelo):
                stem = normalizar(Path(arquivo).stem)
                if normalizar(modelo) not in (stem,normalizar(Path(arquivo).stem.partition("-")[2])):
                    continue
                caminho = self.cache/arquivo
                if caminho.is_file():
                    foto = QPixmap(str(caminho))
                    if not foto.isNull():
                        return foto,False
                if arquivo not in self.falhas:
                    self.buscar(arquivo)
                    break
        return QPixmap(),False

    def buscar(self,arquivo):
        if arquivo in self.pendentes or not re.fullmatch(r"[\w.-]+\.(png|webp|jpg)",arquivo):
            return
        self.pendentes.add(arquivo)
        pedido = QNetworkRequest(QUrl("https://img.openmouse.app/"+arquivo))
        pedido.setTransferTimeout(6000)
        resposta = self.rede.get(pedido)
        resposta.downloadProgress.connect(lambda tamanho,total: resposta.abort()
                                          if max(tamanho,total)>8_000_000 else None)
        def concluir():
            self.pendentes.discard(arquivo)
            dados = resposta.readAll()
            resposta.deleteLater()
            try:
                if (resposta.error()!=QNetworkReply.NetworkError.NoError or
                        len(dados)>8_000_000 or not QPixmap().loadFromData(dados)):
                    self.falhas.add(arquivo)
                else:
                    salvar(self.cache/arquivo,dados)
            except OSError:
                self.falhas.add(arquivo)
            self.mudou.emit("")
        resposta.finished.connect(concluir)

    def escolher(self,pai,id,nome):
        caminho,_ = QFileDialog.getOpenFileName(pai,"Foto do periférico","","Imagens (*.png *.webp *.jpg *.jpeg)")
        if caminho:
            try:
                dados = Path(caminho).read_bytes()
                if not QPixmap().loadFromData(dados):
                    raise OSError("Imagem inválida.")
                salvar(self.pessoal(id,nome),dados)
                self.mudou.emit(id)
            except OSError as erro:
                QMessageBox.warning(pai,"Foto do periférico",str(erro))

    def restaurar(self,id,nome):
        self.pessoal(id,nome).unlink(missing_ok=True)
        self.mudou.emit(id)


@lru_cache(maxsize=1)
def fotos():
    return Fotos()
