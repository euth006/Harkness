"""Gera interface/periferic/drivers/marcas_modelos.py a partir do ckb-next e do libratbag.
Uso: python tools/gerar_marcas.py <pasta com ckb-next.zip e libratbag.zip, a mesma de gerar_base.py>
"""
import json
import re
import sys
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
DESTINO = RAIZ / "interface/periferic/drivers/marcas_modelos.py"
COMMITS = {"ckb-next": "e22eaf2fba7f93764b4c6d4413bb83eeca75d10a", "libratbag": "f77322f9c8fa3d6ef27685628a5bed8080954ac9"}


def corsair(z, base):
    h = z.read(z.namelist()[0] + "src/daemon/usb.h").decode()
    ids = {n: "1b1c:" + v.lower() for n, v in re.findall(r"#define (P_\w+)\s+0x(\w+)", h)}

    def grupo(macro):
        return {ids[n] for n in re.findall(r"\bP_\w+", re.search(rf"#define {macro}\(.*", h)[0]) if n in ids}
    antigos, bragi, sem_fio, receptores = map(grupo, ("IS_LEGACY", "USES_BRAGI", "IS_WIRELESS", "IS_DONGLE"))
    # Os mais antigos só aceitam comandos USB fora do HID, que o Windows não libera.
    return {p: ("bragi" if p in bragi else "nxp", p in sem_fio, p in receptores)
            for p in sorted(ids.values()) if p in base and p not in antigos}


def libratbag(z, base, driver):
    for nome in sorted(n for n in z.namelist() if n.endswith(".device")):
        t = z.read(nome).decode()
        if not re.search(rf"^Driver={driver}$", t, re.M):
            continue
        campos = dict(re.findall(r"^(\w+)=(.+)$", t, re.M))
        for pid in re.findall(r"usb:(\w{4}:\w{4})", campos["DeviceMatch"]):
            if pid in base:
                yield pid, campos


def gerar(ckb, ratbag, base):
    asus, steel = {}, {}
    for pid, c in libratbag(ratbag, base, "asus"):
        extras = set(c.get("Quirks", "").split(";"))
        if "OMNI_RECEIVER" in extras:
            continue  # Fica atrás de um receptor compartilhado, com outro identificador.
        asus[pid] = (int(c["Dpis"]), int(re.search(r":(\d+)", c["DpiRange"])[1]), "DOUBLE_DPI" in extras,
                     "SEPARATE_XY_DPI" in extras, "SETTINGS_V2" in extras)
    for pid, c in libratbag(ratbag, base, "steelseries"):
        if int(c["DeviceVersion"]) < 4:  # O protocolo 4 não tem nenhuma leitura conhecida.
            steel[pid] = int(c["DeviceVersion"])
    linhas = ['"""Gerado por tools/gerar_marcas.py. Não edite.',
              f"Fontes: ckb-next/ckb-next, src/daemon/usb.h, commit {ckb.comment.decode()} (GPL-2.0),",
              f"e libratbag/libratbag, data/devices, commit {ratbag.comment.decode()} (MIT).", '"""']
    for titulo, nome, dados in (
            ("Protocolo, se tem bateria e se é o receptor.", "CORSAIR", corsair(ckb, base)),
            ("Quantidade de DPIs, DPI máximo, passo dobrado, eixos separados e formato novo.", "ASUS", asus),
            ("Versão do protocolo.", "STEELSERIES", steel)):
        linhas += [f"# {titulo}", nome + " = {",
                   *(f'    "{p}": {v!r},'.replace("'", '"') + f"  # {base[p]['modelo']}" for p, v in sorted(dados.items())), "}"]
    return "\n".join(linhas) + "\n"


if __name__ == "__main__":
    base = json.loads((RAIZ / "interface/periferic/dispositivos_db.json").read_text("utf-8"))["dispositivos"]
    pasta = Path(sys.argv[1])
    with zipfile.ZipFile(pasta / "ckb-next.zip") as ckb, zipfile.ZipFile(pasta / "libratbag.zip") as ratbag:
        for nome, z in (("ckb-next", ckb), ("libratbag", ratbag)):
            if z.comment.decode() != COMMITS[nome]:
                raise SystemExit(f"Versão incorreta do {nome}.")
        DESTINO.write_text(gerar(ckb, ratbag, base), "utf-8", newline="\n")
