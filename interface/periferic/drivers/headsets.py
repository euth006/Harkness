"""Consultas baseadas em Sapd/HeadsetControl, lib/devices/*.hpp (GPL-3.0).
Referência e licença em dispositivos_db.json e ui/fotos/database/HeadsetControl.txt.
"""
import re


from time import monotonic, sleep
from . import bateria


# As assinaturas de protocolo são fixas no aplicativo e não vêm do pacote de dados.
ARCTIS = (0xff43,0x202,5,r"\barctis\s+7(?:\s+2019)?(?:\s+edition)?\s*$")
CLOUD = (0xff90,0x303,0,r"\bcloud\s+(?:ii|2)\s+wireless\b")
ASSINATURAS = {"arctis7": ARCTIS, "cloud2": CLOUD, "ht6": (0xff90,1,None,r"\bHT6\b")}
FAMILIA = {"1038:1260": "arctis7", "1038:12ad": "arctis7",
           "03f0:0696": "cloud2", "03f0:018b": "cloud2", "3142:00c3": "ht6"}
MODELOS = {pid: ASSINATURAS[f] for pid, f in FAMILIA.items()}


def assinatura(pid, familia=None):
    return ASSINATURAS.get(FAMILIA.get(pid) or familia)


def canal(pid, itens, familia=None):
    if not assinatura(pid, familia):
        return
    pagina,uso,numero,nome = assinatura(pid, familia)
    portas = {i["path"] for i in itens if i.get("path") and
              (i.get("usage_page"),i.get("usage")) == (pagina,uso)
              and (numero is None or i.get("interface_number")==numero)
              and i.get("bus_type") != 2}
    if len(portas)==1 and any(re.search(nome,i.get("product_string") or "",re.I) for i in itens):
        return portas.pop()


def enviar(dev, pacote):
    if dev.write(pacote) != len(pacote):
        raise OSError("Consulta de bateria incompleta.")


def cloud(dev, comando):
    cab = bytes([6,255,187,comando])
    enviar(dev,cab.ljust(52,b"\0"))
    sleep(0.1)
    r = bytes(dev.read(20,1000))
    if len(r)!=20 or r[:4]!=cab:
        raise OSError("Resposta Cloud II inválida.")
    return r


def ht6(dev, estado):
    enviar(dev,b"\x55\x65\x01".ljust(64,b"\0"))
    fim = monotonic()+0.8
    while (prazo := fim-monotonic())>0:
        r = bytes(dev.read(64,max(1,int(1000*prazo))))
        if not r:
            break
        if len(r)<4 or r[0]!=0x55:
            continue
        if r[1]==0x0a or r[3]==0x1a:
            estado.online = False
            estado.avisos.append("HT6 desligado ou fora de alcance.")
            return
        if r[1]==0x65:
            bateria(estado,r[2],r[3]==3)
            return
    raise OSError("HT6 sem resposta de bateria.")


def consultar(hid, pid, caminho, estado, familia=None):
    dev = hid.device()
    try:
        dev.open_path(caminho)
        if assinatura(pid, familia) == ARCTIS:
            enviar(dev,b"\x06\x18")
            resposta = bytes(dev.read(8,350))
            if len(resposta)!=8 or resposta[2]>100:
                raise OSError("Resposta de bateria ausente ou inválida.")
            estado.bateria_percent = resposta[2]
            estado.fonte_bateria = "SteelSeries Arctis 7 · HID"
        elif assinatura(pid, familia) == CLOUD:
            nivel = cloud(dev,2)
            carga = cloud(dev,3)
            if carga[4] not in (0,1):
                raise OSError("Estado de carga inválido.")
            bateria(estado,nivel[7],carga[4]==1)
            estado.bateria_mv = int.from_bytes(nivel[5:7],"big") or None
            estado.fonte_bateria = "HyperX Cloud II Wireless · HID"
        else:
            ht6(dev,estado)
            if not estado.online:
                return
            estado.fonte_bateria = "FIFINE HT6 · HID"
        estado.capacidades.add("bateria")
    finally:
        dev.close()
