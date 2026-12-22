using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Interop;
using System.Windows.Media;
using System.Windows.Media.Animation;
using System.Runtime.InteropServices;
using System.Diagnostics;
using System.Text;

namespace ResetExplode;

// Backend privado. Só cria a superfície de vídeo se houver um contêiner do Qt.
public partial class App : Application
{
    internal static bool CheckOnly;
    protected override void OnStartup(StartupEventArgs e)
    {
        base.OnStartup(e);
        Console.SetOut(new System.IO.StreamWriter(Console.OpenStandardOutput(),new UTF8Encoding(false)){ AutoFlush=true });
        Console.SetIn(new System.IO.StreamReader(Console.OpenStandardInput(),Encoding.UTF8));
        ShutdownMode = ShutdownMode.OnExplicitShutdown;
        try
        {
            CheckOnly = e.Args.Contains("--verify");
            if (CheckOnly && e.Args.Length==1)
            {
                var test = new MainWindow();
                test.VerifyPages();
                test.Close();
                Shutdown(0);
                return;
            }
            if (e.Args.Length < 3 || !long.TryParse(e.Args[0],out var parent) ||
                !int.TryParse(e.Args[1],out int pid) || !ResetExplode.MainWindow.ValidParent((nint)parent,pid))
                throw new InvalidOperationException("Contêiner Qt inválido.");
            var window = new MainWindow();
            MainWindow = window;
            window.Mount((nint)parent,e.Args[2]);
            if(CheckOnly)window.VerifyPages();
            _ = Task.Run(async () => {
                while (await Console.In.ReadLineAsync() is string command)
                {
                    // Um comando com erro não pode parar a leitura: é por ela que se sabe que o Harkness fechou.
                    try { await Dispatcher.InvokeAsync(()=>window.Command(command)); }
                    catch(Exception ex) { Console.Error.WriteLine(ex.ToString()); }
                    if(command=="exit")return;
                }
                // Sem o Harkness ninguém mais encerra este processo: a limpeza tem 5 s para terminar.
                _ = Dispatcher.InvokeAsync(window.Encerrar);
                await Task.Delay(5000);
                Environment.Exit(0);
            });
        }
        catch(Exception ex)
        {
            Console.Error.WriteLine(ex.ToString());
            Shutdown(1);
        }
    }
}

