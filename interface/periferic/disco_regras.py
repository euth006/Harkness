"""O que cada pasta é, o que pode ser limpo e o que nunca pode ser apagado."""
import ctypes as c
import glob
import os
import re
import sys
import time
from dataclasses import dataclass, field

from . import disco
from .disco import DO_SISTEMA

MB = 1 << 20
CATEGORIAS = ("Windows", "Programas", "Jogos", "IAs", "Arquivos pessoais", "Temporários e caches", "Outros")
# Na raiz de qualquer disco: pertencem ao Windows.
RESERVADAS = DO_SISTEMA + ("system volume information", "$recycle.bin", "recovery", "boot", "bootmgr", "efi", "config.msi",
                           "$winreagent", "documents and settings", "msocache", "dumpstack.log", "dumpstack.log.tmp")
PESSOAIS = ("Desktop", "Documents", "Downloads", "Pictures", "Videos", "Music", "Saved Games", "Contacts", "Favorites",
            "Links", "Searches", "OneDrive", "AppData", "AppData\\Local", "AppData\\LocalLow", "AppData\\Roaming",
            "AppData\\Local\\Microsoft", "AppData\\Local\\Packages", "AppData\\Local\\Programs", "AppData\\Roaming\\Microsoft")


@dataclass
class Lugares:
    """Onde ficam as pastas do Windows neste computador."""
    raiz: str
    perfil: str
    local: str
    roaming: str
    temp: str
    windows: str
    dados: str
    programas: list
    harkness: str
    pessoais: list = field(default_factory=list)

    def expandir(self, modelo):
        """Troca {p}, {l}… pelas pastas e devolve só o que existe."""
        achados = []
        for g in self.programas:
            nomes = {"p": self.perfil, "l": self.local, "r": self.roaming, "w": self.windows, "d": self.dados,
                     "t": self.temp, "g": g, "raiz": self.raiz}
            partes = re.split(r"\{(\w+)\}", modelo)
            texto = "".join(glob.escape(nomes[x]) if n % 2 else x for n, x in enumerate(partes))
            achados += [os.path.normpath(a) for a in glob.glob(texto, include_hidden=True)]
        return list(dict.fromkeys(achados))


def atuais(raiz="C:\\"):
    ler, perfil = os.environ.get, os.path.expanduser("~")
    local, roaming = ler("LOCALAPPDATA", perfil+"\\AppData\\Local"), ler("APPDATA", perfil+"\\AppData\\Roaming")
    pessoais = []
    try:
        import winreg
        # Documentos, Vídeos etc. podem ter sido levados para outro disco.
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as k:
            for n in range(winreg.QueryInfoKey(k)[1]):
                valor = winreg.EnumValue(k, n)[1]
                if isinstance(valor, str) and valor:
                    pessoais.append(os.path.expandvars(valor))
    except OSError:
        pass
    aplicativo = os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else os.path.abspath(__file__+"/../../..")
    return Lugares(raiz=raiz, perfil=perfil, local=local, roaming=roaming, temp=os.path.realpath(ler("TEMP", local+"\\Temp")),
                   windows=ler("SystemRoot", "C:\\Windows"), dados=ler("ProgramData", "C:\\ProgramData"),
                   programas=list(dict.fromkeys(filter(None, (ler("ProgramW6432"), ler("ProgramFiles"), ler("ProgramFiles(x86)"))))),
                   harkness=aplicativo, pessoais=pessoais)


# ---------- proteção ----------
def _chave(caminho):
    return os.path.normcase(os.path.abspath(caminho)).rstrip("\\")


def _dentro(caminho, pasta):
    return caminho == pasta or caminho.startswith(pasta+"\\")


