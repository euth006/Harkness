"""PublicaÃ§Ã£o local opcional. Executar somente na cÃ³pia de desenvolvimento."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import time

RAIZ = Path(__file__).resolve().parent
DESTINO = "https://github.com/euth006/OpenPeriferic.git"
ARQUIVOS = (".github/workflows/publicar.yml", ".gitignore", "README.md", "LICENSE",
            "instalador.iss", "main.py", "requirements.txt", "Publicar.cmd", "publicar.ps1",
            "PublicarAuto.cmd", "publicar_auto.py", "DiagnosticarDongle.cmd",
            "DiagnosticarTeclado.cmd")
ESCOPO = (*ARQUIVOS, "interface")


def git(*args):
    return subprocess.check_output(["git", *args], cwd=RAIZ).decode("utf-8").rstrip("\n")


def conferir():
    if git("branch", "--show-current") != "main":
        raise RuntimeError("A publicaÃ§Ã£o automÃ¡tica requer a branch main.")
    if git("remote", "get-url", "--push", "--all", "origin") != DESTINO:
        raise RuntimeError("Destino de publicaÃ§Ã£o inesperado.")
    if git("diff", "--cached", "--name-only") or git("ls-files", "-u"):
        raise RuntimeError("HÃ¡ alteraÃ§Ãµes preparadas manualmente ou conflitos. Revise no VS Code.")


def captura():
    # Inclui alteraÃ§Ãµes e exclusÃµes rastreadas. Novos arquivos sÃ³ entram nos caminhos previstos.
    alterados = git("diff", "--name-only", "-z", "HEAD", "--", *ESCOPO)
    novos = git("ls-files", "--others", "--exclude-standard", "-z", "--", *ESCOPO)
    nomes = set(filter(None, alterados.split("\0")))
    for nome in filter(None, novos.split("\0")):
        p = Path(nome)
        if nome in ARQUIVOS or (p.suffix in {".py", ".mjs"} and not (RAIZ/p).is_symlink()):
            nomes.add(nome)
    return {n: hashlib.sha256((RAIZ/n).read_bytes()).digest() if (RAIZ/n).is_file() else None
            for n in sorted(nomes)}


def publicar(arquivos):
    conferir()
    print("Testando antes de publicar:", *arquivos, sep="\n  ")
    teste = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests"],
                           cwd=RAIZ/"interface", env=dict(os.environ, QT_QPA_PLATFORM="offscreen"))
    if teste.returncode:
        print("Testes falharam. Aguardando nova alteraÃ§Ã£o.")
        return
    conferir()
    if captura() != arquivos:
        print("Arquivos mudaram durante os testes. Aguardando nova verificaÃ§Ã£o.")
        return
    git("add", "--", *arquivos)
    if set(filter(None, git("diff", "--cached", "--name-only", "-z").split("\0"))) != set(arquivos):
        raise RuntimeError("SeleÃ§Ã£o alterada. Revise o commit manualmente.")
    if captura() != arquivos:
        raise RuntimeError("Arquivos alterados após os testes. Revise o índice do Git.")
    git("-c", "user.name=euth006", "-c", "user.email=euth006@users.noreply.github.com",
        "commit", "-m", "Atualizar OpenPeriferic Beta")
    git("push", "origin", "main")
    print("Envio concluÃ­do. Acompanhe em https://github.com/euth006/OpenPeriferic/actions")


def monitorar():
    conferir()
    print("PublicaÃ§Ã£o pÃºblica em euth006/OpenPeriferic apÃ³s 60 s sem alteraÃ§Ãµes e testes aprovados.")
    print("Inclui mudanÃ§as pendentes. Use Ctrl+C para encerrar.")
    anterior = {}
    prazo = None
    while True:
        atual = captura()
        if atual != anterior:
            anterior = atual
            prazo = time.monotonic() + 60 if atual else None
            if atual:
                print("Pendentes:", *atual, sep="\n  ")
        if prazo and time.monotonic() >= prazo:
            publicar(atual)
            prazo = None
        time.sleep(5)


if __name__ == "__main__":
    try:
        monitorar()
    except KeyboardInterrupt:
        print("Monitor encerrado.")
    except (RuntimeError, OSError, subprocess.CalledProcessError) as erro:
        print("PublicaÃ§Ã£o interrompida.", erro)
        print("Confira o Git. Para reenviar um commit pendente, use Publicar.cmd.")
        sys.exit(1)
