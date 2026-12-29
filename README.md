# Harkness

Aplicativo para Windows que identifica periféricos e permite consultar bateria, remapear botões e ajustar sensibilidade e iluminação em modelos compatíveis. Para desinstalar, procure Harkness (OpenPeriferic nas versões mais antigas) em Configurações → Aplicativos → Aplicativos instalados.

## Compatibilidade multimarcas no Windows

O Harkness usa os drivers HID do Windows. Teclados, mouses e headsets com interface HID podem informar a bateria por Bluetooth LE, pela propriedade de bateria do Windows ou pelos campos HID de carga. As consultas funcionam sem o OpenMouse Bridge. Na tela Dispositivos, abra o menu do cartão e escolha **Identificação** para conferir a fonte da leitura.

O reconhecimento combina o identificador do fabricante com o nome da família para distinguir, por exemplo, um teclado Razer BlackWidow de um mouse Razer Basilisk e um headset SteelSeries Arctis de um mouse SteelSeries Aerox. O nome reconhecido não habilita gravações. DPI, iluminação e gravação na memória interna dependem de integração específica. O remapeamento por software atua na sessão do Windows.

Em mouses e teclados Logitech, o app pergunta ao próprio aparelho o que ele tem, por cabo, Bluetooth ou receptor (Unifying, Nano, Lightspeed e Bolt). Ele lê bateria, DPI, frequência e firmware e informa se há iluminação. No receptor, cada aparelho registrado aparece separado, com o modelo dele. Os mouses G5, G9, G9x, G500, G500s, G700 e G700s são lidos no cabo: firmware e frequência em todos, DPI nos que têm tabela publicada e bateria nos dois G700. Nos headsets G533, G633, G635, G733, G933, G935 e da linha PRO, o app lê o firmware e, quando o aparelho informa, a bateria estimada pela tensão. Essas leituras usam HID++ 1.0 e 2.0, foram testadas só com aparelhos simulados e não alteram o periférico. Mudar DPI e cor continua restrito ao G102 e ao G203. Receptores de 27 MHz não são consultados.

Em teclados com firmware QMK/VIA ligados por cabo, como os Keychron, KBDfans e Mode da base, o app lê a versão do protocolo, o número do firmware, as camadas de teclas e a quantidade de macros e informa se há iluminação. Ele não lê o conteúdo das macros nem grava no teclado. Essas leituras também foram testadas só com aparelhos simulados. Por Bluetooth ou receptor o canal VIA não aparece, e o teclado usa só as funções do Windows.

Em mouses, teclados e headsets Razer, o app lê o firmware e, conforme o modelo, bateria, DPI e frequência, por cabo ou pelo receptor. As perguntas seguem a tabela do OpenRazer, um modelo fora dela não recebe nada e nenhum comando de gravação é enviado. A iluminação ainda não é lida. Essas leituras também foram testadas só com aparelhos simulados. Três mouses antigos (DeathAdder 3.5G, DeathAdder 3.5G Black e Orochi 2011) não respondem a consultas e usam só as funções do Windows, assim como os Razer por Bluetooth.

O mesmo vale para outras três marcas, sempre só com perguntas e só com aparelhos simulados até agora:

- **Corsair**: firmware, frequência, DPI dos mouses e bateria dos modelos sem fio. Nos modelos mais antigos a bateria vem em faixas e aparece como estimativa. Os modelos novos podem recusar parte das perguntas enquanto usam a própria memória. O app não muda esse modo, porque isso seria uma gravação. K65, K70, K90 e K95 da primeira geração e o M95 usam comandos fora do HID e ficam só com as funções do Windows.
- **ASUS**: DPI, estágios, frequência e firmware dos mouses ROG e TUF. A bateria ainda não é lida. O ROG Strix Impact III Wireless usa um receptor compartilhado e ficou de fora.
- **SteelSeries**: firmware dos mouses Kinzu, Rival e Sensei, e DPI no Rival 310 e no Sensei 310. O Rival 650 não tem leitura conhecida.

