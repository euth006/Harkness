# Etapa B — Detector Local e HarknessHIDLib

Inspeção local de 21/12/2026. A branch main em 227be70 já tinha modificações da Preview, inclusive as da etapa A. A instalação contém as versões 1.0.5, 1.0.7 e 1.0.8 Beta. Os números abaixo foram calculados dos pacotes em disco, sem atualizar o executável instalado.

## O que a biblioteca conta

| Origem | Resultado |
| --- | --- |
| dispositivos_db.json v1 da Preview e da Beta 1.0.8 | 1.094 pares VID/PID e 950 combinações distintas de marca e modelo |
| Índice da Preview | 39 fabricantes, 1.059 linhas genéricas, 35 experimentais, nenhuma completa ou parcial pela classificação do pacote |
| Ilustrações da base | 189 associações e 97 hashes distintos. As 189 associações passaram na verificação de hash e decodificação local |
| referencia.json | 733 referências externas, inclusive na 1.0.7. Não se somam aos modelos locais |
| @openmouse/protocol 0.88.0 | 126 entradas de registro em 65 marcas no runtime da Preview. O pacote é fixado por versão e digest em controle.py |
| euth006/HarknessHIDLib, main | Somente README.md. A consulta real a index.json retornou HTTP 404. Nenhum perfil público foi validado |

Os sete nomes de driver do JSON local não medem todos os adaptadores do backend. O nível do catálogo não comprova funções físicas. O catálogo de protocolos em catalogo.mjs produz candidatos offline, sem habilitar gravações.

## Caminhos auditados

- A entrada da Preview é interface/main.py. A aplicação normal solicita elevação, verifica instância única e cria BackendHid e Janela. O modo simulado não usa a rede de perfis.
- BackendHid.listar combina HIDAPI com Raw Input. inventario.py usa o produto, os usos e a interface principal. conexoes.py separa unidades por contêiner e série e resolve o cabo e o rádio do M719. dispositivos.py cruza a categoria com a base. A enumeração usa identificadores físicos internos, e o catálogo recebe somente uma consulta por arquivo público.
- Janela.coletar exibe a lista antes da rede. O novo módulo compatibilidade.py recebe um instantâneo dos descritores. A interface reaproveita a fila de trabalho, consulta o cache, atualiza as fotos e a ficha de identificação e ignora respostas de outra geração ou rota. Uma imagem pessoal continua tendo prioridade. Os controles não consultam o JSON remoto.
- O monitor local mantém o acesso independente da rede. Monitor.pulso e ler pedem o estado ao backend e descartam resultados obsoletos. A mesma leitura alimenta a janela e a bandeja. A prévia e a fila de aplicação passam por Monitor e pelas verificações do backend. Os perfis de ajustes em periferic/perfis.py e ui/perfis.py continuam separados das fichas de compatibilidade.
- Áudio usa Core Audio em audio.py e entradas Qt na tela de microfone. O vínculo por contêiner tem prioridade. Um endpoint sem descritores HID continua disponível pelos controles do sistema e não recebe um VID/PID inventado.
- base.py mantém a atualização e a reversão da base monolítica DeviceDB. O novo armazenamento é independente. A atualização do aplicativo permanece em atualizacao.py. O workflow usa testes Python, PyInstaller, recursos do runtime e Inno Setup. Nenhum instalador ou publicação foi gerado nesta rodada.
- O diagrama local Diagrama Harkness Drivers Projeto.drawio foi lido e preservado. Diferença importante em relação ao desenho: o adaptador já existente é selecionado localmente antes de qualquer resposta de rede. Quando não há adaptador próprio, a família informada pela ficha escolhe um dos drivers que já existem no aplicativo. Ela nunca traz código a executar.
- A inspeção estrutural abrangeu a raiz, interface, periferic, drivers, ui, tests, native/Exploder, tools, docs e .github/workflows. Foram separados .venv, node_modules, runtime, caches, ZIPs, binários, temporários, logs e materiais privados. Não houve revisão manual linha por linha de ferramentas alheias ao fluxo.

## Adaptadores locais

| Caminho | Identificação e escopo |
| --- | --- |
| redragon_m719 | 25a7:fa7e e 25a7:fab0. Bateria e sessão de configuração para DPI, estágios, luz, polling e botões conforme resposta |
| logitech_hidpp | 046d:c08b G502 HERO USB. Registro local e leitura do sensor HID++ 0x2201, sem habilitar gravação |
| logitech | Mouses e teclados Logitech por cabo, Bluetooth ou receptor. HID++ 1.0 e 2.0, somente leitura: bateria, DPI, frequência, firmware e presença de luz. Inclui sete mouses HID++ 1.0 no cabo (9 identificadores) e os headsets da coleção 0xFF43/0x0202. No receptor, lê os aparelhos registrados e usa o identificador sem fio de cada um |
| logitech_g203 | G102/G203 USB. Sensor HID++, frequência, firmware e iluminação quando anunciados |
| x68 | X68 HE USB. Ajustes de iluminação pelo caminho dedicado, com confirmação na primeira gravação de cada sessão |
| atk | N9 PRO. Rotas separadas 373b:11cb e 373b:11ca. Consulta experimental, sem inferir equivalência |
| familias | BIT, Telink, CB, CompX e Ajazz. Consulta experimental de bateria condicionada à identidade e ao descritor |
| headsets | Arctis 7, Cloud II Wireless e HT6. Bateria condicionada ao modelo e à coleção |
| HarknessU | Driver genérico, antes chamado universal. Padrões do Windows e HID, remapeamento e ponteiro, com caminhos locais para bateria. Controladores e áudio também usam APIs próprias do sistema |

