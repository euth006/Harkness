"""Ajuda contextual das opções do OpenPeriferic."""
from PySide6.QtCore import QObject, QEvent
from PySide6.QtWidgets import QApplication, QAbstractButton, QToolTip, QComboBox, QSlider, QLineEdit, QToolButton

PREFERENCIAS = {
    "categorizar": "Agrupa os dispositivos por tipo na barra lateral. Clique no título de um grupo para recolhê-lo.",
    "animacoes": "Suaviza transições e destaques da interface. Desative para reduzir o movimento.",
    "sons": "Toca um aviso sonoro nos eventos configurados abaixo, como conexão e bateria baixa.",
    "avancados": "Abre os detalhes de diagnóstico expandidos para consultar leituras, comandos e dados brutos.",
    "experimentais": "Mostra ajustes em teste para controles compatíveis, como a resistência dos gatilhos do DualSense via USB.",
    "desenvolvimento": "Libera a prévia 3D do mouse e os arquivos GLB/glTF. Desative para voltar ao 2D sem alterar o mouse.",
}

DICAS = {
    "Somente identificação": "O dispositivo foi detectado, mas não há ajustes disponíveis para ele.",
    "Exportar JSON": "Salva os dados de diagnóstico em um arquivo JSON local.",
    "+ Adicionar dispositivo": "Procura periféricos conectados ao computador.",
    "Abrir dispositivo": "Abre o painel de informações e ajustes deste periférico.",
    "Remapear teclas": "Abra o teclado virtual e escolha a tecla que deseja alterar.",
    "Mapear botões": "Abra o perfil de botões deste mouse.",
    "Ver identificação": "Consulte o fabricante, o modelo e os identificadores do dispositivo.",
    "Procurar controles": "Procura controles conectados ao computador.",
    "Testar controle": "Verifique as entradas e os eixos do controle.",
    "•••": "Abre o menu de identificação, visão geral e atualização de dispositivos.",
    "‹": "Mostra os periféricos anteriores.",
    "›": "Mostra os próximos periféricos.",
    "Desligado": "Desliga a iluminação da zona selecionada.",
    "Estático": "Mantém a cor selecionada acesa de forma contínua.",
    "Neon": "Alterna as cores da iluminação automaticamente.",
    "Respiração simples": "Aumenta e reduz o brilho da cor selecionada em ciclos.",
    "Dispositivos": "Mostra os periféricos detectados, o estado da conexão e a bateria disponível.",
    "Mapeamentos": "Configure teclas e botões ou consulte a biblioteca de drivers.",
    "Teste de hardware": "Teste as entradas e consulte as leituras disponíveis dos dispositivos.",
    "Jogos": "Salve volumes por jogo e aplique o perfil desejado à saída de áudio.",
    "Teclado": "Abra o teclado virtual e configure atalhos e remapeamentos do Windows.",
    "Mouse": "Escolha um botão do mouse para consultar ou alterar sua função.",
    "Volume e microfone": "Escolha a saída de áudio, teste o microfone e ajuste a voz.",
    "Jogos e apps": "Salve volumes por jogo e aplique o perfil desejado à saída de áudio.",
    "Compatibilidade": "Consulte quais modelos o Harkness lê e ajusta, mesmo sem conectar o dispositivo.",
    "Volume": "Escolha uma saída de áudio do Windows e ajuste ou silencie o volume.",
    "Controles": "Teste botões e analógicos e configure os recursos disponíveis do controle.",
    "Configurações": "Ajuste aparência, comportamento, avisos de bateria e notificações.",
    "Atualizações": "Procura novas versões do aplicativo e permite atualizar a biblioteca de dispositivos.",
    "Novidades": "Exibe as mudanças e os recursos recentes do aplicativo.",
    "Ajuda": "Exibe orientações sobre conexão e uso dos periféricos.",
    "Visão geral": "Consulte os principais dados e o estado atual do periférico.",
    "Identificação": "Consulte os identificadores usados para reconhecer o dispositivo.",
    "Desempenho": "Ajuste a sensibilidade do sensor, os estágios de DPI e a frequência de reporte disponíveis.",
    "Botões": "Consulte as funções dos botões e os remapeamentos disponíveis.",
    "Iluminação": "Escolha cor, efeito e brilho nas zonas disponíveis do dispositivo.",
    "Avançado": "Consulte informações técnicas, diagnósticos e ajustes adicionais.",
    "Bateria": "Veja a carga disponível, o histórico de leituras e o aviso de bateria baixa.",
    "Áudio": "Ajuste a saída de som do Windows.",
    "Microfone": "Selecione a entrada e teste sua voz localmente.",
    "Equalizador": "Ajuste graves, agudos e processamento de voz no teste local.",
    "Escolher WAV": "Use um arquivo de áudio WAV local para o evento selecionado.",
    "Padrão": "Remove o WAV personalizado deste evento e volta ao som padrão do evento.",
    "Ouvir": "Reproduz uma amostra do som do evento selecionado.",
    "Espelhamento": "Transmita a tela do celular para uma janela de captura.",

    "Ativar sons de conexão": "Toca um som ascendente quando um dispositivo aparece ou muda de conexão.",
    "Ativar sons de desconexão": "Toca um som descendente quando um dispositivo é removido.",
    "Silenciar sons com OBS, Streamlabs ou TikTok LIVE Studio abertos": "Silencia os efeitos durante toda a execução desses programas, inclusive antes de iniciar a gravação.",
    "Permitir notificações": "Ativa os avisos do aplicativo na área de notificações do Windows.",
    "Avisar ao iniciar e concluir o carregamento": "Notifica quando o dispositivo informa o início da carga ou a carga completa.",
    "Avisar ao conectar": "Mostra um aviso quando um periférico é conectado.",
    "Avisar ao desconectar": "Mostra um aviso quando o aplicativo detecta uma desconexão.",
    "Silenciar no Modo Gamer ou em tela cheia": "Suspende os avisos enquanto o Modo Gamer estiver ativo ou houver um aplicativo em tela cheia.",
    "Silenciar dispositivo": "Suspende os avisos apenas para o periférico selecionado.",
    "Consultar serviço local": "Consulta o limite de bateria de uma instalação anterior sem aplicar o valor.",
    "Usar limite": "Substitui o limite de bateria baixa pelo valor consultado no serviço local.",
    "Copiar chave": "Copia a configuração confirmada do mouse para compartilhar com outro usuário do mesmo modelo.",
    "Visualizar alterações": "Compara a chave de perfil com a configuração atual antes de gravar no mouse.",
    "Biblioteca de drivers": "Consulte modelos, identificadores e compatibilidade mesmo sem conectar o dispositivo.",
    "Pesquisar na biblioteca": "Pesquise por nome, fabricante, categoria, VID/PID, conexão, protocolo ou driver.",
    "Visualização": "Escolha qual conjunto de modelos, fabricantes ou referências consultar.",
    "Categoria": "Filtra o catálogo por tipo de periférico.",
    "Conexão": "Filtra por conexão, como USB, Bluetooth ou receptor sem fio.",
    "Suporte": "Mostra somente modelos com o nível de compatibilidade selecionado.",
    "Ordenar por": "Escolha a ordem em que os resultados aparecem.",
    "Identificador": "Selecione uma variante de VID e PID para consultar seu protocolo e suporte.",
    "Lista": "Exibe uma linha por item para comparar os resultados.",
    "Grade": "Organiza os resultados em cartões com imagens.",
    "Limpar filtros": "Remove a busca e os filtros da biblioteca.",
    "‹ Fabricantes": "Volta à seleção de fabricantes.",
    "‹ Voltar aos resultados": "Fecha a ficha e retorna à consulta da biblioteca.",
    "Atualizar biblioteca": "Busca novos identificadores e imagens sem reinstalar o aplicativo.",
    "Restaurar biblioteca": "Volta à base incluída no aplicativo e pausa a atualização automática da biblioteca.",
    "Instalar atualização": "Baixa e instala a versão indicada. O reinício requer confirmação.",
    "Atualizar agora": "Baixa e prepara a instalação da nova versão do Harkness.",
    "Reiniciar agora": "Fecha e reabre o aplicativo para usar a versão instalada.",
    "Mais tarde": "Fecha o aviso e adia a ação proposta.",
    "Ocultar": "Esconde o andamento e mantém a tarefa em segundo plano.",
    "Tentar novamente": "Repete a tentativa de atualização.",
    "Fechar": "Fecha esta janela.",
    "×": "Oculta esta mensagem.",
    "Abrir": "Mostra a janela principal do Harkness.",
    "Atualizar": "Consulta novamente os dispositivos disponíveis.",
    "Atualizar dispositivos": "Refaz a detecção e atualiza as informações dos periféricos.",
    "Permitir alterações no mouse nesta sessão": "Libera a edição dos ajustes do mouse nesta sessão. As gravações no dispositivo podem continuar após fechar o aplicativo.",
    "Adicionar alteração": "Inclui a iluminação selecionada nas alterações pendentes para revisão.",
    "Aplicar alterações": "Envia ao dispositivo os ajustes pendentes que você revisou.",
    "Descartar": "Cancela as alterações pendentes e mantém as configurações já gravadas.",
    "Aplicar": "Envia os ajustes revisados do perfil ao mouse.",
    "Importar": "Abre um perfil JSON local para revisar as alterações antes de aplicá-las.",
    "Exportar": "Salva as configurações atuais do mouse em um arquivo JSON.",
    "Aplicar no mouse": "Grava a função escolhida no botão físico após confirmação. A mudança pode permanecer ao fechar o programa.",
    "Botão físico": "Escolha o botão que será configurado na memória do mouse.",
    "Ação do driver": "Escolha a função que o driver vai atribuir ao botão físico.",
    "Abrir macros e mapeamentos": "Grave macros e configure um perfil de botões aplicado pelo aplicativo no Windows.",
    "Restaurar padrão": "Remove os remapeamentos do perfil do Windows para recuperar as funções originais.",
    "Restaurar botões da abertura do painel": "Recupera as funções dos botões lidas quando este painel foi aberto.",
    "Ativar perfil": "Aplica as regras salvas a todos os dispositivos deste tipo no Windows enquanto o perfil estiver ativo.",
    "Pausar perfil": "Interrompe o remapeamento e preserva as regras salvas.",
    "Ativar Modo Gamer": "Permite usar Caps Lock com a fileira numérica para enviar F1 a F12. Os atalhos Fn do teclado continuam disponíveis.",
    "Pausar Modo Gamer": "Desativa os atalhos do Modo Gamer e restaura a digitação normal.",
    "Salvar tecla": "Guarda a substituição da tecla de origem no perfil do Windows.",
    "Restaurar tecla": "Remove a regra da tecla selecionada e recupera sua função original.",
    "Limpar": "Apaga o texto do teste de digitação.",
    "Velocidade do ponteiro": "Muda o deslocamento do cursor no Windows sem alterar o DPI do sensor.",
    "Rolagem por passo": "Define quantas linhas a roda percorre a cada passo.",
    "Intervalo do clique duplo": "Tempo máximo entre dois cliques para o Windows reconhecer um clique duplo.",
    "Rolar uma página por vez": "Faz a roda avançar uma página inteira a cada passo.",
    "Aceleração do ponteiro (aprimorar precisão)": "Faz o deslocamento do cursor variar conforme a velocidade com que você move o mouse.",
    "Reverter edição": "Descarta esta edição e lê novamente os valores do Windows.",
    "Aplicar no Windows": "Aplica os ajustes do ponteiro a todos os mouses no Windows.",
    "Iluminação do teclado": "Abre os ajustes de cor e efeito disponíveis para o teclado.",
    "Aplicar iluminação": "Envia a iluminação escolhida ao teclado compatível.",
    "Indicador de DPI": "Ajusta a luz que identifica o estágio de sensibilidade.",
    "Escolher cor": "Escolha a cor que identifica este estágio de DPI.",
    "Visualização 3D (Beta)": "Mostra o modelo em 3D. Clique em um número para revelar o botão correspondente.",
    "Voltar ao 2D": "Mostra a vista superior com os botões numerados e suspende o 3D.",
    "Inverter": "Inverte o sentido dos efeitos animados da prévia.",
    "Logo": "Inclui o logotipo no efeito virtual quando o modelo oferece essa zona.",
    "Roda": "Inclui a roda na prévia de iluminação.",
    "Cor virtual": "Muda a cor da simulação sem enviar comandos ao periférico.",
    "Saída de áudio": "Escolha a saída do Windows que deseja controlar.",
    "Volume em porcentagem": "Altera o volume de todos os aplicativos que usam esta saída.",
    "Ajustar volume": "Abre os ajustes de volume e seleção da saída de áudio.",
    "Atualizar saídas": "Procura novamente as saídas de áudio disponíveis no Windows.",
    "Silenciar": "Desliga o som da saída selecionada sem mudar o volume salvo.",
    "Ativar som": "Volta a reproduzir som na saída selecionada.",
    "Aplicar volume": "Usa o volume salvo para o jogo em todos os aplicativos desta saída.",
    "Salvar como…": "Cria um perfil com um nome e os ajustes atuais.",
    "Remover": "Remove o perfil de volume selecionado da lista.",
    "Ouvir na saída padrão · use fones de ouvido para evitar retorno": "Reproduz sua voz durante o teste. Use fones para evitar microfonia.",
    "Ganho automático": "Ajusta automaticamente o nível da voz durante o teste local.",
    "Salvar neste perfil": "Guarda os ajustes de voz no perfil selecionado.",
    "Iniciar teste": "Consulta os dispositivos e as leituras disponíveis sem alterar seus ajustes.",
    "Parar teste": "Interrompe o teste local do microfone e o retorno da voz.",
    "Baixar log": "Salva o relatório de diagnóstico em um arquivo local.",
    "Zerar contadores": "Reinicia a contagem de cliques e rolagens do teste.",
    "Vibrar por 300 ms": "Envia uma vibração curta com a intensidade escolhida ao controle.",
    "Cor da barra USB": "Escolha a cor da barra de luz do controle conectado por USB.",
    "Aplicar L2 e R2": "Envia o nível de resistência selecionado aos dois gatilhos compatíveis.",
    "Enviar teclas ao Windows": "Envia atalhos de teclado ao pressionar os botões configurados sem bloquear a função original.",
    "Excluir": "Apaga o perfil de controle selecionado.",
    "Copiar": "Copia os dados de diagnóstico para a área de transferência.",
    "Limpar leituras": "Limpa o histórico de leituras exibido neste painel.",
    "Leituras e comandos": "Mostra ou recolhe as leituras e os comandos recentes do dispositivo.",
    "Snapshot bruto": "Mostra ou recolhe os dados técnicos da última leitura.",
}

