"""Apaga, move e limpa. Cada item passa pela proteção aqui, não importa o que a tela pediu."""
import os
import shutil
import stat
import time

from . import disco_regras as regras
from .disco import longo

EM_USO, SEM_PERMISSAO = "Está em uso. Feche o programa e tente de novo.", "O Windows negou o acesso."
NAO_COUBE = "Não foi para a Lixeira: está em uso ou é grande demais para ela."


def _motivo(erro):
    return EM_USO if getattr(erro, "winerror", 0) in (32, 33) else SEM_PERMISSAO if isinstance(erro, PermissionError) else \
        (erro.strerror or str(erro))


def _elo(info):
    return bool(info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT) and info.st_reparse_tag in (
        stat.IO_REPARSE_TAG_MOUNT_POINT, stat.IO_REPARSE_TAG_SYMLINK)


def _tirar(caminho, conta, corte=None, raiz=False):
    """Remove um item sem nunca entrar em atalhos. `corte` preserva o que for mais novo."""
    try:
        info = os.lstat(caminho)
        novo = corte is not None and max(info.st_mtime, info.st_birthtime) > corte
        if stat.S_ISDIR(info.st_mode) or (_elo(info) and info.st_file_attributes & stat.FILE_ATTRIBUTE_DIRECTORY):
            if not _elo(info):
                antes = len(conta["falhas"])
                with os.scandir(caminho) as itens:
                    nomes = [i.path for i in itens]
                for i in nomes:
                    _tirar(i, conta, corte)
                if raiz or novo or len(conta["falhas"]) > antes or (corte is not None and os.listdir(caminho)):
                    return
            elif novo:
                return
            _forcar(os.rmdir, caminho, info)
        elif not novo:
            _forcar(os.unlink, caminho, info)
            conta["bytes"] += info.st_size
            conta["arquivos"] += 1
    except FileNotFoundError:
        pass
    except OSError as e:
        conta["falhas"].append({"caminho": caminho.removeprefix("\\\\?\\"), "motivo": _motivo(e)})


def _forcar(acao, caminho, info):
    try:
        acao(caminho)
    except PermissionError as e:
        if e.winerror != 5 or not info.st_file_attributes & stat.FILE_ATTRIBUTE_READONLY:
            raise
        os.chmod(caminho, stat.S_IWRITE)
        acao(caminho)


def _lixeira(caminho):
    from PySide6.QtCore import QFile
    r = QFile.moveToTrash(caminho)  # Recusa, em vez de apagar, quando não cabe.
    return bool(r[0] if isinstance(r, tuple) else r)


def _conta():
    return {"apagados": 0, "arquivos": 0, "bytes": 0, "falhas": []}


def _cada(caminhos, lugares, apps, acao, progresso):
    conta = _conta()
    for n, caminho in enumerate(caminhos):
        if progresso:
            progresso(n, len(caminhos), caminho)
        motivo = regras.protegido(caminho, lugares, apps)
        if not motivo and not os.path.lexists(longo(caminho)):
            motivo = "Já não está mais aqui."
        if not motivo:
            motivo = acao(os.path.abspath(caminho), conta)
        if motivo:
            conta["falhas"].append({"caminho": caminho, "motivo": motivo})
        elif not os.path.lexists(longo(caminho)):
            conta["apagados"] += 1
    return conta


def apagar(caminhos, modo, lugares, apps=(), progresso=None):
    """modo "lixeira" permite recuperar; "vez" libera o espaço na hora."""
    if modo not in ("lixeira", "vez"):
        raise ValueError("Modo de apagar desconhecido.")

    def acao(caminho, conta):
        if modo == "lixeira":
            return "" if _lixeira(caminho) else NAO_COUBE
        _tirar(longo(caminho), conta)
        return ""
    return _cada(caminhos, lugares, apps, acao, progresso)


def mover(caminhos, destino, lugares, apps=(), progresso=None):
    destino = os.path.abspath(destino)

    def acao(caminho, _):
        novo = os.path.join(destino, os.path.basename(caminho))
        if os.path.normcase(novo+"\\").startswith(os.path.normcase(caminho+"\\")):
            return "O destino fica dentro do próprio item."
        if os.path.lexists(novo):
            return "Já existe um item com este nome no destino."
        try:
            os.makedirs(destino, exist_ok=True)
            shutil.move(longo(caminho), longo(novo))
        except (OSError, shutil.Error) as e:
            return _motivo(e) if isinstance(e, OSError) and not isinstance(e, shutil.Error) else "Nem tudo foi copiado. O original continua aqui."
        return ""
    return _cada(caminhos, lugares, apps, acao, progresso)


def limpar(itens, lugares, progresso=None):
    """Esvazia itens do catálogo de limpeza. Só aceita nomes do catálogo, nunca caminhos."""
    catalogo = {x[0]: x[4] for x in regras.LIMPEZA}
    if not set(itens) <= set(catalogo):
        raise ValueError("Item de limpeza desconhecido.")
    conta = _conta()
    for n, item in enumerate(itens):
        if progresso:
            progresso(n, len(itens), item)
        corte = time.time()-catalogo[item]*86400 if catalogo[item] else None
        for pasta in regras._pastas(item, lugares):
            if os.path.normcase(os.path.realpath(pasta)) == os.path.normcase(os.path.abspath(pasta)):  # Atalho não entra.
                _tirar(longo(pasta), conta, corte, raiz=item != "harkness")
        conta["apagados"] += 1
    return conta


def tamanho_lixeira():
    """(bytes, itens) da Lixeira, somando todos os discos."""
    import ctypes as c

    class Info(c.Structure):
        _fields_ = [("tam", c.c_uint32), ("bytes", c.c_int64), ("itens", c.c_int64)]
    i = Info(c.sizeof(Info))
    return (i.bytes, i.itens) if c.windll.shell32.SHQueryRecycleBinW(None, c.byref(i)) == 0 else (0, 0)


def esvaziar_lixeira():
    import ctypes as c
    return c.windll.shell32.SHEmptyRecycleBinW(None, None, 7) == 0
