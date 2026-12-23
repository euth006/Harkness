"""Remapeamento por posição física no Windows, sem gravar no dispositivo."""
import ctypes as c
import sys


FILAS = [
    "Esc 1 2 3 4 5 6 7 8 9 0 - = Backspace Del",
    "Tab Q W E R T Y U I O P [ ] \\ Home",
    "Caps A S D F G H J K L ; ' Enter PgUp",
    "ShiftE Z X C V B N M , . / ShiftD ↑ PgDn",
    "CtrlE Win AltE Espaço AltD Fn CtrlD ← ↓ →",
]

# Scan codes do conjunto 1. O prefixo E0 distingue as teclas estendidas.
CODIGOS = {
    **dict(zip("1234567890-=", range(2, 14))),
    **dict(zip("QWERTYUIOP[]", range(16, 28))),
    **dict(zip("ASDFGHJKL;'", range(30, 41))),
    **dict(zip("ZXCVBNM,./", range(44, 54))),
    **{f"F{i}": 58+i for i in range(1, 11)},
    "F11": 87, "F12": 88, "Esc": 1, "Backspace": 14, "Tab": 15,
    "Enter": 28, "CtrlE": 29, "\x60": 41, "ShiftE": 42, "\\": 43,
    "ShiftD": 54, "AltE": 56, "Espaço": 57, "Caps": 58,
    "CtrlD": 0xE01D, "AltD": 0xE038, "Win": 0xE05B, "Menu": 0xE05D,
    "Home": 0xE047, "↑": 0xE048, "PgUp": 0xE049, "←": 0xE04B,
    "→": 0xE04D, "End": 0xE04F, "↓": 0xE050, "PgDn": 0xE051,
    "Insert": 0xE052, "Del": 0xE053, "Mudo": 0xE020,
    "Volume −": 0xE02E, "Volume +": 0xE030, "Tocar / pausar": 0xE022,
    "WinD":0xE05C,"PrtSc":0xE037,"Scroll":70,"Num":69,"Num/":0xE035,
    "Num*":55,"Num-":74,"Num+":78,"NumEnter":0xE01C,"Num.":83,
    "ISO":86,"ABNT":115,"Num,":126,"Henkan":121,"Kana":112,"Muhenkan":123,"Yen":125,
    **dict(zip(("Num"+n for n in "7894561230"),(71,72,73,75,76,77,79,80,81,82))),
    "Anterior": 0xE010, "Próxima": 0xE019,
}


def validar(regras):
    if not isinstance(regras, dict) or any(
        a not in CODIGOS or not isinstance(b, str) or b not in CODIGOS or a == b
        for a, b in regras.items()
    ):
        raise ValueError("Perfil de teclado inválido.")
    return {CODIGOS[a]: CODIGOS[b] for a, b in regras.items()}


MOUSE = {"Direito": 2, "Central": 3, "Voltar": 4, "Avançar": 5}
ATALHOS_MOUSE = {
    "Recortar": ("CtrlE","X"), "Copiar": ("CtrlE","C"), "Colar": ("CtrlE","V"),
    "Selecionar tudo": ("CtrlE","A"), "Localizar": ("CtrlE","F"),
    "Novo": ("CtrlE","N"), "Imprimir": ("CtrlE","P"), "Salvar": ("CtrlE","S"),
    "Alternar janela": ("AltE","Tab"), "Fechar janela": ("AltE","F4"),
    "Abrir Explorador": ("Win","E"), "Mostrar área de trabalho": ("Win","D"),
    "Navegador · voltar": ("AltE","←"), "Navegador · avançar": ("AltE","→"),
}
DESTINOS = {"Desativar botão": (), **{k: tuple(CODIGOS[t] for t in teclas)
            for k,teclas in ATALHOS_MOUSE.items()}, **CODIGOS, **{"Clique " + k.lower(): -v for k,v in MOUSE.items()}}


def validar_mouse(regras, macros=None):
    destinos = {**DESTINOS, **(macros or {})}
    if not isinstance(regras, dict) or any(
        a not in MOUSE or not isinstance(b,str) or b not in destinos or destinos[b] == -MOUSE[a]
        for a,b in regras.items()
    ):
        raise ValueError("Perfil de mouse inválido.")
    return {MOUSE[a]: destinos[b] for a,b in regras.items()}


def botao_mouse(msg, dados):
    if msg in (0x204,0x205):
        return 2, msg == 0x205
    if msg in (0x207,0x208):
        return 3, msg == 0x208
    if msg in (0x20b,0x20c) and dados >> 16 in (1,2):
        return 3 + (dados >> 16), msg == 0x20c


ATALHOS_GAMER = {CODIGOS[tecla]: CODIGOS[f"F{i}"]
                 for i, tecla in enumerate("1234567890-=", 1)}


