"""Compila a superfície WPF do OpenPeriferic com fontes verificadas, sem instalar drivers."""
from pathlib import Path
import argparse, hashlib, json, re, shutil, subprocess, tempfile, urllib.request, zipfile

ROOT=Path(__file__).resolve().parents[1]
PIN="d5df989fac07141c17aaa3262bddab2ac196cd29"
DEST=ROOT/"interface/runtime/exploder-v8"
ORIGEM=ROOT/"docs/exploder/origem.json"

def copiar(base,local):
    hashes=json.loads(ORIGEM.read_text("utf8"))
    if not local:
        url=f"https://codeload.github.com/GustavoReset/ResetExplode/zip/{PIN}"
        zip_path=base.parent/"origem.zip"
        urllib.request.urlretrieve(url,zip_path)
        pacote=zipfile.ZipFile(zip_path)
    try:
        for nome,digest in hashes.items():
            if nome.startswith(".") or ".." in Path(nome).parts or Path(nome).is_absolute():continue
            data=(local/nome).read_bytes() if local else pacote.read(f"ResetExplode-{PIN}/{nome}")
            if hashlib.sha256(data).hexdigest()!=digest:raise ValueError("Origem alterada: "+nome)
            out=base/nome
            out.parent.mkdir(parents=True,exist_ok=True)
            out.write_bytes(data)
    finally:
        if not local:pacote.close()

def mudar(p,a,b):
    s=p.read_text("utf-8-sig")
    if a not in s:raise ValueError(f"Trecho ausente em {p.name}: {a}")
    p.write_text(s.replace(a,b),"utf8")

def painel_ondas(xml):
    # Reutiliza os painéis e eventos originais, incluindo a seleção das métricas.
    inicio = xml.index('<StackPanel x:Name="DashMetricPanel"')
    fim = xml.index('</StackPanel>', inicio) + len('</StackPanel>')
    metricas = xml[inicio:fim].replace('Style="{StaticResource Chip}"', 'Style="{StaticResource OpTab}"')
    xml = xml[:inicio] + xml[fim:]
    inicio = xml.index('<!-- Linha 2: tabela de componentes')
    fim = xml.index('<!-- Linha 3:', inicio)
    cards = (ROOT/'native/Exploder/Componentes.xaml').read_text('utf8')
    xml = xml[:inicio] + cards + xml[fim:]
    cabecalho = """
        <Grid Margin="0,0,0,20">
            <StackPanel>
                <TextBlock Text="Visão geral" Style="{StaticResource H1}"/>
                <TextBlock Text="Leitura ao vivo do computador." Style="{StaticResource Sub}"/>
            </StackPanel>
            <Border CornerRadius="12" Background="{DynamicResource Bg}" BorderBrush="{DynamicResource Line}" BorderThickness="1"
                    HorizontalAlignment="Right" VerticalAlignment="Top" Padding="3">""" + metricas + """</Border>
        </Grid>"""
    xml = xml.replace('<!-- Linha 1: gráfico grande + desempenho -->', cabecalho, 1)
    xml = xml.replace('x:Name="DashChart" Height="210"', 'x:Name="DashChart" Height="154"')
    return xml

def bloco(xml, inicio, tag):
    """Fim do elemento `tag` que começa em `inicio`, respeitando os aninhados."""
    fundo = 0
    for m in re.finditer(rf'<{tag}(?=[\s>/])[^<>]*?(/?)>|</{tag}>', xml[inicio:]):
        fundo += -1 if m[0].startswith('</') else 0 if m[1] else 1
        if not fundo:
            return inicio+m.end()
    raise ValueError('Elemento sem fim: '+tag)

def cartoes(xml):
    """Todo cartão vira a peça de vidro de Vidro.cs, sem mexer em nomes, eventos ou conteúdo."""
    marca = re.compile(r'<Border(?=\s)[^<>]*Style="{StaticResource CardBorder}"[^<>]*>')
    while m := marca.search(xml):
        fim = bloco(xml, m.start(), 'Border')
        dentro = xml[m.start()+7:fim]
        if not m[0].endswith('/>'):
            dentro = dentro[:-len('</Border>')]+'</local:Cartao>'
        dentro = dentro.replace('Style="{StaticResource CardBorder}"', 'Style="{StaticResource  CardBorder}"', 1)
        xml = xml[:m.start()]+'<local:Cartao'+dentro+xml[fim:]
    return xml.replace('{StaticResource  CardBorder}', '{StaticResource CardBorder}')

