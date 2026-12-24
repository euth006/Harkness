"""Prévia 2D realista dos mouses, calculada das mesmas formas do desenho ilustrado.

Nenhuma foto entra na imagem: volume, luz, cor e textura são contas sobre as peças medidas. A logo vem de desenhos/logos.py.
Uso: python tools/realista.py PASTA [nome ...]   (precisa de numpy, scipy e pillow, que o app não usa)
"""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import re
import sys

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as nd
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve

from desenhos import logos, mouses
from desenhos.base import BRANCO, CLARO, ESCURO, LINHA, MEDIO

E = 6  # pontos por unidade do desenho durante a conta; a imagem sai com metade
M = 14  # folga em volta do mouse, igual em todas: o app conta com ela (MARGEM_REALISTA em imagens.py)
PRETO, GRAFITE, NEVE = (.0105, .0110, .0125), (.030, .031, .034), (.86, .87, .885)
VERDE, AZUL = (.22, 1., .30), (.20, .72, 1.)
# Cor de um modelo à venda. O que não está aqui é preto. "peca" é a cor dos botões laterais, da roda e do trilho.
CORES = {
    "redragon-m719rgb-pro": dict(corpo=NEVE, roda=(.95, .36, .58), trilho=(.78, .79, .80), aba=NEVE),
    "logitech-g305": dict(corpo=NEVE, peca=PRETO, lateral=NEVE), "logitech-mx-ergo": dict(corpo=GRAFITE), "logitech-g602": dict(faixa=(.22, .225, .235)),
    "logitech-mx-vertical": dict(corpo=GRAFITE, faixa=(.18, .185, .19)), "corsair-m65": dict(corpo=NEVE, peca=PRETO, lateral=PRETO, aba=PRETO),
    "razer-viper-v3-pro": dict(corpo=NEVE, peca=PRETO, lateral=NEVE, trilho=NEVE), "vxe-dragonfly-r1": dict(corpo=(.66, .60, .84), peca=PRETO, lateral=PRETO, trilho=(.66, .60, .84)),
    "atk-zero": dict(corpo=(.90, .66, .65), peca=(.93, .74, .73), lateral=(.90, .66, .65), trilho=(.72, .42, .42)),
    "darmoshark-m3": dict(corpo=(.85, .82, .77), peca=(.45, .46, .48), lateral=(.42, .43, .47), trilho=(.80, .77, .72)),
    "attack-shark-r11-ultra": dict(trama=True)}
# Logo sem brilho em volta: tom e reflexo dela. Preto sobre preto fica um pouco mais claro que na foto, para dar para ver.
# No M65 branco a luz da logo é vermelha na foto. As logos que não estão aqui brilham na cor das outras luzes.
IMPRESSA = {
    "logitech-g305": ((.42, .43, .44), .5), "logitech-g602": ((.13, .132, .137), .3), "logitech-g604": ((.040, .041, .044), 1.1),
    "logitech-mx-ergo": ((.20, .20, .21), .2), "logitech-mx-vertical": ((.16, .16, .165), .3), "razer-deathadder-v3": ((.050, .051, .056), 1.2),
    "razer-mamba-2015": ((.045, .046, .050), 1.2), "razer-viper-v3-pro": ((.012, .012, .014), .3), "corsair-katar-pro": ((.032, .033, .036), 1.6),
    "darmoshark-m3": ((.95, .95, .95), .4), "corsair-m65": ((.72, .10, .05), .4), "atk-zero": ((.70, .42, .42), .5)}
# O M719 fica fora: no app ele usa a imagem que já tinha (fotos/m719.webp), a pedido do usuário.
LOTE = [n for n in mouses.DESENHOS if n in {
    "logitech-g203", "logitech-g305", "logitech-g602", "logitech-g604", "logitech-mx-ergo", "logitech-mx-vertical", "razer-basilisk-v3", "razer-mamba-2015",
    "razer-mamba-elite", "razer-deathadder-v2", "razer-deathadder-v3", "razer-viper", "razer-viper-mini", "razer-viper-v3-pro", "razer-basilisk-v2",
    "razer-cobra", "vxe-dragonfly-r1", "atk-zero", "attack-shark-r11-ultra", "darmoshark-m3"} or n.startswith("corsair-")]