## Contrato proposto, esquema 1

A raiz é https://raw.githubusercontent.com/euth006/HarknessHIDLib/main/ . Somente GET nessa origem, sem redirecionamentos. Os arquivos são dados. Nenhuma URL indicada pelo perfil é executada ou consultada.

- index.json contém schema igual a 1, revisao inteira crescente e modelos. Cada modelo tem id estável em minúsculas ASCII, dígitos e hífens, tipo da base local, sha256 dos bytes do perfil e variantes. No esquema 2, pode ter também pasta, o nome legível do modelo. Cada variante tem pid no formato vvvv:pppp, conexao entre com_fio, sem_fio e bluetooth, pagina e uso inteiros de 16 bits e nome do produto HID. O nome ignora caixa e espaços repetidos, preservando sinais. Só um candidato pode ser usado. No esquema 2, o nome pode ser null: com pagina e uso, vale o canal do fabricante (0xFF00 em diante); sem eles, o VID precisa estar em dispositivos.PROPRIAS. dispositivos.confirmado aplica a mesma regra ao cadastro local, e test_ligacao.py compara as duas nos 1.094 IDs.
- profiles/<pasta>/<id>.json (ou profiles/<id>.json, sem pasta no índice) contém schema, revisao, id, marca, modelo, minimo em três números separados por pontos, imagem e variantes na mesma ordem do índice. Cada variante contém identificacao igual à do índice, adaptador local ou null e recursos. No esquema 2, pode ter também familia, o protocolo do modelo. ligacao.py associa a família ao driver. O cadastro do aplicativo vale mais que a ficha, e uma família desconhecida fica no HarknessU. As chaves de recursos vêm de indice.RECURSOS. Valores possíveis são suportada, ausente e desconhecida. Omissão significa desconhecida. A Preview sem versão empacotada assume 0.0.0 para o mínimo.
- No esquema 2, uma variante pode ter leituras. Hoje só bateria, com protocolo e consultas da lista fechada compatibilidade.CONSULTAS, posição, máscara e fator. A ficha não leva pacotes. drivers/ficha.py executa a leitura pelo Canal. Sem driver próprio, ela entra quando os padrões do Windows não informam bateria. No M719, vem antes do driver interno quando a sessão de ajustes não está ativa, e o driver interno assume se ela falhar.
- imagem pode ser null. Caso contrário, exige sha256, licenca permitida e origem HTTPS de atribuição. images/<sha256>.png deve ser um PNG estático de até 2048 × 2048. A declaração de licença não substitui a comprovação de direitos pelo mantenedor. Os hashes conferem integridade em relação ao índice, sem assinatura independente do editor.
- Limites de 2.000.000 bytes para índice e PNG e 48.000 para perfil. Timeout de conexão e leitura de 4 segundos, intervalo de 5 minutos após falha e de 6 horas para renovar o índice válido durante a sessão. Arquivos em %LOCALAPPDATA%/OpenPeriferic/HarknessHIDLib. O índice tem cópia de reserva. O recibo do modelo só é substituído após validar o conjunto, inclusive a foto. Uma revisão anterior só pode atender à mesma identificação, tipo e modelo. Ambiguidade impede a associação.
- Nenhuma consulta envia inventário, caminho HID, contêiner ou série. O servidor pode inferir o modelo pelo caminho público solicitado. O teste test_compatibilidade.py contém um exemplo sintético completo em memória, sem cadastrá-lo na base.

## Reprodução

Na raiz, em PowerShell, execute:

~~~powershell
$env:QT_QPA_PLATFORM = "offscreen"
Set-Location interface
..\.venv\Scripts\python.exe -m unittest discover -s tests
Remove-Item Env:QT_QPA_PLATFORM
..\.venv\Scripts\python.exe main.py
~~~

Na tela inicial, abra o menu de três pontos do dispositivo e escolha Identificação. Com o repositório vazio, a ficha local deve continuar funcionando. Quando houver dados reais compatíveis, confira o modelo, a revisão, o adaptador e a foto. Desconecte ou troque de conexão durante a busca e confirme que o resultado não é usado na outra rota. Reinicie offline e confira a última ficha íntegra. Os testes automatizados usam pasta temporária e transporte simulado para essa parte.

No Windows, Raw Input identificou o M719 por cabo, o receptor ATK e o receptor do teclado. HIDAPI listou zero coleções acessíveis. Core Audio retornou uma entrada e uma saída. Essas verificações não validam bateria, firmware, gravação ou o G502 físico. Não houve mudanças de controles, notificações, espelhamento, identidade, diagrama, instalação ou publicação.
