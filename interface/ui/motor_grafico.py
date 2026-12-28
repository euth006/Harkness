"""Escolhe o motor gráfico: Vulkan quando a placa dá conta, Direct3D 11 no resto.

No Direct3D 11 o Windows recompila os efeitos do 3D a cada execução e trava a tela por uns 3 s.
A escolha vale para a janela inteira. Por isso cada tentativa fica anotada até dar certo: se o
programa cair no meio, a próxima abertura usa o Direct3D 11. Como fechar à força também parece
queda, o Vulkan ganha uma segunda chance; na segunda queda, só volta quando o driver mudar.
"""
import ctypes as c
import os
import sys

from PySide6.QtCore import QSettings

TENTANDO, RECUSADO, APROVADO = "grafico/tentando", "grafico/recusado2", "grafico/aprovado"
QUEDAS, PAUSA = "grafico/quedas", "grafico/pausa"  # Já caiu uma vez; próxima abertura no Direct3D 11.
ANTIGO = "grafico/recusado"  # Até a 2.0.1, uma queda bastava para recusar.
_cfg = None      # Onde anotar; None na simulação, que não grava nada.
_placas = ""
_abertas = set()
em_uso = False


def placas():
    """Nome e versão do driver de cada placa de vídeo, pelo registro."""
    import winreg
    raiz = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
    achadas = []
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, raiz) as k:
            for i in range(winreg.QueryInfoKey(k)[0]):
                try:
                    with winreg.OpenKey(k, winreg.EnumKey(k, i)) as s:
                        achadas.append(" ".join(str(winreg.QueryValueEx(s, n)[0]) for n in ("DriverDesc", "DriverVersion")))
                except OSError:
                    continue
    except OSError:
        pass
    return " | ".join(sorted(achadas))


class _Instancia(c.Structure):
    _fields_ = [("tipo", c.c_int), ("prox", c.c_void_p), ("flags", c.c_uint32), ("app", c.c_void_p),
                ("n_camadas", c.c_uint32), ("camadas", c.c_void_p), ("n_ext", c.c_uint32), ("ext", c.POINTER(c.c_char_p))]


class _Fila(c.Structure):
    _fields_ = [("tipo", c.c_int), ("prox", c.c_void_p), ("flags", c.c_uint32), ("familia", c.c_uint32),
                ("n", c.c_uint32), ("prioridade", c.POINTER(c.c_float))]


class _Placa(c.Structure):
    _fields_ = [("tipo", c.c_int), ("prox", c.c_void_p), ("flags", c.c_uint32), ("n_filas", c.c_uint32),
                ("filas", c.POINTER(_Fila)), ("n_camadas", c.c_uint32), ("camadas", c.c_void_p),
                ("n_ext", c.c_uint32), ("ext", c.POINTER(c.c_char_p)), ("recursos", c.c_void_p)]


def vulkan_serve():
    """Liga e desliga de verdade a primeira placa, a que o Qt usa. Recusa as emuladas por software."""
    try:
        vk = c.WinDLL("vulkan-1.dll", winmode=0x800)  # Só a da pasta do Windows.
        criar, listar, dados = vk.vkCreateInstance, vk.vkEnumeratePhysicalDevices, vk.vkGetPhysicalDeviceProperties
        ligar, desligar, fim = vk.vkCreateDevice, vk.vkDestroyDevice, vk.vkDestroyInstance
    except (OSError, AttributeError):
        return False
    listar.argtypes = [c.c_void_p, c.POINTER(c.c_uint32), c.c_void_p]
    dados.argtypes, dados.restype = [c.c_void_p, c.c_void_p], None
    ligar.argtypes = [c.c_void_p]*4
    desligar.argtypes = fim.argtypes = [c.c_void_p]*2
    desligar.restype = fim.restype = None
    inst, ext = c.c_void_p(), (c.c_char_p*2)(b"VK_KHR_surface", b"VK_KHR_win32_surface")
    if criar(c.byref(_Instancia(1, None, 0, None, 0, None, 2, ext)), None, c.byref(inst)):
        return False
    try:
        n, placa = c.c_uint32(1), (c.c_void_p*1)()
        if listar(inst, c.byref(n), placa) < 0 or not n.value:
            return False
        ficha = (c.c_uint32*512)()  # apiVersion, driverVersion, vendorID, deviceID, deviceType...
        dados(placa[0], ficha)
        if ficha[0] < (1 << 22 | 1 << 12) or ficha[4] not in (1, 2):  # Vulkan 1.1; integrada ou dedicada.
            return False
        fila = _Fila(2, None, 0, 0, 1, (c.c_float*1)(1.))
        troca, dev = (c.c_char_p*1)(b"VK_KHR_swapchain"), c.c_void_p()
        if ligar(placa[0], c.byref(_Placa(3, None, 0, 1, c.pointer(fila), 0, None, 1, troca, None)), None, c.byref(dev)):
            return False
        desligar(dev, None)
        return True
    finally:
        fim(inst, None)


