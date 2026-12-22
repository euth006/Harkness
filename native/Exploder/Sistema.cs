using System.Diagnostics;
using System.IO;
using System.Text.RegularExpressions;
using System.Windows;

namespace ResetExplode;

public partial class MainWindow
{
    private sealed record PowerPlan(Guid Id,string Name);
    private Guid? _previousPlan;
    private bool _planBusy;

    private static async Task<string> PowerCfgAsync(params string[] args)
    {
        var start=new ProcessStartInfo(Path.Combine(Environment.SystemDirectory,"powercfg.exe")){
            UseShellExecute=false,RedirectStandardOutput=true,CreateNoWindow=true
        };
        foreach(var arg in args)start.ArgumentList.Add(arg);
        using var process=Process.Start(start) ?? throw new IOException("Powercfg indisponível.");
        var output=process.StandardOutput.ReadToEndAsync();
        using var timeout=new CancellationTokenSource(TimeSpan.FromSeconds(12));
        try { await process.WaitForExitAsync(timeout.Token); }
        catch(OperationCanceledException){ if(!process.HasExited)process.Kill(); throw new TimeoutException("Tempo de consulta excedido."); }
        if(process.ExitCode!=0)throw new IOException("Windows recusou o comando de energia.");
        return await output;
    }

    private async Task PlansAsync(Guid? target=null)
    {
        if (_planBusy || App.CheckOnly)return;
        _planBusy=true;
        OpPlans.IsEnabled=false;
        try {
            var plans=new List<PowerPlan>();
            var list=await PowerCfgAsync("/list");
            foreach(Match m in Regex.Matches(list,@"(?im)([\da-f]{8}(?:-[\da-f]{4}){3}-[\da-f]{12})\s+\((.+)\)"))
                plans.Add(new PowerPlan(Guid.Parse(m.Groups[1].Value),m.Groups[2].Value));
            async Task<Guid> Active(){
                var text=await PowerCfgAsync("/getactivescheme");
                return Guid.Parse(Regex.Match(text,@"(?i)[\da-f]{8}(?:-[\da-f]{4}){3}-[\da-f]{12}").Value);
            }
            var current=await Active();
            if(target is Guid id && id!=current){
                var plan=plans.First(p=>p.Id==id);
                if(Confirm($"Ativar o plano de energia “{plan.Name}”?")){
                    await PowerCfgAsync("/setactive",id.ToString());
                    if(await Active()!=id)throw new IOException("Plano ativo não confirmado.");
                    _previousPlan=current;
                    current=id;
                }
            }
            OpPlan.ItemsSource=plans;
            OpPlan.SelectedItem=plans.FirstOrDefault(p=>p.Id==current);
            OpPlanStatus.Text=OpPlan.SelectedItem is PowerPlan selected ? "Ativo • "+selected.Name : "Plano ativo não identificado.";
            OpUndo.IsEnabled=plans.Any(p=>p.Id==_previousPlan);
        } catch(Exception ex){OpPlanStatus.Text=ex.Message;}
        finally{_planBusy=false; OpPlans.IsEnabled=true;}
    }
    private async void Plan_Click(object sender,RoutedEventArgs e){
        if(OpPlan.SelectedItem is PowerPlan plan) await PlansAsync(plan.Id);
    }
    private async void UndoPlan_Click(object sender,RoutedEventArgs e)=>await PlansAsync(_previousPlan);

    private async void RestoreInf_Click(object sender,RoutedEventArgs e)
    {
        if(_drvBusy || App.CheckOnly)return;
        var dlg=new Microsoft.Win32.OpenFileDialog{
            Title="Selecione um driver do seu backup",Filter="Driver do Windows (*.inf)|*.inf",
            InitialDirectory=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments),"ResetExplode-Drivers"),
            CheckFileExists=true
        };
        if(dlg.ShowDialog(this)!=true || !dlg.FileName.EndsWith(".inf",StringComparison.OrdinalIgnoreCase))return;
        if(!Confirm($"Adicionar este pacote ao Windows e instalar em dispositivos compatíveis?\n\n{dlg.FileName}\n\nUse apenas um backup confiável. A troca pode exigir reinicialização."))return;
        DrvBusy(true);
        try {
            var info=new ProcessStartInfo(Path.Combine(Environment.SystemDirectory,"pnputil.exe")){UseShellExecute=true,Verb="runas"};
            foreach(var arg in new[]{"/add-driver",dlg.FileName,"/install"})info.ArgumentList.Add(arg);
            using var p=await Task.Run(()=>Process.Start(info)) ?? throw new IOException("Não foi possível iniciar o instalador.");
            await p.WaitForExitAsync();
            DrvSet(p.ExitCode switch {
                0 => "Pacote processado. Confira a versão ativa ao atualizar os dispositivos.",
                3010 => "Pacote processado. O Windows solicitou reinicialização.",
                _ => $"O Windows retornou o código {p.ExitCode}. Confira a assinatura e a compatibilidade do pacote."
            });
        }catch(Exception ex){DrvSet(ex.Message);}
        finally{DrvBusy(false);}
    }
}
