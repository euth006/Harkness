# OpenPeriferic

Aplicativo para Windows que identifica periféricos e permite consultar bateria, remapear botões e ajustar sensibilidade e iluminação em modelos compatíveis. Para desinstalar a Beta, procure OpenPeriferic em Configurações → Aplicativos → Aplicativos instalados.

## Compatibilidade multimarcas no Windows

O OpenPeriferic usa os drivers HID do Windows. Teclados, mouses e headsets com interface HID podem informar a bateria por Bluetooth LE, pela propriedade de bateria do Windows ou pelos campos HID de carga. As consultas funcionam sem o OpenMouse Bridge. Na tela Dispositivos, abra o menu do cartão e escolha **Identificação** para conferir a fonte da leitura.

O reconhecimento combina o identificador do fabricante com o nome da família para distinguir, por exemplo, um teclado Razer BlackWidow de um mouse Razer Basilisk e um headset SteelSeries Arctis de um mouse SteelSeries Aerox. O nome reconhecido não habilita gravações. DPI, iluminação e gravação na memória interna dependem de integração específica. O remapeamento por software atua na sessão do Windows.

Em Logitech conectados diretamente, sem porcentagem disponível pelas consultas padrão, o app também tenta HID++ 2.0 em uma interface longa compatível. Os recursos de bateria 0x1004 e 0x1000 são experimentais. A consulta não percorre os dispositivos emparelhados em receptores compartilhados.

Para obter uma amostra JSON dos periféricos a partir da raiz do projeto, execute no PowerShell

```powershell
Set-Location interface
..\.venv\Scripts\python.exe -m periferic.cli baterias
Set-Location ..
```

O valor `null` em `bateria_percent` indica leitura indisponível. A presença do receptor não confirma que o periférico está ligado.

## Code signing policy

A Beta 1.0.7 foi distribuída sem assinatura. A integração com a SignPath Foundation está em preparação. Quando ativada, cada publicação exigirá aprovação humana no SignPath para o aplicativo e para o instalador. O fluxo verificará a assinatura Authenticode, o titular e o carimbo de tempo de ambos. [Configuração para mantenedores](interface/ASSINATURA.md).

### Privacidade

