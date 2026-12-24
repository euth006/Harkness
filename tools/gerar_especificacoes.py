"""Gera tools/especificacoes.json: DPI, botões e taxa de resposta dos mouses, com a origem de cada dado.
Uso: python tools/gerar_especificacoes.py <pasta com libratbag/, openrazer/, ckb-next/ e wp-logitech.txt>

Depois rode gerar_iluminacao.py, que acrescenta as zonas de luz: este aqui escreve o arquivo do zero.

As fontes são lidas como texto, sem executar nada delas. O que a fonte não informa fica de fora.
"""
import ast
import configparser
import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
DESTINO = RAIZ / "tools/especificacoes.json"
WIKI = "List_of_Logitech_products"
# "url" termina onde entra o campo "arquivo" de cada dado; na Wikipedia o endereço já é completo.
FONTES = {
    "libratbag": dict(licenca="MIT", url="https://github.com/libratbag/libratbag/blob/f77322f9c8fa3d6ef27685628a5bed8080954ac9/"),
    "openrazer": dict(licenca="GPL-2.0-or-later", url="https://github.com/openrazer/openrazer/blob/d2ef6275b0a4b8accc30df10993dd0c2ed7f26dd/"),
    "ckb-next": dict(licenca="GPL-2.0", url="https://github.com/ckb-next/ckb-next/blob/e22eaf2fba7f93764b4c6d4413bb83eeca75d10a/"),
    "openmouse": dict(licenca="AGPL-3.0-or-later", url="https://unpkg.com/@openmouse/protocol@0.88.0/"),
    "wikipedia": dict(licenca="CC-BY-SA-4.0", url=f"https://en.wikipedia.org/w/index.php?title={WIKI}&oldid=1384625181"),
}
COMUM = [125, 250, 500, 1000]
# Taxas que o código do libratbag oferece a todos os aparelhos do mesmo protocolo.
# Os protocolos HID++ ficam de fora: neles a lista vem do aparelho ou não vale para todos os modelos.
TAXAS = {"asus": ("src/asus.c", COMUM), "steelseries": ("src/driver-steelseries.c", COMUM),
         "sinowealth": ("src/driver-sinowealth.c", COMUM), "etekcity": ("src/driver-etekcity.c", COMUM),
         "roccat": ("src/driver-roccat.c", COMUM), "roccat-kone-emp": ("src/driver-roccat-kone-emp.c", COMUM),
         "roccat-kone-pure": ("src/driver-roccat-kone-pure.c", COMUM),
         "sinowealth_nubwo": ("src/driver-sinowealth-nubwo.c", [125, 250, 333, 500, 1000]),
         "logitech_g600": ("src/driver-logitech-g600.c", [125, 142, 166, 200, 250, 333, 500, 1000])}
# Faixas escritas no código de drivers que atendem um modelo só. O Kone Pure fica de fora
# porque o driver usa um valor único para três versões com sensores diferentes.
DPI_DRIVER = {"logitech_g300": ("src/driver-logitech-g300.c", (250, 2500)),
              "logitech_g600": ("src/driver-logitech-g600.c", (200, 8200)),
              "roccat": ("src/driver-roccat.c", (200, 8200)),
              "roccat-kone-emp": ("src/driver-roccat-kone-emp.c", (100, 12000)),
              "gskill": ("src/driver-gskill.c", (100, 8200)),
              "marsgaming": ("src/driver-marsgaming/marsgaming-definitions.h", (50, 16400)),
              "sinowealth_nubwo": ("src/driver-sinowealth-nubwo.c", [1000, 2000, 3000, 5000, 15000])}
