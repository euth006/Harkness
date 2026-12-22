"""Escolhe o desenho de cada modelo entre fontes com licença que permite publicar.
Não usa fotos. Só entram desenhos ligados ao modelo pelo identificador ou pelo nome exato na fonte.
"""
import hashlib
from pathlib import Path
import re

import desenhos
from layout_via import moldura

# Nome do modelo na base e desenho correspondente no Polychromatic.
POLYCHROMATIC = {
    "Basilisk V3": "basilisk_v3", "BlackWidow Elite": "blackwidow_elite_en_US",
    "BlackWidow Chroma": "blackwidow_m_keys_en_US", "BlackWidow Chroma (Overwatch)": "blackwidow_m_keys_en_US",
    "BlackWidow V3": "blackwidow_v3_en_US", "BlackWidow V4 Pro": "blackwidow_v4_pro_en_US",
    "Blade 16 (2023)": "blade_16_2023_en_US", "Blade 15 (2018)": "blade_2018_en_US",
    "Blade 15 Advanced (Early 2021)": "blade_advanced_2021_en_US",
    "Blade 15 Advanced (Mid 2021)": "blade_advanced_2021_en_US",
    "Blade Pro 17 (2019)": "blade_pro_2019_de_DE", "Blade Pro (Late 2019)": "blade_pro_2019_de_DE",
    "Blade Stealth (Late 2016)": "blade_stealth_2016_en_US", "Cynosa V2": "cynosa_v2_en_US",
    "DeathStalker Chroma": "deathstalker_chroma_en_GB", "Huntsman Elite": "huntsman_elite_de_DE",
    "Huntsman Mini": "huntsman_mini_en_US", "Huntsman Tournament Edition": "huntsman_te_en_US",
    "Huntsman V2 Analog": "huntsman_v2_analog_en_GB", "Huntsman V3 Pro": "huntsman_v3_pro_de_DE",
    "Mamba (Wired)": "mamba", "Mamba (Wireless)": "mamba", "Mamba Elite (Wired)": "mamba_elite",
    "Ornata V2": "ornata_v2_us"}
# O ckb-next escolhe o contorno pela linha do produto. A ordem vai do nome mais longo ao mais curto.
MOUSES = [("DARK CORE RGB PRO", "darkcore_rgb_pro"), ("DARK CORE", "darkcore"), ("GLAIVE PRO", "glaivepro"),
          ("GLAIVE", "glaive"), ("HARPOON", "harpoon"), ("IRONCLAW", "ironclaw"), ("KATAR", "katar"),
          ("M55", "m55"), ("M65", "m65"), ("M95", "m95"), ("NIGHTSWORD", "nightsword"),
          ("SABRE", "sabre"), ("SCIMITAR", "scimitar")]
TECLADOS = [("K95 PLATINUM", "K95P"), ("K95", "K95"), ("K70 TKL", "K70_TKL"), ("K70", "K70"), ("K68", "K68"),
            ("K66", "K68"), ("K65 MINI", "K65_MINI"), ("K65", "K65"), ("K63", "K63"), ("K60 PRO TKL", "K60_TKL"),
            ("K60", "K60"), ("K57", "K55"), ("K55", "K55"), ("STRAFE", "STRAFE")]


def familia(nome, tabela):
    return next((v for k, v in tabela if nome == k or nome.startswith(k + " ")), None)


def do_piper(z):
    """VID/PID e desenho da tabela de busca do Piper, sem contornos genéricos."""
    raiz = z.namelist()[0]
    nomes = set(z.namelist())
    def ler(nome):
        # Um arquivo de poucos bytes é um atalho para outro desenho.
        dados = z.read(raiz + "data/svgs/" + nome)
        alvo = dados.decode().strip() if len(dados) < 200 else ""
        return ler(alvo) if raiz + "data/svgs/" + alvo in nomes and alvo else (nome, dados)
    resultado, pids = {}, []
    texto = z.read(next(n for n in nomes if n.endswith("svg-lookup.ini"))).decode()
    for linha in texto.splitlines():
        if linha.startswith("DeviceMatch="):
            pids = re.findall(r"(?:usb|bluetooth):([0-9a-f]{4}:[0-9a-f]{4})", linha)
        elif linha.startswith("Svg="):
            nome, dados = ler(linha[4:].strip())
            if not re.search("generic|fallback", nome):
                resultado.update(dict.fromkeys(pids, (nome, dados)))
    return resultado


def matriz_k95(z):
    """Teclas do K95 em ANSI e fileiras superiores dos outros modelos, no mapa do ckb-next."""
    codigo = z.read(z.namelist()[0] + "src/gui/keymap.cpp").decode().replace("NS,", "12, 12,")
    def numero(s):
        partes = s.replace("K70_X_START", "38").split("-")
        return int(partes[0] or 0) - sum(map(int, partes[1:]))
    def vetor(nome):
        corpo = codigo.split(f"static const Key {nome}[] = {{", 1)[1].split("};", 1)[0]
        return {m[0]: [numero(v) for v in m[1:]] for m in re.findall(
            r'"(\w+)",\s*([\w -]+),\s*([\w -]+),\s*(\d+),\s*(\d+),\s*(?:true|false)', corpo)}
    base = vetor("K95Keys")
    for k in ("yen", "henkan", "muhenkan", "katahira", "ro", "bslash_iso", "hash"):
        base.pop(k, None)
    base["enter"] = [199, 51, 26, 12]
    base["lshift"][0], base["lshift"][2] = 45, 26
    return base, {k: vetor(k + "TopRow") for k in ("K70Tkl", "K68", "K65", "K63")}