class Motor:
    def __init__(self):
        self.hook = None
        self.pressionadas = {}
        self.mapa = {}
        self.gamer = False
        self.caps = False
        self.numeros_normais = set()
        self.com_macro = set()

    def evento(self, origem, solta):
        macro = self.mapa.get(origem)
        if hasattr(macro, "acionar"):
            # Um botão já apertado antes de ativar o perfil precisa ser solto normalmente.
            if solta and origem not in self.com_macro:
                return False
            (self.com_macro.discard if solta else self.com_macro.add)(origem)
            macro.acionar(solta, self.enviar)
            return True
        if self.gamer:
            if origem == CODIGOS["Caps"]:
                self.caps = not solta
                return True
            if origem in ATALHOS_GAMER and origem not in self.pressionadas:
                if solta:
                    self.numeros_normais.discard(origem)
                    return False
                if not self.caps or origem in self.numeros_normais:
                    self.numeros_normais.add(origem)
                    return False
        if solta:
            destino = self.pressionadas.pop(origem, None)
            if destino is None:
                return False
            if destino not in self.pressionadas.values():
                self.enviar(destino, True)
            return True
        destino = ATALHOS_GAMER.get(origem) if self.gamer else self.mapa.get(origem)
        if destino is None or not self.enviar(destino, False):
            return False
        self.pressionadas[origem] = destino
        return True

    def parar(self):
        if self.hook:
            if not self.api.UnhookWindowsHookEx(self.hook):
                raise c.WinError(c.get_last_error())
            self.hook = None
        for destino in set(self.pressionadas.values()):
            self.enviar(destino, True)
        for macro in self.mapa.values():
            if hasattr(macro, "acionar"):
                macro.parar()
        self.pressionadas.clear()
        self.com_macro.clear()
        self.mapa.clear()
        self.gamer = self.caps = False
        self.numeros_normais.clear()

    def iniciar(self, regras, *, mouse=False, gamer=False, macros=None):
        if sys.platform != "win32":
            raise OSError("Recurso disponível apenas no Windows.")
        mapa = validar_mouse(regras, macros) if mouse else validar(regras)
        if gamer and (mouse or mapa):
            raise ValueError("Pause o remapeamento antes de ativar o Modo Gamer.")
        if (not mapa and not gamer) or self.hook:
            raise ValueError("Pause o perfil ou adicione uma regra.")
        from ctypes.wintypes import DWORD, WORD, LONG

        class Evento(c.Structure):
            _fields_ = [("vk", DWORD), ("scan", DWORD), ("flags", DWORD),
                        ("tempo", DWORD), ("extra", c.c_size_t)]

        class Tecla(c.Structure):
            _fields_ = [("vk", WORD), ("scan", WORD), ("flags", DWORD),
                        ("tempo", DWORD), ("extra", c.c_size_t)]

        class Mouse(c.Structure):
            _fields_ = [("x", LONG), ("y", LONG), ("dados", DWORD),
                        ("flags", DWORD), ("tempo", DWORD), ("extra", c.c_size_t)]

        class Dados(c.Union):
            _fields_ = [("tecla", Tecla), ("mouse", Mouse)]

        class Entrada(c.Structure):
            _fields_ = [("tipo", DWORD), ("dados", Dados)]

        ptr = c.c_void_p
        callback = c.WINFUNCTYPE(c.c_ssize_t, c.c_int, c.c_size_t, ptr)
        api = self.api = c.WinDLL("user32", use_last_error=True)
        api.SendInput.argtypes = [c.c_uint, c.POINTER(Entrada), c.c_int]
        api.SetWindowsHookExW.argtypes = [c.c_int, callback, ptr, DWORD]
        api.SetWindowsHookExW.restype = ptr
        api.UnhookWindowsHookEx.argtypes = [ptr]
        api.CallNextHookEx.argtypes = [ptr, c.c_int, c.c_size_t, ptr]
        api.CallNextHookEx.restype = c.c_ssize_t
        modulo = c.WinDLL("kernel32").GetModuleHandleW
        modulo.restype = ptr

        def enviar(scan, solta):
            if isinstance(scan,tuple):
                if solta or not scan:
                    return True
                # Atalho completo em uma chamada, preservando modificadores já pressionados.
                vk = {CODIGOS["CtrlE"]:0x11, CODIGOS["AltE"]:0x12, CODIGOS["Win"]:0x5b}
                codigos = [n for n in scan if n not in vk or not api.GetAsyncKeyState(vk[n]) & 0x8000]
                eventos = [Entrada(1,Dados(tecla=Tecla(0,n & 255,8 | int(n>255) | liberar)))
                           for liberar,ordem in ((0,codigos),(2,reversed(codigos))) for n in ordem]
                lote = (Entrada * len(eventos))(*eventos)
                enviados = api.SendInput(len(lote),lote,c.sizeof(Entrada))
                if enviados and enviados < len(lote):
                    for n in reversed(codigos[:min(enviados,len(lote)-enviados)]):
                        enviar(n,True)
                return bool(enviados)
            if scan < 0:
                flag = {-1:2, -2:8, -3:32, -4:128, -5:128}[scan]
                dados = max(0,-scan-3)
                entrada = Entrada(0, Dados(mouse=Mouse(0,0,dados,flag << int(solta))))
                return api.SendInput(1,c.byref(entrada),c.sizeof(entrada)) == 1
            flags = 8 | int(scan > 255) | (2 if solta else 0)
            entrada = Entrada(1, Dados(tecla=Tecla(0, scan & 255, flags)))
            return api.SendInput(1, c.byref(entrada), c.sizeof(entrada)) == 1

        @callback
        def processar(codigo, msg, endereco):
            if codigo == 0 and mouse:
                if msg in (0x204,0x205,0x207,0x208,0x20b,0x20c):
                    ev = Mouse.from_address(endereco)
                    evento = botao_mouse(msg,ev.dados)
                    if evento and not ev.flags & 1 and self.evento(*evento):
                        return 1
            elif codigo == 0:
                ev = Evento.from_address(endereco)
                # Ignora entradas sintéticas, inclusive as enviadas pelo perfil.
                if not ev.flags & 0x10 and ev.vk != 0x13:
                    scan = ev.scan | (0xE000 if ev.flags & 1 else 0)
                    if self.evento(scan, bool(ev.flags & 0x80)):
                        return 1
            return api.CallNextHookEx(None, codigo, msg, endereco)

        self.enviar = enviar
        self.callback = processar
        self.mapa = mapa
        self.gamer = gamer
        self.hook = api.SetWindowsHookExW(14 if mouse else 13, processar, modulo(None), 0)
        if not self.hook:
            self.gamer = False
            raise c.WinError(c.get_last_error())