SENSORES = {"PMW3327": 10200, "PAW3325": 8000, "PMW3212": 7200, "PMW3360": 12000, "PMW3389": 16000}
# O ckb-next usa no Harpoon sem fio o mapa de botões do Ironclaw, que tem mais botões.
MAPA_EMPRESTADO = {"P_HARPOON_WL_U"}
# Entradas que a própria fonte marca como testadas em um aparelho.
OPENMOUSE = {
    **dict.fromkeys(("25a7:fa7e", "25a7:fab0"),
                    ("dist/redragon/m719-pro.js", (200, 10000), 8, COMUM)),
    "363c:ed1c": ("dist/ajazz/aj200p-products.js", (1, 80000), None, [*COMUM, 2000, 4000, 8000]),
}
# Título na lista da Wikipedia -> PIDs, conferidos um a um. Nomes que cobrem mais de um produto ficam de fora.
TITULOS = {
    "First Mouse+": "c001", "Mouseman Wheel": "c00b", "MouseMan Traveler": "c00f", "iFeel Mouse": "c030",
    "iFeel MouseMan": "c032", "MouseMan Dual Optical": "c012", "MX300": "c024", "MX500": "c025", "MX310": "c01b",
    "MX510": "c01d", "MX1000": "c70e", "MX610 Laser Cordless Mouse": "c518", "LX3 Optical Mouse": "c044",
    "MX Revolution": "c525", "V220 Cordless Optical Mouse for Notebooks": "c51b", "LS1 Laser Mouse M150": "c062",
    "Corded Mouse M500 / M500s": "c069 c093", "Marathon Mouse M705": "101b", "Mouse M100": "c05a",
    "Wireless Mouse M325": "400a", "Wireless Mouse M185": "c542", "MX Master": "4041 4060 4071 b012 b017 b01e",
    "MX Anywhere 2": "404a 4063 4072 b013 b018 b01f", "M337/M535 Bluetooth Mouse": "b014",
    "M720 Triathlon/Precision Pro": "405e b015", "MX Master 2S": "4069 b019", "MX Anywhere 2S": "406a b01a",
    "M585": "406b b01b", "MX Vertical": "407b b020 c077 c08a", "MX Master 3": "4082 b023",
    "MX Anywhere 3": "4090 b025", "MX Master 3s for Business": "b035", "MX Master 3s": "b034",
    "MX Anywhere 3S": "b037", "MX Master 4": "b042", "WingMan Gaming Mouse": "c004",
    "WingMan Force Feedback Mouse": "c2a0 c2a1", "MX518": "c01e", "G3": "c042", "G5": "c041 c049", "G9": "c048",
    "G9x": "c066 c249", "G500": "c068", "G700": "c06b", "G300/G300s": "c246", "G400": "c245", "G600": "c24a",
    "G100s": "c247", "G400s": "c24c", "G500s": "c24e", "G602": "402c", "G700s": "c07c", "G402 Hyperion Fury": "c07e",
    "G502 Proteus Core": "c07d", "G302 Daedalus Prime": "c07f", "G303 Daedalus Apex": "c080",
    "G502 Proteus Spectrum": "c332", "G900 Chaos Spectrum": "4053 c081", "G PRO": "c085", "G403 Prodigy": "c083",
    "G403 Prodigy Wireless": "405d c082", "G102 Prodigy/G203 Prodigy": "c084", "G903 Lightspeed": "4067 c086",
    "G703 Lightspeed": "4070 c087", "G603 Lightspeed": "406c b01c", "G PRO Wireless": "4079 c088",
    "G304/G305 Lightspeed": "4074", "G502 Hero": "c08b", "G PRO Hero": "c08c", "MX518 Legendary": "c08e",
    "G903 HERO": "4087 c091", "G403 HERO": "c08f", "G502 Lightspeed": "407f c08d", "G604 Lightspeed": "4085 b024",
    "G102 LIGHTSYNC/G203 LIGHTSYNC": "c092 c09d", "G PRO X Superlight": "4093 c094", "G303 Shroud Edition": "c097",
    "G502 X": "c099", "G502 X Lightspeed": "409f c098", "G502 X Plus": "4099 c095", "G705 Lightspeed": "409d b02e c096",
    "Wireless Trackball M570": "1028", "MX ERGO Wireless Trackball": "406f b01d",
}
# O M500s tem outro sensor, o cadastro do M100 inclui o M90 e a lista dá ao 3S for Business
# um DPI diferente do 3S. Desses só entra o número de botões.
SEM_DPI = {"c093", "c05a", "b035"}