A Beta consulta o GitHub para verificar versões e baixar atualizações confirmadas pelo usuário. O aplicativo pode solicitar imagens de dispositivos a img.openmouse.app pelo nome do arquivo. A preparação das dependências pode baixar o protocolo do registro npm. Esses serviços recebem o endereço IP e os dados da requisição. Consulte as políticas do [GitHub](https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement) e do [npm](https://docs.npmjs.com/policies/privacy).

## Edições para Windows

- **Preview** é a edição local iniciada pelo VS Code com `python main.py`.
- **Beta** é a edição executável do [GitHub Releases](https://github.com/euth006/OpenPeriferic/releases). Abra a pré-versão mais recente e baixe OpenPeriferic-Setup.exe em Assets. Os arquivos Source code contêm o projeto Python.

A instalação é por usuário. O assistente cria atalhos na área de trabalho e no menu Iniciar. A instalação não altera o projeto do VS Code.

## Atualizações para Windows

As versões Estável e Beta verificam atualizações ao abrir e a cada 30 minutos. O aviso fica salvo por canal e versão. Consulte manualmente para recuperar uma oferta adiada. O programa Beta de distribuição é independente dos recursos em desenvolvimento nas configurações. A Preview e o modo simulado mantêm a verificação manual. Para a primeira instalação, baixe OpenPeriferic-Setup.exe em Releases. Para atualizar, clique em **Atualizações** acima de **Novidades** e confirme **Instalar atualização**. O painel mostra o download, a verificação SHA-256 e a instalação. Ao concluir, escolha **Reiniciar agora** ou **Mais tarde**. O atalho do menu Iniciar aponta para a nova versão. As versões anteriores permanecem em pastas separadas. A execução pelo código-fonte instala o aplicativo separadamente e não substitui o projeto.

## Publicação pelo mantenedor

Execute Publicar.cmd na raiz do projeto e autorize o Git para Windows caso solicitado. O script envia os arquivos do projeto para https://github.com/euth006/OpenPeriferic na branch main. Revise as alterações antes de executar. Para publicar novamente, execute o mesmo arquivo ou faça push na main. Para automatizar os envios, abra **PublicarAuto.cmd** na cópia local de desenvolvimento e mantenha a janela aberta. O monitor inclui mudanças pendentes, espera 60 segundos sem alterações e roda os testes antes do envio público. Ctrl+C encerra o monitor. Evite executar os dois scripts ao mesmo tempo. Arquivos novos em interface só entram automaticamente se forem Python ou MJS. Para novos recursos gráficos, use o fluxo manual. Se os testes falharem, a próxima alteração dispara outra tentativa.

O fluxo em .github/workflows/publicar.yml testa o projeto, gera o instalador Windows x64 e valida a instalação e publica uma pré-versão v1.0.N-beta conforme o número da execução. A cópia de desenvolvimento usa versão 0.0.0 e consulta o repositório euth006/OpenPeriferic. Os instaladores recebem esses dados na compilação.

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

No M719, se o driver ler os botões, **Aplicar no mouse** pede confirmação antes de gravar
uma ação na memória. O aplicativo relê o botão e confere a resposta. Restaurar o perfil
do Windows não desfaz alterações físicas. Para desfazer uma gravação, reaplique a ação original.

Em **Mapeamentos → Biblioteca de drivers**, escolha Modelos, Fabricantes, Base local de
identificadores ou Referências OpenMouse. A busca funciona offline por modelo, marca,
categoria, VID/PID, protocolo, conexão e driver. Selecione um cartão para abrir os
detalhes. Quando há vários IDs, use o seletor para conferir os dados da variante.

O total de compatíveis considera os modelos com pelo menos uma definição completa
ou parcial. Modelos genéricos e experimentais ficam fora dessa soma. O total de drivers
conta os módulos distintos citados na base, incluindo o universal. A data representa
a definição mais recente. As referências OpenMouse têm status próprio e não entram
nas estatísticas. O estado atual depende da identificação pelo Windows.

O catálogo conta imagens únicas pelo SHA-256. As ilustrações Piper e os esquemas
do layout padrão VIA têm origem e licença indicadas na ficha. Os esquemas em cores
neutras representam a disposição das teclas. Os ícones de categoria e as iniciais das
marcas são alternativas visuais quando não há arte redistribuível. O gerador
`tools/gerar_base.py` usa `tools/layout_via.py` e ignora geometrias não suportadas.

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

A barra de navegação preserva o símbolo do OpenPeriferic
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
Esta reconstrução usa a interface Emerald existente. O protótipo antigo e seus drivers estão arquivados em OpenPeriferic-Emerald.zip.

## Abrir no VS Code

Abra a pasta OpenPeriferic fora do OneDrive. No terminal PowerShell, na raiz do projeto, execute um comando por vez.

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
- A janela combina eventos USB com inventário a cada 5 segundos e leituras HID em segundo plano. O alerta padrão é de 20% e pode ser ajustado em Configurações. A entrega pelo Windows depende das configurações de notificações.
- Ajustes opcionais somente no M719 via receptor 25a7:fa7e. A validação em hardware está pendente.
- A interface e o backend compartilham interface/contrato.py. Os testes usam transporte falso e os vetores do briefing local.

## Créditos

OpenPeriferic é uma adaptação independente em Python de [OpenMouse](https://github.com/OpenMouse-Project/openmouse)
e [mouse-protocol](https://github.com/OpenMouse-Project/mouse-protocol), sob GNU AGPL-3.0.
Créditos originais de OpenMouse-Project preservados em LICENSE. O link de código ao final da licença identifica o projeto original.
O código desta adaptação está neste diretório. A fonte DM Sans mantém sua licença SIL OFL em interface/fonts.

## Visualização de mouse e bandeja de bateria (21/12/2026)

Em **Configurações → Comportamento**, ative **Recursos de desenvolvimento (Beta)**.
Por padrão, somente a vista 2D está disponível. Em Mapeamentos → Mouse ou na página de desempenho/iluminação, escolha
**Visualização 3D (Beta)**. O Qt Quick 3D abre a prévia ao exibir o painel. Para o M719, a forma e a disposição
dos botões foram aproximadas a partir da foto da versão branca e do mapa de botões
do projeto. As medidas e as zonas de luz são ilustrativas. Use **Voltar ao 2D**
para selecionar o esquema plano.

![Prévia do M719](docs/previa-m719.png)

![Seleção do botão lateral 04](docs/previa-lateral-m719.png)

A vista começa de cima. Clique em um número para revelar o botão correspondente.
Arrastar ou rolar a roda não altera a câmera. O seletor GLB/glTF abre arquivos locais e não atribui âncoras
ou regiões RGB a geometrias importadas. O diagrama 2D permanece disponível.
Os números do Invader Pro seguem o mapa do driver. Outros modelos usam uma
disposição genérica das teclas entregues pelo Windows. Efeitos virtuais não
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

A base passou para 39 fabricantes, 950 pares marca/modelo e 1.094 identificadores.
Os protocolos de terceiros e os resultados simulados não garantem compatibilidade
em todas as versões de hardware. Não foram adicionadas malhas exatas licenciadas
nem suporte nativo novo de gravação de efeitos. O carregamento QML foi testado,
mas renderização em diferentes GPUs e instalador Windows empacotado não foram
homologados.
