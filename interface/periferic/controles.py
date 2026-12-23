"""XInput do Windows e leitura HID Sony. Referência de relatórios em hid-playstation.c."""
import ctypes as c
from math import hypot
import struct
import sys
from typing import NamedTuple
import zlib
from contrato import EstadoBateria
from . import virtuais
from .dispositivos import SONY
from .inventario import raw_input

DIRECOES = ("↑","↓","←","→")
BOTOES = DIRECOES+("Menu","Voltar","L3","R3","LB","RB","","","A","B","X","Y")
PS = ("□","×","○","△","L1","R1","L2","R2","Criar","Opções","L3","R3","PS","Touchpad","Mudo")


class Carga(NamedTuple):
    """Bateria do controle. O XInput informa só um nível, sem porcentagem."""
    percent: int | None = None
    estado: EstadoBateria = EstadoBateria.DESCONHECIDO
    nivel: str = ""

    def __str__(self):
        if self.percent is None:
            return self.nivel
        return f"{self.percent}%, " + {EstadoBateria.CARREGANDO:"carregando",
                                       EstadoBateria.CHEIA:"carga completa"}.get(self.estado,"em uso")


def carga_sony(byte,ds4):
    """O controle informa a carga em passos de 10%. Valores fora da tabela são avisos de erro."""
    nivel,situacao = byte&15,byte>>4
    if ds4:
        if situacao&1:  # Com cabo, o nível 11 é a carga completa.
            return (Carga(nivel*10,EstadoBateria.CARREGANDO) if nivel<=10 else
                    Carga(100,EstadoBateria.CHEIA) if nivel==11 else Carga())
        return Carga(min(100,nivel*10),EstadoBateria.DESCARREGANDO)
    if situacao==2:
        return Carga(100,EstadoBateria.CHEIA)
    if situacao>2 or nivel>10:
        return Carga()
    return Carga(nivel*10,EstadoBateria.CARREGANDO if situacao else EstadoBateria.DESCARREGANDO)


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
    """Controles do XInput: (nome, slot, None, driver que o criou ou vazio)."""
    api = xinput()
    ligados = [i for i in range(4) if api.XInputGetState(i,c.create_string_buffer(16))==0] if api else []
    if not ligados:
        return []
    # O XInput não liga o slot ao aparelho. Só dá para afirmar algo quando todos têm a mesma origem.
    origens = {virtuais.barramento(d["raw_path"]) for d in raw_input() if "&IG_" in d.get("raw_path","").upper()}
    driver = origens.pop() if len(origens)==1 else ""
    return [(f"Controle virtual {i+1} · {driver}" if driver else f"XInput · Controle {i+1}",i,None,driver) for i in ligados]


def listar():
    """Os controles físicos vêm primeiro: a bateria e o touchpad só existem neles."""
    itens = slots()
    try:
        import hid
        for d in hid.enumerate(0x054c,0):
            pid = d["product_id"]
            if pid in SONY and d.get("usage_page")==1 and d.get("usage")==5:
                driver = virtuais.barramento(d["path"].decode(errors="replace"))
                nome = f"Controle virtual {SONY[pid]} · {driver}" if driver else "Sony "+SONY[pid]
                itens.append((nome,pid,d["path"],driver))
    except (ImportError,OSError):
        pass
    return sorted(itens,key=lambda i:bool(i[3]))


def basico(d):
    """Relatório curto do Bluetooth: tem botões e analógicos, mas não a bateria nem o touchpad."""
    return bool(d) and d[0]==1 and len(d)!=64


def consultar(hid,itens,estado):
    """Lê a bateria do que o controle já envia sozinho. Não grava nem pede outro modo."""
    path = next((d["path"] for d in itens if d.get("path") and d.get("usage_page")==1 and d.get("usage")==5),None)
    if not path:
        raise OSError("Sem acesso à leitura do controle.")
    pid,curto = itens[0]["product_id"],False
    aparelho = hid.device()
    try:
        aparelho.open_path(path)
        for _ in range(10):
            d = bytes(aparelho.read(78,100))
            if lido := sony(pid,d):
                estado.capacidades.add("bateria")
                estado.bateria_percent,estado.bateria_estado,_ = lido[1]
                estado.fonte_bateria = "Relatório do controle Sony"
                return
            curto = curto or basico(d)
    finally:
        aparelho.close()
    if curto:
        estado.avisos.append("O controle está no modo básico do Bluetooth, sem bateria. Abra Controles e use Ler dados completos.")
    else:
        estado.online = False
        estado.avisos.append("O controle não enviou dados.")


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
    bateria = carga_sony(r[29 if ds4 else 52],ds4)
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
        self.nome,self.id,path = item[:3]
        self.contatos=[]
        self.hid = None
        self.bus = ""
        self.bateria = Carga()
        self.basico = False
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
            self.bateria = Carga(nivel=("Vazia","Baixa","Média","Cheia")[b[1]]) if b[0] in (2,3) and b[1]<4 else Carga()

    def completar(self):
        """Pede a calibração por Bluetooth. Com isso o controle passa a enviar o relatório completo até desligar."""
        self.hid.get_feature_report(5,41)

    def ler(self):
        if self.hid:
            ultimo = None
            for _ in range(32):
                bruto = self.hid.read(78)
                if not bruto:
                    break
                ultimo = sony(self.id,bytes(bruto),self.contatos) or ultimo
                self.basico = basico(bruto)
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