Em aparelhos com Iluminação Dinâmica do Windows, a ficha mostra quantas luzes existem e o intervalo de atualização. O app não assume o controle das luzes.

Para obter uma amostra JSON dos periféricos a partir da raiz do projeto, execute no PowerShell

```powershell
Set-Location interface
..\.venv\Scripts\python.exe -m periferic.cli baterias
Set-Location ..
```

O valor `null` em `bateria_percent` indica leitura indisponível. A presença do receptor não confirma que o periférico está ligado.

## Code signing policy

As versões publicadas até agora, inclusive a oficial, não têm assinatura digital, e o Windows pode mostrar um aviso ao abrir o instalador. A integração com a SignPath Foundation está em preparação. Quando ativada, cada publicação exigirá aprovação humana no SignPath para o aplicativo e para o instalador. O fluxo verificará a assinatura Authenticode, o titular e o carimbo de tempo de ambos. [Configuração para mantenedores](interface/ASSINATURA.md).

### Privacidade

O aplicativo consulta o GitHub para verificar versões e baixar atualizações confirmadas pelo usuário. O aplicativo pode solicitar imagens de dispositivos a img.openmouse.app pelo nome do arquivo. A preparação das dependências pode baixar o protocolo do registro npm. Esses serviços recebem o endereço IP e os dados da requisição. Consulte as políticas do [GitHub](https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement) e do [npm](https://docs.npmjs.com/policies/privacy).

## Edições para Windows

- **Preview** é a edição local iniciada pelo VS Code com `python main.py`.
- **Estável** é a versão oficial, publicada no [GitHub Releases](https://github.com/euth006/Harkness/releases/latest). Baixe OpenPeriferic-Setup.exe em Assets.
- **Beta** recebe as novidades antes, nas pré-versões do [GitHub Releases](https://github.com/euth006/Harkness/releases). Abra a mais recente e baixe OpenPeriferic-Setup.exe em Assets. Os arquivos Source code contêm o projeto Python.

A instalação é por usuário. O assistente cria atalhos na área de trabalho e no menu Iniciar. A instalação não altera o projeto do VS Code.

## Atualizações para Windows

As versões Estável e Beta verificam atualizações ao abrir e a cada 30 minutos. Cada edição só recebe avisos do próprio canal. Para passar da Beta para a oficial, abra **Atualizações**, depois **Canal, histórico e biblioteca**, desmarque **Participar do programa Beta** e procure atualizações. O aviso fica salvo por canal e versão. Consulte manualmente para recuperar uma oferta adiada. O programa Beta de distribuição é independente dos recursos em desenvolvimento nas configurações. A Preview e o modo simulado mantêm a verificação manual. Para a primeira instalação, baixe OpenPeriferic-Setup.exe em Releases. Para atualizar, clique em **Atualizações** acima de **Novidades** e confirme **Instalar atualização**. O painel mostra o download, a verificação SHA-256 e a instalação. Ao concluir, escolha **Reiniciar agora** ou **Mais tarde**. Os atalhos abrem o **Harkness.exe**, um iniciador que fica sempre no mesmo lugar. Na primeira abertura depois de atualizar, ele espera a versão nova confirmar que abriu; só então as versões anteriores são apagadas. Se ela não abrir, o iniciador avisa e volta para a anterior. Configurações, perfis, macros e histórico ficam fora da pasta do programa e não mudam. O cache de imagens é refeito quando a versão muda. A execução pelo código-fonte instala o aplicativo separadamente e não substitui o projeto.

## Publicação pelo mantenedor

Execute Publicar.cmd na raiz do projeto e autorize o Git para Windows caso solicitado. O script envia os arquivos do projeto para https://github.com/euth006/Harkness na branch main. Revise as alterações antes de executar. Para publicar novamente, execute o mesmo arquivo ou faça push na main. Para automatizar os envios, abra **PublicarAuto.cmd** na cópia local de desenvolvimento e mantenha a janela aberta. O monitor inclui mudanças pendentes, espera 60 segundos sem alterações e roda os testes antes do envio público. Ctrl+C encerra o monitor. Evite executar os dois scripts ao mesmo tempo. Arquivos novos em interface só entram automaticamente se forem Python ou MJS. Para novos recursos gráficos, use o fluxo manual. Se os testes falharem, a próxima alteração dispara outra tentativa.

O fluxo em .github/workflows/publicar.yml testa o projeto, gera o iniciador e o instalador Windows x64, valida a instalação, a limpeza e a volta para a versão anterior e publica uma pré-versão v2.0.N-beta a cada envio à main. A versão oficial, v2.0.N, sai ao executar o fluxo manualmente com o canal estavel. A cópia de desenvolvimento usa versão 0.0.0 e consulta o repositório euth006/Harkness. Os instaladores recebem esses dados na compilação.

Consulte [recursos, testes e limitações](interface/RECURSOS.md) para as integrações mais recentes.

## Modo Gamer do GB68

Em **Mapeamentos → Teclado**, selecione o teclado e o atalho para voltar à conexão desejada. O padrão é Fn + R para 2,4 GHz. Pause o remapeamento normal e clique em **Ativar Modo Gamer**. A ativação é manual e vale para todos os teclados do Windows durante a sessão.

Segure Caps Lock e pressione 1 a 9 para F1 a F9, 0 para F10, menos para F11 ou igual para F12. Para voltar a usar Caps Lock normalmente, pause o modo nessa tela ou pela bandeja.

O modo reduz a necessidade de usar Fn. Não bloqueia atalhos de firmware. Se o teclado selecionado desaparecer da lista do Windows, a próxima consulta pausa o modo e indica o atalho de retorno. A troca de canal pode passar despercebida se o receptor continuar enumerado.

O arquivo de ícone do Windows fica em `interface/ui/OpenPeriferic.ico`. Inclua-o como recurso nessa mesma pasta e como ícone do executável ao empacotar o aplicativo.

## Mapeamentos e biblioteca de drivers

Abra **Mapeamentos** na barra lateral e selecione o teclado ou o mouse pelo nome e VID/PID.
O atalho **Teclado** abre o mesmo editor. As regras anteriores do GB68 continuam disponíveis
para o receptor Compx 25a7:fa70. Receptores iguais compartilham o mesmo perfil.

Em **Mouse**, escolha a função de cada botão direito, central e lateral. As regras do
Windows são salvas por modelo e iniciam desativadas. Quando ativadas, elas afetam todos
os mouses da sessão. O clique esquerdo é preservado. A bandeja oferece pausas independentes
para mouse e teclado. Botões que o firmware converte em teclas ou DPI podem não chegar
ao Windows como botões do mouse. Jogos que usam entrada direta podem ignorar as regras.

### Macros do mouse

Em **Mapeamentos → Mouse → Macros**, clique em **Gravar**, faça a sequência de teclas e cliques
dentro da área e salve. Depois escolha **Macro · nome** em um botão do perfil do Windows e ative
o perfil. A macro pode rodar de 1 a 100 vezes, repetir enquanto o botão está pressionado ou ligar
e desligar a cada clique. Pausar o perfil interrompe a macro e solta todas as teclas.

As macros servem para qualquer mouse cujo botão chegue ao Windows, valem só com o aplicativo
aberto e não são gravadas no aparelho. Não grave senhas: a sequência fica salva neste computador.
Alguns jogos proíbem macros ou ignoram a entrada enviada pelo Windows.

No M719, se o driver ler os botões, **Aplicar no mouse** pede confirmação antes de gravar
uma ação na memória. O aplicativo relê o botão e confere a resposta. Restaurar o perfil
do Windows não desfaz alterações físicas. Para desfazer uma gravação, reaplique a ação original.

Em **Mapeamentos → Biblioteca de drivers**, escolha Modelos, Fabricantes, Base local de
identificadores ou Referências OpenMouse. A busca funciona offline por modelo, marca,
categoria, VID/PID, protocolo, conexão e driver. Selecione um cartão para abrir os
detalhes. Quando há vários IDs, use o seletor para conferir os dados da variante.

O total de compatíveis considera os modelos com pelo menos uma definição completa
ou parcial. Modelos genéricos e experimentais ficam fora dessa soma. O total de drivers
conta os módulos distintos citados na base, incluindo o HarknessU. A data representa
a definição mais recente. As referências OpenMouse têm status próprio e não entram
nas estatísticas. O estado atual depende da identificação pelo Windows.

O círculo no topo mostra a compatibilidade entre o aplicativo e a HarknessHIDLib. Um
modelo conta quando todos os seus identificadores têm um driver no aplicativo e uma
ficha que o Harkness consegue reconhecer na biblioteca. O driver pode ser somente de
leitura, então a porcentagem não significa que todos os recursos funcionam. Os modelos
validados em aparelho real aparecem à parte. Com a tela aberta, o Harkness confere a
cada minuto se o número mudou e consulta o GitHub no máximo a cada 5 minutos.

Cada modelo informa se é USB, sem fio, Bluetooth ou híbrido. A classificação fica em
`interface/periferic/transportes.py` e também vai para as fichas da biblioteca.

O catálogo conta imagens únicas pelo SHA-256. As imagens vêm do Piper, do Polychromatic,
do ckb-next, do layout padrão VIA e dos desenhos 2D próprios em `tools/desenhos`. Nenhum modelo usa foto. Só entram imagens com
licença que permite publicar, e a origem, a licença e o autor aparecem na ficha.
Modelos de uma mesma linha podem usar o mesmo desenho, como na fonte original. Os esquemas em cores
neutras representam a disposição das teclas. Os ícones de categoria e as iniciais das
marcas são alternativas visuais quando não há arte redistribuível. O gerador
`tools/gerar_base.py` usa `tools/layout_via.py` e `tools/imagens_modelos.py`, e ignora
geometrias não suportadas.

O áudio usa o Windows Core Audio. Para integrar um novo
modelo com ajustes próprios, use o protocolo documentado pelo fabricante, associe VID/PID
e coleções em interface/periferic/backend.py e valide leituras e gravações com testes.

## Dispositivos e áudio

A barra lateral reúne Mouse, Teclado, Headsets, Controles e Desconhecido.
Clique no título para recolher o grupo. As interfaces HID com o mesmo VID/PID
aparecem juntas. Receptores detectados pelo Windows podem aparecer mesmo sem
leitura de bateria. O ATK N9 PRO aparece em Headsets.

Em **Headsets → Áudio**, selecione a saída, ajuste de 0 a 100% ou use **Silenciar**.
O controle afeta os aplicativos daquela saída e preserva a saída padrão.
As saídas virtuais do SteelSeries Sonar ficam no seletor de áudio.
Em **Jogos**, use **Salvar como…** e aplique o volume manualmente quando quiser.
O modo simulado não altera o áudio real. A aba **Botões** mostra os mapeamentos lidos do mouse e dá acesso às regras do Windows.

## Fotos dos periféricos

O M719 branco e o ATK N9 PRO têm imagens locais. Para outros modelos, o app usa as regras de
OpenMouse em `src/shared/device-images.ts`, adaptadas em `interface/ui/fotos/openmouse.json`.
A primeira consulta baixa a imagem de `img.openmouse.app` pelo nome de arquivo do catálogo.
O app guarda a imagem localmente e usa um símbolo da categoria se ela não estiver disponível.
As fotos já personalizadas continuam valendo. Para os outros modelos a seleção é automática.

A barra de navegação preserva o símbolo do Harkness
e adaptações vetoriais para Qt dos ícones Lucide indicados no painel original.

## Ajustes locais do Redragon M719RGB-PRO

O projeto local inclui o runtime do Node e o pacote de protocolo. Só use **Instalar driver de ajustes** se faltar o pacote. Essa recuperação precisa de internet. O aplicativo baixa o pacote do OpenMouse
**@openmouse/protocol 0.88.0**, verifica a integridade indicada no package-lock
original e o extrai no projeto. O botão **Ajuda** reabre a faixa de instalação.
Nenhum driver de sistema é instalado. O processo local do Node se comunica por
entrada e saída padrão com o Python, que acessa o receptor USB pelo hidapi.
O navegador e o OpenMouse Bridge podem permanecer fechados.

Abra o mouse e confira os valores lidos. Habilite **Permitir alterações no mouse
nesta sessão** para desbloquear os controles. Em **Desempenho**, escolher um estágio
ou uma taxa aplica a mudança imediatamente. Para mudar o valor do estágio, use o
controle deslizante e **Aplicar** na linha correspondente. Clicar na amostra de cor de um estágio
e confirmar o seletor envia a nova cor. Em **Iluminação**, escolha o efeito, o brilho e a cor
quando disponíveis e use **Aplicar iluminação**. Em **Avançado**, use **Baixar diagnóstico**
para salvar a última leitura em JSON. O app consulta o mouse
novamente para verificar a alteração. Se a confirmação falhar, atualize antes de repetir.
As mudanças podem permanecer no mouse após sair. A permissão de edição expira ao sair.

Integração experimental, testada com driver e receptor simulados. A compatibilidade
com o pacote real e a revisão física do mouse ainda precisa ser verificada.

## Teclado GB68 no Windows

Abra **Teclado**, clique na tecla original, escolha o destino e clique em **Salvar tecla**.
Repita para as outras teclas e clique em **Ativar perfil**. Para testar, tente Caps → Esc.
As regras ficam salvas e começam desativadas a cada abertura. Para desfazer uma regra,
pause, selecione a tecla original e clique em **Restaurar tecla**.

O perfil se aplica a todos os teclados da sessão. Fechar a janela pode manter o aplicativo
na bandeja. Use **Pausar remapeamento** no ícone ou **Sair** para voltar ao padrão.
O modo simulado permite apenas experimentar o editor.

O tamanho sugerido é uma referência. Use o seletor de formato para corrigir a disposição. A posição física determina a tecla, inclusive para
pontuação em outros layouts. A tecla Fn interna, a iluminação e o firmware permanecem
inalterados. Jogos que leem diretamente o dispositivo e programas elevados podem ignorar
o remapeamento. O app salva as regras, sem manter histórico de digitação.

Aplicativo Windows para acompanhar a bateria dos receptores cadastrados.
Esta reconstrução partiu da interface Emerald.

## Abrir no VS Code

Abra a pasta Harkness Project fora do OneDrive. No terminal PowerShell, na raiz do projeto, execute um comando por vez.

```powershell
.\.venv\Scripts\python.exe main.py
```

Para testar só o visual, acrescente `--simulado`. Os valores desse modo são fictícios.
Para restaurar o ZIP em outra máquina, instale Python 3.13, crie o ambiente com
`py -3.13 -m venv .venv` e rode `.\.venv\Scripts\python.exe -m pip install -r requirements.txt`.

## Interface e bateria

Na tela Dispositivos, use as setas para percorrer os cartões e a barra lateral para abrir cada mouse. Os cartões usam fotos locais ou do catálogo e ilustrações de reserva. Use Adicionar dispositivo para repetir a detecção. Com o aplicativo na bandeja, passe o mouse sobre o ícone para ver a última leitura. No menu da bandeja, Atualizar bateria repete a consulta. O modo simulado não envia alertas de bateria ao Windows.

Em Configurações, Consultar Bridge faz apenas uma consulta local GET a 127.0.0.1 na porta 17846, caminho /v1/status. Se o serviço responder com um limite entre 5 e 50%, Usar limite copia esse valor para o aplicativo. O programa não instala o Bridge, não altera o serviço nem usa seu canal WebSocket para consultar o hardware. O monitoramento usa hidapi.

Referências visuais do OpenMouse usadas nesta adaptação incluem DevicesHome.tsx, AppSidebar.tsx, home.css, shell.css e tokens.css. A consulta local segue src/features/bridge/bridge.ts.

## Espelhamento do iPhone no Windows

Em **Espelhamento → iPhone • AirPlay**, use uma rede privada compartilhada com o iPhone. Clique em **Verificar AirPlay** para conferir os componentes integrados e as portas TCP locais. Se a porta 5001 estiver ocupada, o receptor padrão tenta uma porta disponível de 5002 a 5010 nas versões compatíveis. Para os outros conflitos, feche o outro espelhador antes de iniciar. A verificação não instala drivers nem altera o firewall.

- **Automático** usa o receptor do Harkness, que não precisa de outro programa. Sem ele, usa o receptor padrão do iPhoneMirror (API 18 x64). Se este falhar ao iniciar ou não responder em 12 segundos, tenta uma vez o UxPlay integrado, quando disponível. Esse prazo não limita o tempo para conectar o iPhone depois que o receptor fica pronto. Ambos usam a mesma janela de captura.
- **Decodificador** permite solicitar a troca entre Automático, GPU e Software durante a captura integrada, quando o receptor aceita a mudança. O **UxPlay externo**, quando disponível no PATH, tem janela própria. Nele, escolha o decodificador antes de iniciar: Direct3D 11 usa os plugins GStreamer `d3d11h264dec` e `d3d11videosink`; Software usa `avdec_h264`. Se faltar um plugin, volte a Automático.
- **Reconectar se cair** reinicia a captura do iPhone até 3 vezes, em 3, 6 e 12 segundos, se ela já tinha mostrado vídeo. Um minuto de vídeo estável zera a contagem. No AirPlay, se for o iPhone que desconectar, o receptor continua pronto, mas é preciso escolher o Harkness de novo no iPhone.
- **Perfil AirPlay** combina resolução e FPS compatíveis com a API. Comece em 1920 × 1080 a 60 FPS ou tente 1280 × 720 a 30 FPS. A resolução efetiva depende do aparelho; confira as métricas após conectar. No receptor do Harkness, a resolução e os FPS (30, 60 ou 120) são escolhidos em separado. A resolução é o lado maior da imagem, com o iPhone em pé ou deitado; 120 só em iPhone com tela de 120 Hz, e o iPhone pode enviar menos. O AirPlay não tem um comando de taxa de bits: **Taxa de bits • teste** apenas freia a recepção para o iPhone comprimir mais.
- **Sem bordas** remove a moldura da prévia e da janela independente nos dois receptores integrados e no USB. F11 alterna a tela cheia. Para remover faixas causadas pela proporção da janela, clique com o botão direito sobre o vídeo e escolha **Ajustar janela ao vídeo**. Isso não recorta o conteúdo transmitido.
- **Parar espelhamento** pede o encerramento normal. Se a captura não responder, o aplicativo força a parada após 350 ms no AirPlay e no Android ou 1,5 s no iPhone via USB. Clique novamente em **Forçar encerramento** para não esperar. Se o iPhone não reaparecer no Windows após uma parada forçada, reconecte o cabo.

## Diagnóstico

Na pasta `interface`, execute `..\.venv\Scripts\python.exe -m periferic.cli teclados`
para obter uma lista JSON de teclados. Cada consulta retorna uma amostra.
O campo `bateria_percent` aceita 0 a 100 ou `null` quando a leitura está indisponível.
Veja `fonte_bateria` e `avisos` para conferir a origem ou falhas de acesso.
O receptor e o cabo podem aparecer separadamente quando não há identidade comum.
O comando não grava perfis no teclado nem instala um driver do Windows.

Feche o app pela bandeja e outros configuradores. Conecte os receptores, mova os mouses para acordá-los e execute na raiz.

```powershell
Set-Location interface
..\.venv\Scripts\python.exe -m periferic.cli listar
..\.venv\Scripts\python.exe -m periferic.cli estado 25a7:fa7e
..\.venv\Scripts\python.exe -m periferic.cli estado 373b:11cb
..\.venv\Scripts\python.exe -m unittest discover -s tests -v
Set-Location ..
```

Uma lista vazia indica que a sessão não encontrou receptores cadastrados. Uma bateria desconhecida não significa 0%.
Compare os valores com o configurador de referência aberto separadamente.

## Escopo

- Redragon M719RGB-PRO 25a7:fa7e. Conexão, inicialização e bateria. As notificações de estágio e perfil são processadas apenas durante a consulta. Não há monitoramento contínuo do botão.
- ATK N9 PRO 373b:11cb. Consulta experimental de bateria e tensão.
- Compx 25a7:fa70. Atalho para o remapeamento do Windows.
- O Harkness abre sem administrador. Só partes do Exploder precisam dele, e o app pergunta ao entrar lá. A escolha fica em Configurações.
- A janela combina eventos USB com inventário a cada 5 segundos e leituras HID em segundo plano. O aparelho aberto na tela é lido com mais frequência. O alerta padrão é de 20% e pode ser ajustado em Configurações. A entrega pelo Windows depende das configurações de notificações.
- Ajustes opcionais somente no M719 via receptor 25a7:fa7e. A validação em hardware está pendente.
- A interface e o backend compartilham interface/contrato.py. Os testes usam transporte falso e os vetores de [docs/protocolo-m719-atk.md](docs/protocolo-m719-atk.md).

## Créditos

Harkness (anteriormente OpenPeriferic) é uma adaptação independente em Python de [OpenMouse](https://github.com/OpenMouse-Project/openmouse)
e [mouse-protocol](https://github.com/OpenMouse-Project/mouse-protocol), sob GNU AGPL-3.0.
Créditos originais de OpenMouse-Project preservados em LICENSE. O link de código ao final da licença identifica o projeto original.
O código desta adaptação está neste diretório. A fonte DM Sans mantém sua licença SIL OFL em interface/fonts.

## Novidades da 2.0.2

- **Atualização mais segura:** os atalhos abrem um iniciador fixo. A versão nova só substitui a anterior depois de provar que abre; se ela falhar, o app avisa e volta para a anterior.
- **Sem versões acumuladas:** depois da confirmação, as versões antigas são apagadas do PC. Configurações, perfis, macros e histórico não mudam.
- **Trocas de tela mais rápidas:** as páginas dos aparelhos ficam guardadas e usam uma só área 3D. Voltar ao mouse caiu de 0,65 a 0,8 s para 0,03 a 0,11 s no PC de teste, com aparelhos simulados.
- **3D em todo o app:** ícones e cartões dos mouses com modelo 3D usam uma imagem dele. Se o 3D não abrir, o app avisa e pergunta o que mostrar.
- **Vulkan com segunda chance:** uma queda isolada não desliga mais o Vulkan até a próxima troca do driver de vídeo.

## Novidades da 2.0.1

- **3D corrigido no app instalado:** a 2.0.0 saiu sem o leitor de arquivos GLB do Qt, e os mouses apareciam com uma forma genérica, sem as caixas numeradas. O teste do instalador agora abre todos os modelos.
- **Uma imagem por mouse, sem seletor:** quem tem modelo 3D mostra só o 3D; os demais mostram só o desenho 2D. Se a placa de vídeo não abrir o 3D, o 2D volta sozinho.
- **Fora do app:** a forma 3D genérica, a importação de arquivos GLB/glTF e o interruptor "Recursos de desenvolvimento (Beta)", que só servia para o 3D.

## Novidades da 2.0.0

- **Três versões de cada mouse:** 2D realista, 2D ilustrado e 3D, com um seletor no Resumo. Só aparece o que existe para o modelo.
- **3D de 22 mouses** da ATK, Attack Shark, Corsair, Logitech, Razer, Redragon e VXE, com caixas numeradas, botões que afundam, roda e zonas de luz. A forma é aproximada e não foi conferida em aparelhos reais.
- **30 desenhos 2D novos** e a logo da marca nos periféricos que a têm.
- **Biblioteca única:** o app usa a HarknessHIDLib do GitHub e baixa só os índices e os dados dos aparelhos conectados. **Atualizar biblioteca** busca a versão nova; **Restaurar biblioteca** volta para a anterior e fica nela até você atualizar de novo. Sem internet, vale a lista que vem com o app.
- **Itens de terceiros:** quando uma função depende de um programa, driver ou plugin que não é do Harkness, a tela mostra quais são, se já estão instalados e o link oficial.
- **Harkness Microphone (experimental):** limpa o ruído da voz e a entrega a outros programas. Precisa do driver gratuito usbip-win2, instalado à parte.
- **Armazenamento:** mostra o que ocupa o disco e os restos de programas removidos.
- **Administrador opcional**, pergunta ao fechar a janela, novos sons e motor gráfico Vulkan, com volta automática ao Direct3D 11.

## Visualização de mouse e bandeja de bateria (21/12/2026)

O 3D aparece sozinho no Resumo, na Iluminação e em Mapeamentos → Mouse, só para os mouses que têm modelo próprio.
Os demais usam o desenho 2D. Para o M719, as medidas e as zonas de luz são ilustrativas.

![Prévia do M719](docs/previa-m719.png)

![Seleção do botão lateral 04](docs/previa-lateral-m719.png)

A vista começa de cima. Clique em um número para revelar o botão correspondente.
Arrastar ou rolar a roda não altera a câmera. Os números do Invader Pro seguem o mapa do driver.
Efeitos virtuais não
são comandos de gravação. Os controles de hardware existentes continuam
limitados aos modos confirmados pelo driver.

Clique no ícone da bandeja para ver os periféricos e suas baterias. O menu de
contexto permite escolher o dispositivo principal, menor percentual, alternância,
ícones individuais ou ícone tradicional. A janela flutuante usa o mesmo inventário
da interface e não consulta HID novamente. Ausência de nível aparece como traço.

As novas leituras em periferic/drivers/familias.py são experimentais. Usam
VID/PID, uso HID, comprimento de relatório e validação de resposta. As fontes
foram consultadas em [BatteryHub](https://github.com/krisgfx9/Wireless-Device-Battery-Monitor/tree/2c90c5c0b35dce82df7c3b0258453d1f63767e13)
(GPL-3.0, licença em ui/fotos/database/BatteryHub.txt). Incluem BitMouse (ATK/VXE),
Telink (Darmoshark), CBMouse (AULA SC580), Compx/Kysona (VXE, Attack Shark e Redragon)
e AJAZZ AJ200P. No N9 Pro, a consulta serial verifica o enlace antes da bateria;
nenhum comando BitMouse/Compx é enviado ao headset na implementação Windows.
A consulta local de N9 Pro retornou acesso negado. Os leitores novos dependem
de validação física, e os modos de suspensão/desligamento nem sempre são
distinguíveis pelo receptor.

A base tem 46 fabricantes, 980 pares marca/modelo e 1.129 identificadores.
Os protocolos de terceiros e os resultados simulados não garantem compatibilidade
em todas as versões de hardware. Não foram adicionadas malhas exatas licenciadas
nem suporte nativo novo de gravação de efeitos. O carregamento QML foi testado,
mas renderização em diferentes GPUs e instalador Windows empacotado não foram
homologados.
