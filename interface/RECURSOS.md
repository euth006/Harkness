# Harkness no Windows

## Painel e monitoramento

O inventário reúne avisos WM_DEVICECHANGE em 65 ms e repete a enumeração a cada 5 s. Um temporizador de 350 ms agenda consultas independentes, com intervalo mínimo de 1,2 s após leitura online, 2,8 s após leitura offline e 10 s quando o aparelho não tem bateria nem ajuste. Fora o M719 e o N9 PRO, os aparelhos esperam 15 s, ou 30 s quando não informam bateria. O que está aberto na tela é lido a cada 5 s, só com a janela visível. Os tempos são parâmetros de agendamento. A resposta depende do dispositivo, do Windows e da disponibilidade do canal HID.

O M719 mantém as coleções e o processo local do protocolo abertos. A consulta curta lê conexão sem fio, bateria e índice de DPI. A leitura completa ocorre ao iniciar, ao pedir atualização e periodicamente em torno de um minuto. Notificações do protocolo antecipam a próxima consulta. Mudança de rota invalida resultados antigos e cancela as edições ainda na fila. Em uma falha de sessão há uma tentativa de leitura básica e uma pausa de 8 s antes de abrir novamente o protocolo.

Em **Configurações → Comportamento**, a gravação instantânea vem desligada. Para editar, habilite as alterações na sessão do mouse. Confira a prévia e use **Aplicar alterações** ou **Descartar**. No modo instantâneo, ajustes próximos da mesma propriedade são agrupados por 75 ms. O painel mostra a prévia e retorna ao último valor confirmado em caso de erro. A gravação de uma sequência pode ter sucesso parcial. O aplicativo mantém os comandos já confirmados e interrompe o restante. Uma nova leitura confere o resultado real.