def dado(fonte, arquivo, **valores):
    d = {k: v for k, v in valores.items() if v is not None} | {"fonte": fonte}
    return d | {"arquivo": arquivo} if arquivo else d


def faixa(fonte, arquivo, valor):
    if isinstance(valor, list):
        return dado(fonte, arquivo, valores=valor)
    return dado(fonte, arquivo, minimo=valor[0], maximo=valor[1])


def ler_device(texto, arquivo):
    ini = configparser.ConfigParser(interpolation=None, strict=False)
    ini.optionxform = str
    ini.read_string(texto)
    if ini["Device"].get("DeviceType") != "mouse":
        return {}
    driver = ini["Device"]["Driver"]
    dados, r = {}, {}
    for s in ini.sections():
        if s.startswith("Driver/" + driver):
            dados.update(ini[s])
    if "DpiRange" in dados:
        a, b, passo = map(float, re.fullmatch(r"([\d.]+):([\d.]+)@([\d.]+)", dados["DpiRange"]).groups())
        if a:  # Uma faixa que começa em zero é a conta do protocolo, não o menor DPI do mouse.
            r["dpi"] = dado("libratbag", arquivo, minimo=int(a), maximo=int(b), passo=int(passo))
    elif "DpiList" in dados:
        r["dpi"] = dado("libratbag", arquivo, valores=[int(x) for x in dados["DpiList"].strip(";").split(";")])
    elif dados.get("SensorType") in SENSORES:
        r["dpi"] = dado("libratbag", "src/driver-sinowealth.c", minimo=100, maximo=SENSORES[dados["SensorType"]], passo=100)
    elif driver in DPI_DRIVER:
        r["dpi"] = faixa("libratbag", *DPI_DRIVER[driver])
    if int(dados.get("Buttons", 0)):
        r["botoes"] = dado("libratbag", arquivo, configuraveis=int(dados["Buttons"]))
    if driver in TAXAS:
        r["taxa_hz"] = dado("libratbag", TAXAS[driver][0], valores=TAXAS[driver][1])
    pids = re.findall(r"(?:usb|bluetooth):([0-9a-f]{4}:[0-9a-f]{4})", ini["Device"]["DeviceMatch"].lower())
    return {pid: r for pid in pids} if r else {}


def ler_openrazer(texto):
    arquivo = "daemon/openrazer_daemon/hardware/mouse.py"
    classes, saida = {}, {}

    def valor(no):
        if isinstance(no, ast.BinOp) and isinstance(no.op, ast.Add):
            return valor(no.left) + valor(no.right)
        if isinstance(no, ast.Attribute):
            return classes[no.value.id][no.attr]
        return ast.literal_eval(no)

    for c in ast.parse(texto).body:
        if not isinstance(c, ast.ClassDef):
            continue
        d = {}
        for base in c.bases:
            d.update(classes.get(base.id, {}))
        for a in c.body:
            if isinstance(a, ast.Assign) and a.targets[0].id in ("USB_PID", "DPI_MAX", "POLL_RATES", "AVAILABLE_DPI", "METHODS"):
                d[a.targets[0].id] = valor(a.value)
        classes[c.name] = d
        r = {}
        if d.get("AVAILABLE_DPI"):
            r["dpi"] = dado("openrazer", arquivo, valores=d["AVAILABLE_DPI"])
        elif d.get("DPI_MAX"):
            r["dpi"] = dado("openrazer", arquivo, maximo=d["DPI_MAX"])
        if "set_poll_rate" in d.get("METHODS", ()):
            # Sem lista na classe, device_base.py usa esta para todos.
            r["taxa_hz"] = (dado("openrazer", arquivo, valores=d["POLL_RATES"]) if d.get("POLL_RATES") else
                            dado("openrazer", "daemon/openrazer_daemon/hardware/device_base.py", valores=[125, 500, 1000]))
        if r and "USB_PID" in d:
            saida[f"1532:{d['USB_PID']:04x}"] = r
    return saida