public partial class MainWindow
{
    [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(nint hwnd,out uint pid);
    [DllImport("user32.dll")] static extern nint SetParent(nint child,nint parent);
    [DllImport("user32.dll")] static extern nint GetParent(nint child);
    [DllImport("user32.dll")] static extern nint SetWindowLongPtrW(nint hwnd,int index,nint style);
    [DllImport("user32.dll")] static extern bool GetClientRect(nint hwnd,out NativeRect rect);
    [DllImport("user32.dll")] static extern bool MoveWindow(nint hwnd,int x,int y,int width,int height,bool repaint);
    internal static bool ValidParent(nint h,int pid) => GetWindowThreadProcessId(h,out uint p)!=0 && p==pid;
    private nint _container, _child;
    private bool _oculto;
    private bool Busy => TestRunning || AnyBenchRunning || _ocRunning || _bnSession!=null || _netRunning ||
                         _appsBusy || _drvBusy || _makerBusy || _launchCts!=null || _lightBusy;
    private bool Suspended => _oculto && !Busy && _overlayTimer?.IsEnabled!=true && !_lightRunning;
    private bool Confirm(string action) => MessageBox.Show(this,action,"Harkness | Exploder",
        MessageBoxButton.YesNo,MessageBoxImage.Warning,MessageBoxResult.No)==MessageBoxResult.Yes;

    internal void VerifyPages()
    {
        var pages=new [] { PAGES_LIST };
        foreach(var name in pages){
            var nav=(System.Windows.Controls.RadioButton)FindName("Nav"+name[4..]);
            nav.IsChecked=true;
            if(pages.Count(p=>FindName(p) is FrameworkElement f && f.Visibility==Visibility.Visible)!=1 ||
                FindName(name) is not FrameworkElement item || item.Visibility!=Visibility.Visible)
                throw new InvalidOperationException(name);
            VerifyWheel(item);
            Console.WriteLine("PAGE "+name);
        }
        NavDash.IsChecked=true;
        foreach(var group in new[]{GrpExplode,GrpGames,GrpPerf,GrpTools,GrpMaker}){
            group.IsChecked=true;
            group.IsChecked=false;
        }
        GrpExplode.IsChecked=true;
        Console.WriteLine("VERIFIED");
    }
    private ScrollViewer? _rolando;
    private int _giro;
    private static DependencyObject? Acima(DependencyObject d) =>
        (d is Visual ? VisualTreeHelper.GetParent(d) : null) ?? LogicalTreeHelper.GetParent(d);
    private static bool Anda(ScrollViewer v,int delta) =>
        delta>0 ? v.VerticalOffset>0.5 : v.VerticalOffset<v.ScrollableHeight-0.5;
    /// <summary>A roda rola a página: nunca muda um controle nem para numa lista que já chegou ao fim.</summary>
    protected override void OnPreviewMouseWheel(MouseWheelEventArgs e)
    {
        ScrollViewer? alvo=null;
        bool continua=false;
        for(var d=e.OriginalSource as DependencyObject;d!=null;d=Acima(d)){
            if(d is ComboBox { IsDropDownOpen: true })return;
            if(d is not ScrollViewer v || !Anda(v,e.Delta))continue;
            alvo??=v;
            // A página já estava rolando: uma lista que passa sob o cursor não toma a roda no meio.
            if(v==_rolando && e.Timestamp-_giro<350)continua=true;
        }
        if(continua)alvo=_rolando;
        e.Handled=true;
        if(alvo==null)return;
        (_rolando,_giro)=(alvo,e.Timestamp);
        alvo.RaiseEvent(new MouseWheelEventArgs(e.MouseDevice,e.Timestamp,e.Delta){ RoutedEvent=MouseWheelEvent, Source=alvo });
    }
    private static IEnumerable<DependencyObject> Dentro(DependencyObject d)
    {
        for(int i=0;i<VisualTreeHelper.GetChildrenCount(d);i++){
            var f=VisualTreeHelper.GetChild(d,i);
            yield return f;
            foreach(var n in Dentro(f))yield return n;
        }
    }
    /// <summary>Gira a roda sobre cada elemento da página, nos dois sentidos, e exige que algo role e nada mude.</summary>
    private void VerifyWheel(FrameworkElement pagina)
    {
        pagina.UpdateLayout();
        int tempo=0;
        foreach(var alvo in new DependencyObject[]{pagina}.Concat(Dentro(pagina)).OfType<UIElement>().Where(u=>u.IsVisible).ToList()){
            var caminho=new List<DependencyObject>();
            for(DependencyObject? d=alvo;d!=null;d=Acima(d))caminho.Add(d);
            var areas=caminho.OfType<ScrollViewer>().Where(v=>v.ScrollableHeight>1).ToList();
            foreach(int delta in new[]{-120,120}){
                foreach(var v in areas){ if(delta<0)v.ScrollToTop(); else v.ScrollToBottom(); v.UpdateLayout(); }
                var antes=areas.Select(v=>v.VerticalOffset).ToList();
                object? Valor(DependencyObject d)=>d is System.Windows.Controls.Primitives.Selector s ? s.SelectedIndex : d is System.Windows.Controls.Primitives.RangeBase r ? r.Value : null;
                var valores=caminho.Where(d=>d is not System.Windows.Controls.Primitives.ScrollBar).Select(Valor).ToList();
                if(alvo is ComboBox combo)combo.Focus();
                var e=new MouseWheelEventArgs(Mouse.PrimaryDevice,tempo+=1000,delta){ RoutedEvent=PreviewMouseWheelEvent };
                alvo.RaiseEvent(e);
                if(!e.Handled)alvo.RaiseEvent(new MouseWheelEventArgs(Mouse.PrimaryDevice,tempo,delta){ RoutedEvent=MouseWheelEvent });
                foreach(var v in areas)v.UpdateLayout();
                string onde=pagina.Name+" "+alvo.GetType().Name+" "+(alvo as FrameworkElement)?.Name+" "+delta;
                if(areas.Count>0 && areas.Select(v=>v.VerticalOffset).SequenceEqual(antes))throw new InvalidOperationException("Rolagem parada: "+onde);
                if(!caminho.Where(d=>d is not System.Windows.Controls.Primitives.ScrollBar).Select(Valor).SequenceEqual(valores))throw new InvalidOperationException("Valor mudou: "+onde);
            }
            foreach(var v in areas)v.ScrollToTop();
        }
    }
    private Action? _limpar;
    /// <summary>Para testes, sensores e luzes uma única vez, seja qual for a forma de a janela sumir, e encerra.</summary>
    internal void Encerrar()
    {
        var limpar=_limpar;
        _limpar=null;
        try { limpar?.Invoke(); }
        catch(Exception ex) { Console.Error.WriteLine(ex.ToString()); }
        Application.Current.Shutdown(0);
    }
    internal void Mount(nint parent,string colors)
    {
        _container=parent;
        _child=new WindowInteropHelper(this).EnsureHandle();
        SetWindowLongPtrW(_child,-16,(nint)0x46000000); // WS_CHILD | CLIPSIBLINGS | CLIPCHILDREN
        SetParent(_child,parent);
        if(GetParent(_child)!=parent)throw new InvalidOperationException("Falha ao integrar janela.");
        // Se o Harkness morre, o Windows destrói esta janela por fora e o evento Closed não acontece.
        HwndSource.FromHwnd(_child).Disposed+=(_,_)=>Encerrar();
        Palette(colors);
        LayoutUpdated+=(_,_)=>Cartao.Seguir();
        SizeChanged+=(_,_)=>Acender();
        Show();
        ResizePanel();
        Console.WriteLine("READY "+_child);
    }
    private bool _started;
    private async void ActivatePanel()
    {
        if (_started || App.CheckOnly || _oculto) return;
        _started=true;
        RegisterHotKey(_child,HotkeyId,0x0002 | 0x0004 | 0x4000,0x4F);
        SnapshotUsb();
        RefreshDrives();
        _timer.Start();
        await LoadHardwareAsync();
    }
    private (int,int,double,double) _lastSize;
    void ResizePanel()
    {
        if(!GetClientRect(_container,out var r))return;
        var dpi=VisualTreeHelper.GetDpi(this);
        var size=(r.Right,r.Bottom,dpi.DpiScaleX,dpi.DpiScaleY);
        if(r.Right<1 || r.Bottom<1 || size==_lastSize)return;
        _lastSize=size;
        MoveWindow(_child,0,0,r.Right,r.Bottom,true);
        double scale=Math.Clamp(Math.Min(r.Right/dpi.DpiScaleX/864,r.Bottom/dpi.DpiScaleY/600),.48,1);
        Root.LayoutTransform=new ScaleTransform(scale,scale);
        StressStats.Columns=r.Right/dpi.DpiScaleX/scale<1000?4:8;
    }
    private Color _fundo=Color.FromRgb(7,8,12);
    private bool _movimento=true;
    void Palette(string colors)
    {
        var values=colors.Split(',');
        string[] keys={"Bg","Panel","Card","Hover","Fg","Muted","Faint","Line","LineStrong","Ink"};
        if(values.Length!=keys.Length+2)return;
        ThemeManager.Apply(false);
        var res=Application.Current.Resources;
        void Cor(object chave,Color cor){ var b=new SolidColorBrush(cor); b.Freeze(); res[chave]=b; }
        Color Ler(int i)=>(Color)ColorConverter.ConvertFromString(values[i]);
        Color Branco(byte a)=>Color.FromArgb(a,255,255,255);
        for(int i=0;i<keys.Length;i++)Cor(keys[i],Ler(i));
        _fundo=Ler(0);
        Cor("Base",_fundo);
        // Sobre o vidro, superfícies e linhas são véus: a luz continua passando.
        Cor("Bg",Color.FromArgb(72,0,0,0));
        Cor("Panel",Branco(14));
        Cor("Hover",Branco(30));
        Cor("Alto",Branco(24));
        Cor("Alto2",Branco(40));
        Cor("Line",Branco(20));
        Cor("LineStrong",Branco(46));
        Cor("Claro",Color.FromRgb(242,242,246));
        Cor("Traco",Color.FromRgb(72,73,85));
        Cor("Opaco",Color.FromRgb(29,30,39));
        Cor("AvisoVeu",Color.FromArgb(56,255,154,31));
        Cor("Aviso",Color.FromRgb(255,154,31));
        Cor("ThumbBrush",Branco(46));
        Cor("ThumbHover",Branco(90));
        Cor("ThumbDrag",Branco(120));
        Cor(SystemColors.ControlBrushKey,Colors.Transparent);
        Cor(SystemColors.HighlightBrushKey,Branco(30));
        Cor(SystemColors.InactiveSelectionHighlightBrushKey,Branco(30));
        Cor("OpAccent",Ler(values.Length-2));
        Acender();
    }

    private string _luz="";
    /// <summary>luz x y largura altura transparente movimento: posição do painel na janela do Qt, em pixels.</summary>
    void Iluminar(string texto)
    {
        var n=texto.Split(' ');
        if(n.Length!=6 || !n.Take(4).All(v=>int.TryParse(v,out _)))return;
        _movimento=n[5]=="1";
        var dpi=VisualTreeHelper.GetDpi(this);
        string chave=string.Join(' ',n.Take(5))+dpi.DpiScaleX;
        if(chave==_luz)return;
        _luz=chave;
        Luz.Origem=new Point(int.Parse(n[0])/dpi.DpiScaleX,int.Parse(n[1])/dpi.DpiScaleY);
        Luz.Ligada=n[4]=="1";
        var janela=new Size(int.Parse(n[2])/dpi.DpiScaleX,int.Parse(n[3])/dpi.DpiScaleY);
        if(janela!=Luz.Janela || Luz.Nitida==null)Luz.Desenhar(janela,_fundo);
        Acender();
    }
    void Acender()
    {
        if(Luz.Nitida==null)Luz.Desenhar(new Size(1390,855),_fundo);
        Cartao.Raiz=this;
        Background=Luz.Pincel(Luz.Nitida!,new Rect(0,0,Math.Max(1,ActualWidth),Math.Max(1,ActualHeight)));
        Cartao.Refazer();
    }

    private string _pagina="PageDash";
    /// <summary>Avisa o Qt, que marca o item na barra lateral, e faz a página entrar em 220 ms.</summary>
    void PaginaMudou(string pagina)
    {
        if(_container!=0)Console.WriteLine("NAV "+pagina);
        if(pagina==_pagina)return;
        _pagina=pagina;
        if(!_movimento || !SystemParameters.ClientAreaAnimation || FindName(pagina) is not FrameworkElement f)return;
        var sobe=new TranslateTransform();
        f.RenderTransform=sobe;
        var curva=new QuinticEase{EasingMode=EasingMode.EaseOut};
        var tempo=TimeSpan.FromMilliseconds(220);
        sobe.BeginAnimation(TranslateTransform.YProperty,new DoubleAnimation(8,0,tempo){EasingFunction=curva,FillBehavior=FillBehavior.Stop});
        f.BeginAnimation(OpacityProperty,new DoubleAnimation(0,1,tempo){EasingFunction=curva,FillBehavior=FillBehavior.Stop});
    }
    internal void Command(string command)
    {
        switch(command){
            case "health":
                Console.WriteLine($"HEALTH {_dash.Count} {DashChart.Children.Count} {_monitor.Rows.Count} {Root.ActualWidth} {Root.ActualHeight}");
                break;
            case "resize": ResizePanel();break;
            case "hide": _oculto=true;break;
            case "show":
                _oculto=false;
                ResizePanel();
                if(!_started && !App.CheckOnly)
                    Dispatcher.InvokeAsync(ActivatePanel,System.Windows.Threading.DispatcherPriority.Background);
                break;
            case "quit":
                if(Busy || _lightRunning || _overlayTimer?.IsEnabled==true)
                    Console.WriteLine("BUSY");
                else Close();
                break;
            case "exit": Close();break;
            default:
                if(command.StartsWith("palette "))Palette(command[8..]);
                else if(command.StartsWith("luz "))Iluminar(command[4..]);
                else if(command.StartsWith("nav Page") && FindName("Nav"+command[8..]) is System.Windows.Controls.RadioButton nav)
                    nav.IsChecked=true;
                break;
        }
    }
    private bool _linked;
    private void DisconnectLights()
    {
        ShutdownInteg();
        _cue=null; _corsair=null; _orgb=null; _razer=null;
        _devsByBackend.Clear();
        RebuildLightList();
        _linked=false;
        BtnLightConnect.Content="Conectar tudo";
        LightRunHint.Text="Integrações desconectadas.";
    }
}


