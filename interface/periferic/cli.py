"""Diagnóstico local do OpenPeriferic. AGPL-3.0."""
import argparse
import json
from dataclasses import asdict

from contrato import ErroDispositivo
from .backend import BackendHid


def main():
    parser = argparse.ArgumentParser()
    comandos = parser.add_subparsers(dest="comando", required=True)
    comandos.add_parser("listar")
    comandos.add_parser("estado").add_argument("id", type=str.lower)
    args = parser.parse_args()
    backend = BackendHid()
    codigo = 0
    try:
        if args.comando == "listar":
            resultado = [asdict(i) for i in backend.listar()]
        else:
            estado = backend.estado(args.id)
            resultado = asdict(estado)
            codigo = int(not estado.online)
    except ErroDispositivo as exc:
        resultado = {"erro": str(exc)}
        codigo = 1
    finally:
        backend.fechar()
    print(json.dumps(resultado, default=sorted, ensure_ascii=False, indent=2))
    return codigo


if __name__ == "__main__":
    raise SystemExit(main())
