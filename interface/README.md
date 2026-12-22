# Harkness (interface)

Interface em PySide6, com tema próprio em grafite e laranja. Obra derivada do OpenMouse,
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
    ui/tema.py         cores e estilos do tema único
    ui/widgets.py      painel, figura, bateria, segmentado, fichas, campo ASCII, gráfico
    ui/paginas.py      início, página do dispositivo, configurações
    ui/janela.py       barra lateral, bandeja, atualização em segundo plano, alertas

## Backend real
O pacote periferic implementa BackendHid. Consulte o README da raiz para diagnóstico e testes.
