"""Sons locais de conexão. Nenhuma gravação de áudio."""
from array import array
from math import exp, pi, sin
from pathlib import Path
import wave
from PySide6.QtCore import QTemporaryDir, QUrl, QTimer


def sintetizar(caminho, entrada):
    notas = (740, 1109) if entrada else (1109, 740)
    pcm = array("h")
    for i in range(19200):
        valor = 0
        for inicio, hz in zip((0, .092), notas):
            t = i/48000 - inicio
            if t >= 0:
                valor += min(1, t*150)*exp(-17*t)*sin(2*pi*t*hz)
        pcm.append(int(11600*valor))
    with wave.open(str(caminho),"wb") as arquivo:
        arquivo.setparams((1,2,48000,0,"NONE",""))
        arquivo.writeframes(pcm.tobytes())


def transmitindo():
    import psutil
    apps = {"obs64.exe","obs32.exe","streamlabs obs.exe","tiktok live studio.exe","tiktoklive studio.exe"}
    return any((p.info["name"] or "").lower() in apps for p in psutil.process_iter(["name"]))


class Sons:
    def __init__(self,painel):
        self.p = painel
        self.rotas = None
        self.temp = None
        self.player = None
        self.timer = QTimer(painel,singleShot=True,interval=420)
        self.timer.timeout.connect(self.emitir)

    def atualizar(self,infos):
        atual = {i.id:i.conexao for i in infos}
        if self.rotas is None:
            self.rotas = atual
        self.atual = atual
        if atual==self.rotas:
            self.timer.stop()
        elif not self.timer.isActive():
            self.timer.start()

    def emitir(self):
        anterior,self.rotas = self.rotas,self.atual
        p = self.p
        if p.j.modo_simulado or not p.permitido_global():
            return
        if p.opcoes["transmissao"].isChecked() and transmitindo():
            return
        def mudou(a,b):
            return any(b.get(k)!=v and not p.cfg.value(f"avisosUI/{k}/mudo",False,type=bool)
                       for k,v in a.items())
        if mudou(self.rotas,anterior):
            if p.opcoes["somEntrada"].isChecked():
                self.tocar(0)
        elif mudou(anterior,self.rotas) and p.opcoes["somSaida"].isChecked():
            self.tocar(1)

    def tocar(self,i):
        from PySide6.QtMultimedia import QSoundEffect
        if self.player is None:
            self.temp = QTemporaryDir()
            self.player = QSoundEffect(self.p)
        arquivo = self.p.j.preferencias.arquivos[i]
        if not arquivo or not Path(arquivo).is_file():
            if not self.temp.isValid():
                return
            arquivo = Path(self.temp.path())/f"{i}.wav"
            if not arquivo.exists():
                sintetizar(arquivo,i==0)
        self.player.stop()
        self.player.setVolume(self.p.volume.value()/100)
        self.player.setSource(QUrl.fromLocalFile(str(arquivo)))
        self.player.play()
