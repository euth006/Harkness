# OpenPeriferic (interface)

Interface em PySide6, no visual do OpenMouse (tema Emerald). Obra derivada do OpenMouse,
licenciada sob a GNU AGPL-3.0; a fonte DM Sans usa a SIL OFL 1.1 (veja fonts/).

## Rodar
    py -3.13 -m venv .venv
    .\.venv\Scripts\Activate.ps1
    pip install -r requirements.txt
    python main.py --simulado      # com dispositivos de mentira
    python main.py                 # usa o backend real

## Estrutura
    main.py            entrada: fonte, tema, escolhe o backend
    contrato.py        dados e interface Backend
    ui/tema.py         tokens do OpenMouse convertidos para Qt
    ui/widgets.py      painel, figura, bateria, segmentado, fichas, campo ASCII, gráfico
    ui/paginas.py      início, página do dispositivo, configurações
    ui/janela.py       barra lateral, bandeja, atualização em segundo plano, alertas

## Backend real
O pacote periferic implementa BackendHid. Consulte o README da raiz para diagnóstico e testes.