def protegido(caminho, lugares, apps=()):
    """Motivo para não apagar nem mover, ou "" quando pode. Na dúvida, protege."""
    if not re.match(r"^[A-Za-z]:\\", caminho.replace("/", "\\")) or ":" in caminho[2:]:
        return "Este caminho não é de um disco deste computador."
    alvo = _chave(caminho)
    if _chave(os.path.realpath(os.path.dirname(alvo))) != os.path.dirname(alvo).rstrip("\\"):
        return "O caminho passa por um atalho de pasta."
    unidade, raiz = os.path.splitdrive(alvo)[0], _chave(lugares.raiz)
    if alvo in (unidade, raiz):
        return "É o disco inteiro."
    for base in (unidade, raiz):
        if alvo.startswith(base+"\\") and alvo[len(base)+1:].split("\\")[0] in RESERVADAS:
            return "O Windows precisa deste item."
    perfil = _chave(lugares.perfil)
    usuarios = os.path.dirname(perfil)
    # Nada aqui dentro sai.
    fechadas = [lugares.windows, lugares.dados+"\\Microsoft", lugares.local+"\\Microsoft\\Windows",
                lugares.local+"\\Microsoft\\WindowsApps", *(g+"\\WindowsApps" for g in lugares.programas)]
    if any(_dentro(alvo, _chave(f)) for f in fechadas):
        return "O Windows precisa deste item."
    if _dentro(alvo, _chave(lugares.harkness)):
        return "É o Harkness em uso."
    if _dentro(alvo, usuarios) and not _dentro(alvo, perfil) and not alvo.startswith(usuarios+"\\public\\"):
        return "Pertence a outra conta deste computador."
    if os.path.dirname(alvo) == perfil and os.path.basename(alvo).startswith("ntuser"):
        return "Guarda as configurações da sua conta."
    # Estas podem ser esvaziadas aos poucos, mas não somem inteiras. Quem as contém também não.
    guardadas = [*fechadas, lugares.harkness, lugares.perfil, usuarios+"\\public", lugares.temp, lugares.local, lugares.roaming,
                 lugares.dados, *lugares.programas, *(g+"\\Common Files" for g in lugares.programas),
                 *(lugares.perfil+"\\"+p for p in PESSOAIS), *lugares.pessoais]
    if any(_dentro(_chave(g), alvo) for g in guardadas):
        return "É uma pasta principal do Windows ou da sua conta. Escolha itens dentro dela."
    for a in apps:
        pasta = a.get("pasta") and _chave(a["pasta"])
        if pasta and len(pasta) > 3 and pasta not in (_chave(g) for g in lugares.programas) and (_dentro(alvo, pasta) or _dentro(pasta, alvo)):
            return f"Faz parte de {a['nome']}. Desinstale pelo Windows."
    return ""


def de_programa(caminho, lugares):
    """Verdadeiro quando apagar pode mexer com um programa: vale um aviso a mais."""
    alvo = _chave(caminho)
    return any(_dentro(alvo, _chave(p)) for p in (lugares.perfil+"\\AppData", lugares.dados, *lugares.programas)) or \
        alvo.startswith(_chave(lugares.perfil)+"\\.")


