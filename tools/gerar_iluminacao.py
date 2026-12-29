"""Acrescenta a tools/especificacoes.json as zonas de luz e os efeitos de cada periférico, com a origem de cada dado.
Uso: python tools/gerar_iluminacao.py <pasta com openrgb/, openrazer/, ckb-next/, libratbag/ e via/>
Rode depois de gerar_especificacoes.py, que escreve o arquivo do zero.

As fontes são lidas como texto, sem executar nada delas. O que a fonte não informa fica de fora, e um nome
de zona desconhecido interrompe a geração.
"""
import ast
import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
DESTINO = RAIZ / "tools/especificacoes.json"
CAMPOS = ("iluminacao", "efeitos_luz")
CITACAO = "somente citação"
FONTES = {
    "openrgb": dict(licenca="GPL-2.0-or-later", url="https://gitlab.com/CalcProgrammer1/OpenRGB/-/blob/a4d6ce27d8c031390cefa133e18d0257e3b898f2/"),
    "openrazer": dict(licenca="GPL-2.0-or-later", url="https://github.com/openrazer/openrazer/blob/d2ef6275b0a4b8accc30df10993dd0c2ed7f26dd/"),
    "libratbag": dict(licenca="MIT", url="https://github.com/libratbag/libratbag/blob/f77322f9c8fa3d6ef27685628a5bed8080954ac9/"),
    "ckb-next": dict(licenca="GPL-2.0", url="https://github.com/ckb-next/ckb-next/blob/e22eaf2fba7f93764b4c6d4413bb83eeca75d10a/"),
    "via": dict(licenca="GPL-3.0", url="https://github.com/the-via/keyboards/blob/9a9b0e35ebf2987eea28e195108d9c30ca495a32/"),
    "openmouse": dict(licenca="AGPL-3.0-or-later", url="https://unpkg.com/@openmouse/protocol@0.88.0/"),
    "manual-logitech": dict(licenca=CITACAO, url="https://www.manualslib.com/manual/1567429/Logitech-G635.html"),
    "loja-logitech": dict(licenca=CITACAO, url="https://logitechg.com/en-sa/products/gaming-audio/g733-rgb-wireless-headset.html"),
    "loja-fifine": dict(licenca=CITACAO, url="https://fifinemicrophone.com/collections/microphones/products/"),
    "loja-razer": dict(licenca=CITACAO, url="https://www.razer.com/streaming-microphones/razer-seiren-v3-chroma"),
}
# Nome na fonte -> zona da biblioteca. O aplicativo traduz a zona para o nome que aparece na tela.
ZONAS = {
    "logo": "logo", "logo zone": "logo", "logo light": "logo",
    "scroll wheel": "roda", "scroll wheel zone": "roda", "wheel light": "roda", "dpi wheel light": "roda", "wheel": "roda", "middle button": "roda",
    "underglow": "base", "bottom": "base", "underglow left": "base-esquerda", "underglow right": "base-direita",
    "underglow wrist rest": "apoio", "led strip": "faixa", "left led strip": "faixa-esquerda",
    "right led strip": "faixa-direita", "light bar": "barra", "lightbar": "barra", "controller zone": "barra",
    "void": "faixa", "chroma zone": "corpo", "mouse": "corpo", "mouse zone": "corpo", "nova 3": "fones",
    "keyboard": "teclas", "keypad": "teclas", "numpad": "teclado-lateral", "side buttons": "botoes-laterais",
    "thumb light": "botoes-laterais", "side light": "lateral", "side lights": "lateral", "side zone": "lateral",
    "sidelight": "lateral", "side": "lateral", "front": "frente", "front light": "frente", "front left": "frente-esquerda",
    "front right": "frente-direita", "rear left": "traseira-esquerda", "rear right": "traseira-direita",
    "left": "esquerda", "middle": "centro", "right": "direita", "dpi": "dpi", "dpi light": "dpi",
    "dpi & indicator zone": "dpi", "indicator": "indicador", "indicator light": "indicador", "buttons": "botoes",
    "headset": "fones", "headset left": "fone-esquerdo", "headset right": "fone-direito", "ears": "orelhas",
    "cat ears": "orelhas", "left cat ear": "orelha-esquerda", "right cat ear": "orelha-direita",
    "left logo": "logo-esquerdo", "right logo": "logo-direito", "player leds": "jogador",
    "top": "superior", "back light": "traseira", "bar light": "botoes-laterais",
}
EFEITOS = ("fixo", "ligado", "piscando", "respiracao", "espectro", "onda", "reativo", "ondulacao", "estrelas", "roda-de-cores",
           "cometa", "bateria", "arco-iris", "espiral", "gotas", "chuva-digital", "mapa-de-calor", "respingo")