def contorno(item):
    """Pontos de um elemento do SVG, já com o giro."""
    def n(nome, padrao=0.):
        m = re.search(rf'\b{nome}="([-\d.]+)"', item)
        return float(m[1]) if m else padrao
    if item.startswith("<path"):
        v = [float(x) for x in re.findall(r"-?\d+\.?\d*", re.search(r' d="([^"]+)"', item)[1])]
        p = [np.array(v[:2])]
        t = np.linspace(0, 1, 15)[1:, None]
        for i in range(2, len(v), 6):
            a, (b, c, d) = p[-1], np.array(v[i:i+6]).reshape(3, 2)
            p += list((1-t)**3*a + 3*(1-t)**2*t*b + 3*(1-t)*t*t*c + t**3*d)
        return np.array(p)
    if item.startswith("<rect"):
        x, y, w, h = n("x"), n("y"), n("width"), n("height")
        r = min(n("rx"), w/2, h/2)
        a = np.linspace(0, np.pi/2, 9)
        p = np.concatenate([np.c_[cx + r*np.cos(a+k*np.pi/2), cy + r*np.sin(a+k*np.pi/2)] for k, (cx, cy) in enumerate(
            ((x+w-r, y+h-r), (x+r, y+h-r), (x+r, y+r), (x+w-r, y+r)))])
    else:
        a = np.linspace(0, 2*np.pi, 60, endpoint=False)
        p = np.c_[n("cx") + n("rx")*np.cos(a), n("cy") + n("ry")*np.sin(a)]
    m = re.search(r"rotate\(([-\d.]+) ([-\d.]+) ([-\d.]+)\)", item)
    if m:
        g, centro = np.radians(float(m[1])), np.array([float(m[2]), float(m[3])])
        p = (p-centro) @ np.array([[np.cos(g), np.sin(g)], [-np.sin(g), np.cos(g)]]) + centro
    return p


def mascara(p, forma, largura=0):
    im = Image.new("L", forma[::-1])
    pts = [tuple(q) for q in p*E]
    if largura:
        ImageDraw.Draw(im).line(pts, 255, max(1, round(largura*E)), "curve")
    else:
        ImageDraw.Draw(im).polygon(pts, 255)
    return np.asarray(im) > 127


def mascara_logo(nome, dx, forma):
    """Cobertura da logo em cada ponto, de 0 a 1. Soma o sentido dos contornos, como o SVG faz."""
    k, voltas = 3, 0
    for parte in logos.caminho(nome, dx).split("M")[1:]:
        p = (contorno(f'<path d="M{parte}"/>') + M+2)*E*k
        x, y = p.T
        im = Image.new("1", (forma[1]*k, forma[0]*k))
        ImageDraw.Draw(im).polygon([tuple(q) for q in p], 1)
        voltas = voltas + np.asarray(im)*(1 if (x*np.roll(y, -1)-y*np.roll(x, -1)).sum() > 0 else -1)
    return (voltas != 0).reshape(forma[0], k, forma[1], k).mean((1, 3))