# ---------- IAs ----------
# nome: (programas que indicam "aberta", pastas do programa, pastas de modelos e dados)
IAS = {
    "Ollama": (("ollama.exe", "ollama app.exe"), ("{l}/Programs/Ollama", "{l}/Ollama"), ("{p}/.ollama",)),
    "LM Studio": (("lm studio.exe",), ("{l}/Programs/LM Studio", "{r}/LM Studio", "{g}/LM Studio"), ("{p}/.lmstudio", "{p}/.cache/lm-studio")),
    "Hermes": (("hermes.exe", "hermes desktop.exe"), ("{l}/hermes", "{p}/.hermes"), ()),
    "Claude": (("claude.exe",), ("{l}/AnthropicClaude", "{l}/Programs/Claude", "{p}/.local/share/claude"),
               ("{p}/.claude", "{p}/.claude-mem", "{l}/Claude-Data", "{r}/Claude", "{l}/Packages/Claude_*", "{t}/claude")),
    "ChatGPT e Codex": (("codex.exe", "chatgpt.exe"),
                        ("{r}/npm/node_modules/@openai", "{p}/.vscode/extensions/openai.*", "{r}/Code/agent-host/sdk-cache/codex"),
                        ("{p}/.codex", "{l}/Packages/OpenAI.*")),
    "GitHub Copilot": (("copilot-runtime.exe", "github copilot.exe"),
                       ("{l}/Programs/GitHub Copilot", "{l}/copilot-sdk", "{p}/.vscode/extensions/github.copilot*"), ("{p}/.copilot",)),
    "DeepSeek": (("deepseek.exe", "deepseek harness.exe"), ("{l}/Programs/DeepSeek*", "{r}/DeepSeek*"), ("{p}/.deepseek",)),
    "Cursor": (("cursor.exe",), ("{l}/Programs/cursor", "{p}/.cursor"), ("{r}/Cursor",)),
    "Windsurf": (("windsurf.exe",), ("{l}/Programs/Windsurf", "{p}/.windsurf"), ("{r}/Windsurf", "{p}/.codeium")),
    "Gemini": (("gemini.exe",), ("{r}/npm/node_modules/@google/gemini-cli",), ("{p}/.gemini",)),
    "Jan": (("jan.exe",), ("{l}/Programs/jan",), ("{r}/Jan", "{p}/jan")),
    "GPT4All": (("chat.exe",), ("{p}/gpt4all",), ("{l}/nomic.ai",)),
    "AnythingLLM": (("anythingllm.exe",), ("{l}/Programs/AnythingLLM", "{l}/Programs/anythingllm-desktop"), ("{r}/anythingllm-desktop",)),
    "ComfyUI": (("comfyui.exe",), ("{l}/Programs/ComfyUI", "{l}/Programs/@comfyorgcomfyui-electron"), ("{p}/ComfyUI", "{p}/Documents/ComfyUI", "{r}/ComfyUI", "{raiz}/ComfyUI*")),
    "Stable Diffusion": (("stabilitymatrix.exe",), ("{raiz}/stable-diffusion-webui*", "{p}/stable-diffusion-webui*"), ("{r}/StabilityMatrix",)),
    "Hugging Face": ((), (), ("{p}/.cache/huggingface",)),
    "PyTorch e Whisper": ((), (), ("{p}/.cache/torch", "{p}/.cache/whisper")),
}
AVULSOS = "Modelos avulsos"

JOGOS = ("{l}/Roblox", "{l}/FortniteGame", "{l}/EpicGamesLauncher", "{l}/Riot Games", "{l}/Packages/Microsoft.Minecraft*", "{r}/.minecraft",
         "{r}/horizon-launcher", "{r}/horizon", "{r}/.tlauncher", "{r}/PrismLauncher", "{p}/curseforge", "{p}/XboxGames", "{g}/Steam", "{g}/Epic Games",
         "{g}/Riot Games", "{g}/EA Games", "{g}/Electronic Arts", "{g}/Rockstar Games", "{g}/Ubisoft", "{g}/Battle.net",
         "{g}/Roblox", "{g}/GOG Galaxy", "{raiz}/Riot Games", "{raiz}/XboxGames", "{raiz}/SteamLibrary", "{raiz}/Epic Games",
         "{raiz}/Games", "{raiz}/Jogos", "{d}/Epic", "{d}/Riot Games", "{d}/Hogwarts Legacy")


