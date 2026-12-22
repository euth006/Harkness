"""Representação esquemática da opção padrão de layouts VIA em formato KLE."""
import hashlib
import re


def moldura(largura, altura, teclas):
    # O Qt trata "100%" como 100 pontos, por isso o fundo usa a medida exata.
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {largura:g} {altura:g}">'
            f'<rect width="{largura:g}" height="{altura:g}" rx="7" fill="#354452"/>'
            f'<g fill="#c2ced9">{teclas}</g></svg>').encode()


def esquema(filas):
    y = 0
    teclas = []
    for fila in filas:
        x = 0
        op = {}
        for item in fila:
            if isinstance(item, dict):
                if item.keys() & {"rx","ry","r","d"}:
                    return
                op.update(item)
                x += item.get("x", 0)
                y += item.get("y", 0)
                continue
            w, h = op.get("w",1), op.get("h",1)
            linhas = item.split("\n")
            opcao = linhas[3] if len(linhas)>3 else ""
            if opcao and not re.fullmatch(r"\d+,\d+", opcao):
                return
            if not opcao or opcao.endswith(",0"):
                if not re.fullmatch(r"\d+,\d+",linhas[0]):
                    return
                caixas = [(x,y,w,h)]
                if "w2" in op:
                    caixas.append((x+op.get("x2",0),y,op["w2"],op.get("h2",h)))
                if any(min(a+c,i+k)-max(a,i)>.01 and min(b+d,j+l)-max(b,j)>.01
                       for a,b,c,d in caixas for i,j,k,l in teclas):
                    return
                teclas.extend(caixas)
            x += w
            op = {}
        y += 1
    if len(teclas)<30:
        return
    esq = min(t[0] for t in teclas)
    topo = min(t[1] for t in teclas)
    largura = max(x+w for x,y,w,h in teclas)-esq
    altura = max(y+h for x,y,w,h in teclas)-topo
    if largura>26 or altura>9:
        return
    rects = "".join(f'<rect x="{(x-esq)*24+6:g}" y="{(y-topo)*24+6:g}" width="{w*24-3:g}" height="{h*24-3:g}" rx="3"/>' for x,y,w,h in teclas)
    return moldura(largura*24+9, altura*24+9, rects)


def ilustrar(registro, z, destino):
    caminho = registro["origem"].split(":",1)[1]
    import json
    dados = json.loads(z.read(z.namelist()[0]+caminho))
    svg = esquema(dados.get("layouts",{}).get("keymap", []))
    if svg:
        digest = hashlib.sha256(svg).hexdigest()
        nome = f"via-{digest[:16]}.svg"
        (destino/nome).write_bytes(svg)
        registro["imagem"] = dict(arquivo=nome, origem=registro["origem"], licenca="GPL-3.0", sha256=digest)
