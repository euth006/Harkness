# Assinatura da Beta para Windows

## Candidatura

Confira os [requisitos da Fundação](https://signpath.org/terms) e preencha a [solicitação](https://signpath.org/apply.html) com um contato real do mantenedor. Informe o [repositório](https://github.com/euth006/Harkness), a licença AGPL-3.0 e as [versões distribuídas](https://github.com/euth006/Harkness/releases). Descreva apenas o uso e a reputação comprováveis do projeto.

> Harkness is an open-source Windows desktop application for managing peripherals. It provides device detection, battery monitoring, input remapping and lighting controls on supported hardware. GitHub Actions builds the Python application with PyInstaller and packages it with Inno Setup. We request signing for OpenPeriferic.exe and OpenPeriferic-Setup.exe.

## Ativação após aprovação

1. Ative MFA no GitHub e no SignPath. Na política pública do README, identifique os autores, revisores e aprovadores com links para seus perfis. Após a aprovação, inclua o crédito “Free code signing provided by [SignPath.io](https://about.signpath.io), certificate by [SignPath Foundation](https://signpath.org)”.
2. Vincule o repositório no SignPath e restrinja a política de produção à branch main e ao fluxo de publicação, com aprovação manual. Configure dois arquivos ZIP do GitHub Actions, cada um contendo apenas o executável correspondente na raiz. Preserve o nome na saída. Não assine os binários de terceiros.
3. Em GitHub → Settings → Secrets and variables → Actions, salve o token de envio como segredo SIGNPATH_API_TOKEN. Nunca o coloque no código ou em mensagens.
4. Em Variables, cadastre SIGNPATH_ORGANIZATION_ID, SIGNPATH_PROJECT_SLUG, SIGNPATH_POLICY_SLUG e os identificadores SIGNPATH_APP_CONFIG e SIGNPATH_SETUP_CONFIG. Defina SIGNPATH_PUBLISHER com o nome simples exato do titular confirmado pela Fundação e, por último, SIGNPATH_ENABLED como true.
5. Execute o fluxo em main apenas quando quiser publicar uma Beta. Revise o commit e aprove primeiro o aplicativo e depois o instalador, em até uma hora por pedido. Se alguma validação falhar, a publicação será interrompida. O teste em Windows também compara o hash do executável instalado ao do aplicativo assinado.
6. O instalador também leva o iniciador, Harkness.exe. Antes de ativar, inclua a assinatura dele no fluxo: com SIGNPATH_ENABLED ativo, o teste de instalação para a publicação se ele estiver sem assinatura.

Enquanto SIGNPATH_ENABLED e SIGNPATH_PUBLISHER estiverem ausentes, o fluxo existente continua publicando Betas sem assinatura. A ativação não modifica versões já distribuídas.