def descricao(w):
    """Consulta o rótulo atual sem modificar textos usados pela barra compacta."""
    if isinstance(w, QAbstractButton):
        nome = " ".join(w.text().split())
    elif isinstance(w, (QComboBox, QSlider, QLineEdit)):
        nome = w.accessibleName()
    else:
        return ""
    anterior = w.toolTip()
    if w.objectName() == "categoria":
        return "Recolhe ou expande os dispositivos deste grupo."
    if anterior:
        if w.objectName() not in ("nav", "item", "redondo"):
            return ""
        nome = anterior
    if isinstance(w, QToolButton) and isinstance(w.parent(), QLineEdit):
        return "Limpa o texto da pesquisa."
    if w.objectName() == "ponto":
        return "Mostra este grupo de periféricos na tela inicial."
    if nome.endswith("%") and nome[:-1].isdigit():
        return f"Define o brilho da iluminação em {nome}."
    if nome in DICAS:
        return DICAS[nome]
    if nome.startswith("Ver alterações ("):
        return "Revise a lista de ajustes pendentes antes de aplicá-los."
    if isinstance(w, QComboBox):
        if nome.startswith("Dispositivo de "):
            return "Selecione o periférico cujo perfil você deseja editar."
        if nome:
            return f"Escolha a ação que o botão {nome} executará."
    return ""


