"""Teste interativo da mesma captura usada pelo painel. Não salva mídia."""
from pathlib import Path
import subprocess
import sys
from periferic.iphone import preparar

if __name__=="__main__":
    wifi="--airplay" in sys.argv
    log=Path(__file__).resolve().parents[1]/("TesteAirPlay.log" if wifi else "TesteIPhone.log")
    with log.open("w",encoding="utf8") as saida:
        def informar(msg):
            print(msg,flush=True)
            print(msg,file=saida,flush=True)
        try:
            temp,exe=preparar(not wifi)
            with temp:
                informar("Teste AirPlay · No iPhone, abra Espelhar a Tela e escolha Harkness. Feche a captura com Esc." if wifi else "Teste USB · Feche a janela de captura com Esc após conferir a imagem.")
                with subprocess.Popen([str(exe),"airplay" if wifi else "usb","0"],cwd=exe.parent,stdout=subprocess.PIPE,
                        stdin=subprocess.PIPE,encoding="utf8",errors="replace") as p:
                    try:
                        for linha in p.stdout:
                            if linha.strip():
                                informar(linha.strip())
                    finally:
                        if p.poll() is None:
                            p.stdin.close()
                informar("Fim da captura · código "+str(p.returncode))
        except OSError as erro:
            informar(str(erro))
