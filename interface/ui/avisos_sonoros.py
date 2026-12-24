"""Sons locais de conexão, de abertura e de função aplicada. Nenhuma gravação de áudio."""
from array import array
from math import exp, pi, sin
from pathlib import Path
from time import monotonic
import wave
from PySide6.QtCore import QTemporaryDir, QUrl, QTimer


ABERTURA, APLICADO = 6, 7
ARQUIVO_ABERTURA = Path(__file__).with_name("sons")/"abertura.wav"  # tools/gerar_som_abertura.py


def sintetizar(caminho, entrada):
    notas = (740, 1109) if entrada else (1109, 740)
    _gravar(caminho, [(0, notas[0], 1), (.092, notas[1], 1)], 19200, 17, 11600)


def sintetizar_aplicado(caminho):
    """Toque curto e baixo: ouvido muitas vezes por dia, não pode competir com o de conexão."""
    _gravar(caminho, [(0, 740, .55), (.055, 1480, 1)], 13440, 24, 5600)


def _gravar(caminho, notas, amostras, queda, ganho):
    """notas: (início em segundos, frequência, força)."""
    pcm = array("h")
    for i in range(amostras):
        valor = 0
        for inicio, hz, forca in notas:
            t = i/48000 - inicio
            if t >= 0:
                valor += forca*min(1, t*150)*exp(-queda*t)*sin(2*pi*t*hz)
        pcm.append(int(ganho*valor))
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
        self.players = {}  # Um por arquivo: trocar o som de um só faria o Windows reabri-lo a cada toque.
        self.ultimo = 0.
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

    def abertura(self):
        """Som de carregamento, uma vez a cada vez que o programa abre. Voltar da bandeja não conta."""
        if self.liberado("somAbertura"):
            self.tocar(ABERTURA)

    def aplicado(self):
        """Confirma uma função aplicada. Vários ajustes seguidos soam como um."""
        agora = monotonic()
        if agora-self.ultimo < .3 or not self.liberado("somAplicado"):
            return
        self.ultimo = agora
        self.tocar(APLICADO)

    def liberado(self,opcao):
        p = self.p
        if p.j.modo_simulado or not p.opcoes[opcao].isChecked() or not p.permitido_global():
            return False
        return not (p.opcoes["transmissao"].isChecked() and transmitindo())

    def tocar(self,i):
        from PySide6.QtMultimedia import QSoundEffect
        if self.temp is None:
            self.temp = QTemporaryDir()
        arquivo = self.p.j.preferencias.arquivos[i]
        if not arquivo or not Path(arquivo).is_file():
            arquivo = ARQUIVO_ABERTURA if i==ABERTURA else None
        if arquivo is None:
            if not self.temp.isValid():
                return
            arquivo = Path(self.temp.path())/f"{i}.wav"
            if not arquivo.exists():
                sintetizar_aplicado(arquivo) if i==APLICADO else sintetizar(arquivo,i==0)
        player = self.players.get(str(arquivo))
        if player is None:
            player = self.players[str(arquivo)] = QSoundEffect(self.p)
            player.setSource(QUrl.fromLocalFile(str(arquivo)))
        player.stop()
        player.setVolume(self.p.volume.value()/100)
        player.play()
