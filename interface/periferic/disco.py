"""Leitura do disco para a página Armazenamento: pastas, tipos, datas e arquivos grandes. Nunca grava nada.

O Windows entrega cada pasta em blocos, já com o espaço que cada arquivo ocupa de verdade. É bem mais rápido
que perguntar arquivo por arquivo.
"""
import ctypes as c
import os
import struct
import threading
import time
from collections import Counter, deque
from ctypes import wintypes as w

GRANDE = 1 << 20       # Só estes entram na lista de arquivos.
COM_ELO = 1 << 16      # Acima disto, um arquivo com dois nomes (hard link) conta uma vez só.
FIOS = 4
_ITEM = struct.Struct("<II6qIIIBx24s2xQ")
_PASTA, _ELO, _VAZIO = 0x10, 0x400, c.c_void_p(-1).value
_ATALHOS = (0xA0000003, 0xA000000C)  # Junção e link simbólico: o conteúdo mora em outro lugar.
_EPOCA = 11644473600

TIPOS = {
    "Vídeos": "mp4 mkv avi mov wmv webm flv m4v mpg mpeg",
    "Imagens": "png jpg jpeg gif bmp webp tif tiff psd svg heic raw ico dds",
    "Áudio": "mp3 wav flac ogg m4a aac opus wma",
    "Documentos": "pdf doc docx xls xlsx ppt pptx txt md csv odt epub",
    "Compactados": "zip rar 7z gz tar xz zst bz2 cab jar pack",
    "Programas": "exe dll msi msix appx sys pyd node lib pdb ocx efi msp drv so a o obj vsix asar nupkg wasm",
    "Código": "js mjs cjs ts tsx jsx py pyc json map css html htm c h cpp hpp cs java class rs go xml yaml yml toml",
    "Dados de programas": "db sqlite dat log dmp bin etl evtx cache idx pma ldb",
    "Dados de jogos": "pak ucas utoc parc upk vpk bsa ba2 wad assets bundle bank ushaderprecache mca",
    "Modelos de IA": "gguf safetensors ckpt onnx pt pth ggml",
    "Discos e backups": "iso vhd vhdx vmdk vdi img bak wim esd",
    "Downloads incompletos": "part partial crdownload opdownload download aria2",
}
_TIPO = {e: t for t, lista in TIPOS.items() for e in lista.split()}
OUTROS = "Outros"
DO_SISTEMA = ("pagefile.sys", "hiberfil.sys", "swapfile.sys")

_k = c.WinDLL("kernel32", use_last_error=True)
_k.CreateFileW.restype = w.HANDLE
_k.CreateFileW.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, c.c_void_p, w.DWORD, w.DWORD, w.HANDLE]
_k.GetFileInformationByHandleEx.argtypes = [w.HANDLE, c.c_int, c.c_void_p, w.DWORD]
_k.CloseHandle.argtypes = [w.HANDLE]


def tipo_de(nome):
    if nome.lower() in DO_SISTEMA:
        return "Memória do Windows"
    if nome.startswith("sha256-"):  # O Ollama guarda os modelos com o nome da soma.
        return "Modelos de IA"
    return _TIPO.get(nome.rpartition(".")[2].lower(), OUTROS) if "." in nome else OUTROS


def longo(caminho):
    """Aceita caminhos com mais de 260 letras."""
    return caminho if caminho.startswith("\\\\") else "\\\\?\\"+caminho


def ler(pasta, memoria=None):
    """Itens de uma pasta: (nome, atributos, bytes, criado, modificado, etiqueta, número do arquivo)."""
    memoria = memoria or c.create_string_buffer(65536)
    h = _k.CreateFileW(longo(pasta), 1, 7, None, 3, 0x02000000, None)
    if h == _VAZIO:
        raise c.WinError(c.get_last_error())
    try:
        while _k.GetFileInformationByHandleEx(h, 10, memoria, len(memoria)):
            bloco, o = memoria.raw, 0
            while True:
                prox, _, criado, _, gravado, _, _, ocupa, atr, n, etiqueta, _, _, numero = _ITEM.unpack_from(bloco, o)
                nome = bloco[o+104:o+104+n].decode("utf-16-le", "surrogatepass")
                if nome != "." and nome != "..":
                    yield nome, atr, ocupa, criado/1e7-_EPOCA, gravado/1e7-_EPOCA, etiqueta, numero
                if not prox:
                    break
                o += prox
    finally:
        _k.CloseHandle(h)


def pasta_real(atr, etiqueta):
    return bool(atr & _PASTA) and not (atr & _ELO and etiqueta in _ATALHOS)


def _ntfs(raiz):
    nome = c.create_unicode_buffer(32)
    unidade = os.path.splitdrive(raiz)[0]+"\\"
    return bool(_k.GetVolumeInformationW(unidade, None, 0, None, None, None, nome, 32)) and nome.value == "NTFS"