def ias(analise, lugares, abertos=()):
    """IAs encontradas, com o programa separado dos modelos e dados."""
    abertos, saida, contadas = {a.lower() for a in abertos}, [], []
    for nome, (exes, programa, dados) in IAS.items():
        itens = []
        for modelos, grupo in ((False, programa), (True, dados)):
            for m in grupo:
                for p in lugares.expandir(m):
                    i = analise.achar(p)
                    if i is not None and analise.total[i] and not any(_dentro(_chave(p), _chave(x["caminho"])) for x in itens):
                        itens.append({"caminho": p, "bytes": analise.total[i], "dados": modelos})
        if itens:
            contadas += [_chave(x["caminho"]) for x in itens]
            saida.append({"nome": nome, "bytes": sum(x["bytes"] for x in itens), "aberta": bool(abertos & set(exes)),
                          "dados": sum(x["bytes"] for x in itens if x["dados"]), "itens": itens})
    soltos = [{"caminho": a["caminho"], "bytes": a["bytes"], "dados": True} for a in analise.arquivos(limite=10**6)
              if a["nome"].lower().endswith((".gguf", ".safetensors", ".ckpt")) and not any(_dentro(_chave(a["caminho"]), x) for x in contadas)]
    if soltos:
        total = sum(x["bytes"] for x in soltos)
        saida.append({"nome": AVULSOS, "bytes": total, "aberta": False, "dados": total, "itens": soltos})
    return sorted(saida, key=lambda x: -x["bytes"])


# ---------- limpeza ----------
# (id, nome, o que acontece, pastas, idade mínima em dias, já marcado)
LIMPEZA = (
    ("temp", "Temporários da sua conta", "Sobras de instaladores e programas. Só o que tem mais de um dia.", ("{t}",), 1, True),
    ("wintemp", "Temporários do Windows", "Só o que tem mais de um dia.", ("{w}/Temp",), 1, True),
    ("update", "Downloads do Windows Update", "Pacotes já baixados há mais de dez dias. O Windows baixa de novo se precisar.",
     ("{w}/SoftwareDistribution/Download",), 10, True),
    ("erros", "Relatórios de erro", "Cópias de programas que travaram, usadas só para diagnóstico.",
     ("{d}/Microsoft/Windows/WER/ReportArchive", "{d}/Microsoft/Windows/WER/ReportQueue", "{l}/CrashDumps"), 1, True),
    ("video", "Cache da placa de vídeo", "Os jogos refazem. A primeira abertura de cada um fica mais lenta.",
     ("{l}/AMD/DxCache", "{l}/AMD/DxcCache", "{l}/AMD/GLCache", "{l}/AMD/VkCache", "{l}/NVIDIA/DXCache", "{l}/NVIDIA/GLCache",
      "{l}/D3DSCache", "{l}/Intel/ShaderCache"), 0, False),
    ("navegadores", "Cache dos navegadores", "Não apaga senhas, histórico nem sessões. Feche o navegador antes.",
     tuple(f"{{l}}/{n}/User Data/*/{x}" for n in ("Google/Chrome", "Microsoft/Edge", "BraveSoftware/Brave-Browser", "Vivaldi")
           for x in ("Cache", "Code Cache", "GPUCache")) + ("{l}/Mozilla/Firefox/Profiles/*/cache2",), 0, False),
    ("apps", "Cache de aplicativos", "Discord, VS Code e parecidos. Não apaga conversas nem projetos.", (), 0, False),
    ("ferramentas", "Cache de ferramentas de programação", "npm, pip, uv, Bun, Gradle e NuGet baixam de novo quando precisarem.",
     ("{l}/npm-cache", "{l}/pip/cache", "{l}/uv/cache", "{p}/.bun/install/cache", "{p}/.gradle/caches", "{p}/.nuget/packages",
      "{l}/Yarn/Cache", "{l}/pnpm/store"), 0, False),
    ("harkness", "Versões antigas do Harkness", "Mantém a versão aberta e a mais nova.", (), 0, True),
)


def _numero(versao):
    return tuple(int(x) for x in re.findall(r"\d+", versao))


def _aberto(programa):
    """Pede para apagar sem apagar: o Windows nega enquanto o programa está em execução."""
    k = c.WinDLL("kernel32")
    k.CreateFileW.restype, k.CloseHandle.argtypes = c.c_void_p, [c.c_void_p]
    h = k.CreateFileW(c.c_wchar_p(programa), 0x10000, 7, None, 3, 0, None)
    if h == c.c_void_p(-1).value:
        return os.path.exists(programa)
    k.CloseHandle(h)
    return False


