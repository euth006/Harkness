"""Diagnóstico local do OpenPeriferic. AGPL-3.0."""
import argparse
import json
import re
from pathlib import Path
from dataclasses import asdict

from contrato import Conexao, ErroDispositivo
from .backend import BackendHid
from .drivers import teclado
from . import bateria_windows, conexoes


def diagnosticar_usb(pid, itens):
    """Registra metadados e, no GD68, a resposta curta de diagnóstico."""
    caminhos = {conexoes.caminho(d) for d in teclado.colecoes_usb(pid, itens)}
    resultado = []
    for path in sorted(caminhos - {""}):
        partes = path.split("#")
        hardware = partes[1] if len(partes) > 1 else ""
        info = {"interface": "/".join(re.findall(r"mi_[0-9a-f]{2}|col[0-9a-f]{2}", hardware))}
        try:
            info["nivel"] = bateria_windows.padrao(path, info, pid)
        except OSError as exc:
            info["erro"] = f"Windows {getattr(exc, 'winerror', None) or exc.errno}"
        resultado.append(info)
    return resultado


def teclados(backend, detalhar=False):
    return baterias(backend, somente_teclados=True, detalhar=detalhar)


def baterias(backend, somente_teclados=False, detalhar=False):
    """Uma amostra por periférico, sem caminhos HID ou números de série."""
    resultado = []
    for info in backend.listar(rapido=True):
        if info.tipo not in ("teclado", "mouse", "headset") or (somente_teclados and info.tipo != "teclado"):
            continue
        item = dict(id=info.id, nome=info.nome, conexao=info.conexao,
                    bateria_percent=None, fonte_bateria=None)
        if not somente_teclados:
            item.update(tipo=info.tipo, marca=info.marca, bateria_estado="desconhecido")
        if info.suportado:
            try:
                estado = backend.estado(info.id)
                if not somente_teclados:
                    item.update(bateria_estado=estado.bateria_estado, online=estado.online)
                item.update(bateria_percent=estado.bateria_percent,
                            fonte_bateria=estado.fonte_bateria or None,
                            avisos=estado.avisos)
                if detalhar and info.tipo == "teclado" and estado.conexao != Conexao.BLUETOOTH and estado.bateria_percent is None:
                    item["interfaces"] = diagnosticar_usb(*backend._rotas[info.id])
            except ErroDispositivo as exc:
                item["avisos"] = [str(exc)]
        resultado.append(item)
    return resultado


def main():
    parser = argparse.ArgumentParser()
    comandos = parser.add_subparsers(dest="comando", required=True)
    comandos.add_parser("listar")
    comandos.add_parser("diagnostico")
    comandos.add_parser("baterias")
    comandos.add_parser("teclados").add_argument("--diagnostico", action="store_true")
    comandos.add_parser("estado").add_argument("id", type=str.lower)
    args = parser.parse_args()
    backend = BackendHid()
    codigo = 0
    try:
        if args.comando == "listar":
            resultado = [asdict(i) for i in backend.listar()]
        elif args.comando == "diagnostico":
            from .diagnostico import analisar
            resultado = [analisar(i, itens=backend._rotas.get(i.id,(None,()))[1])
                         for i in backend.listar(rapido=True)]
        elif args.comando == "baterias":
            resultado = baterias(backend)
        elif args.comando == "teclados":
            resultado = teclados(backend, args.diagnostico)
            if args.diagnostico:
                arquivo = Path(__file__).resolve().parents[2] / "DiagnosticoTeclado.log"
                try:
                    arquivo.write_text(json.dumps(resultado, ensure_ascii=False, indent=2), encoding="utf8")
                    print("Relatorio local atualizado em DiagnosticoTeclado.log")
                except OSError as exc:
                    print(f"Falha ao salvar o relatorio local: {exc}")
                for item in resultado:
                    interfaces = item.pop("interfaces", None)
                    if interfaces is not None:
                        item["interfaces_consultadas"] = len(interfaces)
                        item["falhas_de_acesso_ou_descritor"] = sum("erro" in d for d in interfaces)
                        item["campos_de_bateria"] = sum(len(d.get("campos_bateria", [])) for d in interfaces)
        else:
            backend.listar(rapido=True)
            estado = backend.estado(args.id)
            resultado = asdict(estado)
            codigo = int(not estado.online)
    except ErroDispositivo as exc:
        resultado = {"erro": str(exc)}
        codigo = 1
    finally:
        backend.fechar()
    print(json.dumps(resultado, default=sorted, indent=2))
    return codigo


if __name__ == "__main__":
    raise SystemExit(main())
