"""Toca na saída padrão um som curto que está na memória."""


def tocar(dono, pcm, volume):
    """48 kHz, mono, 16 bits. Falso quando a saída não aceita. `dono` guarda e interrompe a reprodução anterior."""
    from PySide6.QtCore import QBuffer, QIODevice
    from PySide6.QtMultimedia import QAudioFormat, QAudioSink, QMediaDevices
    saida, formato = QMediaDevices.defaultAudioOutput(), QAudioFormat()
    formato.setSampleFormat(QAudioFormat.Int16)
    formato.setChannelCount(1)
    formato.setSampleRate(48000)
    if not saida.isFormatSupported(formato):
        return False
    if anterior := getattr(dono, "reproducao", None):
        anterior.stop()
        anterior.deleteLater()
    dono.reproducao = QAudioSink(saida, formato, dono)
    memoria = QBuffer(dono.reproducao)
    memoria.setData(bytes(pcm))
    memoria.open(QIODevice.ReadOnly)
    dono.reproducao.setVolume(volume)
    dono.reproducao.start(memoria)
    return True
