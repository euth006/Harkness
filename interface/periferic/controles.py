"""XInput do Windows e leitura HID Sony. Referência de relatórios em hid-playstation.c."""
import ctypes as c
from math import hypot
import struct
import sys
import zlib
from .dispositivos import SONY

DIRECOES = ("↑","↓","←","→")
BOTOES = DIRECOES+("Menu","Voltar","L3","R3","LB","RB","","","A","B","X","Y")
PS = ("□","×","○","△","L1","R1","L2","R2","Criar","Opções","L3","R3","PS","Touchpad","Mudo")


def zona(x,y,limite):
    r = hypot(x,y)
    if r<=limite or r==0:
        return 0.,0.
    fator = min(1,(r-limite)/(1-limite))/r
    return x*fator,y*fator


def xinput():
    if sys.platform!="win32":
        return None
    try:
        return c.WinDLL("xinput1_4.dll")
    except OSError:
        return None


def slots():
    itens = []
    api = xinput()
    if api:
        for i in range(4):
            if api.XInputGetState(i,c.create_string_buffer(16))==0:
                itens.append((f"XInput · Controle {i+1}",i,None))
    return itens


def listar():
    itens = slots()
    try:
        import hid
        for d in hid.enumerate(0x054c,0):
            pid = d["product_id"]
            if pid in SONY and d.get("usage_page")==1 and d.get("usage")==5:
                itens.append(("Sony "+SONY[pid],pid,d["path"]))
    except (ImportError,OSError):
        pass
    return itens


def sony(pid,d,contatos=None):
    if not d or pid not in SONY:
        return
    ds4 = pid in (0x05c4,0x09cc)
    if d[0]==1 and len(d)==64:
        bus,r = "USB",d[1:]
    elif len(d)==78 and d[0]==(17 if ds4 else 49):
        if zlib.crc32(bytes([0xa1])+d[:-4])!=int.from_bytes(d[-4:],"little"):
            return
        bus,r = "Bluetooth",d[3 if ds4 else 2:]
    else:
        return
    if contatos is not None:
        contatos.clear()
        if not ds4:
            for pos in (32,36):
                contato,lo,meio,hi=r[pos:pos+4]
                x=lo+((meio&15)<<8)
                y=(meio>>4)+(hi<<4)
                if not contato&128 and x<1920 and y<1080:
                    contatos.append((x/1919,y/1079))
    bat = r[29 if ds4 else 52]
    nivel = bat&15
    bateria = f"≈ {min(100,nivel*10+5)}%" if nivel<=10 else "Indisponível"
    if not ds4:
        if bat>>4==2:
            bateria="100%"
        elif bat>>4>2:
            bateria="Indisponível"
    i = 4 if ds4 else 7
    bits = int.from_bytes(r[i:i+3],"little")
    nomes = [k for j,k in enumerate(PS[:14] if ds4 else PS) if bits&(16<<j)]
    direcao = bits&15
    if direcao<8:
        nomes.extend(("↑","↑→","→","↓→","↓","↓←","←","↑←")[direcao])
    eixos = [max(-1,(v-128)/127) for v in r[:4]]
    eixos[1]*=-1
    eixos[3]*=-1
    return bus,bateria,nomes,eixos,r[7:9] if ds4 else r[4:6]


class Leitor:
    def __init__(self,item):
        self.nome,self.id,path = item
        self.contatos=[]
        self.hid = None
        self.bus = ""
        self.bateria = ""
        self.vibrando = self.resistindo = False
        if path is None:
            self.api = xinput()
            self.carga()
        else:
            import hid
            self.hid = hid.device()
            self.hid.open_path(path)
            self.hid.set_nonblocking(True)

    def carga(self):
        if self.hid:
            return
        b = (c.c_ubyte*2)()
        if not self.api.XInputGetBatteryInformation(self.id,0,b):
            self.bus = "Com fio" if b[0]==1 else "Sem fio" if b[0] in (2,3) else "XInput"
            self.bateria = ("Vazia","Baixa","Média","Cheia")[b[1]] if b[0] in (2,3) and b[1]<4 else ""

    def ler(self):
        if self.hid:
            ultimo = None
            for _ in range(32):
                bruto = self.hid.read(78)
                if not bruto:
                    break
                ultimo = sony(self.id,bytes(bruto),self.contatos) or ultimo
            if ultimo:
                self.bus,self.bateria = ultimo[:2]
            return ultimo
        estado = c.create_string_buffer(16)
        if self.api.XInputGetState(self.id,estado):
            raise OSError("Controle desconectado")
        _,bits,l,r,*xy = struct.unpack("<IHBBhhhh",estado.raw)
        return self.bus,self.bateria,[k for i,k in enumerate(BOTOES) if k and bits&(1<<i)], [v/32768 for v in xy],(l,r)

    def enviar_usb(self,relatorio):
        if not self.hid or self.bus!="USB" or self.id not in SONY:
            raise OSError("Comando indisponível nesta conexão.")
        if self.hid.write(bytes(relatorio))!=len(relatorio):
            raise OSError("Comando HID incompleto.")

    def vibrar(self,n):
        if not 0<=n<=100:
            raise ValueError("Intensidade inválida")
        if self.hid:
            ds4 = self.id in (0x05c4,0x09cc)
            d = bytearray(32 if ds4 else 63)
            d[0],d[1] = (5,1) if ds4 else (2,3)
            i = 4 if ds4 else 3
            d[i:i+2] = bytes([round(n*255/100)]*2)
            self.enviar_usb(d)
        else:
            v = int(n*65535/100)
            if self.api.XInputSetState(self.id,(c.c_ushort*2)(v,v)):
                raise OSError("Vibração indisponível")
        self.vibrando = n>0

    def cor(self,rgb):
        if len(rgb)!=3:
            raise ValueError("RGB inválido")
        if self.id in (0x05c4,0x09cc):
            d = bytearray(32)
            d[0],d[1],d[6:9] = 5,2,bytes(rgb)
        else:
            d = bytearray(63)
            d[0],d[2],d[45:48] = 2,4,bytes(rgb)
        self.enviar_usb(d)

    def gatilhos(self,n):
        if self.id not in (0x0ce6,0x0df2) or n not in range(5):
            raise OSError("Gatilhos incompatíveis.")
        self.enviar_usb(resistencia(n))
        self.resistindo = bool(n)

    def fechar(self):
        try:
            if self.vibrando:
                self.vibrar(0)
        finally:
            if self.hid:
                try:
                    if self.resistindo:
                        self.gatilhos(0)
                finally:
                    self.hid.close()


def resistencia(n):
    # DualSense Feedback, zonas 3–9. Referência de protocolo Nielk1, Trigger Effect Factories.
    if type(n) is not int or not 0<=n<=4:
        raise ValueError("Resistência inválida")
    d = bytearray(63)
    d[:2] = bytes([2,12])
    for inicio in (11,22):
        if n:
            bits = sum((n-1)<<(3*i) for i in range(3,10))
            struct.pack_into("<BHI",d,inicio,0x21,0x3f8,bits)
        else:
            d[inicio]=5
    return d