class Analise:
    """Árvore de pastas em listas: o número de uma pasta é sempre maior que o da pasta que a contém."""

    def __init__(self, raiz):
        self.raiz = os.path.abspath(raiz)
        self.nome, self.pai, self.proprio, self.proprios, self.recente = [self.raiz], [0], [0], [0], [0.]
        self.total, self.quantos, self.novo = [0], [0], [0.]
        self.filhos = {}
        self.grandes = []      # (pasta, nome, bytes, criado, modificado)
        self.tipos, self.quantos_tipo, self.dias = Counter(), Counter(), Counter()
        self.negadas = []
        self.lidos = self.bytes = 0
        self._sair = threading.Event()
        self._fuso = -(time.altzone if time.localtime().tm_isdst else time.timezone)

    # ---------- leitura ----------
    def parar(self):
        self._sair.set()

    def varrer(self, progresso=None):
        """Lê tudo. Devolve False quando alguém pediu para parar."""
        ok = self._ler_de(0, progresso)
        if ok:
            self._somar(0)
        return ok

    def _ler_de(self, inicio, progresso=None):
        fila, espera, ativos = deque([(inicio, self.caminho(inicio))]), threading.Condition(), [0]
        vistos, repetidos = {} if _ntfs(self.raiz) else None, []

        def trabalhar():
            memoria = c.create_string_buffer(65536)
            tipos, n_tipo, dias, grandes, negadas = Counter(), Counter(), Counter(), [], []
            while True:
                with espera:
                    while not fila and ativos[0] and not self._sair.is_set():
                        espera.wait(.5)
                    if not fila or self._sair.is_set():
                        espera.notify_all()
                        self.tipos += tipos
                        self.quantos_tipo += n_tipo
                        self.dias += dias
                        self.grandes += grandes
                        self.negadas += negadas
                        return
                    i, pasta = fila.pop()
                    ativos[0] += 1
                sub, soma, n, novo = [], 0, 0, 0.
                try:
                    for nome, atr, ocupa, criado, gravado, etiqueta, numero in ler(pasta, memoria):
                        if atr & _PASTA:
                            if pasta_real(atr, etiqueta):
                                sub.append(nome)
                            continue
                        novo = max(novo, criado, gravado)
                        if vistos is not None and ocupa >= COM_ELO and numero:
                            este = (i, nome, ocupa, criado, gravado)
                            if vistos.setdefault(numero, este) is not este:
                                repetidos.append((numero, este))
                                continue
                        n += 1
                        soma += ocupa
                        t = tipo_de(nome)
                        tipos[t] += ocupa
                        n_tipo[t] += 1
                        dias[int((criado+self._fuso)//86400)] += ocupa
                        if ocupa >= GRANDE:
                            grandes.append((i, nome, ocupa, criado, gravado))
                except OSError:
                    negadas.append(pasta)
                self.proprio[i], self.proprios[i], self.recente[i] = soma, n, novo
                with espera:
                    base = len(self.nome)
                    self.nome += sub
                    vazios = len(sub)
                    self.pai += [i]*vazios
                    for lista in (self.proprio, self.proprios, self.total, self.quantos):
                        lista += [0]*vazios
                    self.recente += [0.]*vazios
                    self.novo += [0.]*vazios
                    if sub:
                        self.filhos[i] = list(range(base, base+vazios))
                    frente = pasta.rstrip("\\")+"\\"
                    fila.extend((base+x, frente+nome) for x, nome in enumerate(sub))
                    self.lidos += n
                    self.bytes += soma
                    ativos[0] -= 1
                    espera.notify_all()

        fios = [threading.Thread(target=trabalhar, daemon=True) for _ in range(FIOS)]
        for f in fios:
            f.start()
        for f in fios:
            while f.is_alive():
                f.join(.25)
                if progresso:
                    progresso(self.lidos, self.bytes)
        if self._sair.is_set():
            return False
        self._assentar(vistos, repetidos)
        return True

    def _assentar(self, vistos, repetidos):
        """Um arquivo com vários nomes conta no primeiro caminho em ordem alfabética, e não no que foi lido antes.
        Sem isto, duas análises seguidas mostrariam mudanças que não houve."""
        donos = {}
        for numero, este in repetidos:
            donos.setdefault(numero, [vistos[numero]]).append(este)
        trocas = {}
        for nomes in donos.values():
            dono = min(nomes, key=lambda x: os.path.join(self.caminho(x[0]), x[1]).lower())
            if dono is not nomes[0]:
                de, para, ocupa = nomes[0][0], dono[0], nomes[0][2]
                self.proprio[de] -= ocupa
                self.proprios[de] -= 1
                self.proprio[para] += ocupa
                self.proprios[para] += 1
                trocas[nomes[0]] = dono
        self.grandes = [trocas.get(g, g) for g in self.grandes]

    def _abaixo(self, i):
        lista = [i]
        for x in lista:
            lista += self.filhos.get(x, ())
        return lista

    def _somar(self, i):
        """Refaz os totais de uma pasta e de tudo dentro dela."""
        dentro = self._abaixo(i)
        for x in dentro:
            self.total[x], self.quantos[x], self.novo[x] = self.proprio[x], self.proprios[x], self.recente[x]
        for x in reversed(dentro[1:]):
            p = self.pai[x]
            self.total[p] += self.total[x]
            self.quantos[p] += self.quantos[x]
            self.novo[p] = max(self.novo[p], self.novo[x])

    def reler(self, caminho):
        """Atualiza uma pasta depois de apagar ou mover algo dentro dela."""
        i = self.achar(caminho)
        while i is None and len(os.path.dirname(caminho)) < len(caminho):
            caminho = os.path.dirname(caminho)
            i = self.achar(caminho)
        if i is None:
            return
        antes, antes_n, pai = self.total[i], self.quantos[i], self.pai[i]
        fora = set(self._abaixo(i))
        # Tipos e dias descontam só os arquivos grandes: os pequenos se acertam na próxima análise.
        for g in self.grandes:
            if g[0] in fora:
                self.tipos[tipo_de(g[1])] -= g[2]
                self.dias[int((g[3]+self._fuso)//86400)] -= g[2]
        self.grandes = [g for g in self.grandes if g[0] not in fora]
        tipos, n_tipo, dias = self.tipos.copy(), self.quantos_tipo.copy(), self.dias.copy()
        for x in fora:
            self.filhos.pop(x, None)
        if os.path.isdir(longo(caminho)):
            self._ler_de(i)
            self._somar(i)
        else:
            self.total[i] = self.quantos[i] = self.proprio[i] = self.proprios[i] = 0
            if i:
                self.filhos[pai].remove(i)
        self.tipos, self.quantos_tipo, self.dias = tipos, n_tipo, dias
        for g in self._grandes_de(i):
            self.tipos[tipo_de(g[1])] += g[2]
            self.dias[int((g[3]+self._fuso)//86400)] += g[2]
        muda, muda_n = self.total[i]-antes, self.quantos[i]-antes_n
        while i:
            i = self.pai[i]
            self.total[i] += muda
            self.quantos[i] += muda_n

    def _grandes_de(self, i):
        dentro = set(self._abaixo(i))
        return [g for g in self.grandes if g[0] in dentro]

    # ---------- consultas ----------
    def caminho(self, i):
        partes = []
        while i:
            partes.append(self.nome[i])
            i = self.pai[i]
        return os.path.join(self.raiz, *reversed(partes))

    def achar(self, caminho):
        """Número da pasta, ou None quando ela não faz parte da análise."""
        base, alvo = self.raiz.rstrip("\\").lower(), os.path.abspath(caminho).rstrip("\\").lower()
        if alvo == base:
            return 0
        if not alvo.startswith(base+"\\"):
            return None
        i = 0
        for parte in alvo[len(base)+1:].split("\\"):
            i = next((x for x in self.filhos.get(i, ()) if self.nome[x].lower() == parte), None)
            if i is None:
                return None
        return i

    def filhos_de(self, i):
        """Subpastas com conteúdo, da maior para a menor."""
        lista = [{"nome": self.nome[x], "caminho": self.caminho(x), "bytes": self.total[x], "arquivos": self.quantos[x],
                  "quando": self.novo[x], "pasta": True} for x in self.filhos.get(i, ())]
        return sorted(lista, key=lambda f: -f["bytes"])

    def dia(self, instante):
        return time.strftime("%Y-%m-%d", time.gmtime(instante+self._fuso))

    def arquivos(self, tipo=None, dia=None, dentro=None, limite=300):
        """Maiores arquivos, com filtro por tipo, dia de criação ou pasta."""
        achados = sorted(self.grandes if dentro is None else self._grandes_de(dentro), key=lambda g: -g[2])
        lista = []
        for i, nome, tam, criado, gravado in achados:
            if (tipo and tipo_de(nome) != tipo) or (dia and self.dia(criado) != dia):
                continue
            lista.append({"nome": nome, "caminho": os.path.join(self.caminho(i), nome), "bytes": tam,
                          "criado": criado, "quando": gravado, "tipo": tipo_de(nome), "pasta": False})
            if len(lista) == limite:
                break
        return lista

    def por_dia(self, dias=30):
        """Bytes dos arquivos criados em cada um dos últimos dias, do mais antigo ao mais novo."""
        hoje = int((time.time()+self._fuso)//86400)
        return [(time.strftime("%Y-%m-%d", time.gmtime(d*86400)), max(0, self.dias[d])) for d in range(hoje-dias+1, hoje+1)]

    def por_tipo(self):
        return [(t, b, self.quantos_tipo[t]) for t, b in self.tipos.most_common() if b > 0]
