"""ATK N9 Pro, leitura SoundMai via USB serial 9600 8N1."""
import ctypes as c
import re
from . import bateria
from ..conexoes import recipiente, caminho

CONSULTA = bytes([2, 0, 3]).ljust(64, b"\0")
STATUS = bytes([2,0,4]).ljust(64,b"\0")


def localizar(itens):
    import winreg
    ids = {d.get("container_id") or recipiente(caminho(d)) for d in itens}
    ids.discard("")
    if len(ids) != 1:
        return None
    pid = itens[0]["product_id"]
    interface = {0x11cb: 5, 0x11ca: 4}.get(pid)
    if interface is None or itens[0]["vendor_id"] != 0x373b:
        return None
    chave = rf"SYSTEM\CurrentControlSet\Enum\USB\VID_373B&PID_{pid:04X}&MI_{interface:02}"
    portas = set()
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, chave) as raiz:
        for i in range(winreg.QueryInfoKey(raiz)[0]):
            with winreg.OpenKey(raiz, winreg.EnumKey(raiz,i)) as dispositivo:
                try:
                    if winreg.QueryValueEx(dispositivo,"ContainerID")[0].lower() not in ids:
                        continue
                    with winreg.OpenKey(dispositivo, "Device Parameters") as parametros:
                        nome = winreg.QueryValueEx(parametros, "PortName")[0]
                    if re.fullmatch(r"COM[1-9]\d*", nome):
                        portas.add(nome)
                except FileNotFoundError:
                    continue
    return portas.pop() if len(portas)==1 else None


def decodificar(p):
    if len(p) < 5 or not 4 <= p[0] <= 63 or len(p) <= p[0] or p[1:3] != b"\x00\x03":
        raise ValueError("Resposta de bateria N9 Pro inválida.")
    nivel = p[4] & 127
    if nivel > 100:
        raise ValueError("Nível fora do intervalo.")
    return nivel, bool(p[4] & 128)


def consultar(porta, estado):
    api = c.WinDLL("kernel32", use_last_error=True)
    api.CreateFileW.restype = c.c_void_p
    h = c.c_void_p(api.CreateFileW("\\\\.\\" + porta, 0xc0000000, 0, None, 3, 0, None))
    if h.value == c.c_void_p(-1).value:
        raise c.WinError(c.get_last_error())
    def exigir(ok):
        if not ok:
            raise c.WinError(c.get_last_error())
    try:
        # DCB do Win32. BuildCommDCBW preenche os campos de comunicação.
        dcb = (c.c_uint32 * 7)()
        dcb[0] = c.sizeof(dcb)
        exigir(api.GetCommState(h, dcb))
        exigir(api.BuildCommDCBW("baud=9600 parity=n data=8 stop=1 octs=off odsr=off xon=off", dcb))
        exigir(api.SetCommState(h, dcb))
        exigir(api.SetCommTimeouts(h, (c.c_uint32*5)(100,0,1500,0,500)))
        n = c.c_uint32()
        def comando(p, repetir=True):
            api.PurgeComm(h,0x0C)
            exigir(api.WriteFile(h,p,len(p),c.byref(n),None))
            if n.value!=len(p):
                raise OSError("Consulta serial incompleta.")
            buf=c.create_string_buffer(64)
            exigir(api.ReadFile(h,buf,64,c.byref(n),None))
            r=buf.raw[:n.value]
            if len(r)<5 or not 4<=r[0]<=63 or len(r)<=r[0] or r[1:3]!=p[1:3]:
                if repetir:  # Depois de uma pausa, a primeira resposta pode ser de outra consulta.
                    return comando(p, False)
                raise ValueError("Resposta serial não corresponde à consulta.")
            return r
        status=comando(STATUS)
        if status[4]!=1:
            estado.online=False
            estado.bateria_percent=None
            estado.capacidades.discard("bateria")
            estado.avisos.append("N9 Pro sem enlace com o receptor.")
            return
        bateria(estado,*decodificar(comando(CONSULTA)))
        estado.fonte_bateria="ATK N9 Pro · SoundMai serial"
        estado.capacidades.add("bateria")
    finally:
        api.CloseHandle(h)
