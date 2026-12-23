"""Partes que ainda não saem nas versões publicadas. Sem o arquivo delas, o aplicativo funciona normalmente."""
from importlib.util import find_spec

MUDO = "Harkness Microphone · mudo"

if find_spec("ui.microfone_virtual"):
    from . import microfone_virtual
else:
    microfone_virtual = None
