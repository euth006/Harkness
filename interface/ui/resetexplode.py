"""Monitor local e diagnósticos do Windows. Sem serviços ou drivers instalados."""
from collections import deque
from datetime import datetime
import json
import os
from pathlib import Path
import subprocess
import time
from threading import Event
import psutil
from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import (QWidget,QVBoxLayout,QHBoxLayout,QPushButton,
    QPlainTextEdit,QFileDialog,QComboBox,QLabel,QMessageBox)
from .widgets import Painel,rotulo,Figura

CONSULTAS = {
    "Sistema": """
        Get-CimInstance Win32_BaseBoard | Select Manufacturer,Product,Version
        Get-CimInstance Win32_BIOS | Select Manufacturer,SMBIOSBIOSVersion,ReleaseDate
        Get-CimInstance Win32_Processor | Select Name,NumberOfCores,MaxClockSpeed
        Get-CimInstance Win32_PhysicalMemory | Select DeviceLocator,Capacity,ConfiguredClockSpeed
        Get-CimInstance Win32_VideoController | Select Name,DriverVersion,VideoModeDescription
    """,
    "Discos e SMART": """
        Get-PhysicalDisk | Select FriendlyName,MediaType,HealthStatus,OperationalStatus,Size
        Get-PhysicalDisk | Get-StorageReliabilityCounter | Select DeviceId,Temperature,Wear,PowerOnHours,ReadErrorsTotal,WriteErrorsTotal
        Get-CimInstance -Namespace root/wmi -ClassName MSStorageDriver_FailurePredictStatus | Select InstanceName,PredictFailure
    """,
    "Erros e memória": """
        Get-WinEvent -FilterHashtable @{LogName='System'; ProviderName='Microsoft-Windows-WHEA-Logger','Microsoft-Windows-MemoryDiagnostics-Results','Display'} -MaxEvents 25 | Select TimeCreated,Id,Message
    """,
    "Drivers": "Get-CimInstance Win32_PnPSignedDriver | Select DeviceName,DriverProviderName,DriverVersion,IsSigned",
    "Rede": "Get-NetAdapter | Select Name,Status,LinkSpeed,InterfaceDescription; Get-NetAdapterStatistics | Select Name,ReceivedPacketErrors,OutboundPacketErrors",
    "Inicialização": "Get-CimInstance Win32_StartupCommand | Select Name,Location",
}
SENSORES = """
    Get-CimInstance -Namespace root/LibreHardwareMonitor -ClassName Sensor |
      Where-Object SensorType -in 'Temperature','Fan','Clock','Power','Load','SmallData' |
      Select Identifier,Name,SensorType,Value
    Get-CimInstance Win32_PerfFormattedData_GPUPerformanceCounters_GPUAdapterMemory | Select Name,DedicatedUsage,SharedUsage
    Get-CimInstance Win32_PerfFormattedData_GPUPerformanceCounters_GPUEngine |
      Where-Object UtilizationPercentage -gt 0 | Select Name,UtilizationPercentage
"""

def consultar(script):
    exe=Path(os.environ.get("SystemRoot","C:/Windows"))/"System32/WindowsPowerShell/v1.0/powershell.exe"
    codigo="[Console]::OutputEncoding=[Text.Encoding]::UTF8; $ErrorActionPreference='SilentlyContinue'; & { "+script+" } | Format-List | Out-String -Width 180"
    try:
        r=subprocess.run([str(exe),"-NoProfile","-NonInteractive","-Command",codigo],
            capture_output=True,timeout=18,creationflags=subprocess.CREATE_NO_WINDOW)
        return r.stdout.decode("utf8","replace").strip() or "Nenhum registro disponível ou acesso restrito."
    except (OSError,subprocess.TimeoutExpired):
        return "Consulta do Windows indisponível ou tempo esgotado."


def medir(cancelar):
    """Amostras curtas de uma thread, sem carga sustentada ou escrita em disco."""
    import math
    dados={}
    inicio=time.perf_counter()
    for i in range(20):
        if cancelar.is_set():
            return {}
        sum(math.sqrt(x) for x in range(10000))
    dados["CPU · 200 mil raízes em Python (ms)"]=round((time.perf_counter()-inicio)*1000,2)
    origem=bytearray(4*1024*1024)
    destino=bytearray(len(origem))
    inicio=time.perf_counter()
    for i in range(16):
        if cancelar.is_set():
            return {}
        destino[:]=origem
    dados["RAM · cópia em memória (MiB/s)"]=round(64/(time.perf_counter()-inicio))
    lidos=0
    inicio=time.perf_counter()
    for arquivo in Path(psutil.__file__).parent.glob("*.pyd"):
        if cancelar.is_set():
            return {}
        with arquivo.open("rb") as f:
            lidos+=len(f.read(4*1024*1024))
    if lidos:
        dados["Leitura de módulos com cache (KiB)"]=round(lidos/1024)
        dados["Tempo de leitura (ms)"]=round((time.perf_counter()-inicio)*1000,2)
    return dados


