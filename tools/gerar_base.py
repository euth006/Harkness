"""Gera o catálogo offline com referências fixas, sem executar código de terceiros."""
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
import sys
import urllib.request
import zipfile
import desenhos
from imagens_modelos import aplicar
from layout_via import ilustrar

BASE = Path(__file__).resolve().parents[1] / "interface"
CACHE = Path(sys.argv[1])
CACHE.mkdir(parents=True, exist_ok=True)
FONTES = {
    "usbids": ("usbids/usbids", "ccc5a57d84913b05486abf86696d36f7574ba483", "LICENSE"),
    "ckb-next": ("ckb-next/ckb-next", "e22eaf2fba7f93764b4c6d4413bb83eeca75d10a", "LICENSE"),
    "libratbag": ("libratbag/libratbag", "f77322f9c8fa3d6ef27685628a5bed8080954ac9", "COPYING"),
    "piper": ("libratbag/piper", "dfc32be18ffa392b269ab42d472562c7e3606f2f", "COPYING"),
    "keyboards": ("the-via/keyboards", "9a9b0e35ebf2987eea28e195108d9c30ca495a32", "LICENSE"),
    "openrazer": ("openrazer/openrazer", "d2ef6275b0a4b8accc30df10993dd0c2ed7f26dd", "LICENSES/GPL-2.0-or-later.txt"),
    "polychromatic": ("polychromatic/polychromatic", "9baaec5e5e210955e0cdc332b26b52e04146fe06", "LICENSE"),
    "HeadsetControl": ("Sapd/HeadsetControl", "daba7f23f2a831d7c12ed0607d55abdec5b1de40", "license"),
}
destino = BASE / "ui/fotos/database"
destino.mkdir(exist_ok=True)
fontes = {}
arquivos = {}
for nome, (repo, commit, licenca) in FONTES.items():
    path = CACHE / (nome + ".zip")
    if not path.exists():
        with urllib.request.urlopen(f"https://codeload.github.com/{repo}/zip/{commit}", timeout=40) as r:
            path.write_bytes(r.read(30000000))
    z = zipfile.ZipFile(path)
    if z.comment.decode() != commit:
        raise ValueError(f"Versão incorreta de {nome}")
    arquivos[nome] = z
    fontes[nome] = f"https://github.com/{repo}/tree/{commit}/"
    (destino / (nome + ".txt")).write_bytes(z.read(z.namelist()[0]+licenca))

candidatos = defaultdict(list)
def adicionar(id, marca, modelo, tipo, origem, protocolo="HID", layout="", matriz=None, imagem=None, transporte=None):
    if not marca or not modelo or id.startswith(("0000:", "ffff:")) or id.endswith((":0000", ":ffff")):
        return
    candidatos[id].append(dict(marca=marca, modelo=modelo, tipo=tipo, origem=origem, protocolo=protocolo,
        layout=layout, matriz=matriz, imagem=imagem, conexoes=transporte or [], hardware=[], firmware=[],
        driver="HarknessU", nivel="generica", recursos=[], bateria=["Windows","HID","BLE"], atualizado="2026-12-20"))

z = arquivos["keyboards"]
for n in sorted(z.namelist()):
    if "/src/" not in n or not n.endswith(".json"):
        continue
    try:
        d = json.loads(z.read(n))
        rows, cols = d["matrix"]["rows"], d["matrix"]["cols"]
        if not (4 <= rows <= 16 and 10 <= cols <= 32):
            continue
        vid, pid = [int(str(d[k]),0) for k in ("vendorId","productId")]
        if not (0 < vid < 65535 and 0 < pid < 65535):
            continue
        nome = " ".join(d["name"].split())
        grupo = n.split("/")[2]
        marca = {"keychron":"Keychron","kbdfans":"KBDfans","drop":"Drop","gmmk":"Glorious",
                 "feker":"Feker","meletrix":"Meletrix","wuque":"Wuque Studio","mode":"Mode"}.get(grupo)
        if not marca:
            continue
        layout = next((x for x in ("ABNT2","ANSI","ISO","JIS") if x in nome.upper()),"")
        adicionar(f"{vid:04x}:{pid:04x}",marca,nome,"teclado","keyboards:"+n.split("/",1)[1],"VIA",layout,[rows,cols])
    except (KeyError, ValueError, TypeError, AttributeError):
        continue