def ler_ckb(usb_c, usb_h, keymap):
    pids = {n: "1b1c:" + v.lower() for n, v in re.findall(r"#define (P_\w+)\s+0x(\w{4})", usb_h)}
    saida = {}
    tabela = re.search(r"mouse_dpi_list\[\] = \{(.*?)\n\};", usb_c, re.S)[1]
    for nome, dpi in re.findall(r"\{ (P_\w+), (\d+) ?\}", tabela):
        saida.setdefault(pids[nome], {})["dpi"] = dado("ckb-next", "src/daemon/usb.c", maximo=int(dpi))
    # Nome curto no daemon -> desenho de botões no programa.
    mapas = {"m95": "M95", "m55": "M55", "m65": "M65", "m65e": "M65", "sabre": "Sabre", "scimitar": "Scim",
             "harpoon": "Harpoon", "katarproxt": "KatarPROXT", "glaive": "Glaive", "katar": "Katar",
             "ironclaw": "Ironclaw", "nightsword": "Nightsword", "ironclaw_wireless": "IronclawWireless",
             "dark_core_rgb_pro": "DarkCoreRgbPro", "darkcore": "DarkCore", "glaivepro": "Glaive"}
    for condicao, nome in re.findall(r'if\((product == [^)]*)\)\s*return "(\w+)";', usb_c):
        bloco = nome in mapas and re.search(rf"static const Key {mapas[nome]}Keys\[\] = \{{(.*?)\n\s*\}};", keymap, re.S)
        if not bloco:
            continue
        # O último campo diz se a posição é um botão ou apenas uma luz.
        teclas = re.findall(r'\{\s*nullptr,\s*"[^"]*",\s*"(\w+)",[^{}]*?(true|false)\s*\}', bloco[1])
        total = sum(botao == "true" and tecla not in ("wheelup", "wheeldn") for tecla, botao in teclas)
        if nome == "glaivepro":
            total += 1  # O programa parte do mapa do Glaive e acrescenta o botão que diminui o DPI.
        for p in re.findall(r"P_\w+", condicao):
            if p not in MAPA_EMPRESTADO:
                saida.setdefault(pids[p], {})["botoes"] = dado("ckb-next", "src/gui/keymap.cpp", configuraveis=total)
    return saida


def ler_wikipedia(texto):
    """{título: linhas}; None marca o que falta ou tem mais de um valor."""
    texto = re.sub(r"<ref[^>]*/>|<ref.*?</ref>|<small>.*?</small>|<!--.*?-->", "", texto, flags=re.S)
    while re.search(r"\{\{[^{}]*\}\}", texto):
        texto = re.sub(r"\{\{([^{}]*)\}\}", lambda m: "" if m[1].startswith("efn") else m[1].split("|")[-1], texto)
    saida = {}
    for tabela in re.findall(r"^\{\|(.*?)^\|\}", texto, re.S | re.M):
        cabecalho, *linhas = re.split(r"^\|-.*$", tabela.split("\n", 1)[1].removeprefix("|-\n"), flags=re.M)
        colunas = [c.split("|")[-1].strip().lower() for c in re.split(r"!!|^!", cabecalho, flags=re.M)[1:]]
        achar = lambda nome: next((i for i, c in enumerate(colunas) if nome in c), None)
        ib, idpi = achar("buttons"), achar("dpi")
        for linha in linhas:
            m = re.match(r"\s*! ?(.*?)\n(.*)", linha, re.S)
            if not m:
                continue
            celulas = [m[1].strip()] + [c.strip() for c in re.split(r"\|\||^\|", m[2], flags=re.M)[1:]]
            pegar = lambda i: celulas[i] if i is not None and i < len(celulas) else ""
            botoes = re.fullmatch(r"\d+", pegar(ib))
            # Um só valor ou uma só faixa; o que vier entre parênteses é comentário.
            dpi = re.fullmatch(r"(?:(\d+|\?)\s*[-–]\s*)?(\d+)", re.sub(r"\([^)]*\)", "", pegar(idpi), count=1).strip())
            saida.setdefault(m[1].strip(), []).append(dict(
                botoes=int(botoes[0]) if botoes else None,
                dpi=(int(dpi[1]) if (dpi[1] or "?") != "?" else None, int(dpi[2])) if dpi else None))
    return saida