class Ajuda(QObject):
    _eventos_realce = frozenset((QEvent.Leave, QEvent.Hide, QEvent.EnabledChange, QEvent.Resize))

    def eventFilter(self, alvo, evento):
        tipo = evento.type()
        if tipo == QEvent.ToolTip:
            texto = descricao(alvo)
            if texto:
                QToolTip.showText(evento.globalPos(), texto, alvo)
                return True
        elif tipo == QEvent.Enter and isinstance(alvo, QAbstractButton):
            if (alvo.objectName() in {"btn","primario","ficha","chave"}
                    and alvo.isEnabled() and getattr(alvo.window(), "animacoes", False)):
                if not hasattr(alvo, "_realce"):
                    from .widgets import RealceBotao
                    alvo._realce = RealceBotao(alvo)
                alvo._realce.animar(.5)
        elif tipo in self._eventos_realce and isinstance(alvo, QAbstractButton):
            realce = getattr(alvo, "_realce", None)
            if realce is not None:
                if tipo == QEvent.Leave:
                    realce.animar(0.)
                elif tipo == QEvent.Resize:
                    realce.setGeometry(alvo.rect())
                else:
                    realce.ocultar()
        return False


def instalar():
    app = QApplication.instance()
    if not hasattr(app, "_ajuda_op"):
        from .comportamento import EN
        for original, traduzido in EN.items():
            if original in DICAS:
                DICAS.setdefault(traduzido, DICAS[original])
        app._ajuda_op = Ajuda(app)
        app.installEventFilter(app._ajuda_op)