z = arquivos["openrazer"]
tipo = None
for linha in z.read(z.namelist()[0]+"README.md").decode().splitlines():
    if linha.startswith("### "):
        tipo = {"Mice":"mouse","Keyboards":"teclado","Headsets":"headset"}.get(linha[4:].strip())
    m = re.search(r"^\|\s*(Razer [^|]+)\|\s*(1532:[a-fA-F0-9]{4})\s*\|",linha)
    if m and tipo and not re.search("dongle|receiver|keypad|stand|orbweaver|tartarus|nostromo",m[1],re.I):
        adicionar(m[2].lower(),"Razer",m[1].strip(),tipo,"openrazer:README.md")

z = arquivos["libratbag"]
piper = arquivos["piper"]
for n in sorted(z.namelist()):
    if not n.endswith(".device"):
        continue
    d = dict(re.findall(r"^(\w+)\s*=\s*(.+)$",z.read(n).decode(),re.M))
    tipo = {"mouse":"mouse","keyboard":"teclado"}.get(d.get("DeviceType"))
    nome = d.get("Name","").strip()
    if not tipo or not nome or "receiver" in nome.lower():
        continue
    if re.search(r"headset|\bG635\b",nome,re.I):
        tipo = "headset"  # O libratbag não tem essa categoria e marca os headsets HID++ como mouse.
    if nome.lower().startswith(("sinowealth", "openinput")):
        continue
    marca = {"ASUSTeK":"ASUS", "G5":"Logitech","G9x":"Logitech","MX518":"Logitech",
             "Mars":"Mars Gaming"}.get(nome.split()[0], nome.split()[0])
    svg = Path(n).stem+".svg"
    src = "data/svgs/"+svg
    img = None
    if piper.namelist()[0]+src in piper.namelist() and "/" not in nome and nome != "SteelSeries Rival":
        dados = piper.read(piper.namelist()[0]+src)
        if len(dados)>1000 and b"<svg" in dados and b"<image" not in dados and b"<script" not in dados:
            img = dict(arquivo=svg, origem="piper:"+src, licenca="GPL-2.0", sha256=hashlib.sha256(dados).hexdigest())
    for bus,id in re.findall(r"(usb|bluetooth):([0-9a-f]{4}:[0-9a-f]{4})",d.get("DeviceMatch","").lower()):
        if id.startswith("046d:c5"):
            continue
        adicionar(id,marca,nome,tipo,"libratbag:"+n.split("/",1)[1],d.get("Driver","HID"),imagem=img,transporte=[bus])

z = arquivos["ckb-next"]
for nome, pid in re.findall(r"^#define P_(\w+)\s+0x([a-f0-9]{4})\b",z.read(z.namelist()[0]+"src/daemon/usb.h").decode(),re.M):
    if nome in ("MM700","POLARIS","ST100","GENERIC_BRAGI_DONGLE") or nome.endswith("_D"):
        continue
    tipo = "teclado" if re.match(r"K\d|STRAFE",nome) else "mouse"
    adicionar("1b1c:"+pid,"Corsair",nome.replace("_"," "),tipo,"ckb-next:src/daemon/usb.h")

for pid, nome in (("1260","Arctis 7"),("12ad","Arctis 7 2019")):
    adicionar("1038:"+pid,"SteelSeries",nome,"headset","HeadsetControl:lib/devices/steelseries_arctis_7.hpp","SteelSeries Legacy",transporte=["usb"])