- O M719 expõe uma quantidade contínua de estágios. Retire o último ou reative o próximo. O seletor Único usa apenas o primeiro. A taxa máxima e os intervalos de DPI vêm do driver.
- O botão de restauração usa as funções lidas na abertura do painel. Ele não faz reset de fábrica. O clique principal permanece protegido.
- A iluminação do corpo e o indicador de DPI seguem as zonas do protocolo. As cores do indicador são definidas por estágio. Não há atualização automática de firmware nem fonte de atualização verificada para esse modelo.
- As chaves OP1 são JSON em Base64 do Harkness. Use o mesmo modelo e quantidade de estágios. A importação sempre pede revisão e aplicação, inclusive no modo instantâneo. As chaves OMK1 não são aceitas. Os antigos perfis em JSON continuam disponíveis.
- O histórico local registra também o estado da bateria nos novos pontos. Passe o cursor sobre o gráfico para consultar o horário. Os diagnósticos incluem os últimos eventos em memória, tempos e dados confirmados. A cópia e a exportação são manuais. Revise o conteúdo antes de compartilhar.
- O português é o idioma principal. A tradução inglesa cobre menus e títulos selecionados. Sons WAV são opcionais. Editores avançados controla a expansão dos blocos de diagnóstico. Controles experimentais permite ocultar a resistência USB dos gatilhos.
- Em **Headsets**, escolha o dispositivo ou Áudio do Windows. A entrada do microfone é independente da saída. O volume de retorno, a equalização e o ganho de entrada atuam no teste local. A captura termina ao sair da aba. Não há RGB validado para o ATK N9 PRO.
- No DualSense, o desenho mostra entradas, dois contatos, gatilhos e afastamento do centro antes da zona morta. O desvio ajuda a investigar drift com o controle em repouso. A cor da barra representa o último comando local. Relatórios Bluetooth completos exigem CRC válido. A resistência e a luz são testadas apenas via USB. Referência de campos em [hid-playstation.c](https://github.com/torvalds/linux/blob/master/drivers/hid/hid-playstation.c).

## Validação e limites

Use `python -m unittest discover -s interface/tests` com PYTHONPATH apontando para interface e QT_QPA_PLATFORM definido como offscreen. O teste de sessão usa o processo local de protocolo com transporte de teste, sem enviar comandos aos aparelhos.

O Raw Input identificou os receptores 25A7:FA7E e 373B:11CB, mas a enumeração HIDAPI não expôs os caminhos de configuração nesta sessão. Os testes automatizados não comprovam latência física, escrita na memória do mouse, troca cabo/receptor, início ou fim de carga, áudio real ou resposta de um controle físico. Para validar em bancada, registre a hora de cada troca, confira os eventos no painel Avançado e compare o DPI após nova leitura. Teste a volta ao valor anterior, as duas zonas de luz, o retorno de áudio em volume baixo e os relatórios do controle em cada transporte.


## Execução e dependências

Na raiz do projeto, rode `.\.venv\Scripts\pythonw.exe main.py`. Para trocar de versão use Sair no menu da bandeja. Os ZIPs antigos não incluem as mudanças. A opção `--simulado` separa o teste visual dos dispositivos reais.

O Python gerencia as conexões. HIDAPI abre as coleções do receptor por caminho. O Windows fornece Raw Input para identificação, Core Audio para saídas e XInput para controles. O M719 usa o protocolo @openmouse/protocol 0.88.0 em um subprocesso local. A pasta runtime inclui a cópia local do node.exe v26.14.0 do computador para dispensar uma instalação global. O módulo controle.runtime prefere a cópia interna. Em uma cópia sem runtime usa o Node do PATH. Essa cópia de desenvolvimento requer a pasta .venv com as bibliotecas Python. A versão instalada pelo OpenPeriferic-Setup.exe já traz o Python e as bibliotecas e não usa a .venv.

O OpenMouse Bridge não é iniciado. Uma consulta manual opcional em Configurações importa o limite de alerta de uma instalação antiga. Os recursos de hardware funcionam sem navegador e sem esse serviço. A primeira busca de fotos de outras marcas e a recuperação de um pacote ausente podem usar internet. Antes de redistribuir o runtime, inclua a licença e os avisos completos da distribuição correspondente de [Node.js](https://github.com/nodejs/node/blob/v26.14.0/LICENSE).

## Integrações e limites

- **Mapeamentos → Teclado.** A escolha de formato é salva por identificador. GB68 e TKL têm regras de sugestão. O receptor Compx do projeto usa a sugestão de 65%. Formatos desconhecidos recebem uma sugestão editável. Os oito desenhos são referências. O Windows informa o layout lógico do thread da janela, consultado a cada 180 ms com a tela visível. MapVirtualKeyExW e ToUnicodeEx traduzem os códigos físicos com Shift, AltGr e acentos. O IME faz a composição de japonês e coreano no campo. Teclas específicas, Fn interno, combinações reservadas e eventos consumidos pelo sistema podem não chegar ao campo. Com remapeamento ativo o campo pode receber a tecla de destino. O campo só trata eventos com foco, limpa ao sair e não grava texto. Os perfis e o Modo Gamer continuam sendo recursos globais ativados manualmente.
- **Macros do mouse.** `periferic/macros.py` executa a sequência em outro fio e envia pelo SendInput. O gancho do mouse só liga ou encerra a macro. São até 200 passos, 10 s por espera e 100 repetições. Toda tecla apertada precisa ter a soltura na própria macro, e pausar solta o que estiver preso. O editor só registra o que é feito com a área de gravação em foco. Não há gravação de macros na memória do mouse: no M719 a biblioteca de protocolo apenas reaproveita macros já existentes.
- **Notebooks.** O inventário procura teclados ACPI PNP03 pela lista de entrada do Windows. A identificação do computador vem do SMBIOS quando disponível. Teclados USB integrados podem aparecer como HID comum. O remapeamento é pelo Windows. Não há implementação de RGB por fabricante de notebook.
- **Controles.** A aba consulta XInput e coleções HID Sony. Atualiza as entradas a cada 15 ms, cerca de 66 vezes por segundo, apenas quando aberta e verifica conexões a cada quatro segundos. O número do slot XInput não identifica o modelo físico. A bateria XInput é categórica. A carga Sony vem em passos de 10%, com o estado de carregamento, e também aparece no Início e nos avisos. Controles criados pelo Nefarius VirtualPad (usado pelo DSX) ou pelo ViGEmBus são reconhecidos pelo driver acima deles no Windows, identificados como virtuais e lidos por XInput. O Harkness não cria controles virtuais. Relatórios Sony completos USB e Bluetooth têm suporte experimental. O Bluetooth requer CRC válido. O modo básico de relatórios não é decodificado. O botão Ler dados completos pede a calibração, e o controle passa ao relatório completo até ser desligado. Perfis locais por modelo Sony ou slot XInput salvam zona morta, intensidade, resistência e atalhos. A zona morta ajusta o teste local, sem mudar o jogo. Os atalhos adicionam teclas do Windows enquanto a página estiver selecionada. Não substituem o dispositivo por um controle virtual. Saídas disponíveis para teste manual incluem vibração XInput, vibração e barra de luz Sony USB e resistência de L2/R2 no DualSense USB. Os comandos não têm confirmação física. Ao sair, o app tenta desligar os efeitos temporários. Teste a leitura antes de usar saídas. Não foram validados em controles físicos.
- **Microfones reconhecidos.** O modelo vem do VID/PID, pelo canal HID ou pela entrada de áudio USB do Windows. O cadastro tem modelos FIFINE, HyperX, Razer, Blue, Samson, Shure, RODE, Audio-Technica, Apogee, Insignia, Logitech e Microsoft. O AmpliGame AM8 tem desenho próprio. As outras imagens são a silhueta genérica. A cor e os botões do AM8 ficam no próprio aparelho: o app não envia comandos HID a ele.
- **Microfone.** Iniciar teste abre a entrada selecionada, em PCM mono de 16 bits a 48 kHz, em um processo separado. Processamento em memória com gate, compressor, equalização de graves e agudos e ganho automático. A escuta opcional usa a saída padrão em volume reduzido. Use fones. **Atraso mínimo** abre o microfone e os fones no modo exclusivo do Windows: enquanto o teste está ligado, os outros programas ficam sem esse som. Se o aparelho não aceitar, a página avisa e usa o modo comum. O atraso mostrado é medido no computador e não inclui o rádio de fones sem fio. O áudio para ao sair da página. Não há gravação de áudio em disco, modelo de IA nem cancelamento de eco.
- **Harkness Microphone.** Microfone virtual para Discord, OBS e jogos, com escolha do microfone real, de um reserva e de uma tecla para silenciar. Precisa do usbip-win2, que é instalado à parte. Nesta etapa a voz passa sem o tratamento do teste local.
- **Iluminação do teclado.** No X68 HE, a primeira gravação em cada teclado pede confirmação e a resposta vale até fechar o aplicativo. O backend recusa a gravação sem essa confirmação.
- **Mouse.** Desempenho permite selecionar de um até o máximo de estágios sequenciais informado pelo driver. Único mantém o primeiro estágio. Avançado exporta e importa arquivos JSON do Harkness para o mesmo modelo e a mesma quantidade de estágios. A importação permite revisar, aplicar ou descartar. Cliques protegidos ficam fora da transferência. Gravações são sequenciais, sem rollback. As edições avulsas mantêm a confirmação anterior. Teste de hardware consulta leituras e exporta o log. Não executa teste de escrita em flash nem atualiza firmware.
- **Armazenamento.** Fica no Exploder. `periferic/disco.py` lê o disco em um processo separado (`main.py --analisar-disco`) e soma o espaço alocado de cada arquivo. `disco_regras.py` decide o que é protegido, o que pode ser limpo e o que precisa ser conferido. `disco_apagar.py` move para a Lixeira, apaga de vez ou move de pasta, sempre depois de uma confirmação e com a proteção verificada de novo. **Confira antes de apagar** também procura restos de programas em Arquivos de Programas, ProgramData e LocalLow: pastas com 1 MB ou mais, paradas há 6 meses, sem programa instalado, sem serviço que as use e sem nenhum executável dentro. O registro só é lido, para saber o que ainda está em uso. Nada sai sem a pessoa escolher. No modo `--simulado` nada é apagado. O histórico para comparar análises fica em `%LOCALAPPDATA%\OpenPeriferic\Armazenamento`.
- **Administrador opcional.** O Harkness abre com as permissões normais. Ao entrar no Exploder sem administrador, ele oferece **Sempre**, **Só desta vez** ou **Entrar sem administrador**. As duas primeiras fecham e reabrem o app, e o Windows pede a confirmação. Negar não fecha nada. Em Configurações → Administrador dá para mudar a escolha e ver o que não funciona sem ele. O código fica em `elevacao.py` e `ui/administrador.py`.
- **Configurações.** Há um único tema, grafite com destaque laranja, definido em `ui/tema.py`. O fundo é estático e desenhado uma vez por tamanho de janela. A bateria mantém pontos locais por sete dias em intervalos de cinco minutos. Não há reconstrução de períodos offline. O limite individual em Padrão usa o limite global. Conexão e desconexão acompanham a presença do receptor no inventário, não o estado de rádio do periférico. Silêncio usa Modo Gamer e o estado de notificações que o Windows expõe para tela cheia. Não reconhece automaticamente todo jogo em janela.

## Catálogo e validação

A referência local em periferic/referencia.json contém 733 registros de 152 marcas do espelho src/features/hardware-test/supported-devices-data.ts do OpenMouse, vinculado à [lista original](https://openmouse.app/supported). O status desse arquivo é do OpenMouse. O catálogo do runtime tem contagem independente. Em Mapeamentos → Biblioteca de drivers, o nível local aparece junto a cada dispositivo conectado. Completo fica reservado a protocolos validados, parcial indica integração do Windows, experimental indica implementação sem validação física completa e sem suporte significa somente identificação. Um VID ou PID compartilhado não comprova compatibilidade. O receptor M719 e o N9 PRO permanecem experimentais. Não foi acrescentada gravação de firmware.

Fontes técnicas dos controles incluem [hid-playstation.c](https://github.com/torvalds/linux/blob/master/drivers/hid/hid-playstation.c) e as [referências dos efeitos DualSense de Nielk1](https://gist.github.com/Nielk1/6d54cc2c00d2201ccb8c2720ad7538db). Paletas e catálogo do OpenMouse seguem a licença AGPL do projeto original.

Testes na raiz do projeto em PowerShell

```powershell
$env:PYTHONPATH = 'interface'
$env:QT_QPA_PLATFORM = 'offscreen'
.\.venv\Scripts\python.exe -m unittest discover -s interface/tests
.\interface\periferic\runtime\node.exe --check interface/periferic/mouse.mjs
Remove-Item Env:QT_QPA_PLATFORM
```

Os testes automatizados não certificam todos os layouts, versões de Windows, controles ou firmwares. Permanecem futuros os perfis automáticos de jogo, macros na memória do mouse, assistente de firmware, logotipos oficiais e integração específica dos teclados internos de cada fabricante.

## Informações do aparelho

A aba Avançado mostra o que qualquer aparelho informa, com a origem de cada dado. A primeira fonte que responde fica com o dado:

1. Aparelho: driver da marca (firmware, faixa de DPI, taxas de consulta).
2. Bluetooth: serviço padrão 180A do Bluetooth LE (fabricante, modelo, firmware, hardware, software).
3. USB: versão, fabricante e nome do descritor. No sem fio, são os do receptor e o nome do dado diz isso.
4. HID: botões e teclas simultâneas declarados.
5. Windows: driver e data de instalação.
6. Biblioteca: protocolo, conexões e ficha do modelo. Para mouses, também DPI, botões e taxas de consulta, com o nome da fonte aberta de cada valor.

DPI, botões e taxas da biblioteca vêm de `especificacoes.json`, na HarknessHIDLib. O Harkness baixa o arquivo só quando reconhece um modelo, no máximo a cada 6 horas, e guarda uma cópia para usar sem internet. Esses dados descrevem o modelo, não o que o aparelho respondeu, e não liberam nenhuma gravação. O que a fonte não informa não aparece.

Nada é gravado no aparelho, e números de série não são lidos nem mostrados. O código fica em `periferic/informacoes.py`.

### Ficha técnica

Quando o aparelho não tem suporte, a mesma aba oferece **Criar ficha técnica**. Ela reúne VID/PID, tipo, conexão, versão, nomes de fábrica do USB e os descritores HID de cada interface. A janela mostra o conteúdo inteiro, e ele só vira arquivo em **Salvar arquivo**. O Harkness não envia a ficha. Número de série, caminho do Windows, nome dado ao aparelho Bluetooth e teclas digitadas ficam de fora. O código fica em `periferic/ficha_aparelho.py`.
