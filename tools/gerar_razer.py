"""Gera interface/periferic/drivers/razer_modelos.py a partir do OpenRazer (GPL-2.0-or-later).
Uso: python tools/gerar_razer.py <pasta com openrazer.zip, a mesma de gerar_base.py>
O número da transação, a espera e o formato do DPI mudam de um modelo para outro.
"""
import json
import re
import sys
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
DESTINO = RAIZ / "interface/periferic/drivers/razer_modelos.py"
COMMIT = "d2ef6275b0a4b8accc30df10993dd0c2ed7f26dd"


def funcao(fonte, assinatura):
    return re.search(rf"^static [^\n;]*\b{assinatura}\([^;]*?\n{{.*?^}}", fonte, re.S | re.M)[0]


def casos(corpo):
    """{modelo: trecho do primeiro switch que o cita}; None guarda o trecho do default."""
    saida, nomes = {}, []
    partes = re.split(r"^\s*(?:case (?:USB_DEVICE_ID_RAZER_)?(\w+):[^\n]*|(default):)$", corpo, flags=re.M)
    for nome, padrao, trecho in zip(partes[1::3], partes[2::3], partes[3::3]):
        nomes.append(None if padrao else nome)
        if trecho.strip():
            for n in nomes:
                saida.setdefault(n, trecho.split("break;")[0])
            nomes = []
    return saida


def transacao(trecho):
    m = re.search(r"transaction_id\.id = (0x\w+);", trecho or "")
    return int(m[1], 16) if m else None


def gerar(z, base):
    raiz = z.namelist()[0] + "driver/"
    ler = lambda n: z.read(raiz + n).decode()
    linhas, ignorados = {}, []
    for arquivo in ("razermouse_driver", "razerkbd_driver", "razeraccessory_driver"):
        h, c = ler(arquivo + ".h"), ler(arquivo + ".c")
        esperas = {n: int(v) for n, v in re.findall(r"#define (RAZER_\w+_WAIT_US) (\d+)", h)}
        corpos = {k: funcao(c, "razer_attr_read_" + k) if "razer_attr_read_" + k + "(" in c else ""
                  for k in ("firmware_version", "charge_level", "charge_status", "poll_rate", "dpi")}
        tabela = {k: casos(v) for k, v in corpos.items()}
        nome_espera = "razer_get_report_params" if "razer_get_report_params(" in c else "razer_get_report"
        espera = casos(funcao(c, nome_espera))
        for nome, pid in re.findall(r"#define USB_DEVICE_ID_RAZER_(\w+)\s+0x(\w+)", h):
            pid = "1532:" + pid.lower()
            if pid not in base or pid in linhas:
                continue
            trecho = {k: v.get(nome, "") for k, v in tabela.items()}
            # Nos teclados, a consulta de firmware é igual para todos.
            fw = transacao(trecho["firmware_version"] or (corpos["firmware_version"] if not tabela["firmware_version"] else ""))
            if fw is None:
                ignorados.append(nome)
                continue
            us = re.search(r"RAZER_\w+_WAIT_US", espera.get(nome) or espera[None])[0]
            carga = trecho["charge_status"]
            pilha = "sysfs_emit" in carga and transacao(carga) is None
            dpi, taxa = trecho["dpi"], trecho["poll_rate"]
            formato = ("byte" if "dpi_xy_byte" in dpi else 1 if "(VARSTORE)" in dpi else 0) if transacao(dpi) else None
            # O nome da lista oficial decide. Depois vale a última marca da constante: MAMBA_WIRELESS_WIRED é o cabo.
            marcas = (re.findall(r"\((wired|wireless|receiver)\)", base[pid]["modelo"].lower())
                      or re.findall(r"WIRED|WIRELESS|RECEIVER", nome))
            sem_fio = marcas[-1].lower() != "wired" if marcas else True if pilha else None
            linhas[pid] = (nome, dict(
                espera=esperas[us] / 1e6, firmware=fw, bateria=transacao(trecho["charge_level"]),
                carga=transacao(carga), taxa=transacao(taxa), taxa_nova="polling_rate2" in taxa,
                dpi=transacao(dpi), dpi_formato=formato,
                sem_fio=sem_fio))
    kraken = sorted("1532:" + v.lower() for v in re.findall(
        r"#define USB_DEVICE_ID_RAZER_\w+\s+0x(\w+)", ler("razerkraken_driver.h")) if "1532:" + v.lower() in base)
    texto = ['"""Gerado por tools/gerar_razer.py. Não edite.',
             f"Fonte GPL-2.0-or-later: openrazer/openrazer, driver/, commit {COMMIT}.", '"""',
             "from typing import NamedTuple, Optional", "", "",
             "class Modelo(NamedTuple):", "    espera: float  # Segundos entre a pergunta e a resposta.",
             "    firmware: int  # Este e os próximos são números de transação; None quando não há a consulta.",
             "    bateria: Optional[int] = None", "    carga: Optional[int] = None", "    taxa: Optional[int] = None",
             "    taxa_nova: bool = False", "    dpi: Optional[int] = None",
             '    dpi_formato: object = None  # "byte" usa uma escala que muda por modelo.',
             "    sem_fio: Optional[bool] = None", "", "", "MODELOS = {"]
    for pid, (nome, m) in sorted(linhas.items()):
        campos = ", ".join(f"{k}={v:#04x}" if k in ("firmware", "bateria", "carga", "taxa", "dpi") else
                           f"{k}={v!r}".replace("'", '"') for k, v in m.items() if v is not None and v is not False
                           or k == "sem_fio" and v is False)
        texto.append(f'    "{pid}": Modelo({campos}),  # {nome}')
    texto += ["}", "# Headsets que guardam a versão na memória e usam outro formato de relatório.",
              f"KRAKEN = {tuple(kraken)!r}".replace("'", '"'), ""]
    return "\n".join(texto), ignorados


if __name__ == "__main__":
    base = json.loads((RAIZ / "interface/periferic/dispositivos_db.json").read_text("utf-8"))["dispositivos"]
    with zipfile.ZipFile(Path(sys.argv[1]) / "openrazer.zip") as z:
        if z.comment.decode() != COMMIT:
            raise SystemExit("Versão incorreta do openrazer.")
        texto, ignorados = gerar(z, base)
    DESTINO.write_text(texto, "utf-8", newline="\n")
    print("Sem consulta no OpenRazer:", ", ".join(ignorados))
