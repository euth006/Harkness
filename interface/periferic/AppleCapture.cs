// Local adapter for RayrenSX/iPhoneMirror 1.8.x, public CoreApi.h (ABI 18).
// The installed GPLv3 runtime is loaded locally and is not redistributed.
using System;
using System.Text;
using System.IO;
using System.Threading;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Windows.Forms;
using System.Drawing;

class AppleCapture {
    const string Dll = "iPhoneMirror.Core.dll";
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
    [DllImport(Dll,CallingConvention=C)] static extern int im_refresh_wireless_devices([In,Out] Device[] items,ref uint count);
    [DllImport(Dll,CallingConvention=C)] static extern int im_wireless_receiver_start_ex(
        [MarshalAs(UnmanagedType.LPWStr)] string name,[MarshalAs(UnmanagedType.LPWStr)] string host,uint width,uint height,uint fps);
    [DllImport(Dll,CallingConvention=C)] static extern void im_wireless_receiver_stop();
    [DllImport(Dll,CallingConvention=C)] static extern int im_wireless_receiver_get_status(out int running,out int ready);
    [DllImport(Dll,CallingConvention=C)] static extern int im_session_create([MarshalAs(UnmanagedType.LPWStr)] string uid,ref Options options,out ulong session);
    [DllImport(Dll,CallingConvention=C)] static extern int im_wireless_session_create([MarshalAs(UnmanagedType.LPWStr)] string uid,ref Options options,out ulong session);
    [DllImport(Dll,CallingConvention=C)] static extern int im_session_get_status(ulong session,ref Status status);
    [DllImport(Dll,CallingConvention=C)] static extern int im_session_attach_preview(ulong session,IntPtr hwnd);
    [DllImport(Dll,CallingConvention=C)] static extern void im_session_detach_preview(ulong session,IntPtr hwnd);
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

