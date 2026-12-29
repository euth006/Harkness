"""O que algumas funções usam e não é do Harkness: programas, drivers e plugins de terceiros."""
from collections import namedtuple
from functools import cache
import shutil
import winreg
from . import ia_voz, iphone, usbip

Item = namedtuple("Item", "nome site opcional", defaults=("",))
ITENS = {
    "iphonemirror": Item("iPhoneMirror", "https://github.com/RayrenSX/iPhoneMirror"),
    "apple": Item("suporte da Apple", "https://apps.microsoft.com/detail/9NP83LWLPZ9K"),
    "libusb0": Item("filtro libusb0", "https://github.com/RayrenSX/iPhoneMirror"),
    "uxplay": Item("UxPlay", "https://github.com/FDH2/UxPlay"),
    "usbip": Item("driver usbip-win2 0.9.8.1", usbip.SITE),
    "deepfilter": Item("DeepFilterNet", "https://github.com/Rikorose/DeepFilterNet", "limpeza de voz"),
    "rnnoise": Item("RNNoise", "https://github.com/xiph/rnnoise", "limpeza de voz"),
}
FUNCOES = {
    "ios-usb": ("iphonemirror", "apple", "libusb0"),
    "ios-padrao": ("iphonemirror",),
    "ios-uxplay": ("iphonemirror",),
    "ios-externo": ("uxplay",),
    "microfone": ("usbip", "deepfilter", "rnnoise"),
}


@cache
def no_caminho(programa):
    """Procurar no PATH inteiro leva quase 0,1 s."""
    return shutil.which(programa) is not None


def servico_apple():
    try:
        winreg.CloseKey(winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Services\Apple Mobile Device Service"))
        return True
    except OSError:
        return False


def presente(chave):
    """Consulta só arquivos e registro, sem falar com nenhum aparelho."""
    if chave == "iphonemirror":
        return iphone.CORE.is_file()
    if chave == "apple":
        return servico_apple()
    if chave == "libusb0":
        return iphone.filtro_instalado()
    if chave == "uxplay":
        return no_caminho("uxplay.exe")
    if chave == "usbip":
        return usbip.programa() is not None
    return bool(ia_voz.presente(chave))


def aviso(funcao):
    """Texto com links para a tela, ou vazio quando a função não depende de ninguém de fora."""
    itens = FUNCOES.get(funcao)
    if not itens:
        return ""
    partes = []
    for chave in itens:
        item, tem = ITENS[chave], presente(chave)
        estado = "instalado" if tem else f"opcional, {item.opcional}" if item.opcional else "falta"
        partes.append(f'<a style="color:#e6e7ee" href="{item.site}">{item.nome}</a> ({estado})')
    return ("Esta função depende de itens de terceiros, que não são do Harkness: " + ", ".join(partes)
            + ". Se um deles for removido ou atualizado, ela pode parar de funcionar.")
