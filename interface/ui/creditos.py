RESET = """MIT License

Copyright (c) 2026 Gustavo (GustavoReset)

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
"""


def avisos():
    """Avisos de licença carregados somente quando a pessoa abre Sobre."""
    from pathlib import Path
    raiz=Path(__file__).resolve().parents[1]
    partes=[
        "Harkness (anteriormente OpenPeriferic) • GNU AGPL-3.0\nhttps://github.com/euth006/Harkness\n"
        "Obra derivada do OpenMouse, com adaptações de interface, protocolos, catálogo e referências sonoras. "
        "Ao redistribuir, mantenha a licença, os créditos e o código-fonte correspondente disponível.",
        "OpenMouse Bridge • importação opcional do limite de bateria\n"
        "@openmouse/protocol • comunicação com periféricos",
        "ResetExplode • Gustavo (GustavoReset) • módulo de hardware e desempenho\n"
        "https://github.com/GustavoReset/ResetExplode\n\n"+RESET,
        "BatteryHub • krisgfx9 • referência para protocolos de bateria • GPL-3.0\n"
        "https://github.com/krisgfx9/Wireless-Device-Battery-Monitor",
        "Mirract (iPhoneMirror) • RayrenSX • GPLv3 • componente opcional para espelhamento de iPhone, API 18 x64\n"
        "https://github.com/RayrenSX/iPhoneMirror",
        "UxPlay • FDH2 • GPLv3 • receptor AirPlay opcional, integrado ao iPhoneMirror ou instalado separadamente\n"
        "https://github.com/FDH2/UxPlay",
        "Pearl Prism Gaming Mouse • gihuder • CC BY 4.0 • referência de forma do modelo 3D do Redragon M719\n"
        "https://www.meshy.ai/s/bkSVBr\nhttps://creativecommons.org/licenses/by/4.0/\n"
        "Malha refeita do zero para o Harkness, com medidas do fabricante e sem os botões do lado direito.",
        "scrcpy • Genymobile • Apache-2.0\nDM Sans • SIL OFL 1.1\nLucide • ISC",
    ]
    arquivos=[raiz/"runtime/scrcpy/LICENSE.txt",raiz/"runtime/exploder-v8/Drivers.md",
              *sorted((raiz/"ui/fotos/database").glob("*.txt"))]
    for arquivo in arquivos:
        if arquivo.is_file():
            partes.append(arquivo.stem+"\n"+arquivo.read_text("utf8",errors="replace"))
    return "\n\n".join(partes)
