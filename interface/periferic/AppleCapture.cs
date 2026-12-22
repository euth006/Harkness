// Local adapter for RayrenSX/iPhoneMirror 1.8.x, public CoreApi.h (ABI 18).
// The installed GPLv3 runtime is loaded locally and is not redistributed.
using System;
using System.Text;
using System.IO;
using System.Net.NetworkInformation;
using System.Threading;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Windows.Forms;
using System.Drawing;

class AppleCapture {
    const string Dll = "iPhoneMirror.Core.dll";
    [DllImport("user32.dll")]
    static extern bool SetProcessDpiAwarenessContext(IntPtr context);
    const CallingConvention C = CallingConvention.Cdecl;
    static readonly string Root = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles),"iPhoneMirror");
    [StructLayout(LayoutKind.Sequential,CharSet=CharSet.Unicode)]
    struct Device {
        public uint size, version, id, port;
        public int state, usb, paired, access;
        [MarshalAs(UnmanagedType.ByValTStr,SizeConst=128)] public string uid;
        [MarshalAs(UnmanagedType.ByValTStr,SizeConst=128)] public string name;
        [MarshalAs(UnmanagedType.ByValTStr,SizeConst=64)] public string product;
        [MarshalAs(UnmanagedType.ByValTStr,SizeConst=32)] public string os;
        [MarshalAs(UnmanagedType.ByValTStr,SizeConst=32)] public string connection;
        [MarshalAs(UnmanagedType.ByValTStr,SizeConst=192)] public string status;
    }
    [StructLayout(LayoutKind.Sequential)]
    struct Options {
        public uint size,version,width,height,fps;
        public int audio;
        public float volume;
        public uint usbWidth,usbHeight,usbMode,decoderPreference,color;
    }
    [StructLayout(LayoutKind.Sequential,CharSet=CharSet.Unicode)]
    struct Status {
        public uint size,version,state,width,height;
        public double fps,latency;
        public ulong frames,packets;
        public uint rate,channels;
        public int failure,stage,error;
        [MarshalAs(UnmanagedType.ByValTStr,SizeConst=192)] public string message;
    }
    [DllImport("kernel32.dll",CharSet=CharSet.Unicode,SetLastError=true)]
    static extern IntPtr LoadLibraryEx(string path,IntPtr file,uint flags);
    [DllImport(Dll,CallingConvention=C)] static extern uint im_api_version();
    [DllImport(Dll,CallingConvention=C)] static extern int im_initialize();
    [DllImport(Dll,CallingConvention=C)] static extern void im_shutdown();
    [DllImport(Dll,CallingConvention=C)] static extern int im_refresh_devices([In,Out] Device[] items,ref uint count);
    [DllImport(Dll,CallingConvention=C)] static extern int im_refresh_devices_ex([In,Out] Device[] items,ref uint count,int metadata);
    [DllImport(Dll,CallingConvention=C)] static extern int im_refresh_wireless_devices([In,Out] Device[] items,ref uint count);
    [DllImport(Dll,CallingConvention=C)] static extern int im_wireless_receiver_start_ex(
        [MarshalAs(UnmanagedType.LPWStr)] string name,[MarshalAs(UnmanagedType.LPWStr)] string host,uint width,uint height,uint fps);
    [DllImport(Dll,CallingConvention=C,CharSet=CharSet.Unicode,ExactSpelling=true)]
    static extern int im_wireless_receiver_start_with_port(string name,string host,uint width,uint height,uint fps,uint port);
    [DllImport(Dll,CallingConvention=C,CharSet=CharSet.Unicode,ExactSpelling=true)]
    static extern int im_wireless_receiver_start_uxplay(string name,string host,string runtime,uint width,uint height,uint fps);
    [DllImport(Dll,CallingConvention=C)] static extern void im_wireless_receiver_stop();
    [DllImport(Dll,CallingConvention=C)] static extern int im_wireless_receiver_get_status(out int running,out int ready);
    [DllImport(Dll,CallingConvention=C)] static extern int im_session_create([MarshalAs(UnmanagedType.LPWStr)] string uid,ref Options options,out ulong session);
    [DllImport(Dll,CallingConvention=C)] static extern int im_wireless_session_create([MarshalAs(UnmanagedType.LPWStr)] string uid,ref Options options,out ulong session);
    [DllImport(Dll,CallingConvention=C)] static extern int im_session_get_status(ulong session,ref Status status);
    [DllImport(Dll,CallingConvention=C)] static extern int im_session_attach_preview(ulong session,IntPtr hwnd);
    [DllImport(Dll,CallingConvention=C)] static extern void im_session_detach_preview(ulong session,IntPtr hwnd);
    [DllImport(Dll,CallingConvention=C)] static extern int im_session_set_window_phone_frame(ulong session,IntPtr hwnd,int enabled);
    [DllImport(Dll,CallingConvention=C)] static extern int im_session_set_window_corner_profile(ulong session,IntPtr hwnd,float radius,float exponent);
    [DllImport(Dll,CallingConvention=C)] static extern int im_session_set_pipeline_preferences(ulong session,uint decoderPreference,uint color);
    [DllImport(Dll,CallingConvention=C)] static extern int im_session_stop(ulong session);
    [DllImport(Dll,CallingConvention=C)] static extern void im_session_destroy(ulong session);

    [StructLayout(LayoutKind.Sequential)]
    struct Frame {
        public uint size,version,width,height,stride,format;
        public long timestamp;
    }
    [DllImport(Dll,CallingConvention=C)] static extern int im_session_copy_latest_video_frame(ulong id, ref Frame frame, IntPtr data, ref uint bytes, uint w,uint h);
    [DllImport(Dll,CallingConvention=C)] static extern int im_is_libusb0_device_available([MarshalAs(UnmanagedType.LPWStr)] string uid,out int available);
    [DllImport(Dll,CallingConvention=C)] static extern int im_session_set_audio_volume(ulong id,float volume);
    [DllImport(Dll,CallingConvention=C)] static extern int im_session_set_audio_enabled(ulong id,int enabled);
    [DllImport(Dll,CallingConvention=C)] static extern int im_session_set_image_adjustments(ulong id,float brightness,float contrast,float saturation,float gamma);

    static readonly ManualResetEvent stopping=new ManualResetEvent(false);
    static bool stop { get { return stopping.WaitOne(0); } }

    // O handle não herdável fica aberto até o processo sair. O Windows encerra
    // apenas os descendentes desta captura, inclusive se o adaptador travar.
    [StructLayout(LayoutKind.Sequential)]
    struct JobLimits {
        public long processTime,jobTime;
        public uint flags;
        public UIntPtr minWorkingSet,maxWorkingSet;
        public uint activeProcesses;
        public UIntPtr affinity;
        public uint priority,scheduling;
        public ulong readOps,writeOps,otherOps,readBytes,writeBytes,otherBytes;
        public UIntPtr processMemory,jobMemory,peakProcess,peakJob;
    }
    [DllImport("kernel32.dll",SetLastError=true)]
    static extern IntPtr CreateJobObject(IntPtr attributes,string name);
    [DllImport("kernel32.dll",SetLastError=true)]
    static extern bool SetInformationJobObject(IntPtr job,int kind,ref JobLimits limits,int size);
    [DllImport("kernel32.dll",SetLastError=true)]
    static extern bool AssignProcessToJobObject(IntPtr job,IntPtr process);
    static void ProtectAirPlay(){
        const uint KILL_ON_JOB_CLOSE=0x2000;
        var limits=new JobLimits{flags=KILL_ON_JOB_CLOSE};
        IntPtr job=CreateJobObject(IntPtr.Zero,null);
        if(job==IntPtr.Zero || !SetInformationJobObject(job,9,ref limits,Marshal.SizeOf(limits))
                || !AssignProcessToJobObject(job,Process.GetCurrentProcess().Handle))
            throw new System.ComponentModel.Win32Exception(Marshal.GetLastWin32Error());
    }
    [DllImport("user32.dll")]
    static extern uint GetWindowThreadProcessId(IntPtr hwnd,out uint pid);
    static void WatchCapture(){
        // A leitura do pipe pode ficar pendente se outro processo herdar uma
        // cópia. Observe também o dono da prévia, sem depender do loop WinForms.
        var watchdog=new Thread(new ThreadStart(delegate(){
            if(panel!=IntPtr.Zero){
                uint pid;
                if(GetWindowThreadProcessId(panel,out pid)==0)stopping.Set();
                else try {
                    using(var parent=Process.GetProcessById((int)pid)){
                        while(!stopping.WaitOne(250)){
                            if(parent.HasExited){stopping.Set();break;}
                        }
                    }
                } catch(ArgumentException){stopping.Set();}
                  catch(System.ComponentModel.Win32Exception){} // ainda há o pipe
            }
            stopping.WaitOne();
            // Salvaguarda para EOF, Esc ou travamento em detach/stop/shutdown.
            // USB não pertence ao job: seu auxiliar pode terminar a restauração.
            Thread.Sleep(wireless?700:usbSessionActive?30000:2000);
            Process.GetCurrentProcess().Kill();
        }));
        watchdog.IsBackground=true;
        watchdog.Start();
        var input=new Thread(new ThreadStart(delegate(){
            try {
                string line;
                while((line=Console.ReadLine())!=null && line!="stop")commands.Enqueue(line);
            } catch(IOException){}
            finally {stopping.Set();}
        }));
        input.IsBackground=true;
        input.Start();
    }
    static uint fps=60,limit,projection,decoder,airHeight;
    static IntPtr panel;
    static bool separate=true, stream, borderless=true;
    static string receiver="Harkness";
    static readonly System.Collections.Concurrent.ConcurrentQueue<string> commands=new System.Collections.Concurrent.ConcurrentQueue<string>();

    static void Snapshot(){
        Frame f=new Frame{size=32,version=18};
        uint bytes=0;
        im_session_copy_latest_video_frame(session,ref f,IntPtr.Zero,ref bytes,0,0);
        if(bytes==0 || bytes>128*1024*1024)throw new Exception("Quadro indisponível.");
        IntPtr data=Marshal.AllocHGlobal((int)bytes);
        try {
            Check(im_session_copy_latest_video_frame(session,ref f,data,ref bytes,0,0));
            if(f.format!=1 || (ulong)f.stride*f.height>bytes)throw new Exception("Formato de quadro inválido.");
            string dir=Environment.GetFolderPath(Environment.SpecialFolder.MyPictures);
            if(String.IsNullOrEmpty(dir))throw new Exception("Pasta Imagens indisponível.");
            string name="Harkness-"+DateTime.Now.ToString("yyyyMMdd-HHmmss-fff")+".png";
            using(var bitmap=new Bitmap((int)f.width,(int)f.height,(int)f.stride,System.Drawing.Imaging.PixelFormat.Format32bppRgb,data))
                bitmap.Save(Path.Combine(dir,name),System.Drawing.Imaging.ImageFormat.Png);
            Console.WriteLine("Imagem salva em Imagens / "+name);
        } finally {Marshal.FreeHGlobal(data);}
    }
    static ulong session;
    static volatile bool usbSessionActive;
    static bool wireless,uxplay,startingReceiver;
    static void Check(int code) {
        if(code==0) return;
        string msg = wireless && code==-1 ? "Perfil AirPlay incompatível. Confira a resolução e os FPS." :
            wireless && code==-4 ? "Não foi possível abrir o receptor AirPlay. Verifique se há outra captura em execução." :
            code==-4 ? "O acesso de captura USB falhou. Feche os outros espelhadores e confira o filtro USB em Drivers." :
            code==-9 ? "O receptor bloqueou a captura por segurança do driver." :
            code==-10 ? "A configuração USB não está pronta. Reconecte o cabo." :
            code==-8 ? "O aparelho já está em uso." : "Não foi possível iniciar ou manter a sessão.";
        throw new Exception(msg+" ("+code+")");
    }
    static bool HasUsbFallback(Device d){
        // Uma consulta incompleta do serviço Apple pode omitir o pareamento. Consulte apenas
        // a existência do registro deste aparelho, nunca o conteúdo ou as chaves.
        if((d.state!=1 && d.state!=2) || d.usb==0 || String.IsNullOrEmpty(d.uid))return false;
        string id=d.uid.Replace("-","");
        if((id.Length!=24 && id.Length!=40) || !Array.TrueForAll(id.ToCharArray(),Uri.IsHexDigit))return false;
        string name=id.Length==24?id.Insert(8,"-"):id;
        string dir=Environment.GetFolderPath(Environment.SpecialFolder.CommonApplicationData);
        if(String.IsNullOrEmpty(dir) || !File.Exists(Path.Combine(dir,"Apple","Lockdown",name+".plist")))return false;
        int available;
        return im_is_libusb0_device_available(d.uid,out available)==0 && available!=0;
    }
    static Device Find(bool refresh=false,string expected=null) {
        Device[] items=new Device[16];
        uint n=(uint)items.Length;
        for(int i=0;i<n;i++){items[i].size=(uint)Marshal.SizeOf(typeof(Device));items[i].version=18;}
        int result;
        if(wireless)result=im_refresh_wireless_devices(items,ref n);
        else if(refresh){
            try {result=im_refresh_devices_ex(items,ref n,1);}
            catch(EntryPointNotFoundException){result=im_refresh_devices(items,ref n);}
        } else result=im_refresh_devices(items,ref n);
        // A API suspende a descoberta enquanto o Windows troca a configuração USB.
        if(!wireless && result==-10 && !refresh)return new Device();
        Check(result);
        Device selected=new Device();
        for(int i=0;i<n;i++) {
            if(String.IsNullOrEmpty(items[i].uid)||(!wireless && items[i].usb==0)) continue;
            if(expected!=null && !String.Equals(expected,items[i].uid,StringComparison.OrdinalIgnoreCase))continue;
            if(selected.uid!=null) throw new Exception("Há mais de um aparelho. Mantenha apenas o iPhone desejado conectado.");
            selected=items[i];
        }
        return selected;
    }
    static int StartReceiver(string host,uint width,uint height){
        // Há diferentes conjuntos de funções opcionais na mesma ABI 18.
        try {
            if(uxplay){
                string runtime=Path.Combine(Path.GetDirectoryName(host),"uxplay.exe");
                return im_wireless_receiver_start_uxplay(receiver,host,runtime,width,height,fps);
            }
            var listeners=IPGlobalProperties.GetIPGlobalProperties().GetActiveTcpListeners();
            if(Array.Exists(listeners,ep=>ep.Port==5001)){
                for(int port=5002;port<=5010;port++){
                    if(Array.Exists(listeners,ep=>ep.Port==port))continue;
                    Console.WriteLine("Porta TCP 5001 ocupada. Tentando AirPlay na porta "+port+".");
                    return im_wireless_receiver_start_with_port(receiver,host,width,height,fps,(uint)port);
                }
            }
        } catch(EntryPointNotFoundException){}
          catch(NetworkInformationException){}
        return im_wireless_receiver_start_ex(receiver,host,width,height,fps);
    }
    static int ReleaseSession(){
        if(session==0)return 0;
        if(!wireless && panel!=IntPtr.Zero)Console.WriteLine("USB_RESTORE");
        int code=im_session_stop(session);
        im_session_destroy(session);
        session=0;
        usbSessionActive=false;
        if(code!=0 && !wireless)Console.WriteLine("Reconecte o cabo para restaurar a conexão USB ("+code+").");
        return code;
    }
    static void Receive(int volume) {
        if(wireless) {
            startingReceiver=true;
            string host=uxplay ? Path.Combine(Root,"Wireless","UxPlay","iPhoneMirror.UxPlayHost.exe")
                               : Path.Combine(Root,"Wireless","iPhoneMirror.WirelessHost.exe");
            uint requested=limit==0?1920u:limit;
            uint height=airHeight==0?requested*9/16:airHeight;
            Check(StartReceiver(host,requested,height));
            var watch=Stopwatch.StartNew();
            while(!stop) {
                int running,ready;
                Check(im_wireless_receiver_get_status(out running,out ready));
                if(running==0)throw new Exception("O receptor AirPlay fechou ao iniciar. Confira os componentes e as portas em uso.");
                if(ready!=0) break;
                if(watch.ElapsedMilliseconds>10000) throw new Exception("O receptor AirPlay não iniciou. Feche outros receptores e confira o firewall.");
                stopping.WaitOne(150);
            }
            if(stop)return;
            startingReceiver=false;
            Console.WriteLine((panel!=IntPtr.Zero?"READY|":"")+(uxplay?"UxPlay":"AirPlay padrão")+" pronto. No iPhone, abra Espelhar a Tela e escolha "+receiver+".");
        } else Console.WriteLine("Aguardando o iPhone desbloqueado. Conecte o cabo de dados e toque em Confiar.");
        string expected=null;
        Stopwatch reconnect=null;
        var muxWait=new Stopwatch();
        while(!stop) {
            if(reconnect!=null && reconnect.ElapsedMilliseconds>=20000)
                throw new Exception("O mesmo iPhone não voltou a ficar disponível. Reconecte o cabo USB e desbloqueie o aparelho.");
            Device d=Find(false,expected);
            if(d.uid==null){muxWait.Reset();stopping.WaitOne(750);continue;}
            if(!wireless && (d.state==1 || (d.state==2 && d.paired==0 && d.access==0))){
                if(!muxWait.IsRunning)muxWait.Start();
                if(muxWait.ElapsedMilliseconds<4000 || !HasUsbFallback(d)){
                    Console.WriteLine(d.state==1?"O Windows detectou o iPhone, mas o serviço Apple não. Desbloqueie o aparelho e permita o acessório USB.":
                        "Aparelho encontrado. Desbloqueie o iPhone e confirme Confiar neste computador.");
                    stopping.WaitOne(1000);continue;
                }
                Console.WriteLine("iPhone pareado. Tentando captura direta pelo filtro USB…");
            } else if(!wireless && (d.state==0 || d.state==5)){
                muxWait.Reset();
                Console.WriteLine("Aparelho encontrado. Desbloqueie o iPhone e confirme Confiar neste computador.");
                stopping.WaitOne(1200);continue;
            }
            if(stop)return;
            Console.WriteLine("Aparelho detectado. Preparando o vídeo…");
            uint localLimit=wireless?0:limit;
            Options op=new Options { size=48,version=18,width=localLimit,height=localLimit,fps=fps,usbMode=projection,decoderPreference=decoder,audio=volume>0 ? 1:0,volume=volume/100f };
            int result=wireless ? im_wireless_session_create(d.uid,ref op,out session) : im_session_create(d.uid,ref op,out session);
            if(!wireless && result==-10 && session==0){
                expected=d.uid;
                if(reconnect==null)reconnect=Stopwatch.StartNew();
                Console.WriteLine("Aguardando a troca de configuração USB…");
                stopping.WaitOne(1000);continue;
            }
            Check(result);
            usbSessionActive=!wireless;
            if(stop)return;

            using(var window=new Preview(!wireless && reconnect==null,volume)) {
                Application.Run(window);
                if(window.retry && !stop){
                    expected=d.uid;
                    volume=window.currentVolume;
                    Console.WriteLine("USB_RETRY");
                    if(ReleaseSession()!=0 || stop)return;
                    muxWait.Reset();
                    reconnect=Stopwatch.StartNew();
                    stopping.WaitOne(1000);
                    continue;
                }
                if(window.error!=null) throw new Exception(window.error);
            }
            return;
        }
    }
    sealed class Preview : Form {
        readonly System.Windows.Forms.Timer timer=new System.Windows.Forms.Timer();
        readonly Stopwatch clock=Stopwatch.StartNew();
        IntPtr attached;
        bool embedded,full;
        long nextStatus;
        Rectangle normal;
        bool fitOnRestore;
        [DllImport("dwmapi.dll")]
        static extern int DwmSetWindowAttribute(IntPtr hwnd, int attr, ref int value, int size);
        protected override void OnHandleCreated(EventArgs e){
            base.OnHandleCreated(e);
            ApplyDwmFrame();
        }
        void ApplyDwmFrame(){
            // Windows 11 desenha seu próprio contorno mesmo sem a moldura WinForms.
            // Em versões anteriores os atributos não suportados retornam E_INVALIDARG.
            const int DWMWA_NCRENDERING_POLICY=2, DWMWA_WINDOW_CORNER_PREFERENCE=33, DWMWA_BORDER_COLOR=34;
            const int DWMNCRP_USEWINDOWSTYLE=0, DWMNCRP_DISABLED=1;
            const int DWMWA_COLOR_NONE=-2, DWMWA_COLOR_DEFAULT=-1;
            bool hidden=borderless || full;
            int policy=hidden?DWMNCRP_DISABLED:DWMNCRP_USEWINDOWSTYLE;
            DwmSetWindowAttribute(Handle,DWMWA_NCRENDERING_POLICY,ref policy,4);
            int corner=hidden?1:0, color=hidden?DWMWA_COLOR_NONE:DWMWA_COLOR_DEFAULT;
            DwmSetWindowAttribute(Handle,DWMWA_WINDOW_CORNER_PREFERENCE,ref corner,4);
            DwmSetWindowAttribute(Handle,DWMWA_BORDER_COLOR,ref color,4);
        }
        void ApplyFrame(){
            FormBorderStyle=borderless || full ? FormBorderStyle.None : FormBorderStyle.Sizable;
            if(IsHandleCreated)ApplyDwmFrame();
            if(borderless || full)RemoveFrame(attached);
            if(borderless && embedded)RemoveFrame(panel);
        }
        void RemoveFrame(IntPtr hwnd){
            if(hwnd==IntPtr.Zero)return;
            try {
                im_session_set_window_phone_frame(session,hwnd,0);
                im_session_set_window_corner_profile(session,hwnd,0f,2f);
            } catch(EntryPointNotFoundException){} // versões sem moldura de aparelho
        }
        protected override void WndProc(ref Message m){
            const int WM_NCHITTEST=0x84, HTCLIENT=1, HTCAPTION=2;
            const int WM_NCLBUTTONDBLCLK=0xA3, WM_LBUTTONDBLCLK=0x203, WM_NCRBUTTONUP=0xA5;
            if(m.Msg==WM_LBUTTONDBLCLK || (borderless && m.Msg==WM_NCLBUTTONDBLCLK && m.WParam==(IntPtr)HTCAPTION)){
                Command(full?"window":"full");
                return;
            }
            if(borderless && m.Msg==WM_NCRBUTTONUP && m.WParam==(IntPtr)HTCAPTION){
                ContextMenuStrip.Show(Cursor.Position);
                return;
            }
            base.WndProc(ref m);
            if(!borderless || full || m.Msg!=WM_NCHITTEST || m.Result!=(IntPtr)HTCLIENT)return;
            // Mantém o arraste e o redimensionamento sem desenhar uma moldura.
            const int HTLEFT=10, HTRIGHT=11, HTTOP=12, HTTOPLEFT=13, HTTOPRIGHT=14;
            const int HTBOTTOM=15, HTBOTTOMLEFT=16, HTBOTTOMRIGHT=17;
            Point p=PointToClient(new Point(unchecked((int)m.LParam.ToInt64())));
            bool left=p.X<6, right=p.X>=ClientSize.Width-6;
            if(p.Y<6)m.Result=(IntPtr)(left?HTTOPLEFT:right?HTTOPRIGHT:HTTOP);
            else if(p.Y>=ClientSize.Height-6)m.Result=(IntPtr)(left?HTBOTTOMLEFT:right?HTBOTTOMRIGHT:HTBOTTOM);
            else m.Result=(IntPtr)(left?HTLEFT:right?HTRIGHT:HTCAPTION);
        }
        void Panel(bool show){
            if(!separate || panel==IntPtr.Zero || embedded==show)return;
            if(show){
                Check(im_session_attach_preview(session,panel));
                embedded=true;
                if(borderless)RemoveFrame(panel);
                Console.WriteLine("PANEL");
            }else{
                im_session_detach_preview(session,panel);
                embedded=false;
            }
        }
        void FullScreen(bool enabled){
            if(enabled==full)return;
            if(WindowState!=FormWindowState.Normal)WindowState=FormWindowState.Normal;
            if(enabled)normal=new Rectangle(Location,ClientSize);
            full=enabled;
            ApplyFrame();
            if(full)Bounds=Screen.FromControl(this).Bounds;
            else {
                Location=normal.Location;
                ClientSize=normal.Size;
                if(fitOnRestore)FitVideo();
            }
        }
        void FitVideo(){
            if(width==0 || height==0)return;
            // A rotação do telefone também pode acontecer em tela cheia.
            if(full){fitOnRestore=true;return;}
            fitOnRestore=false;
            if(WindowState!=FormWindowState.Normal)return;
            var area=Screen.FromControl(this).WorkingArea;
            double scale=Math.Min(.85*area.Height/height,.85*area.Width/width);
            ClientSize=new Size(Math.Max(1,(int)Math.Round(scale*width)),Math.Max(1,(int)Math.Round(scale*height)));
            Location=new Point(area.Left+(area.Width-Width)/2,area.Top+(area.Height-Height)/2);
        }
        void Command(string cmd){
            if(cmd=="borderless 0" || cmd=="borderless 1"){
                borderless=cmd=="borderless 1";
                if(full && borderless && embedded)RemoveFrame(panel);
                if(!full){
                    var size=ClientSize;
                    ApplyFrame();
                    if(WindowState==FormWindowState.Normal)ClientSize=size;
                }
                return;
            }
            if(cmd=="panel 0" || cmd=="panel 1"){Panel(cmd=="panel 1");return;}
            if(cmd=="decoder 0" || cmd=="decoder 1" || cmd=="decoder 2"){
                uint preference=UInt32.Parse(cmd.Substring(8));
                try {
                    Check(im_session_set_pipeline_preferences(session,preference,0));
                    decoder=preference;
                    Console.WriteLine("Troca de decodificador solicitada. Aguarde o próximo quadro-chave.");
                } catch(EntryPointNotFoundException){
                    Console.WriteLine("Reinicie a captura para aplicar o decodificador nesta versão do receptor.");
                }
                return;
            }
            if(cmd=="shot"){Snapshot();return;}
            if(cmd=="window" || cmd=="full"){
                if(attached==IntPtr.Zero){
                    Check(im_session_attach_preview(session,Handle));
                    attached=Handle;
                    if(borderless || full)RemoveFrame(attached);
                }
                if(!Visible)Show();
                if(WindowState==FormWindowState.Minimized)WindowState=FormWindowState.Normal;
                Activate();
                FullScreen(cmd=="full");
                return;
            }
            string[] parts=cmd.Split(' ');
            if(parts[0]=="color" && parts.Length==5){
                int b=int.Parse(parts[1]),c=int.Parse(parts[2]),s=int.Parse(parts[3]),g=int.Parse(parts[4]);
                if(b>=-100 && b<=100 && c>=0 && c<=200 && s>=0 && s<=200 && g>=50 && g<=200)
                    Check(im_session_set_image_adjustments(session,b/100f,c/100f,s/100f,g/100f));
                return;
            }
            int v;
            if(parts.Length!=2 || !Int32.TryParse(parts[1],out v) || Math.Abs(v)>100)return;
            if(parts[0]=="volume" && v>=0){
                Check(im_session_set_audio_volume(session,v/100f));
                Check(im_session_set_audio_enabled(session,v>0?1:0));
                currentVolume=v;
            }
            if(parts[0]=="light")Check(im_session_set_image_adjustments(session,v/100f,1,1,1));
        }
        uint width,height;
        public string error;
        readonly bool canRetry;
        public bool retry;
        long videoStart=-1;
        public int currentVolume;
        public Preview(bool canRetry,int volume){
            this.canRetry=canRetry;
            currentVolume=volume;
            Text="Harkness • Captura";
            BackColor=Color.Black;
            ApplyFrame();
            ContextMenuStrip=new ContextMenuStrip();
            var toggle=ContextMenuStrip.Items.Add("Tela cheia    F11");
            ContextMenuStrip.Opening+=delegate {toggle.Text=full?"Voltar à janela    F11":"Tela cheia    F11";};
            toggle.Click+=delegate {Command(full?"window":"full");};
            ContextMenuStrip.Items.Add("Ajustar janela ao vídeo").Click+=delegate {
                FullScreen(false);
                WindowState=FormWindowState.Normal;
                FitVideo();
            };
            ClientSize=new Size(390,700);
            StartPosition=FormStartPosition.CenterScreen;
            KeyPreview=true;
            timer.Interval=100;
            timer.Tick+=Tick;
        }
        protected override void OnShown(EventArgs e){
            base.OnShown(e);
            ApplyDwmFrame();
            embedded=!stream && panel!=IntPtr.Zero && im_session_attach_preview(session,panel)==0;
            if(embedded)Console.WriteLine("PANEL");
            if(embedded && !separate)Hide();
            else {
                int result=im_session_attach_preview(session,Handle);
                if(result!=0){
                    error="Falha ao anexar a janela de vídeo ("+result+").";
                    Close();return;
                }
                attached=Handle;
                if(stream && panel!=IntPtr.Zero && im_session_attach_preview(session,panel)==0){
                    embedded=true;
                    Console.WriteLine("PANEL");
                }
            }
            ApplyFrame();
            timer.Start();
        }
        void Tick(object sender,EventArgs args){
            if(stop){Close();return;}
            string cmd;
            while(!stop && commands.TryDequeue(out cmd)){
                try{Command(cmd);}catch(Exception ex){Console.WriteLine(ex.Message);}
            }
            if(clock.ElapsedMilliseconds<nextStatus)return;
            nextStatus=clock.ElapsedMilliseconds+500;
            Status s=new Status {size=464,version=18};
            int result=im_session_get_status(session,ref s);
            if(result!=0 || s.state==7){
                // ABI 18: perda USB, desconexão, timeout ou escrita USB expirada.
                // Não reabra ao encerrar pelo iPhone (SystemClosed), Esc ou Parar.
                retry=canRetry && result==0 && (s.failure==1 || s.failure==8 || s.failure==9 || s.error==-116);
                error="Captura interrompida. Etapa "+s.stage+", erro "+(result!=0?result:s.error)+".";
                Close();return;
            }
            // O próprio telefone pode pedir a parada antes de chegar a Stopped.
            if(s.state==5 || s.state==6){Close();return;}
            if(s.frames==0){
                // Ativação e reenumeração USB ainda não são espera por vídeo.
                if(!wireless && (s.state==1 || s.state==2)){
                    videoStart=-1;
                    return;
                }
                if(videoStart<0)videoStart=clock.ElapsedMilliseconds;
                if(clock.ElapsedMilliseconds-videoStart>25000){error="Nenhum quadro recebido em 25 segundos.";Close();}
                return;
            }
            if(width!=s.width || height!=s.height){
                width=s.width;height=s.height;
                FitVideo();
            }
            if(panel!=IntPtr.Zero)
                Console.WriteLine(String.Format(System.Globalization.CultureInfo.InvariantCulture,"STATS|{0}|{1}|{2:F1}|{3:F1}|{4}|{5}",width,height,s.fps,s.latency,s.rate,s.channels));
            else Console.WriteLine("Captura ativa · "+width+" × "+height+" · "+s.fps.ToString("0.0")+" FPS");
        }
        protected override void OnFormClosing(FormClosingEventArgs e){
            if(error==null || wireless)stopping.Set();
            timer.Stop();
            if(panel!=IntPtr.Zero && error==null)Console.WriteLine("STOPPING");
            Hide();
            if(embedded){im_session_detach_preview(session,panel);embedded=false;}
            if(attached!=IntPtr.Zero){im_session_detach_preview(session,attached);attached=IntPtr.Zero;}
            base.OnFormClosing(e);
        }
        protected override void OnKeyDown(KeyEventArgs e){
            if(e.KeyCode==Keys.Escape){if(full)Command("window");else Close();}
            if(e.KeyCode==Keys.F11)Command(full?"window":"full");
            base.OnKeyDown(e);
        }
        protected override void Dispose(bool disposing){
            if(disposing){
                timer.Dispose();
                if(ContextMenuStrip!=null)ContextMenuStrip.Dispose();
            }
            base.Dispose(disposing);
        }
    }
    [STAThread]
    static int Main(string[] args){
        Console.OutputEncoding=new UTF8Encoding(false);
        try {
            if(args.Length!=2 && args.Length!=9 && args.Length!=10)return 1;
            uxplay=args[0]=="airplay-uxplay";
            wireless=args[0]=="airplay" || uxplay;
            if(!wireless && args[0]!="usb" && args[0]!="probe")return 1;
            if(args.Length>=9){
                if(args.Length==10)borderless=args[9]=="1";
                fps=UInt32.Parse(args[2]);
                if(fps<24 || fps>(args[0]=="usb"?120:60))return 1;
                panel=new IntPtr(Int64.Parse(args[3]));
                stream=args[4]=="2";
                separate=stream || args[4]=="1";
                limit=UInt32.Parse(args[5]);
                receiver=args[6];
                // USB: modo de projeção. AirPlay: altura anunciada (0 = 16:9 legado).
                if(wireless)airHeight=UInt32.Parse(args[7]);
                else projection=UInt32.Parse(args[7]);
                decoder=UInt32.Parse(args[8]);
                if(projection>1 || decoder>2)return 1;
            }
            if(args[0]!="probe")WatchCapture();
            if(LoadLibraryEx(Path.Combine(Root,Dll),IntPtr.Zero,0x1100)==IntPtr.Zero)
                throw new Exception("Não foi possível carregar o receptor instalado.");
            if(im_api_version()!=18 || Marshal.SizeOf(typeof(Device))!=1184 || Marshal.SizeOf(typeof(Status))!=464)
                throw new Exception("Versão incompatível. Verifique a versão do receptor local (API 18).");
            // Usa os pixels físicos do monitor, inclusive com escala do Windows acima de 100%.
            try {SetProcessDpiAwarenessContext(new IntPtr(-4));}
            catch(EntryPointNotFoundException){} // Windows anterior ao suporte por monitor v2
            if(wireless)ProtectAirPlay();
            Check(im_initialize());
            try {
                if(args[0]=="probe"){
                    var device=Find(true);
                    if(device.uid==null)Console.WriteLine("Nenhum iPhone no USB.");
                    else {
                        int available;
                        bool ok=im_is_libusb0_device_available(device.uid,out available)==0 && available!=0;
                        Console.WriteLine(device.name+" · "+device.product+" · iOS "+device.os);
                        string status=device.access!=0?"Acesso Apple autorizado":
                            HasUsbFallback(device)?"Registro de pareamento encontrado. Captura USB direta disponível":
                            device.state==1?"USB detectado, aguardando o serviço Apple":
                            device.paired!=0?"iPhone pareado. Desbloqueie o aparelho":"Desbloqueie o iPhone e toque em Confiar";
                        Console.WriteLine(status+" · "+(ok?"Filtro USB acessível":"Filtro USB sem acesso confirmado"));
                    }
                    return 0;
                }
                if(!stop)Receive(Math.Min(100,Math.Max(0,Int32.Parse(args[1]))));
            } finally {
                // Em falhas USB, deixe a biblioteca restaurar o aparelho antes
                // de armar o encerramento rápido. Parar/EOF ainda o arma na hora.
                if(wireless)stopping.Set();
                ReleaseSession();
                stopping.Set();
                if(wireless)im_wireless_receiver_stop();
                im_shutdown();
            }
            return 0;
        } catch(Exception ex){
            Console.WriteLine(ex.Message);
            // Só uma falha de inicialização admite tentar outro receptor automaticamente.
            return startingReceiver ? 3 : 1;
        }
    }
}