def _pastas(item, lugares):
    if item == "apps":
        # O arquivo "Local State" identifica programas feitos com o mesmo motor dos navegadores.
        return [p for x in ("Cache", "Code Cache", "GPUCache", "CachedData", "CachedExtensionVSIXs", "DawnGraphiteCache", "DawnWebGPUCache")
                for p in lugares.expandir("{r}/*/"+x) if os.path.isfile(os.path.join(os.path.dirname(p), "Local State"))]
    if item == "harkness":
        base, aberta = os.path.dirname(lugares.harkness), os.path.basename(lugares.harkness)
        if os.path.basename(base).lower() != "versoes":
            base = lugares.local+"\\Programs\\OpenPeriferic\\versoes"
        try:
            versoes = [v for v in os.listdir(base) if re.fullmatch(r"\d+(\.\d+)+", v)]
        except OSError:
            return []
        manter = {aberta, max(versoes, key=_numero, default="")}
        return [os.path.join(base, v) for v in versoes if v not in manter and not _aberto(os.path.join(base, v, "OpenPeriferic.exe"))]
    return [p for m in next(x[3] for x in LIMPEZA if x[0] == item) for p in lugares.expandir(m)]


def medir(pasta, corte):
    """Bytes e quantidade do que é mais antigo que `corte` dentro de uma pasta."""
    fila, soma, n = [pasta], 0, 0
    memoria = c.create_string_buffer(65536)
    while fila:
        atual = fila.pop()
        try:
            for nome, atr, ocupa, criado, gravado, etiqueta, _ in disco.ler(atual, memoria):
                if atr & 0x10:
                    if disco.pasta_real(atr, etiqueta):
                        fila.append(atual+"\\"+nome)
                elif max(criado, gravado) <= corte:
                    soma += ocupa
                    n += 1
        except OSError:
            pass
    return soma, n


def medir_antigos(lugares, medidas):
    """Mede em `medidas` as pastas em que só o que é antigo pode sair. Pula as que já estão lá."""
    for item, _, _, _, dias, _ in LIMPEZA:
        for p in _pastas(item, lugares) if dias else ():
            if p not in medidas:
                medidas[p] = medir(p, time.time()-dias*86400)
    return medidas


def limpeza(lugares, analise, medidas=None):
    """Itens que podem ser limpos com segurança, com o tamanho de agora."""
    antigos = medir_antigos(lugares, {} if medidas is None else medidas)
    saida = []
    for item, nome, texto, _, dias, marcado in LIMPEZA:
        caminhos = _pastas(item, lugares)
        # Sem idade mínima, vale o que a análise já mediu; ler de novo levaria muito mais tempo.
        medidas = [antigos.get(p, (0, 0)) if dias else (analise.total[i], analise.quantos[i])
                   for p in caminhos for i in [analise.achar(p)] if dias or i is not None]
        total = sum(m[0] for m in medidas)
        if total:
            saida.append({"id": item, "nome": nome, "texto": texto, "bytes": total, "arquivos": sum(m[1] for m in medidas),
                          "caminhos": caminhos, "marcado": marcado})
    return saida


_LIGADAS = {"microsoft", "packages", "temp", "programs", "google", "nvidia", "nvidiacorporation", "amd", "intel", "mozilla", "npm",
            "npmcache", "pip", "uv", "crashdumps", "d3dscache", "connecteddevicesplatform", "openperiferic", "comms", "publishers",
            "virtualstore", "placeholdertilelogofolder", "history", "applicationdata", "temporaryinternetfiles"}


# Em Program Files e ProgramData: partes do Windows ou compartilhadas entre programas, que não aparecem na lista de instalados.
_COMUNS = ("windows", "microsoft", "commonfiles", "modifiablewindows", "referenceassemblies", "internetexplorer", "msbuild", "dotnet",
           "packagecache", "packages", "uso", "regid", "ssh", "softwaredistribution", "nvidia", "amd", "intel", "realtek", "uninstallinformation")


