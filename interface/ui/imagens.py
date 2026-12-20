"""Resolução baseada em OpenMouse src/shared/device-images.ts (AGPL-3.0)."""
from functools import lru_cache
from pathlib import Path
import json
import re
from hashlib import sha256

from PySide6.QtCore import QObject, QStandardPaths, QUrl, Signal, QSaveFile, QIODevice
from PySide6.QtGui import QPixmap
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkRequest, QNetworkReply
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox

PASTA = Path(__file__).with_name("fotos")
REGRAS = [(re.compile(rx, re.I), nome) for rx,nome in json.loads(
    (PASTA/"openmouse.json").read_text(encoding="utf8"))]
LOCAIS = {"25a7:fa7e":"m719.webp", "373b:11cb":"n9.png"}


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
        if tipo in (None, "headset") and re.search(r"\batk\s+n9\s*pro\b",nome,re.I):
            return QPixmap(str(PASTA/"n9.png")),False
        if id in LOCAIS and tipo in (None, "mouse" if id=="25a7:fa7e" else "headset"):
            local = QPixmap(str(PASTA/LOCAIS[id]))
            if not local.isNull():
                return local,id=="25a7:fa7e"
        if id and nome and tipo in (None, "mouse"):
            for arquivo in candidatos(nome) or candidatos(self.modelos.get(id,"")):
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
