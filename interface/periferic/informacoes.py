"""Tudo o que dá para saber de um aparelho, de qualquer marca, com a origem de cada dado.

As fontes vão da mais próxima do aparelho à mais distante: driver da marca, serviço padrão do Bluetooth LE,
descritor USB, descritor HID, Windows e biblioteca. O primeiro que informa um dado fica com ele.
Nada aqui grava no aparelho, e números de série não são lidos nem mostrados.
"""
import ctypes as c
from datetime import datetime, timedelta, timezone
import sys
from typing import NamedTuple
from uuid import UUID

from contrato import Conexao
from . import conexoes, funcoes, zonas_luz

FONTES = {"openrazer": "OpenRazer", "openmouse": "OpenMouse", "wikipedia": "Wikipedia", "openrgb": "OpenRGB", "via": "VIA",
          "manual-logitech": "manual da Logitech", "loja-logitech": "página da Logitech", "loja-fifine": "página da FIFINE",
          "loja-razer": "página da Razer", "headsetcontrol": "HeadsetControl", "linux": "driver do Linux", "sdl": "SDL",
          "samson": "Samson", "hyperx": "HyperX", "suporte-hyperx": "HyperX", "shure": "manual da Shure", "rode": "RØDE",
          "audio-technica": "manual da Audio-Technica", "logitech": "página da Logitech", "logitech-g": "página da Logitech"}
CONEXOES = {"usb": "USB", "2.4ghz": "sem fio 2,4 GHz", "bluetooth": "Bluetooth"}


class Dado(NamedTuple):
    nome: str
    valor: str
    origem: str


def limpo(texto):
    """O texto vem do aparelho: fica em uma linha, sem caracteres de controle."""
    return " ".join("".join(x if x.isprintable() else " " for x in str(texto)).split())[:120]


def milhar(n):
    return f"{n:,}".replace(",", ".")


def do_driver(e):
    if e and e.online:
        yield "Firmware", e.firmware
        if e.dpi_opcoes:
            yield "Faixa de DPI", f"{milhar(min(e.dpi_opcoes))} a {milhar(max(e.dpi_opcoes))}"
        if e.polling_suportados:
            yield "Taxas de consulta", ", ".join(map(str, sorted(e.polling_suportados))) + " Hz"
        yield from e.tecnicos.items()


def do_usb(info, itens):
    if info.dado_usb:
        yield info.dado_usb
    receptor = info.conexao == Conexao.SEM_FIO
    for campo, aparelho, dongle in (("manufacturer_string", "Fabricante", "Fabricante do receptor"),
                                    ("product_string", "Nome de fábrica", "Nome do receptor")):
        yield dongle if receptor else aparelho, next((d[campo] for d in itens if d.get(campo) and d.get("bus_type") != 2), "")


def do_bluetooth(itens, lidos):
    yield from (lidos or {}).items()
    versoes = {d["release_number"] for d in itens if d.get("release_number") and d.get("bus_type") == 2}
    if len(versoes) == 1:
        yield "Versão do produto", conexoes.bcd(versoes.pop())


def medida(d):
    """Faixa, lista ou quantidade no formato de especificacoes.json."""
    if "valores" in d:
        *inicio, fim = map(milhar, d["valores"])
        return ", ".join(inicio) + " e " + fim if inicio else fim
    if "maximo" in d:
        return f"{milhar(d['minimo'])} a {milhar(d['maximo'])}" if "minimo" in d else "até " + milhar(d["maximo"])
    return str(d.get("total") or d["configuraveis"])


def da_biblioteca(info, registro, ficha):
    # O mesmo receptor pode vir com aparelhos de outra categoria.
    if registro and registro["tipo"] == info.tipo:
        yield "Protocolo do modelo", registro["protocolo"]
        yield "Conexões do modelo", ", ".join(CONEXOES.get(x, x) for x in registro["conexoes"])
        yield "Layout do modelo", registro["layout"]
        yield "Revisão de hardware do modelo", ", ".join(registro["hardware"])
    if ficha:
        for campo, nome, unidade in (("dpi", "Faixa de DPI", ""), ("botoes", "Botões do modelo", ""),
                                     ("taxa_hz", "Taxas de consulta", " Hz")):
            if d := ficha.especificacoes.get(campo):
                nome = "Botões configuráveis do modelo" if "configuraveis" in d else nome
                if len(v := d.get("valores", ())) > 8:
                    d = {"minimo": min(v), "maximo": max(v), "fonte": d["fonte"]}
                yield nome, f"{medida(d)}{unidade} (fonte: {FONTES.get(d['fonte'], d['fonte'])})"
        for campo, nome, ler in (("iluminacao", "Zonas de luz", zonas_luz.resumo),
                                 ("efeitos_luz", "Efeitos de luz do modelo", zonas_luz.resumo_efeitos),
                                 ("funcoes", "Funções do aparelho", funcoes.resumo),
                                 ("audio", "Áudio do modelo", funcoes.resumo_audio)):
            if d := ficha.especificacoes.get(campo):
                yield nome, f"{ler(d)} (fonte: {FONTES.get(d['fonte'], d['fonte'])})"
        yield "Ficha do modelo", f"{ficha.modelo}, revisão {ficha.revisao}"


