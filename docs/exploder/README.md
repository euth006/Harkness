# Modo Exploder

O seletor no topo da barra lateral alterna a pilha central do Qt. O painel é uma janela filha Win32 sob o controle do Qt, com um processo auxiliar privado em .NET 8 e WPF. O programa original não precisa estar instalado. A versão de desenvolvimento usa o componente em interface/runtime/exploder-v8. Se estiver ausente, o painel informa como compilar o componente.

## Páginas

| Grupo | Páginas |
| --- | --- |
| RESET EXPLODE | Visão geral, Sistema, Sensores, Placa de vídeo, Discos, Energia, Rede |
| RESET JOGOS | Biblioteca, FPS estimado, Gargalo, Overlay |
| RESET DESEMPENHO | Benchmark, Stress test, Overclock |
| RESET FERRAMENTAS | Otimização, Inicialização, Instalar apps, Drivers, Integração |
| RESET MAKER | Portas COM, Drivers seriais |

Visão geral permanece fixada acima dos grupos, como no painel de origem. Os resultados de FPS estimado dependem do serviço externo. O overlay usa o monitoramento da versão original e pode não funcionar em todas as sessões. O histórico de benchmarks e os perfis do ambiente ficam separados das configurações do ResetExplode, em %APPDATA%\OpenPeriferic\Exploder.

Em **Energia**, a opção **Restaurar anterior** vale para a última troca feita nesta sessão. Em **Drivers**, o backup fica em Documentos\OpenPeriferic-Drivers. **Restaurar pacote .inf** abre um seletor para escolher um pacote do backup. Após confirmação, o PnPUtil solicita elevação e deixa a seleção de compatibilidade e prioridade a cargo do Windows. Adicionar o pacote ao repositório de drivers não garante que ele se tornará o driver ativo.

## Como compilar

Com Python e o SDK .NET 8 x64 no Windows, execute na raiz do projeto

```powershell
python tools/preparar_exploder.py
```

Para usar a pasta local, acrescente --origem seguido do caminho da pasta que contém ResetExplode.csproj. O preparo confere os arquivos individualmente com [origem.json](origem.json). A revisão [d5df989](https://github.com/GustavoReset/ResetExplode/tree/d5df989fac07141c17aaa3262bddab2ac196cd29) coincide com os 124 arquivos inventariados. A compilação precisa das dependências NuGet. Depois de compilado, o painel não requer SDK nem download de código na abertura.

O código dos módulos vem da revisão fixada, organizado nos arquivos C# e XAML originais. O adaptador nativo está em native/Exploder. O script em tools integra a navegação, as confirmações, os gráficos, as mensagens RGB e o gerenciamento de sessão. O PyInstaller recebe o diretório nativo completo após compilar a interface. O Inno Setup empacota esse diretório recursivamente. Os binários gerados não devem ser adicionados ao Git.

A licença MIT de Gustavo (GustavoReset) acompanha o componente. Os pacotes seriais possuem condições próprias, descritas em Drivers.md. A DLL opcional da Corsair não é distribuída pelo projeto. Verifique os direitos de redistribuição dos pacotes de terceiros antes de distribuir a compilação.

## Validação

A [matriz de controles](matriz.csv) é um inventário estático com arquivos, linhas e eventos. Inclui seletores, controles dinâmicos, métodos e dependências. Uma linha de evento pode corresponder a vários estados do painel. Para regenerar os dados, execute python tools/inventario_exploder.py seguido do caminho da origem. Só atualize os hashes após revisar a nova revisão.

O teste --verify do módulo percorre as 21 páginas em modo de verificação sem iniciar operações nos dispositivos. O aplicativo empacotado aceita --simulado --testar-exploder para testar a janela filha, a quantidade de páginas e o retorno ao ambiente anterior. A compilação de desenvolvimento passou por esses testes e pela coleta local de sensores. A validação em Windows recém-instalado continua pendente.

O controle de limites de GPU segue o NVML original. Em GPUs AMD, os sensores disponíveis são usados para leitura. Não há gravação de limites AMD. O ambiente inicia com as permissões do usuário. Ações que exigem administrador podem depender da reabertura com privilégios. Os controladores de iluminação só devem ser conectados por iniciativa do usuário. Enquanto o Exploder sincroniza LEDs, a configuração RGB direta de periféricos fica bloqueada.

Ainda exigem validação em hardware os resultados comparativos de benchmark, a proteção térmica sob carga, os perfis de jogo, o overlay em jogos protegidos, a sincronização com controladores físicos e as operações de gravação e restauração de drivers, inicialização, portas e limites de GPU. Não há garantia de que toda alteração ofereça reversão automática.