PADRAO_ID = re.compile(r"[0-9a-f]{4}:[0-9a-f]{4}")
UMA = {"leds": 1}


def zona(nome, **medidas):
    return {"zona": ZONAS[nome.strip().lower()]} | medidas


def dado(fonte, arquivo, **valores):
    return valores | {"fonte": fonte} | ({"arquivo": arquivo} if arquivo else {})


def ordenar(efeitos):
    return [e for e in EFEITOS if e in efeitos]


def definicoes(textos):
    return {n: int(v, 16) for t in textos for n, v in re.findall(r"#define\s+(\w+)\s+(0x[0-9A-Fa-f]{1,4})\b", t)}


def tabela(texto, marca, vid, pids, arquivo):
    """RazerDevices.cpp e CorsairPeripheralV2Devices.cpp: zonas com nome, forma, linhas e colunas; aparelhos com a lista delas."""
    zonas, saida, texto = {}, {}, re.sub(r"//.*", "", texto)
    for m in re.finditer(rf"static const {marca}_zone\s+(\w+)\s*=\s*\{{\s*([^,]+),\s*ZONE_TYPE_(\w+),\s*(\w+),\s*(\w+)", texto):
        nome = "Keyboard" if m[2].strip() == "ZONE_EN_KEYBOARD" else m[2].strip().strip('"')
        linhas, colunas = int(m[4]), int(m[5])
        zonas[m[1]] = nome, ({"linhas": linhas, "colunas": colunas} if linhas > 1 else {"leds": colunas})
    for corpo in re.findall(rf"static const {marca}_device\s+\w+\s*=\s*\{{(.*?)\n\}};", texto, re.S):
        pid = pids[re.search(r"\b\w+_PID\b", corpo)[0]]
        achadas = [zonas[n] for n in re.findall(r"&(\w+)", re.search(r"\{(.*?)\}", corpo, re.S)[1])]
        # Zonas que não existem no vocabulário só interrompem a geração se o aparelho estiver no cadastro.
        saida[f"{vid}:{pid:04x}"] = achadas, arquivo
    return saida


def detectores(textos, nomes):
    """VID:PID -> função que o OpenRGB usa para abrir o aparelho."""
    saida = {}
    for t in textos.values():
        for m in re.finditer(r'^REGISTER_HID_\w*DETECTOR\w*\s*\(\s*"([^"]+)"\s*,\s*(\w+)\s*,\s*(\w+)\s*,\s*(\w+)', t, re.M):
            a, b = (int(x, 16) if x.startswith("0x") else nomes.get(x) for x in m.groups()[2:])
            if a and b:
                saida.setdefault(f"{a:04x}:{b:04x}", set()).add(m[2])
    return saida