def teclado_corsair(modelo, base, topos):
    m = {k: list(v) for k, v in base.items()}
    midia = ("light", "lock", "mute", "volup", "voldn", "stop", "prev", "play", "next")
    def tirar(*nomes):
        for k in nomes:
            m.pop(k, None)
    if modelo in ("K95P", "K55"):
        tirar("m1", "m2", "m3", *(f"g{i}" for i in range(7, 19)))
        if modelo == "K95P":
            tirar("mr")
        for i in range(6):
            m[f"g{i+1}"][:2] = 22, 14 + 12*i
    elif modelo != "K95":
        tirar("mr", "m1", "m2", "m3")
        m = {k: [v[0]-38, *v[1:]] for k, v in m.items() if v[0] >= 38}
    if modelo == "K68":
        m.update(topos["K68"])
    if modelo in ("K65", "K65_MINI", "K63", "K70_TKL", "K60_TKL"):
        m = {k: v for k, v in m.items() if v[0] < 209}
        m.update(topos["K65" if modelo.startswith("K65") else "K63"])
    if modelo == "K70_TKL":
        m.update({k: v for k, v in topos["K70Tkl"].items() if k != "logo"})
    if modelo == "K65_MINI":
        m["esc"][1] += 13
        tirar("grave")
        m = {k: [v[0]-3, v[1]-27, *v[2:]] for k, v in m.items() if v[1] >= 27 and v[0]-3 <= 164}
    if modelo in ("K60", "K60_TKL"):
        tirar(*midia)
    if modelo == "STRAFE":
        tirar(*midia[2:])
        m["light"][0], m["lock"][0] = 247, 259
    # x e y indicam o centro da tecla.
    caixas = [(x-w/2, y-h/2, w, h) for x, y, w, h in m.values()]
    esq, topo = min(c[0] for c in caixas), min(c[1] for c in caixas)
    largura, altura = max(c[0]+c[2] for c in caixas)-esq, max(c[1]+c[3] for c in caixas)-topo
    rects = "".join(f'<rect x="{(x-esq)*2+7:g}" y="{(y-topo)*2+7:g}" width="{w*2-3:g}" height="{h*2-3:g}" rx="3"/>'
                    for x, y, w, h in caixas)
    return moldura(largura*2+11, altura*2+11, rects)


def aplicar(dispositivos, arquivos, destino):
    def gravar(d, nome, dados, origem, licenca, **extra):
        if b"<script" in dados or b"<image" in dados:
            raise ValueError(f"Desenho com conteúdo incorporado: {nome}")
        (destino/nome).write_bytes(dados)
        d["imagem"] = dict(arquivo=nome, origem=origem, licenca=licenca,
                           sha256=hashlib.sha256(dados).hexdigest(), **extra)
    piper = do_piper(arquivos["piper"])
    ckb, poly = arquivos["ckb-next"], arquivos["polychromatic"]
    base, topos = matriz_k95(ckb)
    for pid, d in dispositivos.items():
        marca, nome = d["marca"], d["modelo"]
        if d["imagem"]:
            continue
        # O desenho próprio é ligado pelo identificador, porque o mesmo nome serve a mais de um aparelho.
        if pid in desenhos.MODELOS:
            arquivo = f"harkness-{desenhos.MODELOS[pid]}.svg"
            gravar(d, arquivo, desenhos.desenhar(desenhos.MODELOS[pid]), "harkness:" + arquivo, "CC-BY-4.0", autor="Harkness")
        # A tabela do Piper dá a este PID genérico da Sinowealth o desenho de outro mouse.
        elif pid in piper and pid != "258a:0012" and "/" not in nome.replace("G102/G103/G203", "").replace("O/O-", ""):
            arquivo, dados = piper[pid]
            gravar(d, arquivo, dados, "piper:data/svgs/" + arquivo, "GPL-2.0")
        elif marca == "Razer" and nome.removeprefix("Razer ") in POLYCHROMATIC:
            arquivo = POLYCHROMATIC[nome.removeprefix("Razer ")] + ".svg"
            caminho = "data/devicemaps/" + arquivo
            gravar(d, "razer-" + arquivo.lower(), poly.read(poly.namelist()[0] + caminho),
                   "polychromatic:" + caminho, "GPL-3.0")
        elif marca == "Corsair" and d["tipo"] == "mouse" and familia(nome, MOUSES):
            caminho = f"src/gui/resources/overlay_{familia(nome, MOUSES)}.png"
            gravar(d, "corsair-" + Path(caminho).name[8:], ckb.read(ckb.namelist()[0] + caminho),
                   "ckb-next:" + caminho, "GPL-2.0")
        elif marca == "Corsair" and d["tipo"] == "teclado" and familia(nome, TECLADOS):
            modelo = familia(nome, TECLADOS)
            gravar(d, f"corsair-{modelo.lower()}.svg", teclado_corsair(modelo, base, topos),
                   "ckb-next:src/gui/keymap.cpp", "GPL-2.0")
    # O mesmo modelo pode ter um identificador por conexão, e a fonte às vezes só liga a imagem a um deles.
    modelos = {}
    for d in dispositivos.values():
        if d["imagem"]:
            modelos.setdefault((d["marca"], d["modelo"], d["tipo"]), []).append(d["imagem"])
    for d in dispositivos.values():
        iguais = modelos.get((d["marca"], d["modelo"], d["tipo"]), [])
        if not d["imagem"] and iguais and all(i == iguais[0] for i in iguais):
            d["imagem"] = dict(iguais[0])