def volume(corpo):
    """Bojo de meia elipse: resolve a equação de uma membrana presa na borda e tira a raiz."""
    k = 5
    m = corpo[::k, ::k]
    idx = -np.ones(m.shape, int)
    ys, xs = np.nonzero(m)
    idx[ys, xs] = np.arange(len(ys))
    lin, col = [np.arange(len(ys))], [np.arange(len(ys))]
    val = [np.full(len(ys), 4.)]
    borda = np.pad(idx, 1, constant_values=-1)
    for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        viz = borda[ys+1+dy, xs+1+dx]
        ok = viz >= 0
        lin.append(np.nonzero(ok)[0]); col.append(viz[ok]); val.append(np.full(ok.sum(), -1.))
    a = coo_matrix((np.concatenate(val), (np.concatenate(lin), np.concatenate(col)))).tocsc()
    u = np.zeros(m.shape)
    u[ys, xs] = spsolve(a, np.ones(len(ys)))
    u = nd.zoom(u, k, order=1)[:corpo.shape[0], :corpo.shape[1]]
    u = np.pad(u, [(0, corpo.shape[i]-u.shape[i]) for i in (0, 1)], mode="edge")
    # Perto da borda a conta grossa serrilha: ali vale a distância até o contorno.
    dentro = nd.distance_transform_edt(corpo)
    fino = nd.gaussian_filter(u, 6)*k*k
    return np.sqrt(np.maximum(2*fino, 0)*np.clip(dentro/14, 0, 1)), dentro


def distancia(m, fora=False, margem=8):
    """Distância até a borda, em unidades do desenho. Só calcula em volta da peça, porque longe dela o valor não é usado."""
    ys, xs = np.nonzero(m.any(1))[0], np.nonzero(m.any(0))[0]
    r = np.full(m.shape, 99.)
    if len(ys):
        g = margem*E
        corte = np.s_[max(0, ys[0]-g):ys[-1]+g, max(0, xs[0]-g):xs[-1]+g]
        c = m[corte]
        r[corte] = np.where(c, 0 if fora else nd.distance_transform_edt(c), nd.distance_transform_edt(~c))/E
    return r


def gauss(x, s):
    return np.exp(-(x/s)**2)