def da_wikipedia(texto):
    linhas, saida = ler_wikipedia(texto), {}
    for titulo, pids in TITULOS.items():
        [linha] = linhas[titulo]  # Um título ausente ou repetido interrompe a geração.
        for pid in pids.split():
            r = {}
            if linha["botoes"]:
                r["botoes"] = dado("wikipedia", None, total=linha["botoes"])
            if linha["dpi"] and pid not in SEM_DPI:
                r["dpi"] = faixa("wikipedia", None, linha["dpi"])
            saida["046d:" + pid] = r
    return saida


def do_openmouse():
    return {pid: {"dpi": faixa("openmouse", arq, dpi), "taxa_hz": dado("openmouse", arq, valores=taxas),
                  **({"botoes": dado("openmouse", arq, total=botoes)} if botoes else {})}
            for pid, (arq, dpi, botoes, taxas) in OPENMOUSE.items()}


def juntar(fontes, pids):
    """A primeira fonte que informa um campo vence; as demais completam."""
    saida = {}
    for fonte in fontes:
        for pid, campos in fonte.items():
            if pid in pids:
                for k, v in campos.items():
                    saida.setdefault(pid, {}).setdefault(k, v)
    return {k: v for k, v in sorted(saida.items()) if v}


def main(pasta):
    ler = lambda p: (pasta / p).read_text("utf-8")
    db = json.loads((RAIZ / "interface/periferic/dispositivos_db.json").read_text("utf-8"))["dispositivos"]
    mouses = {k for k, d in db.items() if d["tipo"] == "mouse"}
    libratbag = {}
    for f in sorted((pasta / "libratbag/data/devices").glob("*.device")):
        libratbag |= ler_device(f.read_text("utf-8"), "data/devices/" + f.name)
    wiki = da_wikipedia(ler("wp-logitech.txt"))
    fontes = [libratbag, ler_openrazer(ler("openrazer/daemon/openrazer_daemon/hardware/mouse.py")),
              ler_ckb(ler("ckb-next/src/daemon/usb.c"), ler("ckb-next/src/daemon/usb.h"), ler("ckb-next/src/gui/keymap.cpp")),
              do_openmouse(), wiki]
    modelos = juntar(fontes, mouses)
    for pid in sorted(libratbag.keys() & wiki.keys()):  # Divergências para revisão.
        a, b = libratbag[pid].get("dpi"), wiki[pid].get("dpi")
        if a and b and (a.get("maximo") or a["valores"][-1]) != b["maximo"]:
            print("DPI diferente:", pid, a, b)
    print("Fora do cadastro:", sorted(wiki.keys() - mouses))
    usadas = {c["fonte"] for m in modelos.values() for c in m.values()}
    texto = json.dumps(dict(schema=1, fontes={k: v for k, v in FONTES.items() if k in usadas}, modelos=modelos),
                       ensure_ascii=False, indent=2, sort_keys=True)
    # Listas de números em uma linha só.
    texto = re.sub(r"\[\s+([\d,\s]+?)\s+\]", lambda m: "[" + " ".join(m[1].split()) + "]", texto)
    DESTINO.write_text(texto + "\n", "utf-8", newline="\n")
    print(len(modelos), "de", len(mouses), "identificadores;",
          {k: sum(k in m for m in modelos.values()) for k in ("dpi", "botoes", "taxa_hz")})


if __name__ == "__main__":
    main(Path(sys.argv[1]))
