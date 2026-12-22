"""Consultas experimentais com identidades e descritores fechados.
Referência GPL-3.0: krisgfx9/Wireless-Device-Battery-Monitor, atk_bitmouse.cpp,
autodetect.cpp, family_readers.h e darmoshark.cpp. Não tenta famílias em IDs desconhecidos.
"""
import ctypes as c
import sys
from contextlib import contextmanager
from time import monotonic
from contrato import Conexao, EstadoBateria
from . import bateria

# nome, VID/PID, família, transporte, coleção, tamanhos Windows
BIT = {"373b:1216": ("VXE R1 NK / ATK NearLink","near",False),
       "373b:124c": ("VXE R1 NK","near",True),
       "373b:1154": ("ATK Zero","zero",True),
       "373b:124f": ("ATK Zero","zero",False),
       "373b:1155": ("ATK Zero","zero",False)}
TELINK = {"248a:ff30": ("Darmoshark M3",0xff12), "248a:ff31": ("Darmoshark M3S",0xff18)}
CB = {"088d:062e": True, "089d:062f": False}
COMPX = {"3554:f58a":False,"3554:f58c":True,"3554:f505":False,"3554:f506":True,
         "373b:1085":False,"3554:f58f":True,"373b:1272":True,
         "3554:fb43":True,"3554:fb44":False,"3554:f55d":False,
         "3554:f5d5":False,"3554:f55e":True}
AJAZZ = {"363c:ed1c"}
FAMILIA = {**{pid: "bitmouse-" + b[1] for pid, b in BIT.items()}, **dict.fromkeys(TELINK, "telink"),
           **dict.fromkeys(CB, "cbmouse"), **dict.fromkeys(COMPX, "compx"), **dict.fromkeys(AJAZZ, "aj200p")}
IDS = FAMILIA.keys()
# Coleção e tamanhos dos relatórios, conferidos no Windows antes de qualquer envio.
CANAIS = {"bitmouse-near": (0xff05,1,64,64,None), "bitmouse-zero": (0xff05,1,64,64,None),
          "telink": (0x008c,1,33,33,1001), "cbmouse": (0xff02,0,33,33,None),
          "compx": (0xff02,2,17,17,None), "aj200p": (0xffa0,2,128,128,None)}


def atende(pid, familia=None):
    """A família do aplicativo vale mais que a da ficha. O Telink ainda exige um modelo conhecido."""
    familia = FAMILIA.get(pid) or familia
    if familia in CANAIS and (familia != "telink" or pid in TELINK):
        return familia


@contextmanager
def preparado(path):
    """(biblioteca HID, descritor do Windows). Não envia nada; o descritor é nulo quando não dá para ler."""
    if sys.platform!="win32":
        yield None,None
        return
    k=c.WinDLL("kernel32",use_last_error=True)
    k.CreateFileW.restype=c.c_void_p
    if isinstance(path,bytes):
        path=path.decode()
    h=c.c_void_p(k.CreateFileW(path,0,3,None,3,0,None))
    hid=c.windll.hid
    dados=c.c_void_p()
    if h.value==c.c_void_p(-1).value:
        yield hid,dados
        return
    try:
        hid.HidD_GetPreparsedData(h,c.byref(dados))
        yield hid,dados
    finally:
        if dados:
            hid.HidD_FreePreparsedData(dados)
        k.CloseHandle(h)


def descritor(path):
    with preparado(path) as (hid,dados):
        caps=(c.c_ushort*32)()
        if dados and hid.HidP_GetCaps(dados,caps)==0x110000:
            return caps[1],caps[0],caps[2],caps[3],caps[4]


def porta(pid,itens,ler=None,familia=None):
    familia=atende(pid,familia)
    if not familia:
        return None
    pg,u,entrada,saida,feat=CANAIS[familia]
    caminhos={i["path"] for i in itens if i.get("path") and i.get("usage_page")==pg
               and i.get("usage")==u and i.get("bus_type")!=2
               and (pid not in TELINK or i.get("interface_number")==1)}
    if len(caminhos)!=1:
        return None
    path=caminhos.pop()
    caps=(ler or descritor)(path)
    if caps and caps[:4]==(pg,u,entrada,saida) and (feat is None or caps[4]==feat):
        return path


def pedido_bit(cmd,zero=False,cabo=False):
    p=bytearray(64)
    p[0],p[2],p[3],p[5],p[6],p[7]=8,0x72,2,0 if zero and cabo else 1,cmd,1
    p[1]=0x7d if zero else sum(p[2:])&255
    return bytes(p)


def resposta_bit(r,cmd,zero):
    if len(r)<8 or r[:2]!=b'\x08\x72' or r[5]!=cmd or (zero and r[6]!=1):
        return None
    if r[2]==255 or (zero and r[2]!=0):
        raise OSError("Receptor recusou a leitura.")
    return r[7]


def bit(dev,cmd,zero,cabo):
    # Esvazia apenas o canal de fornecedor, nunca uma coleção de entrada do usuário.
    for _ in range(8):
        if not dev.read(64,1):
            break
    p=pedido_bit(cmd,zero,cabo)
    if dev.write(p)!=len(p):
        raise OSError("Consulta HID incompleta.")
    limite=monotonic()+.7
    while (tempo:=limite-monotonic())>0:
        r=bytes(dev.read(64,max(1,int(tempo*1000))))
        if not r:
            break
        val=resposta_bit(r,cmd,zero)
        if val is not None:
            return val
    return None