def estilos(tema):
    """Troca em Theme.xaml os estilos que existem em Estilos.xaml e acrescenta os novos."""
    padrao = re.compile(r'^    <Style (?:x:Key="(\w+)"|TargetType="(\w+)").*?^    </Style>\n', re.S|re.M)
    novos = {m[1] or 't:'+m[2]:m[0] for m in padrao.finditer((ROOT/'native/Exploder/Estilos.xaml').read_text('utf8'))}
    usados = set()
    def por(m):
        k = m[1] or 't:'+m[2]
        usados.add(k)
        return novos.get(k, m[0])
    foco = novos.pop('Foco')
    tema = padrao.sub(por, tema)
    tema = tema.replace('    <!-- ===== Tipografia ===== -->', foco+'    <!-- ===== Tipografia ===== -->', 1)
    resto = ''.join(v for k,v in novos.items() if k not in usados)
    tema = tema.replace('Cascadia Mono, Consolas', 'Segoe UI Variable Text, Segoe UI', 1)
    tema = tema.replace('xmlns:x="http://schemas.microsoft.com/winfx/2006/xaml"', 'xmlns:x="http://schemas.microsoft.com/winfx/2006/xaml" xmlns:local="clr-namespace:ResetExplode"', 1)
    return tema.replace('</ResourceDictionary>', resto+'</ResourceDictionary>')

SIGLAS = {"CPU","GPU","RAM","VRAM","FPS","USB","IDE","OC","BIOS","DLSS","FSR","SDK","EXE","GB","ESP32","C"}
NOMES = {"windows":"Windows","arduino":"Arduino","steam":"Steam","corsair":"Corsair","openrgb":"OpenRGB","microsoft":"Microsoft",
         "store":"Store","update":"Update"}
def frase(s):
    """"TEMP. CPU" vira "Temp. CPU": caixa alta só em siglas."""
    porta = re.search(r"PORTAS? COM|COM (PRESOS|RESERVADOS)", s)  # senão "COM" é a preposição
    saida = re.sub(r'[A-Za-zÀ-ú0-9]+', lambda m: m[0] if m[0] in SIGLAS or m[0]=="COM" and porta else NOMES.get(m[0].lower(), m[0].lower()), s)
    return saida if s[0].isdigit() else re.sub(r'[A-Za-zà-ú]', lambda m: m[0].upper(), saida, count=1)

def tudo_alto(s):
    return re.search(r'[A-ZÀ-Ú]{3}', s) and not re.search(r'[a-zà-ú{\\]', s)

ESTADOS = ("ABORTADO","ARQUIVO NÃO EXISTE","ATENÇÃO","ATIVADO","BARRAMENTO","COM PROBLEMA","CRÍTICO","DEFEITO","DESATIVADO","DESGASTADA",
           "DRIVER E BIOS","EM USO","ENERGIA","ERRO","ESTIMATIVA","ESTÁVEL","EXCELENTE","FRACO","FUNCIONANDO","IDENTIFICAÇÃO","INJOGÁVEL",
           "INSTALADO","JOGÁVEL","JÁ INSTALADO","MEMÓRIA","NORMAL","REQUER REINICIAR","RUIM","SAUDÁVEL","SEM DADOS","SEM REDE","TECNOLOGIAS",
           "UNIDADES DE PROCESSAMENTO","ÓTIMO")

def caixa(base):
    """Rótulos em caixa de frase, no XAML e nos textos que o código troca durante o uso."""
    botoes = set()
    for arquivo in base.glob('*.xaml'):
        x = arquivo.read_text('utf-8-sig')
        botoes |= {b for b in re.findall(r'Content="([^"]+)"', x) if tudo_alto(b) and len(b)>4}
        x = re.sub(r'\b(Text|Content|Header)="([^"]*)"', lambda m: f'{m[1]}="{frase(m[2])}"' if tudo_alto(m[2]) else m[0], x)
        arquivo.write_text(x, 'utf8')
    # Os mesmos textos são comparados no código: a troca vale para todos os arquivos de uma vez.
    for arquivo in [*base.glob('*.cs'), *base.glob('*.xaml')]:
        x = arquivo.read_text('utf-8-sig')
        for e in ESTADOS:
            x = re.sub('"'+e+'(?=[":])', '"'+frase(e), x)
        arquivo.write_text(x, 'utf8')
    botoes.add('INSTALADO')
    nomes = re.compile(r'(?<![\wÀ-ú])('+'|'.join(map(re.escape, sorted(botoes, key=len, reverse=True)))+r')(?![\wÀ-ú])')
    for arquivo in base.glob('*.xaml'):
        x = arquivo.read_text('utf8')
        x = re.sub(r'>[^<>]*[a-zà-ú][^<>]*<', lambda m: nomes.sub(lambda n: frase(n[1]), m[0]), x)
        arquivo.write_text(re.sub(r'\b(Text|Content|ToolTip)="([^"]*[a-zà-ú][^"]*)"', lambda m: f'{m[1]}="{nomes.sub(lambda n: frase(n[1]), m[2])}"', x), 'utf8')
    texto = re.compile(r'"((?:[^"\\\n]|\\.)*)"')
    for arquivo in [*base.glob('MainWindow*.cs'), base/'MakerDrivers.cs']:
        linhas = arquivo.read_text('utf-8-sig').split('\n')
        for i,l in enumerate(linhas):
            if re.search(r'\.(Content|Text) = |\?|: "|=> "', l):
                l = texto.sub(lambda m: '"'+frase(m[1])+'"' if tudo_alto(m[1]) and len(m[1])>3 and m[1] not in SIGLAS else m[0], l)
            linhas[i] = texto.sub(lambda m: '"'+nomes.sub(lambda n: frase(n[1]), m[1])+'"' if re.search('[a-zà-ú] ', m[1]) else m[0], l)
        arquivo.write_text('\n'.join(linhas), 'utf8')