def _limpo(texto):
    return re.sub(r"[^a-z0-9]", "", texto.lower())


def _tem_programa(pasta, limite=20000):
    """Há algo que o Windows executa aqui dentro? Na dúvida, sim."""
    vistos = 0
    negado = []
    for _, _, nomes in os.walk(pasta, onerror=negado.append):
        vistos += len(nomes)
        if negado or vistos > limite or any(n.lower().endswith((".exe", ".dll", ".sys", ".msi", ".bat", ".cmd", ".ps1", ".jar")) for n in nomes):
            return True
    return bool(negado)


def conferir(analise, lugares, apps, em_uso=()):
    """Achados que podem ser lixo, mas só a pessoa sabe dizer. `em_uso` são pastas que o Windows ainda cita."""
    agora, saida = time.time(), []
    downloads = _chave(lugares.perfil+"\\Downloads")
    for a in analise.arquivos(limite=10**6):
        parado = agora-max(a["criado"], a["quando"])
        if a["bytes"] < 10*MB:
            break  # A lista vem do maior para o menor.
        if a["tipo"] == "Downloads incompletos" and parado > 6*3600:  # Seis horas sem crescer: não está mais baixando.
            motivo = "Download incompleto"
        elif a["nome"].lower().endswith((".exe", ".msi", ".msix", ".iso")) and _dentro(_chave(a["caminho"]), downloads) and parado > 30*86400:
            motivo = "Instalador antigo"
        else:
            continue
        saida.append({**a, "motivo": motivo})
    vivos = [_limpo(x) for a in apps for x in (a["nome"], a.get("editor") or "", a.get("pasta") or "") if x]
    palavras = {_limpo(x) for a in apps for x in re.split(r"[\s._-]+", a["nome"]+" "+(a.get("editor") or "")) if len(_limpo(x)) > 3}
    conhecidas = {_chave(p) for nome in IAS for grupo in IAS[nome][1:] for m in grupo for p in lugares.expandir(m)}
    conhecidas |= {_chave(p) for m in JOGOS for p in lugares.expandir(m)}
    usadas = [_chave(p) for p in (*em_uso, *(a["pasta"] for a in apps if a.get("pasta")))]

    def citada(caminho):
        alvo = _chave(caminho)
        return any(_dentro(p, alvo) for p in usadas)
    for base in (lugares.local, lugares.roaming, lugares.perfil+"\\AppData\\LocalLow"):
        i = analise.achar(base)
        for f in analise.filhos_de(i) if i is not None else ():
            nome = _limpo(f["nome"])
            if f["bytes"] < 50*MB or agora-f["quando"] < 180*86400 or nome in _LIGADAS or _chave(f["caminho"]) in conhecidas:
                continue
            if any(nome in v for v in vivos) or any(p in nome for p in palavras) or citada(f["caminho"]):
                continue
            saida.append({**f, "motivo": "Sem uso e sem programa instalado"})
    for base in (*lugares.programas, lugares.dados):
        i = analise.achar(base)
        for f in analise.filhos_de(i) if i is not None else ():
            nome = _limpo(f["nome"])
            if f["bytes"] < MB or agora-f["quando"] < 180*86400 or not nome or nome.startswith(_COMUNS) or _chave(f["caminho"]) in conhecidas:
                continue
            if any(nome in v for v in vivos) or any(p in nome for p in palavras) or citada(f["caminho"]):
                continue
            if protegido(f["caminho"], lugares, apps) or _tem_programa(f["caminho"]):
                continue
            saida.append({**f, "motivo": "Sobra de programa removido"})
    return sorted(saida, key=lambda x: -x["bytes"])