def zonas_fixas(textos):
    """Controladores do OpenRGB que montam as zonas no código. Cada nome citado aqui é conferido no arquivo."""
    logi, steel = "LogitechController/", "SteelSeriesController/"
    um, dois = logi + "LogitechGLightsyncController/RGBController_LogitechGLightsync1zone.cpp", logi + "LogitechGLightsyncController/RGBController_LogitechGLightsync.cpp"
    rival = steel + "SteelSeriesRivalController/RGBController_SteelSeriesRival.cpp"
    par = [("Logo", UMA), ("Scroll Wheel", UMA)]
    fixas = {
        "DetectLogitechMouseG203": (um, [("Logo", UMA)]), "DetectLogitechMouseGPRO": (um, [("Logo", UMA)]),
        "DetectLogitechMouseG303": (dois, [("DPI", UMA), ("Logo", UMA)]), "DetectLogitechMouseG403": (dois, [("DPI", UMA), ("Logo", UMA)]),
        "DetectLogitechMouseG203L": (logi + "LogitechG203LController/RGBController_LogitechG203L.cpp", [("Mouse Zone", {"leds": 3})]),
        "DetectLogitechMouseG600": (logi + "LogitechG600Controller/RGBController_LogitechG600.cpp", [("Side Lights", UMA)]),
        "DetectLogitechKeyboardG213": (logi + "LogitechG213Controller/RGBController_LogitechG213.cpp", [("Keyboard", {"leds": 5})]),
        "DetectLogitechKeyboardG815": (logi + "LogitechG815Controller/RGBController_LogitechG815.cpp", [("Keyboard", {"leds": 117})]),
        "DetectLogitechKeyboardG915Wired": (logi + "LogitechG915Controller/RGBController_LogitechG915.cpp", [("Keyboard", {})]),
        "DetectLogitechG933": (logi + "LogitechG933Controller/RGBController_LogitechG933.cpp", [("Logo", UMA), ("LED Strip", UMA)]),
        "DetectSteelSeriesRival100": (rival, par[:1]), "DetectSteelSeriesRival300": (rival, par),
        "DetectSteelSeriesRival600": (rival, [*par, ("Mouse", {"leds": 6})]), "DetectSteelSeriesRival650": (rival, [*par, ("Mouse", {"leds": 6})]),
        "DetectSteelSeriesSensei": (steel + "SteelSeriesSenseiController/RGBController_SteelSeriesSensei.cpp", par),
        "DetectSteelSeriesArctis5": (steel + "SteelSeriesArctis5Controller/RGBController_SteelSeriesArctis5.cpp", [("Left", UMA), ("Right", UMA)]),
        "DetectHyperXMicrophoneControllers": ("HyperXMicrophoneController/RGBController_HyperXMicrophone.cpp", [("Top", UMA), ("Bottom", {"zona": "inferior"} | UMA)]),
        "DetectCorsairK55RGBPROXTControllers": ("CorsairPeripheralController/RGBController_CorsairK55RGBPROXT.cpp", [("Keyboard", {})]),
        "DetectRoccatKoneXTDControllers": ("RoccatController/RoccatKoneXTDController/RGBController_RoccatKoneXTD.cpp", [("Mouse", {"leds": 4})]),
        "DetectSinowealthMouse": ("SinowealthController/SinowealthController/RGBController_Sinowealth.cpp", [("Mouse", UMA)]),
        "DetectSonyDS4Controllers": ("SonyGamepadController/SonyDS4Controller/RGBController_SonyDS4.cpp", [("Controller Zone", UMA)]),
        "DetectSonyDualSenseControllers": ("SonyGamepadController/SonyDualSenseController/RGBController_SonyDualSense.cpp", [("Lightbar", UMA), ("Player LEDs", {"leds": 5})]),
    }
    for arquivo, zonas in fixas.values():
        for nome, _ in zonas:
            if f'"{nome}"' not in textos[arquivo] and not (nome == "Keyboard" and "ZONE_EN_KEYBOARD" in textos[arquivo]):
                raise ValueError(f"{nome} não aparece em {arquivo}")
    return fixas


