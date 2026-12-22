# Harkness — auditoria de compatibilidade de 20/12/2026

## Resultado e alcance

A implementação funciona no espaço do usuário do Windows. O Harkness usa os drivers nativos e módulos próprios, sem instalar um filtro de teclado, alterar firmware ou exigir o OpenMouse Bridge para as novas consultas. Não foi publicado instalador nem criada uma distribuição remota. A revisão combinou análise sintática dos arquivos Python do projeto com inspeção dirigida de inventário, transporte, comunicação, interface, cache, perfis e atualizações. Não houve revisão manual linha a linha de dependências externas ou certificação de hardware.

A base local v1 tem 35 marcas, 936 pares distintos de marca e modelo e 1.071 chaves VID/PID. Há 516 identificadores de teclado, 462 de mouse, 46 de headset, 43 de controle e 4 de microfone. Uma família pode cobrir variantes. Um modelo pode ter vários IDs. As 28 ilustrações SVG do Piper estão associadas a 40 registros. São ilustrações licenciadas, não fotos oficiais. Sem correspondência segura, o aplicativo pode recorrer ao ícone genérico. Imagens pessoais e o mecanismo legado de imagens externas continuam disponíveis.

Marcas presentes em pelo menos um registro — 8BitDo, ASUS, ATK, Apple, Attack Shark, Cooler Master, Corsair, Dell, Drop, Etekcity, FIFINE, Feker, G.Skill, Glorious, HP, HyperX, KBDfans, Keychron, Kingston, Lenovo, Logitech, MCHOSE, Mars Gaming, Meletrix, Microsoft, Mode, Nubwo, Rapoo, Razer, Redragon, Roccat, Sennheiser, Sony, SteelSeries e Wuque Studio.

## O que mudou

- **Identificação** — a seleção cruza VID/PID, categoria HID, nome, interfaces do Windows e cadastro. O diagnóstico mostra origem da classificação, confiança, divergências e driver escolhido. Há tratamento de microfone, categoria desconhecida e bloqueios para conflitos de categoria e transporte. Um receptor USB pode representar um dispositivo sem fio. A conexão pode continuar desconhecida.
- **Identidade** — o agrupamento considera contêineres e caminhos. A chave de perfil pode acompanhar mudanças de PID na sessão se fabricante, categoria, nome e série forem estáveis e únicos. Em caso de série repetida simultaneamente, o app mantém perfis separados. Trocas sem identidade compartilhada, nomes diferentes ou reinícios podem exigir associação manual futura.
- **Atualização de estado** — a rota participa da invalidação de leituras antigas. As leituras usam travas por grupos de dispositivos para reduzir bloqueios entre aparelhos. Não foi feita medição de latência em carga.
- **Bateria** — o fluxo comum consulta propriedades do Windows, campos HID e serviço de bateria BLE GATT quando disponível. Ausência de resposta continua como valor nulo. O alerta de nível baixo agora admite carga desconhecida com porcentagem válida. O M719 não é dado como carregando só por estar no cabo.
- **Logitech** — consulta experimental HID++ 2.0 direta para recursos 0x1004 e 0x1000. Exige interface compatível, evita receptores compartilhados e verifica se há porcentagem disponível. Os ajustes G102/G203 e a iluminação X68 HE têm restrições de rota USB.
- **Headsets** — consultas experimentais de bateria para SteelSeries Arctis 7 e 2019, HyperX Cloud II Wireless e FIFINE HT6. Conferem identificador, nome, interface e caminho antes da consulta. Os pacotes de consulta não gravam configurações. As respostas simuladas cobrem percentual, tensão quando disponível, desligamento e falhas. As revisões de firmware podem divergir.
- **Interface** — em Mapeamentos → Biblioteca de drivers, pesquise por nome, marca, ID ou categoria. A visão geral e o diagnóstico separam cadastro, suporte e dados lidos. Foram limitados controles RGB sem suporte e atalhos específicos de outros teclados. O catálogo de referência do OpenMouse permanece separado da capacidade detectada localmente.
- **Níveis** — desconhecida para tipo indefinido, genérica para identificação básica, parcial para capacidades detectadas, experimental para integrações ainda não homologadas ou conflitos e incompatível para rejeição explícita do protocolo. Nenhum modelo recebeu o selo de compatibilidade completa.

## Fontes e licenças

O gerador fixa revisões de usbids/usbids, ckb-next/ckb-next, libratbag/libratbag, libratbag/piper, the-via/keyboards, openrazer/openrazer e Sapd/HeadsetControl. Os links com commits estão em fontes no JSON. Os textos de licença acompanham os ativos. Foram consultados identificadores, descrições, matrizes, ilustrações e implementações de referência. O gerador evita candidatos conflitantes. Campos vazios indicam falta de evidência. O método listado para bateria representa uma tentativa possível.