def escolher(gravar=True):
    """Chamar uma vez, antes da primeira janela. Devolve True quando o Vulkan foi escolhido."""
    global _cfg, _placas, em_uso
    em_uso = False
    _abertas.clear()
    if sys.platform != "win32" or os.environ.get("QSG_RHI_BACKEND") or os.environ.get("QT_QPA_PLATFORM") == "offscreen":
        return False
    cfg = QSettings("OpenPeriferic", "OpenPeriferic")
    _cfg, _placas = cfg if gravar else None, placas()
    caiu, pausa = cfg.value(TENTANDO, ""), cfg.value(PAUSA, "")
    if gravar:
        if cfg.value(ANTIGO, ""):
            cfg.setValue(QUEDAS, cfg.value(ANTIGO))
            cfg.remove(ANTIGO)
        if caiu:
            _contar_queda(cfg, caiu)
        cfg.remove(TENTANDO)
        cfg.remove(PAUSA)
        cfg.sync()
    if _placas in (caiu, pausa, cfg.value(RECUSADO, "")):
        return False
    tentar("abertura")
    if cfg.value(APROVADO, "") != _placas:  # Conferir leva uns 0,2 s: só quando a placa ou o driver mudam.
        if not vulkan_serve():
            confirmar("abertura")
            return False
        if gravar:
            cfg.setValue(APROVADO, _placas)
    from PySide6.QtQuick import QQuickWindow, QSGRendererInterface
    QQuickWindow.setGraphicsApi(QSGRendererInterface.GraphicsApi.Vulkan)
    em_uso = True
    return True


def _contar_queda(cfg, placas):
    if cfg.value(QUEDAS, "") == placas:
        cfg.setValue(RECUSADO, placas)
        cfg.remove(QUEDAS)
    else:
        cfg.setValue(QUEDAS, placas)
    cfg.remove(APROVADO)


def tentar(etapa):
    if not em_uso and etapa != "abertura":
        return  # No Direct3D 11 não há o que vigiar.
    _abertas.add(etapa)
    if _cfg is not None:
        _cfg.setValue(TENTANDO, _placas)
        _cfg.sync()


def confirmar(etapa=None):
    """A etapa terminou bem. Sem etapa: o programa está saindo por conta própria."""
    if not _abertas:
        return
    if etapa == "3d" and etapa in _abertas and _cfg is not None:
        _cfg.remove(QUEDAS)
    _abertas.clear() if etapa is None else _abertas.discard(etapa)
    if not _abertas and _cfg is not None:
        _cfg.remove(TENTANDO)
        _cfg.sync()


def recusar():
    """O Qt avisou que a placa falhou: conta como uma queda, e a próxima abertura é no Direct3D 11."""
    _abertas.discard("3d")
    if em_uso and _cfg is not None and _cfg.value(PAUSA, "") != _placas:
        _contar_queda(_cfg, _placas)
        _cfg.setValue(PAUSA, _placas)
        _cfg.sync()