def ler_openrgb(pasta, cadastro):
    raiz = pasta / "openrgb/Controllers"
    textos = {f.relative_to(raiz).as_posix(): f.read_text("utf-8", "replace") for f in sorted(raiz.rglob("*")) if f.suffix in (".cpp", ".h")}
    nomes = definicoes(textos.values())
    razer, corsair = "RazerController/RazerDevices", "CorsairPeripheralV2Controller/CorsairPeripheralV2Devices"
    achadas = tabela(textos[razer + ".cpp"], "razer", "1532", definicoes([textos[razer + ".h"]]), razer + ".cpp")
    achadas |= tabela(textos[corsair + ".cpp"], "corsair_v2", "1b1c", definicoes([textos[corsair + ".h"]]), corsair + ".cpp")
    fixas, antigo = zonas_fixas(textos), "CorsairPeripheralController/RGBController_CorsairPeripheral.cpp"
    do_aparelho = {}
    for pid, funcoes in detectores(textos, nomes).items():
        if pid in achadas or pid not in cadastro or len(funcoes) > 1:
            continue  # Um identificador que abre controladores diferentes é usado por mais de um produto.
        [funcao] = funcoes
        if funcao in fixas:
            arquivo, zonas = fixas[funcao]
            achadas[pid] = zonas, arquivo
        elif funcao in ("DetectLogitechWired", "DetectLogitechWireless"):
            do_aparelho[pid] = "LogitechController/LogitechLightspeedController/RGBController_LogitechLightspeed.cpp"
        elif funcao == "DetectCorsairPeripheralControllers" and cadastro[pid]["tipo"] == "teclado":
            nome = cadastro[pid]["modelo"].lower()
            achadas[pid] = ([("Left", UMA), ("Middle", UMA), ("Right", UMA)] if "k55" in nome else
                            [("Keyboard", {}), ("Light Bar", {"leds": 19})] if "platinum" in nome else [("Keyboard", {})]), antigo
    saida = {}
    for pid, (zonas, arquivo) in achadas.items():
        if pid in cadastro and zonas:
            saida[pid] = {"iluminacao": dado("openrgb", "Controllers/" + arquivo, zonas=[zona(n, **m) for n, m in zonas])}
    for pid, arquivo in do_aparelho.items():
        saida[pid] = {"iluminacao": dado("openrgb", "Controllers/" + arquivo, zonas_do_aparelho=True)}
    # O controlador genérico HID++ atende estes teclados tecla a tecla e lê o mapa no próprio aparelho.
    generico = "LogitechController/LogitechHIDPP20Controller/RGBController_LogitechHIDPP20.cpp"
    for pid in ("046d:c32b", "046d:c335", "046d:c339", "046d:c33c"):
        if pid in cadastro:
            saida.setdefault(pid, {"iluminacao": dado("openrgb", "Controllers/" + generico, zonas=[zona("Keyboard")])})
    asus = "AsusAuraUSBController/AsusAuraMouseController/AsusAuraMouseDevices.h"
    partes = {"LOGO": "Logo", "SCROLL": "Scroll Wheel", "UNDERGLOW": "Underglow"}
    modos = {"STATIC": "fixo", "BREATHING": "respiracao", "SPECTRUM": "espectro", "WAVE": "onda", "REACTIVE": "reativo",
             "COMET": "cometa", "BATTERY": "bateria"}
    for m in re.finditer(r"\{\s*(AURA_\w+),[^\n]*\n\s*\{(.*?)\n\s*\}\s*\n?\s*\},?", textos[asus], re.S):
        pid = f"0b05:{nomes[m[1]]:04x}" if m[1] in nomes else ""
        zonas = [partes[z] for z in re.findall(r"AURA_MOUSE_ZONE_(\w+)", m[2]) if z in partes]
        if pid in cadastro and zonas:
            nomes_zona = [ZONAS[z.lower()] for z in zonas]
            efeitos = ordenar({modos[x] for x in re.findall(r"AURA_MOUSE_MODE_(\w+)", m[2]) if x in modos})
            saida[pid] = {"iluminacao": dado("openrgb", "Controllers/" + asus, zonas=[zona(z, **UMA) for z in zonas]),
                          "efeitos_luz": dado("openrgb", "Controllers/" + asus, zonas={z: efeitos for z in nomes_zona})}
    return saida