def coletar(info, itens, estado=None, *, bluetooth=None, hid=None, windows=None, registro=None, ficha=None):
    dados = {}
    for origem, pares in (("Aparelho", do_driver(estado)), ("Bluetooth", do_bluetooth(itens, bluetooth)),
                          ("USB", do_usb(info, itens)), ("HID", (hid or {}).items()),
                          ("Windows", (windows or {}).items()), ("Biblioteca", da_biblioteca(info, registro, ficha))):
        for nome, valor in pares:
            valor = limpo(valor or "")
            if valor and nome not in dados:
                dados[nome] = Dado(nome, valor, origem)
    return list(dados.values())


def do_hid(info, itens):
    """Botões e teclas que o descritor declara. Abre sem acesso de leitura e não envia nada."""
    pagina = {"mouse": 9, "teclado": 7}.get(info.tipo)
    if not pagina or info.numero:  # Em um receptor com vários aparelhos, o descritor vale para todos.
        return {}
    from .drivers import familias
    maior = 0
    for path in {conexoes.caminho(d) for d in itens if d.get("usage_page") == 1 and d.get("usage") in (2, 6)}:
        try:
            with familias.preparado(path) as (hid, dados):
                if dados:
                    maior = max(maior, hid.HidP_MaxUsageListLength(0, pagina, dados))
        except OSError:
            continue
    if pagina == 9:
        return {"Botões no Windows": str(maior)} if maior else {}
    # As oito teclas modificadoras contam à parte.
    return {"Teclas ao mesmo tempo": f"até {maior - 8}, mais os modificadores"} if maior > 8 else {}


# Propriedades de dispositivo do Windows: grupo e número.
FORNECEDOR = "a8b865dd-2e3d-4094-ad97-e593a70c75d6", 9
VERSAO = "a8b865dd-2e3d-4094-ad97-e593a70c75d6", 3
PRIMEIRA = "83da6326-97a6-4088-9453-a1923f573b29", 101


def propriedade(cm, no, chave):
    buf, tipo, tamanho = c.create_string_buffer(1024), c.c_uint(), c.c_uint(1024)
    if cm.CM_Get_DevNode_PropertyW(no, UUID(chave[0]).bytes_le + chave[1].to_bytes(4, "little"),
                                   c.byref(tipo), buf, c.byref(tamanho), 0):
        return None
    bruto = buf.raw[:tamanho.value]
    if tipo.value == 18:
        return bruto.decode("utf-16-le", "replace").rstrip("\0")
    if tipo.value == 16 and len(bruto) == 8:
        return datetime(1601, 1, 1, tzinfo=timezone.utc) + timedelta(microseconds=int.from_bytes(bruto, "little") // 10)


def do_windows(itens):
    """O que o Windows guarda sobre o aparelho físico, acima das coleções HID."""
    partes = next((p.split("#") for d in itens if len((p := conexoes.caminho(d)).split("#")) >= 3), None)
    if sys.platform != "win32" or not partes:
        return {}
    cm = c.windll.cfgmgr32
    no = c.c_uint()
    if cm.CM_Locate_DevNodeW(c.byref(no), "\\".join(["HID", *partes[1:3]]), 0):
        return {}
    nome = c.create_unicode_buffer(512)
    for _ in range(4):
        pai = c.c_uint()
        if cm.CM_Get_Parent(c.byref(pai), no, 0) or cm.CM_Get_Device_IDW(pai, nome, len(nome), 0):
            return {}
        no, id = pai, nome.value.upper()
        if id.startswith(("BTHLE\\DEV_", "BTHENUM\\DEV_")) or (id.startswith("USB\\VID_") and "&MI_" not in id):
            break
    else:
        return {}
    primeira = propriedade(cm, no, PRIMEIRA)
    return {"Driver do Windows": " ".join(filter(None, (propriedade(cm, no, FORNECEDOR), propriedade(cm, no, VERSAO)))),
            "Instalado neste PC em": primeira.astimezone().strftime("%d/%m/%Y") if primeira else ""}
