"""Mede a abertura, as trocas de tela, a memória e o processador do Harkness em simulação. Não lê nem grava aparelhos.

Uso: python tools/medir_desempenho.py abertura|telas|repouso [vulkan|d3d11] [--perfil arquivo]
Cada chamada é um processo novo. A janela fica fora da tela, mas é desenhada de verdade.
"""
import ctypes as c
import json
import os
import sys
import time
from ctypes import wintypes as w

k = c.WinDLL("kernel32", use_last_error=True)
k.GetCurrentProcess.restype = w.HANDLE


def tempos():
    """(segundos desde a criação do processo, segundos de processador)."""
    t = [w.FILETIME() for _ in range(4)]
    k.GetProcessTimes(w.HANDLE(k.GetCurrentProcess()), *map(c.byref, t))
    n = [(x.dwHighDateTime << 32 | x.dwLowDateTime)/1e7 for x in t]
    return time.time()+11644473600-n[0], n[2]+n[3]


class _Memoria(c.Structure):
    _fields_ = [("cb", w.DWORD), ("faltas", w.DWORD)]+[(n, c.c_size_t) for n in (
        "pico", "uso", "a", "b", "d", "e", "arquivo", "pico_arquivo", "privada")]


def memoria():
    m = _Memoria(cb=c.sizeof(_Memoria))
    k.K32GetProcessMemoryInfo(w.HANDLE(k.GetCurrentProcess()), c.byref(m), m.cb)
    return round(m.privada/1e6)


marcas = {"python": tempos()[0]}
modo, motor = sys.argv[1], next((a for a in sys.argv[2:] if a in ("vulkan", "d3d11")), "vulkan")
perfil = sys.argv[sys.argv.index("--perfil")+1] if "--perfil" in sys.argv else None
os.environ["QSG_RHI_BACKEND"] = motor
INTERFACE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "interface")
sys.path.insert(0, INTERFACE)

from PySide6.QtCore import QEvent
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QApplication

from contrato import BackendSimulado
from ui import tema
from ui.janela import Janela

marcas["módulos"] = tempos()[0]
app = QApplication(["harkness"])
QFontDatabase.addApplicationFont(os.path.join(INTERFACE, "fonts", "DMSans-Variable.ttf"))
app.setFont(tema.fonte_base())
if perfil and modo == "abertura":
    import cProfile
    prof = cProfile.Profile()
    prof.enable()
janela = Janela(BackendSimulado(), True)
marcas["janela montada"] = tempos()[0]
janela.setGeometry(-4000, 60, 1390, 855)
janela.show()
app.processEvents()
marcas["primeira imagem"] = tempos()[0]


def rodar(segundos, ate=lambda: False):
    """Deixa o app viver e devolve a maior travada e o total de trabalho, em ms."""
    maior = soma = 0
    fim = time.perf_counter()+segundos
    while time.perf_counter() < fim and not ate():
        t = time.perf_counter()
        app.processEvents()
        app.sendPostedEvents(None, QEvent.DeferredDelete)  # Fora do app.exec() o Qt não apaga o que foi descartado.
        d = (time.perf_counter()-t)*1000
        maior, soma = max(maior, d), soma+d*(d > 1)
        time.sleep(.002)
    return round(maior), round(soma)


if modo == "abertura":
    travada, _ = rodar(3)
    if perfil:
        prof.disable()
        prof.dump_stats(perfil)
    print(json.dumps({"motor": motor, **{n: round(v, 2) for n, v in marcas.items()},
                      "maior travada depois (ms)": travada, "memória (MB)": memoria()}, ensure_ascii=False), flush=True)
    os._exit(0)

rodar(2.5)
M719 = "25a7:fa7e"


def disp(aba):
    return lambda: (janela.mostrar_dispositivo(M719), janela.pagina_disp.abrir(aba))


TELAS = {"Início": janela.mostrar_home, "M719 · Resumo": disp("geral"), "M719 · Desempenho": disp("desempenho"),
         "M719 · Botões": disp("botoes"), "M719 · Iluminação": disp("luz"), "M719 · Bateria": disp("bateria"),
         "M719 · Avançado": disp("avancado"), "Headset N9": lambda: janela.mostrar_dispositivo("373b:11cb"),
         "Volume e microfone": janela.abrir_som, "Mapeamentos": lambda: janela.abrir_mapa("mouse"),
         "Compatibilidade": lambda: janela.abrir_mapa("livro"), "Controles": janela.abrir_controles,
         "Jogos e apps": lambda: janela.pilha.setCurrentWidget(janela.jogos),
         "Espelhamento": lambda: janela.abrir_extra("Espelhamento"),
         "Teste de hardware": lambda: janela.pilha.setCurrentWidget(janela.teste), "Configurações": janela.mostrar_config}

if modo == "telas":
    if perfil:
        import cProfile
        prof = cProfile.Profile()
        prof.enable()
    for volta in (1, 2):
        for nome, ir in TELAS.items():
            t = time.perf_counter()
            ir()
            app.processEvents()
            primeira = round((time.perf_counter()-t)*1000)
            travada, soma = rodar(1.1)
            print(json.dumps({"volta": volta, "tela": nome, "resposta": primeira, "travada": max(primeira, travada),
                              "trabalho": primeira+soma, "memória": memoria()}, ensure_ascii=False), flush=True)
    if perfil:
        prof.disable()
        prof.dump_stats(perfil)
else:
    for nome, ir in (("Início", janela.mostrar_home), ("M719 · Resumo (3D)", disp("geral")),
                     ("Mapeamentos", lambda: janela.abrir_mapa("mouse")), ("minimizado", janela.showMinimized)):
        ir()
        rodar(2)
        cpu, t = tempos()[1], time.perf_counter()
        fim = t+6
        from PySide6.QtCore import QEventLoop, QTimer
        laco = QEventLoop()
        QTimer.singleShot(6000, laco.quit)
        laco.exec()
        print(json.dumps({"tela": nome, "processador (% de um núcleo)": round((tempos()[1]-cpu)/(time.perf_counter()-t)*100, 1),
                          "memória (MB)": memoria()}, ensure_ascii=False), flush=True)
os._exit(0)
