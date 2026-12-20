"""Posições físicas e rótulos do layout ativo no thread da janela."""
import ctypes as c
import sys
import re
from .remapeamento import FILAS, CODIGOS

FORMATOS = ("40%", "60%", "65%", "70%", "75%", "80% · TKL", "96%", "100%")
MIDIA = ["Anterior","Tocar / pausar","Próxima","Mudo","Volume -","Volume +"]
NOMES = {v:k for k,v in CODIGOS.items()}


def detectar(info):
    if info:
        if info.id=="25a7:fa70" or re.search(r"\b(?:gb[ -]?68|x68 he)\b",info.nome,re.I):
            return "65%"
        if re.search(r"\btkl\b",info.nome,re.I):
            return FORMATOS[5]
        for f in FORMATOS:
            if f in info.nome:
                return f
    return None


def filas(formato,idioma=0):
    compacto = [r.split() for r in FILAS]
    normal = [r[:-1] for r in compacto[:3]]+[compacto[3][:-2], "CtrlE Win AltE Espaço AltD WinD Menu CtrlD".split()]
    normal[0][0] = chr(96)
    if formato=="40%":
        return [("Esc Q W E R T Y U I O P Backspace").split(),"Tab A S D F G H J K L Enter".split(),
                "ShiftE Z X C V B N M , . ↑".split(),"CtrlE Win AltE Espaço AltD Fn ← ↓ →".split()]
    if formato=="60%":
        linhas = normal
        linhas[0][0] = "Esc"
        linhas[-1][-3] = "Fn"
    elif formato=="65%":
        linhas = compacto
    else:
        linhas = normal
        if formato=="70%":
            linhas[0][0] = "Esc"
        else:
            linhas.insert(0,["Esc"]+[f"F{i}" for i in range(1,13)]+["PrtSc","Scroll","Pause"])
        if formato in ("75%","96%"):
            linhas[-5]+= ["Del"]
            linhas[-4]+= ["Home"]
            linhas[-3]+= ["PgUp"]
            linhas[-2]+= ["↑","PgDn"]
            linhas[-1][-3:] = ["Fn","CtrlD","←","↓","→"]
            linhas[0][-3:]=["Insert","End","PrtSc"]
        else:
            linhas[-5]+= ["Insert","Home","PgUp"]
            linhas[-4]+= ["Del","End","PgDn"]
            linhas[-3]+= ["","",""]
            linhas[-2]+= ["","↑",""]
            linhas[-1]+= ["←","↓","→"]
        if formato in ("96%","100%"):
            for linha,num in zip(linhas[-5:],["Num Num/ Num* Num-","Num7 Num8 Num9 Num+","Num4 Num5 Num6 _",
                                             "Num1 Num2 Num3 NumEnter","Num0 Num. _"]):
                linha.extend("" if k=="_" else k for k in num.split())
    if idioma in (0x416,0x809,0x407,0x40c,0x40a,0xc0a):
        linhas[-2].insert(1,"ISO")
    if idioma==0x416:
        linhas[-2].insert(linhas[-2].index("ShiftD"),"ABNT")
        if "Num." in linhas[-1]:
            linhas[-1].append("Num,")
    if idioma==0x411:
        linhas[-5].insert(-1,"Yen")
        i = linhas[-1].index("Espaço")
        linhas[-1][i:i+1]=["Muhenkan","Espaço","Henkan","Kana"]
    return linhas


def ativo():
    if sys.platform!="win32":
        return 0,""
    api = c.windll.user32
    api.GetKeyboardLayout.restype = c.c_void_p
    hkl = api.GetKeyboardLayout(0) or 0
    texto = c.create_unicode_buffer(9)
    api.GetKeyboardLayoutNameW(texto)
    return hkl,texto.value


def legenda(nome,hkl,shift=False,altgr=False):
    sc = CODIGOS.get(nome,0)
    if not hkl or not (2<=sc<=13 or 16<=sc<=27 or 30<=sc<=41 or 43<=sc<=53 or sc in (86,115,125)):
        return nome
    api = c.windll.user32
    handle = c.c_void_p(hkl)
    vk = api.MapVirtualKeyExW(sc,3,handle)
    estado = (c.c_ubyte*256)()
    if shift:
        estado[16]=estado[160]=128
    if altgr:
        estado[17]=estado[18]=estado[165]=128
    saida = c.create_unicode_buffer(16)
    # Bit 2 mantém intacta a composição das teclas mortas do Windows.
    n = api.ToUnicodeEx(vk,sc,estado,saida,16,4,handle)
    texto = saida.value if n else ""
    return texto if texto.isprintable() and texto else nome