def renderizar(nome):
    d = mouses.DESENHOS[nome]()
    tinta = CORES.get(nome, {})
    corpo_cor = np.array(tinta.get("corpo", PRETO))
    peca_cor = np.array(tinta.get("peca", corpo_cor))
    claro = corpo_cor.mean() > .4
    forma = (int((d.a+2*M+10)*E), int((d.l+2*M+4)*E))
    papel = {}
    for i, f, p in d.marcas:
        papel.update(dict.fromkeys(range(i, f), p))
    itens = []
    for i, item in enumerate(d.itens):
        cor, linha = re.search(r'fill="([^"]+)"', item)[1], re.search(r'stroke="([^"]+)"', item)[1]
        if papel.get(i) != "painel":
            itens.append((papel.get(i), contorno(item)+np.array([M+2, M+2]), None if cor == "none" else cor, linha,
                          float(re.search(r'stroke-width="([\d.]+)"', item)[1])))
    cheios = [(p, pts, cor, mascara(pts, forma)) for p, pts, cor, _, _ in itens if cor and p != "cabo"]
    corpo = np.logical_or.reduce([m for *_, m in cheios])
    # Frestas estreitas entre as peças mostram o fundo escuro do mouse, não o papel branco.
    pecas, r = corpo, 2.6*E
    folga = np.pad(corpo, 30)
    corpo = (nd.distance_transform_edt(nd.distance_transform_edt(~folga) <= r) > r)[30:-30, 30:-30] | corpo
    corpo = nd.binary_fill_holes(corpo)
    h, dentro = volume(corpo)
    h *= .62
    rodas = [m for p, _, _, m in cheios if p == "roda"]
    roda_uniao = np.logical_or.reduce(rodas) if rodas else np.zeros(forma, bool)
    maior = max(m.sum() for *_, m in cheios)
    yy, xx = np.mgrid[:forma[0], :forma[1]] / E

    base = np.broadcast_to(corpo_cor, (*forma, 3)).copy()
    base[corpo & ~pecas] = .004
    brilho = np.where(pecas, .55, .05)      # quanto reflete
    aspero = np.full(forma, 1.)       # largura do reflexo
    relevo = np.zeros(forma)
    sombra = np.ones(forma)
    emite = np.zeros((*forma, 3))
    luz_cor = np.array(VERDE if nome.startswith("razer") else AZUL)
    trama = np.zeros(forma, bool)

    def emenda(m, forca=.75, larg=.55):
        """Fresta entre duas peças: linha escura e canto arredondado dos dois lados."""
        nonlocal relevo, sombra
        dist = distancia(m)
        perto = corpo & (dentro > .8*E)
        relevo -= np.where(perto, 1.5*gauss(dist, 1.1), 0)*E*.55
        sombra *= 1 - np.where(perto, forca*gauss(dist, larg), 0)

    for i, (p, pts, cor, m) in enumerate(cheios):
        area = m.sum()
        if p == "roda":
            if cor == MEDIO:
                base[m], brilho[m], aspero[m] = (.012, .012, .014), .10, 1
                sombra[m] = 1
                relevo[m] = 0
                emenda(m, .6)
            elif cor == BRANCO:
                (y0, y1), (x0, x1) = ((v.min(), v.max()) for v in pts.T[::-1])
                t = np.clip((yy-(y0+y1)/2)/((y1-y0)/2), -1, 1)
                u = np.clip((xx-(x0+x1)/2)/((x1-x0)/2), -1, 1)
                borracha = np.array(tinta.get("roda", tinta.get("peca", (.020, .021, .023))))
                nervura = .5+.5*np.cos(2*np.pi*np.arcsin(t)*(y1-y0)/2/2.3)
                nervura = np.where(abs(u) < .68, nervura, .85)
                faixa = np.sqrt(1-.92*t*t)
                tom = (.35+.65*nervura)*(.30+.95*faixa*(1-.35*t)) * (1-.45*abs(u)**4)
                claro_roda = (.10 if claro else .035)*gauss(t+.42, .22)*(.3+.7*nervura)*(1-u*u)
                cor_roda = borracha*tom[..., None]*1.5 + claro_roda[..., None]
                base[m], brilho[m], sombra[m], relevo[m] = cor_roda[m], 0, 1, 0
                aspero[m] = -1        # já vem iluminada
            continue
        if cor == ESCURO and area < 60*E*E:
            base[m], brilho[m] = .015, .2
            continue
        if cor in (LINHA, MEDIO) and area < 40*E*E:   # pontos de aderência: covinhas rasas na mesma borracha
            relevo -= m*.55*E
            sombra *= 1-.18*m
            continue
        envolve = roda_uniao.any() and (m & roda_uniao).sum() > .6*roda_uniao.sum()
        # Primeiro a peça apaga o que ela cobre.
        relevo[m], sombra[m] = 0, 1
        if area == maior or cor == CLARO:
            base[m], brilho[m], aspero[m] = corpo_cor, .55, 1
        elif cor == LINHA:
            base[m] = tinta.get("faixa", np.minimum(corpo_cor*.6, .5) if not claro else (.05, .05, .055))
            brilho[m], aspero[m] = (1.5 if "faixa" in tinta else 1.15), .55
        elif cor == MEDIO and envolve:
            base[m], brilho[m], aspero[m] = tinta.get("trilho", (.0055, .0057, .0065)), .9, .6
            relevo[m] = -.5*E
        elif cor == MEDIO:
            base[m], brilho[m], aspero[m] = np.array(tinta.get("aba", corpo_cor*.8)), .32, 1.3
            if area > 250*E*E:
                trama |= m
        else:
            grande = area > 1500*E*E
            lateral = not grande and (pts[:, 0].mean() < 56+M or pts[:, 0].mean() > d.l-52+M)
            base[m] = corpo_cor if grande else np.array(tinta.get("lateral", peca_cor)) if lateral else peca_cor
            brilho[m], aspero[m] = (.55, 1) if grande else (.85, .75)
            if not grande:
                dist = distancia(m)
                relevo[m] += (1.5*(1-np.exp(-dist/1.3)))[m]*E
                if not lateral and not claro:
                    base[m] = base[m]*1.35+.002
        if cor != MEDIO or envolve:
            trama &= ~m
        if area != maior:
            emenda(m, .8 if cor != LINHA else .55)
    for p, pts, cor, linha, esp in itens:
        if cor or p == "cabo":
            continue
        m = mascara(pts, forma, 1)
        dist = distancia(m, True, 16)
        if p == "luz":
            if linha == BRANCO:
                emite += (1.1*gauss(dist, .9)+.35*gauss(dist, 5))[..., None]*luz_cor
        elif p == "setas":
            base += (.35*gauss(dist, .35))[..., None]
        elif not (m & roda_uniao).sum() > .7*m.sum():
            relevo -= np.where(corpo, gauss(dist, .9), 0)*E*.7*min(1, esp/1.6)
            sombra *= 1-np.where(corpo, .7*min(1, esp/1.4)*gauss(dist, .5), 0)

    if trama.any():
        g = 2.1
        a = np.sin(2*np.pi*(xx+yy)/g/1.41)*np.sin(2*np.pi*(xx-yy)/g/1.41)
        margem = np.clip(nd.distance_transform_edt(trama)/E/2-.4, 0, 1)
        relevo += a*margem*.17*E
        sombra *= 1-.22*margem*(a < 0)
    if tinta.get("trama"):            # fibra de carbono: fios cruzados em sarja
        c = np.floor(xx/4.2).astype(int), np.floor(yy/4.2).astype(int)
        urdume = (c[0]+c[1]) % 4 < 2
        fio = np.where(urdume, np.sin(np.pi*((xx/4.2) % 1)), np.sin(np.pi*((yy/4.2) % 1)))
        alvo = corpo & (aspero == 1)
        base = np.where(alvo[..., None], (np.where(urdume, .060, .010)*(.55+.45*fio))[..., None]*np.array([1, 1.01, 1.04]), base)
        brilho = np.where(alvo, 1.0, brilho); aspero = np.where(alvo, .7, aspero)

    if nome in logos.POSICOES:
        marca = mascara_logo(nome, d.dx, forma)
        if nome in IMPRESSA:
            tom, reflete = IMPRESSA[nome]
            base = base*(1-marca[..., None]) + marca[..., None]*np.array(tom)
            brilho = brilho*(1-marca) + reflete*marca
        else:
            halo_logo = nd.gaussian_filter(marca, .8*E) + .9*nd.gaussian_filter(marca, 3*E)
            emite += (.95*marca + .22*halo_logo)[..., None]*luz_cor

    alt = h + nd.gaussian_filter(relevo, 1.6)
    gy, gx = np.gradient(nd.gaussian_filter(alt, 1.2))
    nz = 1/np.sqrt(gx*gx+gy*gy+1)
    nx, ny = -gx*nz, -gy*nz
    rng = np.random.default_rng(7)     # semente fixa: a mesma entrada dá sempre a mesma imagem
    grao = nd.gaussian_filter(rng.standard_normal(forma), .9)*2.2
    ambiente = .50+.50*nz
    difusa = np.clip(nx*-.38+ny*-.50+nz*.78, 0, 1)
    rx, ry = 2*nz*nx, 2*nz*ny
    s = np.where(aspero > 0, aspero, 1)
    # Estúdio: uma caixa de luz comprida de cada lado, uma no alto à esquerda e um contraluz na borda.
    reflexo = (.30*gauss(rx+.66, .24*s)*gauss(ry+.05, .95) + .20*gauss(rx-.74, .20*s)*gauss(ry, .95)
               + .22*gauss(rx+.20, .42*s)*gauss(ry+.52, .30*s) + .05*gauss(rx, .8)*gauss(ry-.3, .6))
    borda = (1-nz)**3
    if not claro:
        reflexo *= .36
    luz = base*(ambiente*.55+difusa*.62)[..., None]
    if claro:
        escuro = base.mean(-1) < .3
        reflexo = np.where(escuro, reflexo, reflexo*.35)
        luz *= np.where(escuro, 1, 1-.34*borda-.10*(1-nz))[..., None]
    img = luz + (reflexo*brilho + (.10 if claro else .022)*borda*brilho)[..., None]*np.array([.97, .99, 1.03])
    img *= (1 + grao*np.where(aspero >= 1, .016 if claro else .075, .006 if claro else .02))[..., None]
    pronta = aspero < 0
    img[pronta] = base[pronta]
    img *= sombra[..., None]
    img = img*(1-np.clip(emite, 0, 1)*.6) + emite
    img = np.clip(img, 0, 1)

    # Sem fundo: a transparência leva o mouse, o cabo, o brilho das luzes e uma sombra leve.
    alfa = nd.gaussian_filter(corpo.astype(float), 1.0)[..., None]
    def por_cima(cor, a, fundo, af):
        """Soma uma camada às de baixo. As cores ficam multiplicadas pela transparência."""
        return cor*a + fundo*(1-a), a + af*(1-a)
    # Fora do corpo, a cor é a do ponto mais próximo dele: a borda suavizada não ganha contorno claro.
    perto = nd.distance_transform_edt(~corpo, return_distances=False, return_indices=True)
    img = img[perto[0], perto[1]]
    img = np.where(img <= .0031308, img*12.92, 1.055*np.maximum(img, 1e-6)**(1/2.4)-.055) if not claro else np.clip(img, 0, 1)**(1/1.25)
    solta = corpo.astype(float)
    af = (.30*nd.gaussian_filter(np.roll(solta, (int(3.5*E), int(1.0*E)), (0, 1)), 5*E)
          + .22*nd.gaussian_filter(np.roll(solta, int(1.2*E), 0), 1.6*E))[..., None]
    fundo = np.zeros((*forma, 3))
    halo = np.clip(nd.gaussian_filter(emite, (5, 5, 0)), 0, 1)
    ah = halo.max(-1, keepdims=True)
    fundo, af = por_cima(halo/np.maximum(ah, 1e-6), ah, fundo, af)
    for p, pts, cor, *_ in itens:
        if p == "cabo":
            pts = np.where(pts[:, 1:] > pts[:, 1].mean(), pts+[0, 14], pts)  # entra por baixo do corpo
            m = mascara(pts, forma)
            x0, x1 = pts[:, 0].min(), pts[:, 0].max()
            u = np.clip((xx-(x0+x1)/2)/((x1-x0)/2), -1, 1)
            malha = .82+.18*np.sin(2*np.pi*(yy*1.1+abs(u)*1.0))
            c = (np.sqrt(1-u*u*.95)*.022+.03*gauss(u+.35, .25)+.003)*malha
            c = np.maximum(c, 1e-6)**(1/2.4)*1.055-.055 if not claro else np.clip(c, 0, 1)**(1/1.25)
            fundo, af = por_cima(np.clip(c, 0, 1)[..., None], nd.gaussian_filter(m.astype(float), 1.0)[..., None], fundo, af)
    fundo, af = por_cima(np.clip(img, 0, 1), alfa, fundo, af)
    img = np.concatenate([np.clip(fundo/np.maximum(af, 1e-6), 0, 1), np.clip(af, 0, 1)], -1)
    ys, xs = np.nonzero(np.logical_or.reduce([corpo, *(mascara(pts, forma) for p, pts, *_ in itens if p == "cabo")]))
    # A borda recebe a mesma folga nos quatro lados.
    im = Image.new("RGBA", (int(xs.max()-xs.min()+1+2*M*E), int(ys.max()-ys.min()+1+2*M*E)))
    im.paste(Image.fromarray((img*255+.5).astype("uint8")), (int(M*E-xs.min()), int(M*E-ys.min())))
    return im.resize((im.width//2, im.height//2), Image.LANCZOS)


def _gravar(tarefa):
    pasta, nome = tarefa
    renderizar(nome).save(Path(pasta)/f"{nome}.webp", quality=92, method=6)
    return nome


if __name__ == "__main__":
    pasta, *nomes = sys.argv[1:]
    Path(pasta).mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(6) as grupo:
        for feito in grupo.map(_gravar, [(pasta, n) for n in nomes or LOTE]):
            print(feito)