# ---------- visão geral ----------
def categorias(analise, lugares):
    """Quanto cada tipo de conteúdo ocupa. A regra mais funda vence, e cada byte conta uma vez."""
    regra = {}

    def marcar(categoria, *modelos):
        for m in modelos:
            for p in lugares.expandir(m) if "{" in m else [m]:
                i = analise.achar(p)
                if i:
                    regra[i] = categoria
    marcar("Windows", "{w}", "{raiz}/Recovery", "{raiz}/System Volume Information")
    marcar("Programas", *lugares.programas, "{d}", "{p}/AppData", "{p}/.*")
    marcar("Arquivos pessoais", os.path.dirname(lugares.perfil))
    marcar("Jogos", *JOGOS)
    marcar("IAs", *(m for x in IAS.values() for grupo in x[1:] for m in grupo))
    marcar("Temporários e caches", "{t}", "{raiz}/$Recycle.Bin", *(p for x in LIMPEZA if x[0] != "harkness" for p in _pastas(x[0], lugares)))
    de, soma = [None]*len(analise.nome), dict.fromkeys(CATEGORIAS, 0)
    de[0] = "Outros"
    for i in range(1, len(de)):
        de[i] = regra.get(i) or de[analise.pai[i]]
    for i in analise._abaixo(0):
        soma[de[i]] += analise.proprio[i]
    for i, nome, tam, *_ in analise.grandes:
        if i == 0 and nome.lower() in DO_SISTEMA:
            soma["Outros"] -= tam
            soma["Windows"] += tam
    return list(soma.items())


def principais(analise, lugares, limite=10):
    """As maiores pastas que dizem algo: abre as genéricas, como Users e AppData, até chegar aos donos."""
    abrir = {_chave(x) for x in (lugares.raiz, os.path.dirname(lugares.perfil), lugares.perfil, lugares.local, lugares.roaming, lugares.dados,
                                 *lugares.programas, *(lugares.perfil+"\\"+p for p in PESSOAIS if p.startswith("AppData") or p == "Documents"))}
    fila, saida = [0], []
    for i in fila:
        for f in analise.filhos.get(i, ()):
            if analise.total[f] < 100*MB:
                continue
            if _chave(analise.caminho(f)) in abrir:
                fila.append(f)
            else:
                saida.append({"nome": analise.nome[f], "caminho": analise.caminho(f), "bytes": analise.total[f],
                              "arquivos": analise.quantos[f], "quando": analise.novo[f], "pasta": True})
    saida += [a for a in analise.arquivos(limite=50) if os.path.dirname(a["caminho"]).rstrip("\\") == analise.raiz.rstrip("\\")]
    return sorted(saida, key=lambda x: -x["bytes"])[:limite]


# ---------- Windows ----------
def pasta_do_programa(local, desinstalar):
    """(pasta, é palpite). Sem pasta registrada, usa a do desinstalador."""
    pasta = os.path.expandvars(local).strip('" ')
    if re.match(r"^[A-Za-z]:[\\/].", pasta):
        return os.path.normpath(pasta), False
    achado = re.match(r'^"?([A-Za-z]:\\[^"]+?\.exe)', desinstalar.strip(), re.I)
    pasta = os.path.dirname(achado[1]) if achado else ""
    if len(pasta) < 4 or re.match(r"^[a-z]:\\(windows|programdata\\package cache)(\\|$)", pasta, re.I):
        return "", False
    return os.path.normpath(pasta), True


def pasta_do_servico(linha):
    """Pasta do arquivo que um serviço executa, ou "" quando ele é do próprio Windows."""
    achado = re.match(r'^"?(?:\\\?\?\\)?([A-Za-z]:\\[^"]+?\.(?:exe|sys|dll))', os.path.expandvars(linha).strip(), re.I)
    return os.path.dirname(achado[1]) if achado else ""


