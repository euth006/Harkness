"""Geometria paramétrica do mouse, em milímetros aproximados, sem arquivos externos."""
from functools import lru_cache
from math import sin, cos, pi, sqrt
from struct import pack
from PySide6.QtGui import QVector3D
from PySide6.QtQuick3D import QQuick3DGeometry


def sinal(v, expoente):
    return abs(v)**expoente * (-1 if v < 0 else 1)


def largura(t):
    return 32 * max(.00001, 1-abs(t)**(4 if t>0 else 2.6))**.42 * (1-.046*sin(4*t))


def corpo(u,t):
    x = largura(t)*u
    altura = (37-10*t-6*t*t)*max(.0001,1-abs(t)**4)**.24
    z = -16+altura*max(.0001,1-abs(u)**3.6)**.25
    return x, 59*t, z


def arredondado(x,y,z,a,b,c,expoente=.42):
    def ponto(i,j):
        h=(j-.5)*pi
        r=sinal(cos(h),expoente)
        return (x+a*r*sinal(cos(2*pi*i),expoente),
                y+b*r*sinal(sin(2*pi*i),expoente),z+c*sinal(sin(h),expoente))
    return ponto


def grade(funcao,n,m):
    def vetor(i,j):
        return QVector3D(*funcao(max(0,min(1,i)), max(0,min(1,j))))
    vertices=bytearray()
    indices=bytearray()
    for j in range(m+1):
        for i in range(n+1):
            u,v=i/n,j/m
            p=vetor(u,v)
            dx=vetor(u+.0001,v)-vetor(u-.0001,v)
            dy=vetor(u,v+.0001)-vetor(u,v-.0001)
            normal=QVector3D.crossProduct(dx,dy).normalized()
            vertices.extend(pack("<8f",p.x(),p.y(),p.z(),normal.x(),normal.y(),normal.z(),.51+p.x()*.0072,.494+p.y()*.00738))
            if i<n and j<m:
                k=j*(n+1)+i
                indices.extend(pack("<6H",k,k+1,k+n+1,k+1,k+n+2,k+n+1))
    return bytes(vertices),bytes(indices)


def pecas():
    def casco(i,j):
        x,y,z=corpo(i*2-1,j*2-1)
        return x*.982,y*.986,z-1.4
    yield casco,64,88
    for lado in (-1,1):
        def clique(i,j,l=lado):
            u=(i if l==1 else 1-i)
            t=.169+.81*j+.102*u*u*(1-j)
            w=largura(t)
            return corpo(l*(min(.95,6.6/w)*(1-u)+.995*u),t)
        yield clique,24,36
    def roda(i,j):
        h=i*2*pi
        r=9.2+.36*cos(h*32)
        return 9*(j-.5), 32+r*sin(h), 12+r*cos(h)
    yield roda,192,2
    for y in (4,-12,20):
        yield arredondado(-31.5,y,-1,2.6,6.8,3.1),24,12
    for y in (9,-4):
        yield arredondado(0,y,corpo(0,y/59)[2]+.65,3.6,5.4,1.7),20,12
    def palma(i,j):
        u=2*i-1
        return corpo(.997*u,-.999+j*(1.153+.102*u*u))
    yield palma,56,60
    def faixa(i,j):
        t=j*1.10-.12
        return corpo((2*i-1)*min(.94,6/ largura(t)),t)
    yield faixa,10,40
    yield arredondado(0,32,11,5.6,11,3),32,12
    def aro(i,j):
        t=sin(2*pi*i)*.998
        return (largura(t)*(1 if cos(2*pi*i)>0 else -1),59*t,-14+j*1.6)
    yield aro,160,1
    # Dois chevrons sobre a curvatura da palma.
    for y in (-32,-37):
        def emblema(i,j,y=y):
            u=(2*i-1)*7
            t=(y+abs(u)*.56+j*2.4)/59
            x,yy,z=corpo(u/largura(t),t)
            return x,yy,z+.3
        yield emblema,16,2
    yield arredondado(0,0,-16,29,54,2.2,.72),48,12


def m719():
    # Coordenadas locais da foto superior, aproximadas em milímetros.
    def superficie(x,y):
        t=y/59
        u=min(1,abs(x)/max(.1,largura719(t)))
        h=37-8*t-6*t*t
        return x,y,-14+h*max(.001,1-abs(t)**5)**.23*max(.0001,1-u**4)**.22

    def largura719(t):
        return 31.9*(1-.06*t)*max(.00001,1-abs(t)**(5 if t>0 else 2.5))**.46

    def topo(i,j):
        t=j*1.998-.999
        return superficie((2*i-1)*largura719(t),59*t)

    def base(i,j):
        x,y,z=topo(i,j)
        return .997*x,.997*y,z-.55

    yield base,72,98
    for lado in (-1,1):
        def botao(i,j,l=lado):
            u=i if l==1 else 1-i
            inicio=11.4+6.2*u*u
            y=inicio+j*(58.87-inicio)
            w=largura719(y/59)
            x=min(w*.94,4.8 if y<22 else 6.6)
            return superficie(l*(x+(.953*w-x)*u),y)
        yield botao,36,55
    def roda(i,j):
        h=i*2*pi
        r=10+.25*cos(30*h)
        return 8.2*(j-.5),36+r*sin(h),11+r*cos(h)
    yield roda,180,6
    for y in (5,-10,22):
        yield arredondado(-largura719(y/59)+.18,y,1,1.9,6.6,2.9,.54),28,16
    for y in (13,0):
        yield arredondado(0,y,superficie(0,y)[2]+.35,2.45,5.25,1.15,.66),28,16
    def palma(i,j):
        u=2*i-1
        y=-58.93+j*(69.95+6.2*u*u)
        return superficie(.953*u*largura719(y/59),y)
    yield palma,80,82
    def faixa(i,j):
        y=11+j*47.88
        return superficie((2*i-1)*min(largura719(y/59)*.92,4.6 if y<22 else 6.45),y)
    yield faixa,18,54
    yield arredondado(0,36,11,5.2,11,3),32,12
    def borda(i,j):
        t=.32-1.319*sin(pi*i)
        x=largura719(t)*(1 if i<.5 else -1)*1.002
        return x,t*59,-4+j*1.25
    yield borda,170,2
    yield from list(pecas())[13:]


@lru_cache(maxsize=2)
def dados(branco=False):
    return [grade(f,n,m) for f,n,m in (m719() if branco else pecas())]


def criar(branco=False):
    partes=[]
    for vertices,indices in dados(branco):
        g=QQuick3DGeometry()
        g.setStride(32)
        g.setBounds(QVector3D(-40,-65,-25),QVector3D(40,65,30))
        g.setVertexData(vertices)
        g.setIndexData(indices)
        a=g.Attribute
        g.addAttribute(a.Semantic.PositionSemantic,0,a.ComponentType.F32Type)
        g.addAttribute(a.Semantic.NormalSemantic,12,a.ComponentType.F32Type)
        g.addAttribute(a.Semantic.TexCoord0Semantic,24,a.ComponentType.F32Type)
        g.addAttribute(a.Semantic.IndexSemantic,0,a.ComponentType.U16Type)
        g.setPrimitiveType(g.PrimitiveType.Triangles)
        partes.append(g)
    return partes


def extras(quantos):
    """Lugares ilustrativos do botão 9 em diante: duas fileiras na lateral do polegar, à esquerda."""
    lugares=[]
    for k in range(quantos):
        y,z=26-9*(k//2),(7,-9)[k%2]
        lugares.append([-largura(y/59)*(.955 if z>0 else .99),y,z])
    return lugares