def visual(base):
    """A moldura, o menu lateral e a marca são do Qt; aqui ficam as páginas, o aviso e a leitura ao vivo."""
    x = base/'MainWindow.xaml'
    xml = x.read_text('utf8')
    i = xml.index('<StackPanel DockPanel.Dock="Bottom" Margin="16,6,16,16">')
    xml = xml[:i]+xml[bloco(xml, i, 'StackPanel'):]
    estado = (ROOT/'native/Exploder/Estado.xaml').read_text('utf8')
    for a,b in (('            <!-- ===== Conteúdo ===== -->', estado+'            <!-- ===== Conteúdo ===== -->'),
                ('<RowDefinition Height="44"/>\n                <RowDefinition Height="*"/>',
                 '<RowDefinition Height="Auto"/>\n                <RowDefinition Height="*"/>\n                <RowDefinition Height="Auto"/>'),
                ('x:Name="SideCol" Width="256"', 'x:Name="SideCol" Width="0"'),
                ('<Border x:Name="Sidebar"', '<Border x:Name="Sidebar" Visibility="Collapsed"'),
                ('<StackPanel Grid.ColumnSpan="2" Orientation="Horizontal" Margin="30,0,0,0"', '<StackPanel Visibility="Collapsed" Orientation="Horizontal" Margin="30,0,0,0"'),
                ('<Border x:Name="Root" BorderBrush="{DynamicResource Line}" BorderThickness="1">', '<Border x:Name="Root">'),
                ('Background="{DynamicResource Bg}" Foreground="{DynamicResource Fg}"', 'Background="{DynamicResource Base}" Foreground="{DynamicResource Fg}"'),
                ('<StackPanel Margin="20,6,24,20">', '<StackPanel Margin="36,30,36,30">'),
                ('CornerRadius="4" Padding="16,14"', 'CornerRadius="14" Padding="16,14"'),
                ('Text="&#xE739;" FontFamily="{StaticResource Icons}" FontSize="18" Foreground="{DynamicResource Faint}"',
                 'Text="&#xE7BA;" FontFamily="{StaticResource Icons}" FontSize="17" Foreground="{DynamicResource Aviso}"'),
                ('Property="Text" Value="&#xE73D;"', 'Property="Text" Value="&#xE930;"'),
                ('TargetName="chk" Property="Foreground" Value="{DynamicResource Fg}"', 'TargetName="chk" Property="Foreground" Value="{DynamicResource OpAccent}"'),
                ('<Rectangle Width="14" Height="2" Fill="{DynamicResource Fg}"', '<Rectangle Width="14" Height="2" Fill="{DynamicResource OpAccent}"'),
                ('CornerRadius="17" Background="{DynamicResource Fg}"', 'CornerRadius="17" Background="{DynamicResource Alto2}"'),
                ('FontSize="14" Foreground="{DynamicResource Ink}"', 'FontSize="14" Foreground="{DynamicResource Fg}"'),
                ('<Border Background="#050505">', '<Border Background="#050505" CornerRadius="10" ClipToBounds="True">'),
                ('<Border Width="24" Height="24"', '<Border CornerRadius="8" Width="24" Height="24"')):
        if a not in xml:raise ValueError('Trecho ausente no layout: '+a)
        xml = xml.replace(a,b,1)
    for a,b in (('Text="RESET JOGOS" Style="{StaticResource H1}"', 'Text="Biblioteca" Style="{StaticResource H1}"'),
                ('Text="Jogos" Style="{StaticResource H1}"', 'Text="FPS estimado" Style="{StaticResource H1}"'),
                ('<Border x:Name="StatusCard">', '<Border x:Name="StatusCard" CornerRadius="12">'),
                ('<Border x:Name="OcVerdictCard" Background="{DynamicResource Card}"', '<Border x:Name="OcVerdictCard" CornerRadius="14"'),
                ('<Border x:Name="LightPreview"', '<Border x:Name="LightPreview" CornerRadius="10"')):
        if a not in xml:raise ValueError('Trecho ausente no layout: '+a)
        xml = xml.replace(a,b,1)
    # Texto solto por cima da parte mais clara da luz ganha um cartão.
    def envolver(marca, tag, cartao, dentro):
        nonlocal xml
        i = xml.index(marca)
        f = bloco(xml, i, tag)
        xml = xml[:i]+cartao+dentro+xml[i+len(marca):f]+'</Border>'+xml[f:]
    envolver('<UniformGrid Grid.Row="2" Columns="8" Margin="-4,0,-4,14">', 'UniformGrid',
             '<Border Grid.Row="2" Style="{StaticResource CardBorder}" Padding="10,4" Margin="0,0,0,14">', '<UniformGrid x:Name="StressStats" Columns="8">')
    envolver('<ListBox x:Name="InfoCategories"', 'ListBox', '<Border Style="{StaticResource CardBorder}" Padding="8" VerticalAlignment="Top">', '<ListBox x:Name="InfoCategories"')
    envolver('<ListBox x:Name="LGameList" Grid.Row="2"', 'ListBox', '<Border Grid.Row="2" Style="{StaticResource CardBorder}" Padding="8">', '<ListBox x:Name="LGameList"')
    # Janela pequena: o Stress test rola em vez de esconder o gráfico e o registro.
    i = xml.index('<Grid x:Name="PageStress" Margin="36,30,36,30" Visibility="Collapsed">')
    f = bloco(xml, i, 'Grid')
    xml = (xml[:i]+'<ScrollViewer x:Name="PageStress" Visibility="Collapsed" VerticalScrollBarVisibility="Auto">'
           +xml[i:f].replace('x:Name="PageStress" Margin="36,30,36,30" Visibility="Collapsed"', 'Margin="36,30,36,30"', 1)+'</ScrollViewer>'+xml[f:])
    legenda = '<Rectangle Width="14" Height="2" Fill="{DynamicResource Fg}"'
    i = xml.index(legenda, xml.index('TEMPERATURAS — ÚLTIMOS 5 MIN'))
    xml = xml[:i]+legenda.replace('Fg}', 'OpAccent}')+xml[i+len(legenda):]
    # Grupos de opções que quebram de linha precisam de respiro entre as linhas.
    i = 0
    while (i := xml.find('<WrapPanel', i)) >= 0:
        f = bloco(xml, i, 'WrapPanel')
        t = xml[i:f]
        if re.match(r'<WrapPanel[^>]*>\s*<StackPanel Margin="0,0,[23]\d,0">\s*<TextBlock[^>]*Label}', t):
            t = re.sub(r'<StackPanel(?: Margin="0,0,(\d+),0")?>(?=\s*<TextBlock[^>]*Label})', lambda m: f'<StackPanel Margin="0,0,{m[1] or 0},12">', t)
            t = '<WrapPanel Margin="0,0,0,-12"'+t[len('<WrapPanel'):]
            xml = xml[:i]+t+xml[f:]
        i += 10
    xml = xml.replace('Content="RESET OTIMIZA"', 'Content="Otimizar agora"')
    pequena = lambda s: re.sub(r'FontSize(="| = )(?:9\.5|10|10\.5|11|11\.5)(?=["\s,;])', r'FontSize\g<1>12', s)
    xml = pequena(xml)
    # Barras de andamento, anéis de uso e selos.
    xml = xml.replace('<Border Background="{DynamicResource Fg}" RenderTransformOrigin', '<Border Background="{DynamicResource OpAccent}" RenderTransformOrigin')
    xml = xml.replace('<Border Background="{DynamicResource Fg}" HorizontalAlignment="Stretch" RenderTransformOrigin', '<Border Background="{DynamicResource OpAccent}" HorizontalAlignment="Stretch" RenderTransformOrigin')
    xml = xml.replace('Stroke="{DynamicResource Fg}" StrokeThickness="8"', 'Stroke="{DynamicResource OpAccent}" StrokeThickness="8"')
    alerta = re.compile(r'(<DataTrigger Binding="{Binding IsAlert}" Value="True">\s*<Setter Property="(?:Background|Foreground)" Value="{DynamicResource )(Fg|Ink)}')
    ambar = lambda s: alerta.sub(lambda m: m[1]+('AvisoVeu' if m[2]=='Fg' else 'Fg')+'}', s)
    xml = ambar(xml)
    selo = 'BorderBrush="{DynamicResource Fg}" BorderThickness="1" Padding="12,4"'
    xml = xml.replace(selo, 'CornerRadius="10" BorderBrush="{DynamicResource LineStrong}" BorderThickness="1" Padding="12,4"')
    x.write_text(cartoes(xml), 'utf8')
    t = base/'Theme.xaml'
    tema = ambar(pequena(estilos(t.read_text('utf-8-sig')))).replace(selo, 'CornerRadius="10" BorderBrush="{DynamicResource LineStrong}" BorderThickness="1" Padding="12,4"')
    t.write_text(cartoes(tema), 'utf8')
    shutil.copy2(ROOT/'native/Exploder/Vidro.cs', base/'Vidro.cs')

    # Alerta é um véu âmbar sobre o vidro; o texto continua claro e legível.
    for nome in ('MainWindow.xaml.cs','MainWindow.Oc.cs','MainWindow.Dash.cs','MainWindow.Launcher.cs'):
        p = base/nome
        s = pequena(p.read_text('utf-8-sig')).replace('veja o aviso no menu','veja o aviso no rodapé')
        s = re.sub(r'alert \? Fg : Card', 'alert ? AvisoVeu : Card', s).replace('(flag4 ? Card : Fg)', '(flag4 ? Card : AvisoVeu)')
        s = re.sub(r'alert \? Ink : (Fg|Muted)', r'\1', s).replace('(flag4 ? Fg : Ink)', 'Fg')
        p.write_text(s.replace('BtnOptimize.Content = "RESET OTIMIZA"', 'BtnOptimize.Content = "Otimizar agora"'), 'utf8')
    dash = base/'MainWindow.Dash.cs'
    mudar(dash, 'var fg = (SolidColorBrush)FindResource("Fg");', 'var fg = (SolidColorBrush)FindResource("OpAccent");')
    mudar(dash, 'FontWeight = FontWeights.SemiBold, Foreground = fg }', 'FontWeight = FontWeights.SemiBold, Foreground = Fg }')
    mudar(dash, 'Background = (Brush)FindResource("Hover"), CornerRadius', 'Background = (Brush)FindResource("Opaco"), CornerRadius')
    mudar(dash, 'Brush fg = (Brush)FindResource("Fg"),', 'Brush fg = (Brush)FindResource("OpAccent"),')
    mudar(dash, 'Foreground = fg };\n        center.Measure', 'Foreground = Fg };\n        center.Measure')
    m = base/'MainWindow.xaml.cs'
    mudar(m, 'private Brush Card => (Brush)FindResource("Card");', 'private Brush Card => Brushes.Transparent;\n    private Brush AvisoVeu => (Brush)FindResource("AvisoVeu");')
    mudar(m, 'Series(_tempHistory, Fg, fill: true);', 'Series(_tempHistory, (Brush)FindResource("OpAccent"), fill: true);')
    mudar(m, 'SolidColorBrush(Color.FromArgb(0x16, ((SolidColorBrush)FindResource("Fg")).Color.R, ((SolidColorBrush)FindResource("Fg")).Color.G, ((SolidColorBrush)FindResource("Fg")).Color.B))',
          'SolidColorBrush(((SolidColorBrush)stroke).Color) { Opacity = .09 }')
    mudar(m, '        ShowPage(page);\n', '        ShowPage(page);\n        PaginaMudou(page);\n')
    mudar(base/'MainWindow.Startup.cs', '{list.Count} PROGRAMAS · {on} ATIVADOS · {list.Count - on} DESATIVADOS', '{list.Count} programas · {on} ativados · {list.Count - on} desativados')
    # Lê atalhos e arquivos do disco: em segundo plano, para a tela não parar na primeira abertura.
    inicio = base/'MainWindow.Startup.cs'
    mudar(inicio, 'private void ScanStartup()', 'private async void ScanStartup()')
    mudar(inicio, 'try { list = StartupManager.List(); }', 'StartupSummary.Text = "Lendo os programas de inicialização…";\n        try { list = await System.Threading.Tasks.Task.Run(StartupManager.List); }')
    mudar(inicio, 'RESTAURAR REMOVIDOS (', 'Restaurar removidos (')
    mudar(base/'MainWindow.Overlay.cs', 'group.Key.ToUpperInvariant()', 'group.Key')
    for a,b in (('Background="#F2080808" BorderBrush="#40FFFFFF" BorderThickness="1" CornerRadius="4"', 'Background="#F51D1E27" BorderBrush="#33FFFFFF" BorderThickness="1" CornerRadius="18"'),
                ('Background="#F5F5F5" CornerRadius="3"', 'Background="#1FFFFFFF" CornerRadius="10"'),
                ('Foreground="#000000"', 'Foreground="#F5F5F7"'), ('Foreground="#9A9A9A"', 'Foreground="#BFC0C9"'), ('Foreground="#4A4A4A" FontSize="9.5" FontWeight="Bold"', 'Foreground="#ABADB9" FontSize="11"')):
        mudar(base/'ToastWindow.xaml', a, b)
    mudar(base/'OverlayWindow.xaml', 'Background="#C8000000" BorderBrush="#33FFFFFF" BorderThickness="1" CornerRadius="4"', 'Background="#C807080C" BorderBrush="#33FFFFFF" BorderThickness="1" CornerRadius="12"')

