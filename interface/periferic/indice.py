"""Índice em memória. Uma linha por identificador, agregação por marca e modelo."""
from collections import defaultdict
from dataclasses import dataclass
from functools import lru_cache
import re
import unicodedata

from . import transportes

CATEGORIAS = dict(mouse="Mouse", teclado="Teclado", headset="Headset", fone="Fone de ouvido",
                  microfone="Microfone", controle="Controle", receptor="Receptor USB", outro="Outro")
CONEXOES = {"usb":"USB", "bluetooth":"Bluetooth", "24ghz":"Wireless 2,4 GHz",
            "p2":"P2", "p3":"P3", "p2p3":"P2 / P3", "interno":"Interno do notebook"}
NIVEIS = dict(completa="Completa", parcial="Parcial", generica="Genérica",
              experimental="Experimental", incompativel="Incompatível", desconhecida="Desconhecida")
RECURSOS = dict(bateria="Bateria", iluminacao="Iluminação", dpi="DPI", polling="Taxa de consulta",
                botoes="Botões", remapeamento="Remapeamento", memoria="Memória interna",
                volume="Volume", microfone="Microfone", firmware="Leitura de firmware",
                atualizar_firmware="Atualização de firmware", vibracao="Vibração", perfil="Perfis",
                ponteiro="Ponteiro do Windows")


@lru_cache(maxsize=8192)
def normal(s):
    return re.sub("[^a-z0-9]", "", unicodedata.normalize("NFKD",s.casefold()))


def conexao(s):
    k = normal(s)
    return {"semfio":"24ghz","wireless24ghz":"24ghz","bt":"bluetooth","comfio":"usb"}.get(k,k)


def buscar(q):
    q = re.sub(r"(?:\b(?:vid|pid)[_ :\-]*|0x)(?=[0-9a-f]{4})"," ",q.lower())
    return normal(q), [normal(p) for p in q.split() if normal(p)]


@dataclass
class Linha:
    pid: str
    dados: dict
    nome: str
    marca: str
    tipo: str
    nivel: str
    links: frozenset
    indice: str
    conexao: str = ""

    @property
    def chave(self):
        return self.marca, self.dados["modelo"]

    def aceita(self, termo):
        inteiro, partes = termo
        return inteiro in self.indice or all(t in self.indice for t in partes)


def linha(pid,d,tipos=()):
    marca, nome, tipo = d["marca"], d["modelo"], d["tipo"]
    if normal(nome).startswith(normal(marca)) and nome.casefold().startswith(marca.casefold()+" "):
        nome = nome[len(marca):].strip()
    links = frozenset(map(conexao,tipos or d.get("conexoes",[])))
    nivel = normal(d.get("nivel",""))
    if nivel not in NIVEIS:
        nivel = "desconhecida"
    campos = [marca,nome,CATEGORIAS[tipo],pid,d.get("protocolo",""),d.get("driver",""),
              d.get("layout",""),d.get("subcategoria",""), *[f"{p:04x}" for p in d.get("pids",[]) if isinstance(p,int)],
              *[CONEXOES.get(c,c) for c in sorted(links)]]
    if "24ghz" in links:
        campos.append("sem fio 2.4 GHz")
    if d.get("protocolo","").startswith("hidpp"):
        campos.append("hid++")
    descricao = transportes.descrever(tipos)
    return Linha(pid,d,nome,marca,tipo,nivel,links," ".join(map(normal,[*campos,descricao]))+" "+normal(marca+nome),descricao)


def agrupar(linhas, chave):
    grupos = defaultdict(list)
    for l in linhas:
        grupos[chave(l)].append(l)
    return list(grupos.values())


def resumo(linhas):
    return (len({l.marca for l in linhas}),len({l.chave for l in linhas}),
            len({l.chave for l in linhas if l.nivel in ("completa","parcial")}),
            len({l.dados["driver"] for l in linhas}),
            len({l.dados["imagem"]["sha256"] for l in linhas if l.dados.get("imagem")}))


class Indice:
    def __init__(self,pacote):
        self.pacote = pacote
        tipos = transportes.todos(pacote["dispositivos"])
        self.linhas = [linha(pid,d,tipos[pid]) for pid,d in pacote["dispositivos"].items()]
        self.resumo = resumo(self.linhas)
        self.data = max(l.dados["atualizado"] for l in self.linhas)
        self.multi = {g[0].chave for g in agrupar(self.linhas,lambda l:l.chave)
                      if len(set().union(*(l.links for l in g)))>1}

    def consultar(self, modo, texto="", tipo="", link="", nivel="", ordem="", marca=""):
        termo = buscar(texto)
        def aceita(l):
            if (marca and marca!=l.marca) or (tipo and tipo!=l.tipo) or (nivel and nivel!=l.nivel):
                return False
            if link=="multi":
                return l.chave in self.multi
            if link=="p2p3":
                return bool(l.links & {"p2","p3","p2p3"})
            return not link or link in l.links
        linhas = [l for l in self.linhas if aceita(l) and l.aceita(termo)]
        if modo=="marcas":
            return sorted(agrupar(linhas,lambda l:l.marca),
                          key=lambda g:(normal(g[0].marca)!=termo[0],normal(g[0].marca)))
        if modo=="ids":
            grupos = [[l] for l in linhas]
        else:
            grupos = agrupar(linhas,lambda l:l.chave)
        def chave(g):
            l = g[0]
            prefixo = {"arte":not any(x.dados.get("imagem") for x in g),"marca":normal(l.marca),"tipo":CATEGORIAS[l.tipo],
                       "nivel":list(NIVEIS).index(l.nivel)}.get(ordem,"")
            return prefixo,normal(l.nome),normal(l.marca),l.pid
        return sorted(grupos,key=chave)