    static volatile bool stop;
    static uint fps=60,limit,projection,decoder;
    static IntPtr panel;
    static bool separate=true;
    static string receiver="OpenPeriferic";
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
            string name="OpenPeriferic-"+DateTime.Now.ToString("yyyyMMdd-HHmmss-fff")+".png";
            using(var bitmap=new Bitmap((int)f.width,(int)f.height,(int)f.stride,System.Drawing.Imaging.PixelFormat.Format32bppRgb,data))
                bitmap.Save(Path.Combine(dir,name),System.Drawing.Imaging.ImageFormat.Png);
            Console.WriteLine("Imagem salva em Imagens / "+name);
        } finally {Marshal.FreeHGlobal(data);}
    }
    static ulong session;
    static bool wireless;
    static void Check(int code) {
        if(code==0) return;
        string msg = code==-4 ? "O acesso de captura USB falhou. Feche o iPhoneMirror e confira o filtro USB em Drivers." :
            code==-9 ? "O iPhoneMirror bloqueou a captura por segurança do driver." :
            code==-10 ? "A configuração USB não está pronta. Reconecte o cabo." :
            code==-8 ? "O aparelho já está em uso." : "Não foi possível iniciar ou manter a sessão.";
        throw new Exception(msg+" ("+code+")");
    }
    static Device Find() {
        Device[] items=new Device[16];
        uint n=(uint)items.Length;
        for(int i=0;i<n;i++){items[i].size=(uint)Marshal.SizeOf(typeof(Device));items[i].version=18;}
        Check(wireless ? im_refresh_wireless_devices(items,ref n) : im_refresh_devices(items,ref n));
        Device selected=new Device();
        for(int i=0;i<n;i++) {
            if(String.IsNullOrEmpty(items[i].uid)||(!wireless && items[i].usb==0)) continue;
            if(selected.uid!=null) throw new Exception("Há mais de um aparelho. Mantenha apenas o iPhone desejado conectado.");
            selected=items[i];
        }
        return selected;
    }
    static void Receive(int volume) {
        if(wireless) {
            string host=Path.Combine(Root,"Wireless","iPhoneMirror.WirelessHost.exe");
            Check(im_wireless_receiver_start_ex(receiver,host,1920,1080,60));
            var watch=Stopwatch.StartNew();
            while(!stop) {
                int running,ready;
                Check(im_wireless_receiver_get_status(out running,out ready));
                if(ready!=0) break;
                if(watch.ElapsedMilliseconds>10000) throw new Exception("O receptor AirPlay não iniciou. Feche outros receptores e confira o firewall.");
                Thread.Sleep(150);
            }
            if(stop)return;
            Console.WriteLine("AirPlay pronto. No iPhone, abra Espelhar a Tela e escolha "+receiver+".");
        } else Console.WriteLine("Aguardando o iPhone desbloqueado. Conecte o cabo de dados e toque em Confiar.");
        while(!stop) {
            Device d=Find();
            if(d.uid==null){Thread.Sleep(750);continue;}
            if(!wireless && d.paired==0 && d.access==0 && d.state<3){
                Console.WriteLine("Aparelho encontrado. Desbloqueie o iPhone e confirme Confiar neste computador.");
                Thread.Sleep(1200);continue;
            }
            if(stop)return;
            Console.WriteLine("Aparelho detectado. Preparando o vídeo…");
            Options op=new Options { size=48,version=18,width=limit,height=limit,fps=fps,usbMode=projection,decoderPreference=decoder,audio=volume>0 ? 1:0,volume=volume/100f };
            Check(wireless ? im_wireless_session_create(d.uid,ref op,out session) : im_session_create(d.uid,ref op,out session));
            if(stop)return;

            using(var window=new Preview()) {
                Application.Run(window);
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
        void Command(string cmd){
            if(cmd=="shot"){Snapshot();return;}
            if(cmd=="window" || cmd=="full"){
                if(attached==IntPtr.Zero){
                    Check(im_session_attach_preview(session,Handle));
                    attached=Handle;
                }
                if(!Visible)Show();
                if(WindowState==FormWindowState.Minimized)WindowState=FormWindowState.Normal;
                Activate();
                if((cmd=="full")!=full){
                    full=!full;
                    if(full){
                        if(WindowState!=FormWindowState.Normal)WindowState=FormWindowState.Normal;
                        normal=Bounds;
                        FormBorderStyle=FormBorderStyle.None;
                        Bounds=Screen.FromControl(this).Bounds;
                    } else {FormBorderStyle=FormBorderStyle.Sizable;Bounds=normal;}
                }
                return;
            }
            string[] parts=cmd.Split(' ');
            int v;
            if(parts.Length!=2 || !Int32.TryParse(parts[1],out v) || Math.Abs(v)>100)return;
            if(parts[0]=="volume" && v>=0){
                Check(im_session_set_audio_volume(session,v/100f));
                Check(im_session_set_audio_enabled(session,v>0?1:0));
            }
            if(parts[0]=="light")Check(im_session_set_image_adjustments(session,v/100f,1,1,1));
        }
        uint width,height;
        public string error;
        public Preview(){
            Text="OpenPeriferic • Captura";
            BackColor=Color.Black;
            ClientSize=new Size(390,700);
            StartPosition=FormStartPosition.CenterScreen;
            KeyPreview=true;
            timer.Interval=100;
            timer.Tick+=Tick;
        }
        protected override void OnShown(EventArgs e){
            base.OnShown(e);
            embedded=panel!=IntPtr.Zero && im_session_attach_preview(session,panel)==0;
            if(embedded)Console.WriteLine("PANEL");
            if(embedded && !separate)Hide();
            else {
                int result=im_session_attach_preview(session,Handle);
                if(result!=0){
                    error="Falha ao anexar a janela de vídeo ("+result+").";
                    Close();return;
                }
                attached=Handle;
            }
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
            if(im_session_get_status(session,ref s)!=0 || s.state==7 || s.state==6){
                error="Captura interrompida. Etapa "+s.stage+", erro "+s.error+".";
                Close();return;
            }
            if(s.frames==0){
                if(clock.Elapsed.TotalSeconds>25){error="Nenhum quadro recebido em 25 segundos.";Close();}
                return;
            }
            if(width!=s.width || height!=s.height){
                width=s.width;height=s.height;
                if(width>0 && height>0 && !full && WindowState==FormWindowState.Normal){
                    var area=Screen.FromControl(this).WorkingArea;
                    double scale=Math.Min(.85*area.Height/height,.85*area.Width/width);
                    ClientSize=new Size((int)(scale*width),(int)(scale*height));
                    CenterToScreen();
                }
            }
            if(panel!=IntPtr.Zero)
                Console.WriteLine(String.Format(System.Globalization.CultureInfo.InvariantCulture,"STATS|{0}|{1}|{2:F1}|{3:F1}|{4}|{5}",width,height,s.fps,s.latency,s.rate,s.channels));
            else Console.WriteLine("Captura ativa · "+width+" × "+height+" · "+s.fps.ToString("0.0")+" FPS");
        }
        protected override void OnFormClosing(FormClosingEventArgs e){
            timer.Stop();
            if(panel!=IntPtr.Zero)Console.WriteLine("STOPPING");
            if(embedded){im_session_detach_preview(session,panel);embedded=false;}
            if(attached!=IntPtr.Zero){im_session_detach_preview(session,attached);attached=IntPtr.Zero;}
            base.OnFormClosing(e);
        }
        protected override void OnKeyDown(KeyEventArgs e){
            if(e.KeyCode==Keys.Escape){if(full)Command("window");else Close();}
            if(e.KeyCode==Keys.F11)Command(full?"window":"full");
            base.OnKeyDown(e);
        }
        protected override void Dispose(bool disposing){if(disposing)timer.Dispose();base.Dispose(disposing);}
    }
    [STAThread]
    static int Main(string[] args){
        Console.OutputEncoding=new UTF8Encoding(false);
        try {
            if(args.Length!=2 && args.Length!=9)return 1;
            if(args.Length==9){
                fps=UInt32.Parse(args[2]);
                if(fps<24 || fps>(args[0]=="usb"?120:60))return 1;
                panel=new IntPtr(Int64.Parse(args[3]));
                separate=args[4]=="1";
                limit=UInt32.Parse(args[5]);
                receiver=args[6];
                projection=UInt32.Parse(args[7]);
                decoder=UInt32.Parse(args[8]);
                if(projection>1 || decoder>2)return 1;
            }
            if(LoadLibraryEx(Path.Combine(Root,Dll),IntPtr.Zero,0x1100)==IntPtr.Zero)
                throw new Exception("Não foi possível carregar o iPhoneMirror instalado.");
            if(im_api_version()!=18 || Marshal.SizeOf(typeof(Device))!=1184 || Marshal.SizeOf(typeof(Status))!=464)
                throw new Exception("Versão incompatível. Instale o Mirract 1.8.x com API 18.");
            Check(im_initialize());
            wireless=args[0]=="airplay";
            try {
                if(args[0]=="probe"){
                    var device=Find();
                    if(device.uid==null)Console.WriteLine("Nenhum iPhone no USB.");
                    else {
                        int available;
                        bool ok=im_is_libusb0_device_available(device.uid,out available)==0 && available!=0;
                        Console.WriteLine(device.name+" · "+device.product+" · iOS "+device.os);
                        Console.WriteLine((device.access!=0?"Acesso Apple autorizado":"Verifique a autorização Apple")+" · "+(ok?"Filtro USB acessível":"Filtro USB sem acesso confirmado"));
                    }
                    return 0;
                }
                var input=new Thread(new ThreadStart(delegate(){
                    string line;
                    while((line=Console.ReadLine())!=null && line!="stop")commands.Enqueue(line);
                    stop=true;
                }));
                input.IsBackground=true;
                input.Start();
                Receive(Math.Min(100,Math.Max(0,Int32.Parse(args[1]))));
            } finally {
                if(session!=0){
                    int code=im_session_stop(session);
                    im_session_destroy(session);
                    if(code!=0)Console.WriteLine("Reconecte o cabo para restaurar a conexão USB ("+code+").");
                }
                if(wireless)im_wireless_receiver_stop();
                im_shutdown();
            }
            return 0;
        } catch(Exception ex){Console.WriteLine(ex.Message);return 1;}
    }
}