def telink(dev,op,limite):
    p=bytes([0x51,op]).ljust(1001,b'\0')
    if dev.send_feature_report(p)!=len(p):
        raise OSError("Consulta Telink incompleta.")
    while monotonic()<limite:
        r=bytes(dev.read(33,20))
        if r[:3]==b'\x54\xe4\x02':
            return None
        r=bytes(dev.get_feature_report(0x51,1001))
        if len(r)>=12 and r[:2]==bytes([0x51,op]):
            return r


def sc580_resposta(r,estado):
    # HIDAPI omite o byte zero em relatórios sem ID.
    if len(r)==33 and r[0]==0:
        r=r[1:]
    if len(r)!=32 or r[0]!=0x30:
        return False
    if r[1]==2:
        estado.online=False
        return True
    if r[1] or r[31]!=sum(r[4:31])&255 or r[4:8]!=b"M137":
        return False
    if r[14]==0:
        estado.online=False
        return True
    if r[12] not in (0,1,2) or r[13]>100:
        return False
    if r[12]==1:
        # A leitura 100 recebida durante a carga é um valor fixo do firmware.
        estado.bateria_estado=EstadoBateria.CARREGANDO
    else:
        bateria(estado,r[13],False)
    estado.fonte_bateria="AULA SC580 · CBMouse"
    if estado.bateria_percent is not None:
        estado.capacidades.add("bateria")
    return True


def sc580(dev,estado):
    p=bytes([0,0x30,0,1]).ljust(33,b"\0")
    for _ in range(8):
        if not dev.read(33,1):
            break
    if dev.write(p)!=len(p):
        raise OSError("Consulta CBMouse incompleta.")
    limite=monotonic()+.8
    while (tempo:=limite-monotonic())>0:
        r=bytes(dev.read(33,max(1,int(tempo*1000))))
        if not r:
            return
        if sc580_resposta(r,estado):
            return


def resposta_compx(r,cmd):
    return len(r)==17 and r[:2]==bytes([8,cmd]) and sum(r)&255==0x55


def compx(dev,cmd):
    p=bytearray(17)
    p[:2]=bytes([8,cmd])
    p[16]=(0x55-sum(p[:16]))&255
    for _ in range(8):
        if not dev.read(17,1):
            break
    if dev.write(p)!=len(p):
        raise OSError("Consulta Compx incompleta.")
    limite=monotonic()+.5
    while (tempo:=limite-monotonic())>0:
        r=bytes(dev.read(17,max(1,int(tempo*1000))))
        if not r:
            return
        if resposta_compx(r,cmd):
            return r


def ajazz(dev,estado):
    p=bytes([0x0b,0x13,0]).ljust(128,b"\0")
    for _ in range(8):
        if not dev.read(128,1):
            break
    if dev.write(p)!=len(p):
        raise OSError("Consulta AJAZZ incompleta.")
    limite=monotonic()+.5
    while (tempo:=limite-monotonic())>0:
        r=bytes(dev.read(128,max(1,int(tempo*1000))))
        if not r:
            return
        if len(r)>=21 and r[0] in (10,11) and r[1]==0x13 and r[2]>=18 and r[3]==0 and 1<=r[18]<=100:
            bateria(estado,r[18],r[20]!=1 and r[17]==1)
            estado.fonte_bateria="AJAZZ AJ200P · HID"
            estado.capacidades.add("bateria")
            return


def consultar(hid,info,itens,estado):
    pid=info.vid_pid
    if info.tipo!="mouse" or info.conflitos or info.conexao==Conexao.BLUETOOTH:
        return
    familia=atende(pid,info.familia)
    path=porta(pid,itens,familia=familia)
    if not path:
        return
    dev=hid.device()
    try:
        dev.open_path(path)
        if familia=="aj200p":
            ajazz(dev,estado)
            return
        if familia=="compx":
            link=compx(dev,3)
            if link is not None and link[6]==0:
                estado.online=False
                return
            r=compx(dev,4)
            if r is not None and r[6]<=100:
                bateria(estado,r[6],bool(r[7]))
                estado.bateria_mv=int.from_bytes(r[8:10],"big") or None
                estado.fonte_bateria="Compx · Kysona"
                estado.capacidades.add("bateria")
            return
        if familia=="cbmouse":
            sc580(dev,estado)
            return
        if familia.startswith("bitmouse-"):
            cabo=BIT[pid][2] if pid in BIT else info.conexao==Conexao.COM_FIO
            zero=familia=="bitmouse-zero"
            nivel=bit(dev,7,zero,cabo)
            if nivel is None or nivel>100:
                return
            carga=bit(dev,8 if zero else 15,zero,cabo) if cabo or not zero else None
            if carga is None:
                estado.bateria_percent=nivel
            else:
                bateria(estado,nivel,carga==(2 if zero else 1))
            estado.fonte_bateria="ATK BitMouse · "+familia.removeprefix("bitmouse-")
        else:
            _,mouse=TELINK[pid]
            limite=monotonic()+.95
            r=telink(dev,3,limite)
            if not r or r[3:7]!=bytes([0x8a,0x24,mouse&255,mouse>>8]) or not r[7]:
                return
            r=telink(dev,6,limite)
            if not r or r[2]!=1 or r[4:8]!=bytes([0x8a,0x24,mouse&255,mouse>>8]) or r[11]>100:
                return
            estado.bateria_percent=r[11]
            estado.fonte_bateria="Darmoshark · Telink"
        estado.capacidades.add("bateria")
    finally:
        dev.close()