OPENRAZER = {"static": "fixo", "on": "ligado", "active": "ligado", "blinking": "piscando", "spectrum": "espectro", "wave": "onda",
             "reactive": "reativo", "ripple": "ondulacao", "starlight": "estrelas", "wheel": "roda-de-cores", "breath": "respiracao"}


def ler_openrazer(pasta, cadastro):
    saida = {}
    for nome, principal in (("mouse", "corpo"), ("keyboards", "teclas"), ("headsets", "fones")):
        arquivo = f"daemon/openrazer_daemon/hardware/{nome}.py"
        classes = {}

        def valor(no):
            if isinstance(no, ast.BinOp) and isinstance(no.op, ast.Add):
                return valor(no.left) + valor(no.right)
            if isinstance(no, ast.Attribute):
                return classes[no.value.id][no.attr]
            return ast.literal_eval(no)

        for c in ast.parse((pasta / "openrazer" / arquivo).read_text("utf-8")).body:
            if not isinstance(c, ast.ClassDef):
                continue
            d = {}
            for base in c.bases:
                d.update(classes.get(base.id, {}))
            for a in c.body:
                if isinstance(a, ast.Assign) and a.targets[0].id in ("USB_PID", "METHODS", "MATRIX_DIMS"):
                    d[a.targets[0].id] = valor(a.value)
            classes[c.name] = d
            zonas = {}
            for metodo in d.get("METHODS", ()):
                m = (re.fullmatch(r"set_(logo|scroll|left|right|backlight)_([a-z]+)(?:_\w+)?", metodo) or
                     re.fullmatch(r"set_()([a-z]+)(?:_\w+)?_effect(?:_\w+)?", metodo))
                if not m or metodo in ("set_custom_effect", "set_macro_effect", "set_charge_effect"):
                    continue
                qual = {"logo": "logo", "scroll": "roda", "left": "faixa-esquerda", "right": "faixa-direita"}.get(m[1], principal)
                # Ajustes da roda que não são luz e o brilho não são efeitos; "none" só diz que a zona apaga.
                if m[2] in ("mode", "acceleration", "smart"):
                    continue
                zonas.setdefault(qual, set()).update([OPENRAZER[m[2]]] if m[2] in OPENRAZER else [])
            pid = f"1532:{d['USB_PID']:04x}" if "USB_PID" in d else ""
            unica = "bw_set_static" in d.get("METHODS", ())
            if unica:  # O driver liga e pulsa a luz destes teclados sem receber cor.
                zonas = {"teclas": {"ligado", "respiracao"}}
            zonas = {z: ordenar(e) for z, e in zonas.items() if e}
            if pid not in cadastro or not zonas:
                continue
            linhas, colunas = d.get("MATRIX_DIMS") or (0, 0)
            grade = {"linhas": linhas, "colunas": colunas} if linhas > 1 else {}
            saida[pid] = {"iluminacao": dado("openrazer", arquivo, zonas=[{"zona": z} | (grade if z == "teclas" else {}) | ({"cor": "unica"} if unica else {}) for z in zonas]),
                          "efeitos_luz": dado("openrazer", arquivo, zonas=zonas)}
    return saida


