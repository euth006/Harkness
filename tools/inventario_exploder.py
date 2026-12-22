"""Inventário estático de origem, incluindo XAML e controles criados em C#."""
import csv
import hashlib
import json
import re
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

def inventario(origem, destino):
    destino.mkdir(parents=True,exist_ok=True)
    dados=[]
    hashes={}
    for p in sorted(origem.rglob("*")):
        nome=p.relative_to(origem).as_posix()
        if not p.is_file() or nome.split('/')[0] in ('.git','bin','obj','.vs'):
            continue
        bruto=p.read_bytes()
        hashes[nome]=hashlib.sha256(bruto).hexdigest()
        def registrar(linha,tipo,controle,eventos=''):
            origem="Módulo nativo • "+nome
            estado="Incluído, requer validação funcional"
            teste="Não"
            if nome=="App.xaml.cs" or any(x in eventos for x in ("Min_Click","Max_Click","Close_Click","Theme_Click")):
                origem="ui/janela.py + native/Exploder/App.xaml.cs"
                estado="Substituído pela janela e pelo tema do Qt"
            elif nome=="MainWindow.xaml" and "Checked=Nav_Checked" in eventos:
                estado="Página incluída"
                teste="Navegação sem ações de hardware"
            elif tipo=="NuGet":
                estado="Dependência da compilação"
                teste="Compilação"
            dados.append([controle[:160],nome,linha,tipo,eventos[:300],origem,estado,teste])
        if p.suffix=='.xaml':
            xml=bruto.decode('utf-8-sig')
            ET.fromstring(xml)
            for m in re.finditer(r'<([\w.:]+)\b([^<>]*)>',re.sub(r'<!--.*?-->',lambda x:'\n'*x[0].count('\n'),xml,flags=re.S)):
                tag,attrs=m.groups()
                a=dict(re.findall(r'([\w:.]+)="([^"]*)"',attrs))
                eventos='; '.join(k+'='+v for k,v in a.items() if re.match(r'^\w+_\w+$',v))
                if eventos or 'x:Name' in a or tag in ('Button','CheckBox','MenuItem','TextBox','PasswordBox','RadioButton','ComboBox','ToggleButton','ProgressBar','Slider','Canvas','DataGrid','ListBox','KeyBinding','Expander','ContextMenu','Polygon','Polyline','Path'):
                    registrar(xml.count('\n',0,m.start())+1,tag,a.get('x:Name') or a.get('Content') or a.get('Header') or tag,eventos)
        elif p.suffix=='.cs':
            for n,line in enumerate(bruto.decode('utf-8-sig').splitlines(),1):
                t=line.strip()
                if not t or t.startswith('//'): continue
                for tipo,rx in [('Método',r'^(public|private|internal|protected|static)\b.*?\b\w+\s*\('),
                    ('Dinâmico',r'new (?:\w+\.)*(Button|RadioButton|MenuItem|ToggleButton|ComboBox|TextBox|CheckBox|Slider|ProgressBar|Canvas|TextBlock|Border|Grid|StackPanel|Path|Polygon|Polyline|Ellipse|Rectangle)\b'),
                    ('Evento',r'\.\w+\s*\+='),('Confirmação',r'MessageBox\.Show|Confirm\('),
                    ('Atalho',r'HotKey|KeyDown'),('Estado',r'IsEnabled\s*=|IsIndeterminate\s*=|\bcatch\b|\.Visibility\s*='),
                    ('Operação',r'Process\.Start|Registry\.|SetValue\(|\.Delete\(|\.Kill\(|RunElevated|\.StartAsync\(')]:
                    if re.search(rx,t):registrar(n,tipo,t)
        elif p.suffix=='.csproj':
            for dep in ET.fromstring(bruto).iter('PackageReference'):
                registrar('', 'NuGet',dep.get('Include'),dep.get('Version'))
    (destino/'origem.json').write_text(json.dumps(hashes,indent=2,ensure_ascii=False),encoding='utf8')
    with (destino/'matriz.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f,delimiter=';')
        w.writerow(['Funcionalidade','Arquivo original','Linha','Tipo','Eventos','Implementação atual','Situação','Testado'])
        w.writerows(dados)
    print(len(hashes),'arquivos,',len(dados),'entradas')

if __name__=='__main__':
    inventario(Path(sys.argv[1]),Path('docs/exploder'))