for pid,marca,nome,arquivo in [
    ("03f0:0696","HyperX","Cloud II Wireless","hyperx_cloud_2_wireless"),
    ("03f0:018b","HyperX","Cloud II Wireless","hyperx_cloud_2_wireless"),
    ("3142:00c3","FIFINE","HT6","fifine_ht6"),("291d:385d","MCHOSE","V9 Pro","mchose_v9_pro"),
    ("054c:0ebf","Sony","INZONE H5","sony_inzone_h5"),("1395:009a","Sennheiser","GSP 370","sennheiser_gsp370"),
    ("03f0:098d","HyperX","Cloud Alpha Wireless","hyperx_cloud_alpha_wireless"),
    ("373b:12d6","ATK","Neptune N9 V2 Ultra","atk_neptune_n9_v2_ultra")]:
    adicionar(pid,marca,nome,"headset","HeadsetControl:lib/devices/"+arquivo+".hpp",transporte=["usb"])
for pid,marca,nome,tipo,driver,protocolo in [
    ("25a7:fa7e","Redragon","M719RGB-PRO","mouse","redragon_m719","Compx"),
    ("25a7:fab0","Redragon","M719RGB-PRO","mouse","redragon_m719","Compx"),
    ("373b:11cb","ATK","N9 PRO","headset","atk","SoundMai"),
    ("3151:502d","Attack Shark","X68 HE","teclado","x68","HID")]:
    adicionar(pid,marca,nome,tipo,"OpenPeriferic:drivers/"+driver+".py",protocolo,transporte=["usb"])
    candidatos[pid][-1].update(driver=driver,nivel="experimental")
fontes["OpenPeriferic"]="interface/periferic/"
fontes["BatteryHub"]="https://github.com/krisgfx9/Wireless-Device-Battery-Monitor/tree/2c90c5c0b35dce82df7c3b0258453d1f63767e13/"
for pid,marca,nome,tipo,protocolo,cabo,arquivo in [
    ("373b:11ca","ATK","N9 PRO","headset","SoundMai",True,"atk_serial.cpp"),
    ("373b:1216","VXE","R1 NK / ATK NearLink","mouse","BitMouse",False,"atk_bitmouse.cpp"),
    ("373b:124c","VXE","R1 NK","mouse","BitMouse",True,"atk_bitmouse.cpp"),
    ("373b:1154","ATK","Zero","mouse","BitMouse",True,"atk_bitmouse.cpp"),
    ("373b:124f","ATK","Zero","mouse","BitMouse",False,"atk_bitmouse.cpp"),
    ("373b:1155","ATK","Zero","mouse","BitMouse",False,"atk_bitmouse.cpp"),
    ("248a:ff30","Darmoshark","M3","mouse","Telink",False,"darmoshark.cpp"),
    ("248a:ff31","Darmoshark","M3S","mouse","Telink",False,"darmoshark.cpp"),
    ("088d:062e","AULA","SC580 / SC580X","mouse","CBMouse",True,"aula.cpp"),
    ("089d:062f","AULA","SC580 / SC580X","mouse","CBMouse",False,"aula.cpp")]:
    adicionar(pid,marca,nome,tipo,"BatteryHub:src/drivers/"+arquivo,protocolo,
              transporte=["usb" if cabo else "2.4ghz"])
    candidatos[pid][-1].update(driver="atk" if tipo=="headset" else "familias",
                              nivel="experimental",recursos=["bateria"],bateria=["HID" if tipo=="mouse" else "serial"],
                              atualizado="2026-12-21")

