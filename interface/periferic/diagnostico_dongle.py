"""Observação local e limitada da coleção proprietária FF01 do receptor."""
import json
from pathlib import Path
from time import monotonic


def observar(hid):
    canais = {d["path"] for d in hid.enumerate(0x25a7, 0xfa70)
              if d.get("usage_page") == 0xff01 and d.get("usage") == 0
              and d.get("path") and b"&mi_01&col02#" in d["path"].lower()}
    if len(canais) != 1:
        return {"erro": "Canal FF01 ausente ou ambiguo. Nenhuma leitura realizada."}
    canal = hid.device()
    canal.open_path(canais.pop())
    fases = []
    try:
        for texto, segundos in (("Deixe o teclado ligado.", 5),
                                ("DESLIGUE o teclado pelo interruptor.", 5),
                                ("LIGUE o teclado novamente.", 10)):
            print(texto, f"({segundos} s)", flush=True)
            fase = {"instrucao": texto, "recebidos": 0, "amostras": []}
            fases.append(fase)
            inicio = monotonic()
            while (restante := segundos - (monotonic() - inicio)) > 0:
                pacote = bytes(canal.read(8, max(1, int(restante * 1000))))
                if not pacote:
                    continue
                fase["recebidos"] += 1
                if len(fase["amostras"]) < 16:
                    fase["amostras"].append([round(monotonic()-inicio, 3), pacote.hex()])
    finally:
        canal.close()
    return {"fases": fases, "total": sum(f["recebidos"] for f in fases)}


if __name__ == "__main__":
    import hid
    try:
        resultado = observar(hid)
    except (OSError, ValueError):
        resultado = {"erro": "Falha ao abrir ou ler o canal FF01."}
    arquivo = Path(__file__).resolve().parents[2] / "DiagnosticoDongle.log"
    arquivo.write_text(json.dumps(resultado, indent=2), encoding="utf8")
    print(resultado.get("erro") or f"Pacotes recebidos: {resultado['total']}")
    print("Teste concluido. Relatorio salvo em DiagnosticoDongle.log")
