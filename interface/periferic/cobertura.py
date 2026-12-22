"""Mede quantos modelos o aplicativo e a HarknessHIDLib atendem juntos.
Um modelo só conta quando todos os seus identificadores têm driver no aplicativo
e uma ficha que o aplicativo consegue reconhecer.
"""
from collections import defaultdict
from dataclasses import dataclass

from . import ligacao
from .dispositivos import propria


@dataclass(frozen=True)
class Cobertura:
    total: int
    prontos: int
    com_driver: int
    com_ficha: int
    validados: int
    carregada: bool

    @property
    def porcentagem(self):
        return 100 * self.prontos / self.total if self.carregada and self.total else None


def reconhecivel(pid, tabela):
    """A ficha tem nome, canal ou VID da própria marca para confirmar o aparelho."""
    return any(v["nome"] or v["pagina"] is not None or propria(pid) for _, v in tabela.get(pid, ()))


def calcular(dispositivos, tabela):
    modelos = defaultdict(list)
    for pid, d in dispositivos.items():
        modelos[d["marca"], d["modelo"]].append((ligacao.driver_do_cadastro(pid, d) is not None,
                                                 reconhecivel(pid, tabela or {}), d["nivel"] == "completa"))
    grupos = [tuple(map(all, zip(*g))) for g in modelos.values()]
    return Cobertura(len(grupos), sum(d and f for d, f, _ in grupos), sum(d for d, _, _ in grupos),
                     sum(f for _, f, _ in grupos), sum(v for _, _, v in grupos), bool(tabela))
