"""Prepara o pacote oficial no runtime ignorado pelo Git, antes de empacotar."""
from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile
from io import BytesIO
import sys

URL = "https://github.com/Genymobile/scrcpy/releases/download/v5.1/scrcpy-win64-v5.1.zip"
DIGEST = "c605b06a5875f54dcceecc499dcee0eca0e3102ecfacf738660c12dbcbdc78d4"
destino = Path(__file__).resolve().parents[1]/"interface"/"runtime"/"scrcpy"
if __name__ == "__main__":
    if len(sys.argv)>1:
        dados = Path(sys.argv[1]).read_bytes()
    else:
        with urlopen(URL,timeout=60) as resposta:
            dados = resposta.read(100_000_000)
    if sha256(dados).hexdigest()!=DIGEST:
        raise ValueError("Pacote scrcpy inválido")
    destino.mkdir(parents=True,exist_ok=True)
    with ZipFile(BytesIO(dados)) as pacote:
        for arquivo in pacote.namelist():
            nome = Path(arquivo).name
            if not arquivo.endswith("/") and nome and not nome.endswith((".bat",".vbs")):
                (destino/nome).write_bytes(pacote.read(arquivo))