for pid,marca,nome,cabo in [
    ("3554:f58a","VXE","Dragonfly R1",False),("3554:f58c","VXE","Dragonfly R1",True),
    ("3554:f505","VXE","Dragonfly R1 4K",False),("3554:f506","VXE","Dragonfly R1 4K",True),
    ("373b:1085","VXE","Dragonfly R1 SE+",False),("3554:f58f","VXE","Dragonfly R1 SE+",True),
    ("373b:1272","VXE","Dragonfly R1 Pro",True),
    ("3554:fb43","Attack Shark","R11 Ultra",True),("3554:fb44","Attack Shark","R11 Ultra",False),
    ("3554:f55d","Redragon","Mouse Compx (receptor compartilhado)",False),
    ("3554:f5d5","Redragon","Mouse Compx (receptor compartilhado)",False),
    ("3554:f55e","Redragon","Mouse Compx (USB compartilhado)",True),
    ("363c:ed1c","Ajazz","AJ200P",False)]:
    adicionar(pid,marca,nome,"mouse","BatteryHub:src/drivers/"+("ajazz_aula_receivers.cpp" if marca=="Ajazz" else "kysona.cpp"),
              "AJ200P" if marca=="Ajazz" else "Compx",transporte=["usb" if cabo else "2.4ghz"])
    candidatos[pid][-1].update(driver="familias",nivel="experimental",recursos=["bateria"],
                              bateria=["HID"],atualizado="2026-12-21")
# O usb.ids lista estes códigos com nomes longos ou só com o código da peça.
for pid,marca,nome in [
    ("0909:001c","Audio-Technica","AT2020USB+"),("0951:16df","HyperX","QuadCast"),("0c60:000b","Apogee","MiC"),
    ("0d8c:0005","Blue","Snowball"),("b58e:9e84","Blue","Yeti"),("14ed:1000","Shure","MV5"),("14ed:1002","Shure","MV51"),
    ("1532:0511","Razer","Seiren X"),("17a0:0001","Samson","C01U"),("17a0:0002","Samson","Q1U"),
    ("17a0:0100","Samson","C03U"),("17a0:0101","Samson","UB1"),("17a0:0120","Samson","Meteorite"),
    ("17a0:0130","Samson","Go Mic Direct"),("17a0:0240","Samson","Go Mic Connect"),("17a0:0241","Samson","G-Track Pro"),
    ("17a0:0301","Samson","Q2U"),("17a0:0302","Samson","Go Mic"),("17a0:0303","Samson","C01U Pro"),
    ("17a0:0304","Samson","Q2U"),("17a0:0305","Samson","Go Mic"),("17a0:0310","Samson","Meteor"),
    ("17a0:0311","Samson","Satellite"),("19f7:0001","RODE","Podcaster"),("a014:b014","Insignia","NS-PAUM50")]:
    adicionar(pid,marca,nome,"microfone","usbids:usb.ids",transporte=["usb"])
    candidatos[pid][-1]["atualizado"]="2026-12-23"
# Códigos que ainda não estão no usb.ids, cada um com a página que o informa.
fontes["web"]="https://"
for pid,marca,nome,pagina in [
    ("3142:a008","FIFINE","AmpliGame AM8","goughlui.com/2024/08/12/review-fifine-ampligame-am8-rgb-usb-xlr-dynamic-mic/"),
    ("3142:a010","FIFINE","AmpliGame AM8","github.com/Austrum-lab/fifine-am8"),
    ("3142:00a8","FIFINE","AmpliGame A8","linux-hardware.org/?id=usb%3A3142-00a8"),
    ("0951:171f","HyperX","QuadCast S","github.com/Ors1mer/QuadcastRGB"),
    ("03f0:0f8b","HyperX","QuadCast S","github.com/lavrovpy/macmic/pull/6"),
    ("03f0:048c","HyperX","QuadCast S","github.com/lavrovpy/macmic/pull/6"),
    ("03f0:098c","HyperX","DuoCast","github.com/lavrovpy/macmic/pull/6"),
    ("03f0:0b8b","HyperX","SoloCast","github.com/alsa-project/alsa-ucm-conf/blob/master/ucm2/USB-Audio/USB-Audio.conf"),
    ("1532:056f","Razer","Seiren V3 Chroma","github.com/openrazer/openrazer/issues/2640"),
    ("19f7:0035","RODE","NT-USB+","lkml.iu.edu/hypermail/linux/kernel/2401.3/00800.html")]:
    adicionar(pid,marca,nome,"microfone","web:"+pagina,transporte=["usb"])
    candidatos[pid][-1]["atualizado"]="2026-12-23"