def ler_ckb(pasta, cadastro):
    """Mouses Corsair: o programa desenha cada luz com nome. Nos teclados só aproveita quais têm uma cor única."""
    ler = lambda p: (pasta / "ckb-next/src" / p).read_text("utf-8")
    usb_c, usb_h, keymap = ler("daemon/usb.c"), ler("daemon/usb.h"), ler("gui/keymap.cpp")
    pids = {n: "1b1c:" + v.lower() for n, v in re.findall(r"#define (P_\w+)\s+0x(\w{4})", usb_h)}
    mapas = {"m95": "M95", "m55": "M55", "m65": "M65", "m65e": "M65", "sabre": "Sabre", "scimitar": "Scim",
             "harpoon": "Harpoon", "katarproxt": "KatarPROXT", "glaive": "Glaive", "katar": "Katar", "ironclaw": "Ironclaw",
             "nightsword": "Nightsword", "dark_core_rgb_pro": "DarkCoreRgbPro", "darkcore": "DarkCore", "glaivepro": "Glaive"}
    saida = {}
    for condicao, nome in re.findall(r'if\((product == [^)]*)\)\s*return "(\w+)";', usb_c):
        bloco = nome in mapas and re.search(rf"static const Key {mapas[nome]}Keys\[\] = \{{(.*?)\n\s*\}};", keymap, re.S)
        if not bloco:
            continue
        luzes = re.findall(r'\{\s*nullptr,\s*"([^"]*)",\s*"\w+",[^{}]*?true,\s*false\s*\}', bloco[1])
        for p in re.findall(r"P_\w+", condicao):
            pid = pids[p]
            if pid not in cadastro or p == "P_HARPOON_WL_U":  # Usa emprestado o desenho do Ironclaw.
                continue
            contagem = {}
            for luz in luzes:
                # O programa numera as luzes que ele não nomeia; sem nome, são partes do corpo.
                z = "corpo" if re.fullmatch(r"Zone \d+", luz) else ZONAS[re.sub(r" ?\d+", "", luz).lower()]
                contagem[z] = contagem.get(z, 0) + 1
            if contagem:
                saida[pid] = {"iluminacao": dado("ckb-next", "src/gui/keymap.cpp", zonas=[{"zona": z, "leds": n} for z, n in contagem.items()])}
    # Teclados com desenho por tecla no programa que nenhuma outra fonte descreve.
    for condicao in re.findall(r'if\((product == [^)]*)\)\s*return "k70_core_rgb";', usb_c):
        for p in re.findall(r"P_\w+", condicao):
            if pids[p] in cadastro:
                saida[pids[p]] = {"iluminacao": dado("ckb-next", "src/gui/keymap.cpp", zonas=[{"zona": "teclas"}])}
    unica = {pids[p] for p in re.findall(r"P_\w+", re.search(r"#define IS_MONOCHROME\(vendor, product\)(.*)", usb_h)[1])}
    unica &= cadastro.keys()
    for pid in unica:
        saida.setdefault(pid, {"iluminacao": dado("ckb-next", "src/daemon/usb.h", zonas=[{"zona": "teclas"}])})
    return saida, unica


QMK = (("SOLID_COLOR", "fixo"), ("BREATHING", "respiracao"), ("CYCLE_ALL", "espectro"), ("RAINBOW_ALL", "espectro"),
       ("CYCLE_LEFT_RIGHT", "onda"), ("CYCLE_UP_DOWN", "onda"), ("RAINBOW", "arco-iris"), ("SPIRAL", "espiral"), ("PINWHEEL", "espiral"),
       ("RAINDROPS", "gotas"), ("PIXEL_RAIN", "gotas"), ("DIGITAL_RAIN", "chuva-digital"), ("HEATMAP", "mapa-de-calor"),
       ("REACTIVE", "reativo"), ("SPLASH", "respingo"))


