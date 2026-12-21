"""Resolução baseada em OpenMouse src/shared/device-images.ts (AGPL-3.0)."""
from functools import lru_cache
from pathlib import Path
import json
import re
from hashlib import sha256
import base64
from periferic import base
from periferic.dispositivos import corresponde, normalizar

from PySide6.QtCore import QObject, QStandardPaths, QUrl, Signal, QSaveFile, QIODevice
from PySide6.QtGui import QPixmap
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkRequest, QNetworkReply
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox

PASTA = Path(__file__).with_name("fotos")
REGRAS = [(re.compile(rx, re.I), nome) for rx,nome in json.loads(
    (PASTA/"openmouse.json").read_text(encoding="utf8"))]
LOCAIS = {"25a7:fa7e":"m719.webp", "373b:11cb":"n9.png"}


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
    from PySide6.QtCore import Qt
    foto = QPixmap()
    if not foto.loadFromData(bruto, "PNG" if "dados" in imagem else "SVG"):
        return QPixmap()
    return foto.scaled(512,512,Qt.KeepAspectRatio,Qt.SmoothTransformation)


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

    def identificar(self,biblioteca):
        # Receptores compartilhados podem corresponder a mais de um modelo.
        novos = {id:nomes[0] for id,nomes in biblioteca.get("encontrados",{}).items()
                 if len(nomes)==1}
        if novos != self.modelos:
            self.modelos = novos
            self.mudou.emit("")

    def pessoal(self,id,nome):
        return self.personalizadas/(chave(id,nome)+".img")

    def carregar(self,id,nome,tipo=None):
        pessoal = self.pessoal(id,nome)
        if pessoal.is_file():
            foto = QPixmap()
            if foto.load(str(pessoal)):
                return foto,False
        id = id.split("-")[0]
        cadastro = base.registro(id)
        if cadastro and cadastro.get("imagem"):
            if tipo not in (None,cadastro["tipo"]) or not corresponde(cadastro,nome):
                return QPixmap(),False
            return ilustracao(id,base.obter()["versao"]),False
        if tipo in (None, "headset") and re.search(r"\batk\s+n9\s*pro\b",nome,re.I):
            return QPixmap(str(PASTA/"n9.png")),False
        if id in LOCAIS and tipo in (None, "mouse" if id=="25a7:fa7e" else "headset"):
            local = QPixmap(str(PASTA/LOCAIS[id]))
            if not local.isNull():
                return local,id=="25a7:fa7e"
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