def integrar(base):
    mudar(base/'app.manifest','requireAdministrator','asInvoker')
    mudar(base/'ResetExplode.csproj','<AssemblyName>ResetExplode','<AssemblyName>OpenPeriferic.Exploder')
    mudar(base/'ResetExplode.csproj','<Product>RESET EXPLODE','<Product>Harkness | Exploder')
    mudar(base/'AppSettings.cs','"ResetExplode"','"OpenPeriferic", "Exploder"')
    x=base/'MainWindow.xaml'
    xml=x.read_text("utf-8-sig")
    pages=re.findall(r'Tag="(Page\w+)"[^>]+Checked="Nav_Checked"',xml)
    if len(set(pages))!=21 or xml.count('Style="{StaticResource NavGroup}"')!=5:raise ValueError('Navegação inesperada')
    xml=re.sub(r'<WindowChrome.WindowChrome>.*?</WindowChrome.WindowChrome>', '',xml,flags=re.S)
    xml=xml.replace('MinWidth="1120" MinHeight="660"','MinWidth="1" MinHeight="1" ShowInTaskbar="False" ShowActivated="False"').replace('CenterScreen','Manual').replace('CanResize','NoResize')
    xml=xml.replace('Title="RESET EXPLODE"','Title="Harkness | Exploder"').replace('Text="RESET" FontWeight="Bold"','Text="Harkness" FontWeight="Bold"').replace('Text=" EXPLODE" FontWeight="Light"','Text="  |  Exploder" FontWeight="SemiBold"')
    xml=xml.replace('WindowChrome.IsHitTestVisibleInChrome="True">','Visibility="Collapsed">',1)
    x.write_text(painel_ondas(xml),"utf8")
    app=(ROOT/'native/Exploder/App.xaml.cs').read_text("utf8").replace("PAGES_LIST",", ".join(map(json.dumps,pages)))
    (base/'App.xaml.cs').write_text(app,"utf8")
    shutil.copy2(ROOT/'native/Exploder/Radeon.cs',base/'Radeon.cs')
    shutil.copy2(ROOT/'native/Exploder/Sistema.cs',base/'Sistema.cs')
    mudar(x,'<ItemsControl x:Name="EnergyCards"', '''<StackPanel x:Name="OpPlans" Margin="0,0,0,20">
        <TextBlock Text="Plano de energia" Style="{StaticResource Label}"/>
        <WrapPanel Margin="0,8">
            <ComboBox x:Name="OpPlan" Width="245" DisplayMemberPath="Name"/>
            <Button Content="Ativar plano" Click="Plan_Click" Style="{StaticResource PrimaryButton}" Padding="14,8" Margin="8,0"/>
            <Button x:Name="OpUndo" Content="Restaurar anterior" Click="UndoPlan_Click" IsEnabled="False" Style="{StaticResource OutlineButton}" Padding="14,8"/>
        </WrapPanel>
        <TextBlock x:Name="OpPlanStatus" Foreground="{DynamicResource Muted}" TextWrapping="Wrap"/>
        </StackPanel><ItemsControl x:Name="EnergyCards"''')
    mudar(base/'MainWindow.Net.cs','_energyBusy = true;', '_energyBusy = true; _ = PlansAsync();')
    mudar(x,'Click="BtnDrvBackup_Click"/>','''Click="BtnDrvBackup_Click"/>
        <Button x:Name="OpRestore" Content="Restaurar pacote .inf" Click="RestoreInf_Click" HorizontalAlignment="Left"
                Style="{StaticResource OutlineButton}" Padding="18,8" Margin="0,10,0,0"/>''')
    mudar(base/'MainWindow.Driver.cs','BtnDrvBackup.IsEnabled = !busy;', 'BtnDrvBackup.IsEnabled = OpRestore.IsEnabled = !busy;')
    mudar(x,'Click="BtnOcReset_Click"', 'x:Name="OpReset" Click="BtnOcReset_Click"')
    mudar(base/'MainWindow.Oc.cs','            Slider ocPower = OcPower;',
          '            OpReset.IsEnabled=OcClockPanel.IsEnabled=false;\n            Slider ocPower = OcPower;')
    m=base/'MainWindow.xaml.cs'
    mudar(m,'            UpdateGpuLive();','            UpdateGpuLive();\n            ReadRadeon();')
    mudar(m,'Esta ação precisa do RESET EXPLODE aberto como administrador.',
          'Esta operação exige privilégios administrativos. Salve seu trabalho e reabra o Harkness como administrador apenas para esta tarefa.')
    mudar(m,'        Closed += (_, _) =>','        Closed += (_, _) => Encerrar();\n        _limpar = () =>')
    mudar(m,'        ShowPage(page);','        ShowPage(page);\n        if (App.CheckOnly) return;')
    mudar(m,'            if (_gpuBenchActive) return;', '''            SideStress.Text = AnyBenchRunning ? "benchmark" : TestRunning ? "stress ativo" :
                _ocRunning ? "estabilidade" : _netRunning ? "rede" : _bnSession != null ? "sessão" : "parado";
            if (_gpuBenchActive) return;''')
    mudar(m,'        _monitor = new SensorMonitor();','''        if (App.CheckOnly) {
            SideVersion.Text="Simulação, somente navegação";
            foreach(var name in new string[]{ PAGES_LIST })
                ((FrameworkElement)FindName(name)).IsEnabled=false;
            CpuSensorWarn.IsEnabled=false;
        }
        _monitor = new SensorMonitor();'''.replace("PAGES_LIST",", ".join(map(json.dumps,pages))))
    mudar(m,'        SnapshotUsb();\n        RefreshDrives();','')
    mudar(m,'Loaded += async (_, _) => await LoadHardwareAsync();','')
    mudar(m,'        _timer.Start();','')
    mudar(m,'if (_gpuBenchActive) return;', 'if (Suspended || _gpuBenchActive) return;')
    mudar(m,'RegisterHotKey(hwnd, HotkeyId, 0x0002 | 0x0004 | 0x4000, 0x4F);','')
    mudar(m,'        UpdateDashboard();\n\n        // A janela','\n        // A janela')
    mudar(m,'        if (msg == 0x0312','        if (!_started) return IntPtr.Zero;\n        if (msg == 0x0312')
    mudar(m,'SideStress.Text = running ? "rodando" : "parado";','SideStress.Text = running ? "stress ativo" : AnyBenchRunning ? "benchmark" : _ocRunning ? "estabilidade" : _netRunning ? "rede" : _bnSession != null ? "sessão" : "parado";')
    mudar(m,'        bool turnOn = box.IsChecked == true;','''        bool turnOn = box.IsChecked == true;
        if (!Confirm("Aplicar a alteração selecionada no Windows?")) { box.IsChecked = t.IsOn; return; }''')
    mudar(base/'MainWindow.Startup.cs','        bool turnOn = box.IsChecked == true;', '''        bool turnOn = box.IsChecked == true;
        if (!Confirm("Alterar a inicialização de " + item.Name + "?")) { box.IsChecked=item.Enabled;return; }''')
    lights=base/'MainWindow.Integ.cs'
    mudar(lights,'_ = ConnectAllAsync();','LightRunHint.Text="Clique em conectar para consultar os serviços locais.";')
    mudar(lights,'_lightRunning = true;', '_lightRunning = true; Console.WriteLine("RGB ON");')
    mudar(lights,'_lightRunning = false;', '_lightRunning = false; Console.WriteLine("RGB OFF");')
    mudar(lights,'if (_lightRunning) StopLighting(true);\n        await ConnectAllAsync();',
          'if (_linked) { DisconnectLights(); return; }\n        await ConnectAllAsync();')
    mudar(lights,'finally { _lightBusy = false; BtnLightConnect.IsEnabled = true; }',
          'finally { _lightBusy = false; BtnLightConnect.IsEnabled = true; _linked=true; BtnLightConnect.Content="DESCONECTAR"; }')
    for p in base.glob("MainWindow*.cs"):
        s=p.read_text('utf-8-sig')
        for nome,msg in {
            'BtnOcApply':'Aplicar os limites selecionados à GPU? Use Restaurar para desfazer.',
            'BtnOcReset':'Restaurar os limites padrão da GPU?',
            'BtnComDbRestore':'Restaurar as reservas de portas COM do backup?',
            'MakerReinstall':'Reinstalar o dispositivo selecionado?',
            'MakerInstallBundled':'Instalar o pacote de driver selecionado?',
            'BtnMakerBundleAll':'Instalar os pacotes de drivers seriais incluídos?',
            'BtnMakerIde':'Instalar ou atualizar a IDE selecionada?',
            'BtnMakerCache':'Modificar o cache de drivers?',
            'BtnOrgbOpen':'Iniciar ou abrir o serviço OpenRGB?',
            'BtnPlay':'Iniciar o jogo com os ajustes e programas auxiliares do perfil selecionado?',
            'BtnLightRun':'Iniciar a sincronização RGB? Encerre outros controladores dos mesmos LEDs antes de continuar.'
        }.items():
            guard={'BtnPlay':'_launchCts == null && ','BtnLightRun':'!_lightRunning && '}.get(nome,'')
            s=re.sub(r'(void '+nome+r'_Click\([^)]*\)\s*\{)',lambda m:m[1]+'\n        if ('+guard+'!Confirm("'+msg+'")) return;',s)
        p.write_text(s,'utf8')
    dash=base/'MainWindow.Dash.cs'
    mudar(dash, 'string Power, string Target);', '''string Power, string Target)
    {
        public double Percent => double.TryParse(Load.Replace("%", "").Trim(), out var n)
            ? Math.Clamp(n, 0, 100) : 0;
    }''')
    mudar(dash,'Nvml.ClockGraphics) : null;', 'Nvml.ClockGraphics) : RadeonClock();')
    mudar(dash,'        var firstC = data.Select(cpu)', '''        var firstGpu = data.Select(gpu).FirstOrDefault(v => v != null);
        if (firstGpu.HasValue && gNow.HasValue)
            DashChartValue2.Text += $"  ({gNow.Value-firstGpu.Value:+0.#;-0.#;0}{unit})";
        var firstC = data.Select(cpu)''')
    mudar(dash,'double Y(double v) =>','''DashChart.Background = Brushes.Transparent;
        DashChart.MouseMove -= InspectChart;
        _inspect = px => {
            int i=(int)Math.Round((px-left)*Math.Max(1,range-1)/plotW)-(range-data.Count);
            if (i<0 || i>=data.Count) return "Sem amostra";
            string Format(float? v) => v.HasValue ? $"{v:0.#}{unit}" : "—";
            return $"{data.Count-1-i} s atrás   CPU {Format(cpu(data[i]))}   GPU {Format(gpu(data[i]))}";
        };
        DashChart.MouseMove += InspectChart;
        double Y(double v) =>''')
    mudar(base/'App.xaml.cs','    private nint _container', '''    private Func<double,string>? _inspect;
    void InspectChart(object sender,System.Windows.Input.MouseEventArgs e) {
        DashChart.ToolTip=_inspect?.Invoke(e.GetPosition(DashChart).X);
    }
    private nint _container''')

    # Trocar rótulos sem modificar namespaces, pacotes, licenças ou algoritmos.
    rotulos={"RESET EXPLODE":"Harkness","RESET DESEMPENHO":"DESEMPENHO",
             "RESET BENCH":"Benchmark","RESET OTIMIZA":"Otimização","RESET DRIVER":"Drivers",
             "RESET JOGOS":"JOGOS","RESET MAKER":"MAKER","RESET FERRAMENTAS":"FERRAMENTAS",
             "RESET INTEGRAÇÃO":"Integração","RESET OC":"Overclock",
             "ResetExplode-Drivers":"OpenPeriferic-Drivers","pasta do ResetExplode":"pasta do Harkness"}
    visual(base)
    for arquivo in [*base.glob('*.xaml'), *base.glob('*.cs')]:
        t=arquivo.read_text('utf-8-sig').replace('Content="RESET EXPLODE"','Content="SISTEMA"')
        for de,para in rotulos.items():
            t=t.replace(de,para)
        arquivo.write_text(t,'utf8')
    caixa(base)

def build(local):
    with tempfile.TemporaryDirectory(prefix='exploder-') as tmp:
        base=Path(tmp)/'src'
        copiar(base,local)
        integrar(base)
        out=Path(tmp)/'publish'
        subprocess.run(['dotnet','publish',str(base/'ResetExplode.csproj'),'-c','Release','-r','win-x64',
            '--self-contained','true','-p:DebugType=None','-o',str(out)],check=True)
        shutil.copy2(base/'LICENSE',out/'LICENSE-ResetExplode.txt')
        shutil.copy2(base/'Drivers/LEIA-ME.md',out/'Drivers.md')
        result=subprocess.run([str(out/'OpenPeriferic.Exploder.exe'),'--verify'],timeout=60,capture_output=True)
        if result.returncode or result.stdout.count(b'PAGE ')!=21 or b'VERIFIED' not in result.stdout:
            raise RuntimeError(result.stderr.decode(errors="replace") or "Falha ao verificar as páginas nativas")
        print(result.stdout.decode("utf8"))
        shutil.copytree(out,DEST,dirs_exist_ok=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--origem',type=Path)
    build(parser.parse_args().origem)
