using LibreHardwareMonitor.Hardware;
namespace ResetExplode;

public partial class MainWindow
{
    // Não fazer correspondência apenas pela marca em computadores com várias GPUs.
    private bool IsRadeon => _gpus.Count>0 &&
        _gpus[0].Name.Contains("Radeon",StringComparison.OrdinalIgnoreCase);

    private uint? RadeonClock()
    {
        if (!IsRadeon) return null;
        var clock=_monitor.Rows.FirstOrDefault(r=>r.Hardware==_gpus[0].Name &&
            r.Type==SensorType.Clock && r.Name=="GPU Core")?.RawValue;
        return clock is float v && float.IsFinite(v) && v>0 ? (uint)Math.Round(v) : null;
    }

    private void ReadRadeon()
    {
        if(!PageOc.IsVisible || !IsRadeon)return;
        static string Format(float? n,string unit)=>n.HasValue ? $"{n.Value:0.#} {unit}" : "—";
        OcGpuState.Text=$"AMD • Somente leitura   {Format(RadeonClock(),"MHz")}   {Format(MainGpuLoad(),"%")}   "+
                        $"{Format(MainGpuTemp(),"°C")}   {Format(MainGpuPower(),"W")}";
    }
}