def ler_via(pasta, cadastro):
    """Teclados: o arquivo v3 diz qual luz o firmware oferece. RGB por tecla, luz por baixo e luz de uma cor são coisas diferentes."""
    raiz, novos, saida = pasta / "via", {}, {}
    numero = lambda x: int(str(x), 16)
    for f in sorted((raiz / "v3").rglob("*.json")):
        j = json.loads(f.read_text("utf-8"))
        novos[f"{numero(j['vendorId']):04x}:{numero(j['productId']):04x}"] = f, j

    def controles(no):
        if isinstance(no, str):
            yield no
        elif isinstance(no, (list, dict)):
            for x in no.values() if isinstance(no, dict) else no:
                yield from controles(x)

    for pid, d in cadastro.items():
        if not d["origem"].startswith("keyboards:"):
            continue
        antigo = raiz / d["origem"].removeprefix("keyboards:")
        luz = json.loads(antigo.read_text("utf-8")).get("lighting")
        efeitos = [str(e[0]).upper().replace(" ", "_").replace("/", "_") for e in luz.get("underglowEffects", ())] if isinstance(luz, dict) else []
        if pid in novos:
            arquivo, j = novos[pid]
            marcas = " ".join([*map(str, j.get("keycodes") or ()), *controles(j.get("menus") or [])])
            zonas = [z for marca, z in (("qmk_rgb_matrix", "teclas"), ("qmk_backlight", "teclas"), ("qmk_rgblight", "base")) if marca in marcas]
            if "qmk_backlight_rgblight" in marcas:
                zonas = ["teclas", "base"]
            unica = "qmk_backlight" in marcas and "qmk_rgb_matrix" not in marcas
        else:
            # Só no arquivo antigo: os efeitos por tecla mostram que não é a luz de baixo.
            arquivo, unica = antigo, False
            zonas = ["teclas"] if any("REACTIVE" in e or "HEATMAP" in e for e in efeitos) else []
        if not zonas and " White" in d["modelo"]:  # A versão White do mesmo teclado tem só luz branca.
            zonas, unica = ["teclas"], True
        if not zonas:
            continue
        lista = [{"zona": z} | ({"cor": "unica"} if unica and z == "teclas" else {}) for z in dict.fromkeys(zonas)]
        saida[pid] = {"iluminacao": dado("via", arquivo.relative_to(raiz).as_posix(), zonas=lista)}
        achados = {nome for e in efeitos for marca, nome in QMK if marca in e}
        if achados and zonas == ["teclas"] and not unica:
            saida[pid]["efeitos_luz"] = dado("via", antigo.relative_to(raiz).as_posix(), zonas={"teclas": ordenar(achados)})
    return saida


def ler_libratbag(pasta, cadastro):
    """Última opção: a fonte diz quantas luzes o mouse tem, mas não onde ficam."""
    saida = {}
    for f in sorted((pasta / "libratbag/data/devices").glob("*.device")):
        t = f.read_text("utf-8")
        if re.search(r"^Driver=roccat-kone-emp$", t, re.M):  # O número está no código do driver.
            t += "\nLeds=4"
        n = re.search(r"^Leds=(\d+)", t, re.M)
        if n and int(n[1]):
            for pid in PADRAO_ID.findall(re.search(r"^DeviceMatch=(.*)", t, re.M)[1].lower()):
                if pid in cadastro:
                    saida[pid] = {"iluminacao": dado("libratbag", "data/devices/" + f.name, zonas=[{"zona": "luz", "leds": int(n[1])}])}
    return saida


def conferidos():
    """Dados conferidos um a um: o driver do M719 e as páginas dos fabricantes."""
    m719 = "dist/drivers/redragon/m719-pro-hid.js"
    roda = ["fixo", "respiracao"]
    saida = {pid: {"iluminacao": dado("openmouse", m719, zonas=[{"zona": "traseira"}, {"zona": "roda"}]),
                   "efeitos_luz": dado("openmouse", m719, zonas={"traseira": [*roda, "espectro"], "roda": roda})}
             for pid in ("25a7:fa7e", "25a7:fab0")}
    saida["046d:0a89"] = {"iluminacao": dado("manual-logitech", None, zonas=[{"zona": "logo"}, {"zona": "faixa"}])}
    for pid in ("046d:0ab5", "046d:0afe"):  # "Dual-zone, front-facing": a página não dá nome às duas.
        saida[pid] = {"iluminacao": dado("loja-logitech", None, zonas=[{"zona": "frente", "leds": 2}])}
    # Uma luz só, trocada pelo botão do próprio microfone.
    for pid, pagina in (("3142:00a8", "a8"), ("3142:a008", "am8"), ("3142:a010", "am8")):
        saida[pid] = {"iluminacao": dado("loja-fifine", f"fifine-ampligame-{pagina}-microphone", zonas=[{"zona": "corpo"}])}
    saida["3142:00c3"] = {"iluminacao": dado("loja-fifine", "fifine-ampligame-ht6-wireless-headset", zonas=[{"zona": "fones"}])}
    scimitar = "dist/corsair/bragi.js"  # Conferido pela fonte em um Scimitar RGB Elite de verdade.
    saida["1b1c:1be3"] = {"iluminacao": dado("openmouse", scimitar, zonas=[{"zona": z} for z in ("logo", "roda", "frente", "lateral")])}
    saida["1532:056f"] = {"iluminacao": dado("loja-razer", None, zonas=[{"zona": "corpo"}])}
    return saida