def amostra():
    from periferic.desempenho import gpu
    uso,vram=gpu()
    ram=psutil.virtual_memory()
    rede=psutil.net_io_counters()
    freq=psutil.cpu_freq()
    return dict(hora=datetime.now().isoformat(timespec="seconds"),t=time.monotonic(),
        gpu=uso,vram=vram,cpu=psutil.cpu_percent(.12),ram=ram.percent,gb=round(ram.used/2**30,1),
        mhz=round(freq.current) if freq else None,rx=rede.bytes_recv,tx=rede.bytes_sent)


class ResetExplode(QWidget):
    def __init__(self,j):
        super().__init__()
        self.j=j
        self.dados={}
        self.hist=deque(maxlen=300)
        self.ocupado=False
        self.fechado=False
        v=QVBoxLayout(self)
        v.addWidget(rotulo("ResetExplode","titulo"))
        p=Painel("Desempenho em tempo real")
        v.addWidget(p)
        h=QHBoxLayout()
        p.lay.addLayout(h)
        self.figuras=[]
        for nome in ("Processador","Memória","Recebido","Enviado"):
            fig=Figura(nome)
            self.figuras.append(fig)
            h.addWidget(fig)
        self.grafica=p.add(rotulo("GPU · aguardando leitura","valor"))
        self.grafica.setToolTip("Motor gráfico mais ocupado e memória dedicada em uso, somada entre adaptadores.")
        self.log=p.add(QPlainTextEdit(readOnly=True))
        self.log.setMaximumHeight(105)
        self.log.setMaximumBlockCount(300)
        self.overlay=QLabel("",self,Qt.Tool|Qt.WindowStaysOnTopHint|Qt.FramelessWindowHint|Qt.WindowTransparentForInput)
        self.overlay.setStyleSheet("background:#181d24;color:#f3f6fa;padding:9px;border-radius:8px")
        self.overlay.move(15,15)
        p=Painel("Diagnóstico local")
        v.addWidget(p)
        h=QHBoxLayout()
        p.lay.addLayout(h)
        self.tipo=QComboBox()
        self.tipo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.tipo.addItems([*CONSULTAS,"Sensores e GPU"])
        self.tipo.setToolTip("Escolha as informações do Windows para consultar. Campos ausentes não representam valores zero.")
        h.addWidget(self.tipo)
        self.buscar=QPushButton("Consultar",objectName="primario")
        self.buscar.setToolTip("Lê os dados disponíveis sem alterar o sistema.")
        self.buscar.clicked.connect(self.diagnostico)
        h.addWidget(self.buscar)
        for nome,fn,dica in [
            ("Exportar relatório",self.exportar,"Salva o histórico e os diagnósticos já consultados em JSON."),
            ("Sobreposição",self.exibir,"Exibe CPU e RAM sobre outras janelas e mantém a coleta ativa.")]:
            b=QPushButton(nome,objectName="btn")
            b.clicked.connect(fn)
            b.setToolTip(dica)
            h.addWidget(b)
        self.texto=p.add(QPlainTextEdit(readOnly=True))
        self.texto.setMinimumHeight(215)
        self.tipo.currentTextChanged.connect(self.exibir_dados)
        self.exibir_dados()
        p.add(rotulo("Temperaturas, potência e ventoinhas dependem de sensores publicados pelo LibreHardwareMonitor. A memória dedicada da GPU é informada em bytes. A utilização é por motor gráfico.",wrap=True))
        extras=Painel("Ferramentas")
        v.addWidget(extras)
        self.cancelar=Event()
        self.medida=extras.add(QPushButton("Teste rápido de CPU e memória",objectName="btn"))
        self.medida.setToolTip("Mede uma tarefa curta em Python e uma cópia de memória. Não é um teste de estabilidade.")
        self.medida.clicked.connect(self.benchmark)
        self.resultado=extras.add(rotulo("",wrap=True))
        self.utilitario=extras.add(QComboBox())
        self.utilitario.setToolTip("Escolha uma ferramenta do Windows. Você decide quais mudanças fazer na janela do sistema.")
        self.utilitario.addItems(["Aplicativos de inicialização","Gerenciador de dispositivos","Diagnóstico de memória","Energia e suspensão"])
        abrir=extras.add(QPushButton("Abrir ferramenta do Windows",objectName="btn"))
        abrir.setToolTip("Solicita confirmação antes de abrir o painel escolhido.")
        abrir.clicked.connect(self.abrir_utilitario)
        abrir.setEnabled(not j.modo_simulado)
        self.timer=QTimer(self,interval=2000)
        self.timer.timeout.connect(self.atualizar)

    def abrir_utilitario(self):
        from PySide6.QtGui import QDesktopServices
        from PySide6.QtCore import QUrl
        indice=self.utilitario.currentIndex()
        explicacoes=["Revise os aplicativos que iniciam com o Windows. É possível reativá-los no mesmo painel.",
            "Revise os drivers. Alterar ou remover um driver pode interromper o funcionamento do dispositivo.",
            "O diagnóstico pode solicitar reinicialização. Salve seu trabalho antes de agendar o teste.",
            "Ajuste energia e suspensão. Guarde os valores atuais para restaurá-los depois."]
        if QMessageBox.question(self,"Abrir ferramenta?",explicacoes[indice]+" Abrir agora?",
                QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:
            return
        try:
            if indice in (0,3):
                if not QDesktopServices.openUrl(QUrl("ms-settings:startupapps" if indice==0 else "ms-settings:powersleep")):
                    raise OSError("Painel indisponível")
            else:
                pasta=Path(os.environ["SystemRoot"])/"System32"
                os.startfile(str(pasta/("devmgmt.msc" if indice==1 else "mdsched.exe")))
        except OSError as erro:
            QMessageBox.warning(self,"Windows",str(erro))

    def benchmark(self):
        if self.medida.text()=="Interromper":
            self.cancelar.set()
            return
        self.cancelar.clear()
        self.medida.setText("Interromper")
        def fim(dados):
            self.medida.setText("Teste rápido de CPU e memória")
            if dados:
                self.dados["Teste rápido"]=dados
            self.resultado.setText("\n".join(f"{k} · {v}" for k,v in dados.items()) or "Teste interrompido.")
        self.j.executar(lambda:medir(self.cancelar),fim,lambda:fim({}))


    def exibir_dados(self):
        self.texto.setPlainText(self.dados.get(self.tipo.currentText(),"Clique em Consultar para ler os dados disponíveis."))

    def diagnostico(self):
        chave=self.tipo.currentText()
        self.buscar.setEnabled(False)
        self.texto.setPlainText("Consultando…")
        def fim(texto):
            self.dados[chave]=texto
            self.buscar.setEnabled(True)
            self.exibir_dados()
        self.j.executar(lambda:consultar(CONSULTAS.get(chave,SENSORES)),fim,lambda:fim("Consulta indisponível."))

    def exibir(self):
        self.overlay.setVisible(not self.overlay.isVisible())

    def showEvent(self,e):
        self.timer.start()
        self.atualizar()

    def hideEvent(self,e):
        if not self.overlay.isVisible():
            self.timer.stop()

    def atualizar(self):
        if self.ocupado or self.fechado or (self.j.isMinimized() and not self.overlay.isVisible()):
            return
        self.ocupado=True
        self.j.executar(amostra,self.mostrar,lambda:setattr(self,"ocupado",False))

    def mostrar(self,d):
        self.ocupado=False
        if self.fechado:
            return
        a,b,c,e=self.figuras
        a.definir(d["cpu"],"%",f'{d["mhz"]} MHz' if d["mhz"] else "")
        b.definir(d["ram"],"%",f'{d["gb"]} GiB')
        if self.hist:
            antes=self.hist[-1]
            for fig,k in ((c,"rx"),(e,"tx")):
                delta=(d[k]-antes[k])/(d["t"]-antes["t"])
                fig.definir(round(delta/1024,1) if delta>=0 else "—","KiB/s")
        gpu="—" if d["gpu"] is None else str(d["gpu"])+"%"
        dedicada="—" if d["vram"] is None else str(d["vram"])+" MiB"
        self.grafica.setText(f"GPU  {gpu}       VRAM  {dedicada}")
        self.hist.append(d)
        linha=f'CPU  {d["cpu"]}%     GPU  {gpu}     RAM  {d["ram"]}%'
        self.log.appendPlainText(d["hora"][11:]+"     "+linha)
        self.overlay.setText(linha)
        self.overlay.adjustSize()

    def exportar(self):
        nome,_=QFileDialog.getSaveFileName(self,"Relatório local","desempenho.json","JSON (*.json)")
        if nome:
            try:
                Path(nome).write_text(json.dumps({"amostras":list(self.hist),"diagnosticos":self.dados},ensure_ascii=False,indent=2),"utf8")
            except OSError as erro:
                QMessageBox.warning(self,"Relatório",str(erro))

    def parar(self):
        self.fechado=True
        self.cancelar.set()
        self.timer.stop()
        self.overlay.hide()
