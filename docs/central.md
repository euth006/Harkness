# OpenPeriferic no Windows

## Espelhamento

A preparação da cópia de desenvolvimento usa `python tools/preparar_mobile.py` na raiz. O script baixa o [scrcpy para Windows x64](https://github.com/Genymobile/scrcpy/releases/tag/v5.1), verifica o SHA-256 e extrai o pacote em `interface/runtime/scrcpy`. O fluxo de empacotamento faz essa etapa automaticamente. A captura Android usa a janela do scrcpy com controle remoto desativado.

1. Autorize a depuração USB no Android ou ative a depuração sem fio na rede local.
2. Para parear, use o IP e a porta da opção de pareamento com código. Clique em **Parear** e insira o código. Em seguida, informe a porta de conexão do Android, que pode ser diferente, e clique em **Conectar por Wi-Fi**.
3. Selecione o aparelho, um perfil e **Iniciar espelhamento**. No OBS ou TikTok LIVE Studio, capture a janela **OpenPeriferic • Captura**. O mixer do Windows controla o áudio.
4. Para encerrar, use **Parar espelhamento**. Desative a depuração no celular quando terminar, se preferir.

As resoluções são limites do lado maior de 1280, 1920 e 2560 pixels. A orientação e a proporção são do aparelho. A taxa de quadros real depende do conteúdo. O perfil Gamer usa buffer de vídeo zero, o que não implica latência zero. A reconexão espera o mesmo identificador ADB após perda da conexão. Redes que alteram endereço ou porta podem exigir nova conexão.

### Compatibilidade dos componentes

| Componente | Uso no Windows |
| --- | --- |
| [scrcpy](https://github.com/Genymobile/scrcpy) | Janela de vídeo, rotação, áudio quando oferecido pelo Android, FPS, H.264 e H.265. A decodificação por GPU usa D3D11VA quando suportado. |
| [ADB](https://developer.android.com/tools/adb) | Detecção e pareamento autorizado. O servidor ADB é compartilhado com outras ferramentas. |
| [UxPlay](https://github.com/FDH2/UxPlay) | Integração opcional para AirPlay na rede local. Requer uxplay.exe no PATH, GStreamer e descoberta mDNS adequada à compilação. Selecione OpenPeriferic no iPhone ou iPad e use o PIN exibido no painel. A janela é a do receptor. |
| [libimobiledevice](https://github.com/libimobiledevice/libimobiledevice) | Comunicação e identificação de aparelhos Apple. Não foi confirmado um caminho de vídeo USB em tempo real para Windows. |
| [FFmpeg](https://ffmpeg.org/) | As bibliotecas do pacote scrcpy realizam a decodificação. Não há segundo processo de transcodificação. |
| [GStreamer](https://gstreamer.freedesktop.org/documentation/installing/on-windows.html) | Utilizado pelo receptor AirPlay opcional. Não é exigido para Android. |

### iPhone e iPad

O adaptador local usa a API 18 do [Mirract 1.8.5](https://github.com/RayrenSX/iPhoneMirror/tree/v1.8.5), de RayrenSX, sob GPLv3. Os componentes instalados pelo usuário são usados localmente. A integração requer Windows x64, .NET Framework 4 e a instalação padrão do iPhoneMirror. O processo de captura é compilado em pasta temporária. Nenhum driver é instalado pelo OpenPeriferic.

Feche o Mirract, inclusive na bandeja. Em **Espelhamento → iPhone • USB**, conecte um único aparelho desbloqueado, autorize o computador e clique em **Verificar USB**. A autorização Apple e o acesso ao filtro de captura são verificações separadas. A consulta não reinstala drivers.

**USB • Demo** mantém o modo de captura anterior. **USB • AirPlay** usa o protocolo alternativo pelo cabo. Em **Limite local • FPS**, escolha até 120 no USB. O limite controla a renderização e não força a taxa de origem. A barra inferior mostra os dados da sessão, incluindo a latência local informada pelo componente.

Para **iPhone • AirPlay** sem fio, use a mesma rede privada, inicie o receptor e selecione o nome configurado em Espelhar a Tela. O UxPlay é uma alternativa quando o componente local não está instalado. Nesse caso, use a janela do próprio receptor e o PIN exibido.

Com o adaptador do Mirract, **Janela para OBS** abre a captura separada ao iniciar. **Janela** também permite abri-la depois. F11 alterna tela cheia. Esc sai da tela cheia ou encerra a sessão em modo janela. **Salvar PNG** grava o quadro original na pasta Imagens. Ao parar, aguarde a liberação do USB antes de reiniciar. O Windows pode solicitar confirmação para reconectar o aparelho.

Não há driver de câmera virtual nem medição de latência ponta a ponta. A interface não remove proteções de conteúdo.

## Atualizações

O fluxo manual de publicação permite escolher **estavel** ou **beta**. Pushes na main mantêm o canal Beta. As tags são vX.Y.Z para o estável e vX.Y.Z-beta para o Beta. O instalador tem o mesmo AppId para os dois canais. O canal escolhido define a próxima consulta. A identificação instalada só muda depois da instalação. O retorno ao estável pode oferecer uma versão de número inferior.

A primeira consulta ocorre em segundo plano nas edições distribuídas. A versão Preview mantém consulta manual. O histórico vem das notas das versões consultadas no GitHub. A ausência de uma publicação estável não é preenchida com uma Beta.

## ResetExplode

O painel usa psutil, contadores do Windows e consultas locais do PowerShell. GPU representa o motor mais ocupado. A memória dedicada é somada entre adaptadores. Leituras térmicas adicionais dependem de sensores WMI já disponíveis. O relatório JSON contém as últimas 300 amostras e as consultas realizadas. Revise-o antes de compartilhar.

O teste rápido mede uma tarefa de CPU em Python, cópias em RAM e uma pequena leitura de módulos com cache. Não mede estabilidade nem a velocidade física do SSD. O diagnóstico de memória e as ferramentas administrativas abrem os painéis nativos após confirmação. Não há alteração automática de drivers, energia ou inicialização. Os testes Direct3D, estresse, FPS de jogos, frametime e biblioteca de jogos do projeto C# ainda não foram portados.

## Áudio

O vínculo de entrada e saída usa o identificador físico do Windows quando disponível e inequívoco. O processamento de voz é local. A amostra de cinco segundos fica na memória. O botão de saída padrão abre as configurações do Windows. A opção de silêncio para gravações considera o programa de captura aberto, mesmo se estiver ocioso.