z = arquivos["usbids"]
fabricantes = {"0300":"Ajazz","045e":"Microsoft","054c":"Sony","05ac":"Apple","0951":"Kingston",
    "0b05":"ASUS","0db0":"MSI","1462":"MSI","1377":"Sennheiser","24ae":"Rapoo","2dc8":"8BitDo",
    "413c":"Dell","17ef":"Lenovo","03f0":"HP","2516":"Cooler Master","046d":"Logitech","1038":"SteelSeries"}
vid = ""
for linha in z.read(z.namelist()[0]+"usb.ids").decode("utf8", "replace").splitlines():
    if linha and not linha.startswith(("\t","#")):
        vid = linha[:4]
    if vid not in fabricantes:
        continue
    m = re.fullmatch(r"\t([0-9a-f]{4})  ([^<>]+)", linha)
    if not m:
        continue
    nome = m[2].strip()
    id = vid+":"+m[1]
    if id in candidatos or re.search("receiver|dongle|hub|adapter|controller hub|switch|converter|emulation|interface|composite",nome,re.I):
        continue
    tipos = [t for t,rx in (("teclado","keyboard"),("mouse","mouse|trackball"),("headset","headset|headphones"),
             ("microfone","microphone"),("controle","gamepad|joystick|dualshock|dualsense|xbox.*controller")) if re.search(rx,nome,re.I)]
    if len(tipos)==1 and len(nome.split())>1:
        adicionar(id,fabricantes[vid],nome,tipos[0],"usbids:usb.ids",transporte=["usb"])

dados = {}
for id, opcoes in sorted(candidatos.items()):
    if len({(x["marca"],x["modelo"],x["tipo"]) for x in opcoes}) != 1:
        continue
    item = dados[id] = opcoes[0]
    item["conexoes"] = sorted({c for x in opcoes for c in x["conexoes"]})
    if id in desenhos.MODELOS:
        item["imagem"] = None  # O desenho próprio vale mais que o do Piper.
    if item["imagem"]:
        nome = item["imagem"]["arquivo"]
        (destino/nome).write_bytes(piper.read(piper.namelist()[0]+"data/svgs/"+nome))
    if item["origem"]=="usbids:usb.ids":
        if "headphones" in item["modelo"].casefold():
            item["tipo"] = "fone"
        if "transceiver" in item["modelo"].casefold():
            item["tipo"] = "receptor"
    if item["protocolo"] == "VIA":
        ilustrar(item, arquivos["keyboards"], destino)
    if id in ("25a7:fa7e","373b:11cb","1038:1260","1038:12ad","03f0:0696","03f0:018b","3142:00c3"):
        item["conexoes"] = ["2.4ghz"]
    if id in ("1038:1260","1038:12ad","03f0:0696","03f0:018b","3142:00c3"):
        item.update(driver="headsets", nivel="experimental", recursos=["bateria"], bateria=["HID"])
    if id in ("046d:c084","046d:c092","046d:c09d"):
        item.update(driver="logitech_g203", nivel="experimental")
        item.update(recursos=["dpi","iluminacao","firmware"])
        item["bateria"] = []
fontes["harkness"] = "https://github.com/euth006/HarknessHIDLib/tree/main/third_party/image_sources/harkness/"
aplicar(dados, arquivos, destino)
out = dict(schema=1, versao=1, fontes=fontes, dispositivos=dados)
(BASE/"periferic/dispositivos_db.json").write_text(json.dumps(out,ensure_ascii=False,indent=1)+"\n",encoding="utf8")
print(len(dados), sorted({d["marca"] for d in dados.values()}),sum(bool(d["imagem"]) for d in dados.values()))