def em_uso():
    """Pastas citadas por serviços e por componentes ocultos. Só lê o registro."""
    import winreg
    pastas = set()

    def cada(chave, caminho, visao, valor, tratar):
        try:
            pai = winreg.OpenKey(chave, caminho, 0, winreg.KEY_READ | visao)
        except OSError:
            return
        with pai:
            for n in range(winreg.QueryInfoKey(pai)[0]):
                try:
                    with winreg.OpenKey(pai, winreg.EnumKey(pai, n)) as k:
                        pastas.add(tratar(str(winreg.QueryValueEx(k, valor)[0])))
                except OSError:
                    pass
    cada(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Services", 0, "ImagePath", pasta_do_servico)
    for chave, base, visao in ((winreg.HKEY_LOCAL_MACHINE, "SOFTWARE", winreg.KEY_WOW64_64KEY),
                               (winreg.HKEY_LOCAL_MACHINE, "SOFTWARE", winreg.KEY_WOW64_32KEY), (winreg.HKEY_CURRENT_USER, "Software", 0)):
        cada(chave, base+r"\Microsoft\Windows\CurrentVersion\Uninstall", visao, "InstallLocation", lambda v: pasta_do_programa(v, "")[0])
    return sorted(p for p in pastas if len(p) > 3)


def instalados():
    """Programas registrados no Windows, sem os componentes ocultos."""
    import winreg
    saida = {}
    for chave, base, visao in ((winreg.HKEY_LOCAL_MACHINE, "SOFTWARE", winreg.KEY_WOW64_64KEY),
                               (winreg.HKEY_LOCAL_MACHINE, "SOFTWARE", winreg.KEY_WOW64_32KEY), (winreg.HKEY_CURRENT_USER, "Software", 0)):
        try:
            pai = winreg.OpenKey(chave, base+r"\Microsoft\Windows\CurrentVersion\Uninstall", 0, winreg.KEY_READ | visao)
        except OSError:
            continue
        with pai:
            for n in range(winreg.QueryInfoKey(pai)[0]):
                dados = {}
                try:
                    with winreg.OpenKey(pai, winreg.EnumKey(pai, n)) as k:
                        for x in range(winreg.QueryInfoKey(k)[1]):
                            nome, valor, _ = winreg.EnumValue(k, x)
                            dados[nome.lower()] = valor
                except OSError:
                    continue
                nome = str(dados.get("displayname") or "").strip()
                if not nome or dados.get("systemcomponent") == 1 or dados.get("parentkeyname"):
                    continue
                pasta, palpite = pasta_do_programa(str(dados.get("installlocation") or ""), str(dados.get("uninstallstring") or ""))
                tam, data = dados.get("estimatedsize"), str(dados.get("installdate") or "")
                saida[nome] = {"nome": nome, "pasta": pasta, "palpite": palpite, "editor": str(dados.get("publisher") or ""),
                               "versao": str(dados.get("displayversion") or ""), "bytes": tam*1024 if isinstance(tam, int) else 0,
                               "data": f"{data[:4]}-{data[4:6]}-{data[6:]}" if re.fullmatch(r"20\d\d(0[1-9]|1[0-2])\d\d", data) else ""}
    return list(saida.values())


def abertos():
    """Nomes dos programas em execução."""
    from ctypes import wintypes as w

    class Processo(c.Structure):
        _fields_ = [("tam", w.DWORD), ("uso", w.DWORD), ("id", w.DWORD), ("heap", c.c_size_t), ("modulo", w.DWORD), ("fios", w.DWORD),
                    ("pai", w.DWORD), ("base", w.LONG), ("marcas", w.DWORD), ("nome", w.WCHAR*260)]
    k = c.WinDLL("kernel32")
    k.CreateToolhelp32Snapshot.restype = w.HANDLE
    k.Process32NextW.argtypes = k.Process32FirstW.argtypes = [w.HANDLE, c.POINTER(Processo)]
    k.CloseHandle.argtypes = [w.HANDLE]
    foto, p, nomes = k.CreateToolhelp32Snapshot(2, 0), Processo(tam=c.sizeof(Processo)), set()
    try:
        segue = k.Process32FirstW(foto, c.byref(p))
        while segue:
            nomes.add(p.nome.lower())
            segue = k.Process32NextW(foto, c.byref(p))
    finally:
        k.CloseHandle(foto)
    return nomes