def reunir(pasta, cadastro):
    corsair, unica = ler_ckb(pasta, cadastro)
    # A primeira fonte que informa um campo vence; as demais completam.
    fontes = [conferidos(), ler_openrgb(pasta, cadastro), corsair, ler_openrazer(pasta, cadastro), ler_via(pasta, cadastro),
              ler_libratbag(pasta, cadastro)]
    saida = {}
    for fonte in fontes:
        for pid, campos in fonte.items():
            for k, v in campos.items():
                if pid in cadastro:
                    saida.setdefault(pid, {}).setdefault(k, v)
    for pid in unica & saida.keys():
        for z in saida[pid]["iluminacao"].get("zonas", ()):
            z["cor"] = "unica"
    for campos in saida.values():
        # As fontes dão nomes diferentes à luz principal; o efeito só vale para uma zona que o mapa também tem.
        mapa, efeitos = campos["iluminacao"].get("zonas", ()), campos.get("efeitos_luz")
        if efeitos:
            nomes = {z["zona"] for z in mapa}
            certos = {z: e for z, e in efeitos["zonas"].items() if z in nomes and e}
            if certos:
                efeitos["zonas"] = certos
            else:
                del campos["efeitos_luz"]
    return dict(sorted(saida.items()))


def formatar(dados):
    texto = json.dumps(dados, ensure_ascii=False, indent=2, sort_keys=True)
    # Listas sem outras listas dentro e zonas pequenas ficam em uma linha só.
    texto = re.sub(r"\[\s+([^\[\]{}]+?)\s+\]", lambda m: "[" + " ".join(m[1].split()) + "]", texto)
    texto = re.sub(r"\{\s+([^\[\]{}]*?\"zona\"[^\[\]{}]*?)\s+\}", lambda m: "{" + " ".join(m[1].split()) + "}", texto)
    return texto + "\n"


def escrever(dados):
    DESTINO.write_text(formatar(dados), "utf-8", newline="\n")


def main(pasta):
    cadastro = json.loads((RAIZ / "interface/periferic/dispositivos_db.json").read_text("utf-8"))["dispositivos"]
    dados = json.loads(DESTINO.read_text("utf-8"))
    for pid, campos in list(dados["modelos"].items()):
        for k in CAMPOS:
            campos.pop(k, None)
        if not campos:
            del dados["modelos"][pid]
    novos = reunir(pasta, cadastro)
    for pid, campos in novos.items():
        dados["modelos"].setdefault(pid, {}).update(campos)
    usadas = {c["fonte"] for m in dados["modelos"].values() for c in m.values()}
    dados["fontes"] = {k: v for k, v in (dados["fontes"] | FONTES).items() if k in usadas}
    escrever(dados)
    for tipo in sorted({d["tipo"] for d in cadastro.values()}):
        todos = [p for p, d in cadastro.items() if d["tipo"] == tipo]
        print(tipo, sum(p in novos for p in todos), "de", len(todos))
    print("com mais de uma zona:", sum(len(c["iluminacao"].get("zonas", ())) > 1 for c in novos.values()),
          "| com efeitos:", sum("efeitos_luz" in c for c in novos.values()), "| bytes:", DESTINO.stat().st_size)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