Na revisão dirigida também foram examinados OpenRGB (detecção Logitech), Solaar (HID++), QMK (VIA), HIDAPI e HidSharp (transporte), OpenLinkHub (inventário), DualSenseY-v2 (controle) e Aiacos/ajazz-control-center (variantes e VIA). Consultar essas fontes não adiciona todos os protocolos ao aplicativo. Não foram importadas fotos de lojas. Antes de distribuir, revisar licenças dos ativos legados, avisos de atribuição e obrigações de disponibilização de fontes de cada componente.

## Atualização independente

Em Atualização, use a opção da biblioteca para verificar pacotes ou voltar à versão anterior. A base embarcada funciona offline. O fluxo consulta releases estáveis do repositório configurado no aplicativo, com tag db-vN e um ativo dispositivos_db.json. Compara versão, endereço esperado, tamanho e SHA-256 informado pela API do GitHub, valida o formato e substitui o arquivo local de forma atômica. Há cópia anterior e recuperação local em %LOCALAPPDATA%\OpenPeriferic\DeviceDB. O hash comprova integridade em relação ao arquivo publicado na mesma origem. Não há assinatura independente do mantenedor.

O pacote permite atualizar dados, descrições de protocolos, matrizes, layouts e imagens PNG incorporadas. Um novo comando proprietário requer código revisado e atualização do aplicativo. A base está no projeto atual. Para publicar uma v2 futuramente, revisar e incrementar a versão do JSON, publicar o ativo na tag db-v2 e testar atualização e reversão numa instalação limpa. Não houve publicação nem teste de uma release real. Para regenerar a base inicial na raiz, execute `.venv\Scripts\python.exe tools\gerar_base.py cache-fontes` usando uma pasta de cache de sua escolha. O gerador reescreve a v1.

## Verificação

- **Automação** — 141 testes passaram em 27,31 segundos com Qt em modo offscreen. Para repetir, dentro de interface, defina `$env:QT_QPA_PLATFORM='offscreen'` e execute `..\.venv\Scripts\python.exe -m unittest discover -s tests`.
- **Simulação** — foram cobertos HID++, BLE, três famílias de headset, respostas truncadas e inválidas, caminhos ambíguos, conflito Bluetooth com driver USB, preservação e isolamento de perfis, interfaces duplicadas e privacidade do diagnóstico. A API de releases foi simulada. Os testes de integridade, gravação local, restauração e corrupção usaram arquivos temporários reais. O Qt carregou as ilustrações da base.
- **Inventário físico** — o comando `..\.venv\Scripts\python.exe -m periferic.cli diagnostico` dentro de interface identificou Redragon M719RGB-PRO (25a7:fa7e), ATK N9 PRO (373b:11cb) e receptor Compx (25a7:fa70). O inventário não comprova qual aparelho está ativo atrás do receptor. O acesso direto nesta sessão foi limitado. Nenhum novo protocolo teve bateria ou escrita validada fisicamente. Não houve desmontagem ou alteração do teclado.

## Arquivos alterados ou adicionados

- Na raiz — README.md (seção de compatibilidade), tools/gerar_base.py e este relatório.
- Em interface — contrato.py.
- Em interface/periferic — backend.py, base.py, cli.py, conexoes.py, diagnostico.py, dispositivos.py, dispositivos_db.json, hid_io.py e inventario.py.
- Em interface/periferic/drivers — __init__.py, headsets.py, logitech_bateria.py, logitech_g203.py, redragon_m719.py, teclado.py e universal.py.
- Em interface/ui — ajustes_mouse.py, atualizacao.py, diagnostico.py, digitacao.py, imagens.py, inicio.py, janela.py, mapeamentos.py, monitor.py, teclado.py e fotos/database/ (28 SVG e 7 textos de licença).
- Em interface/tests — test_carga.py, test_database.py e test_universal.py.

## Pendências e próximos testes

1. Validar cada variante física com aplicativo oficial fechado e aberto. Comparar percentual, estado de carga, suspensão, reconexão, mudança de transporte, duas unidades iguais e leituras concorrentes. Confirmar a aplicação de ajustes por releitura antes de promover um driver.
2. Ampliar cobertura brasileira e de fabricantes OEM usando descritores e revisões confirmados. Priorizar associações persistentes entre transportes, receptores com múltiplos dispositivos e imagens licenciadas ausentes.
3. Continuam dependentes do modelo e sem cobertura universal a gravação interna de teclas e macros, perfis, RGB, DPI, polling, debounce, LOD, Rapid Trigger, layouts físicos completos ABNT2/ANSI/ISO, equalização, balanço, ganho, supressão de ruído, zonas mortas, vibração e iluminação de controles. Os recursos locais do Windows não garantem persistência na memória do aparelho. Não há estimativa de carga confiável para todo periférico.
4. Validar a distribuição empacotada em Windows limpo, assinar os pacotes separadamente, verificar a recuperação após interrupção de rede e acompanhar consumo de CPU, memória e tempo de resposta com muitos periféricos.

