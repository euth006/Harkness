// Iniciador do Harkness: fica sempre no mesmo lugar e abre a versão instalada em "versoes".
//
//   atual.txt     versão que já provou que abre (quem escreve é o próprio aplicativo, depois de aberto)
//   nova.txt      versão recém-instalada, ainda em teste (quem escreve é o instalador)
//   recusada.txt  última versão que não abriu
//
// C# 5: é o que o compilador do Windows entende. Compilado por tools/preparar_iniciador.py.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Windows.Forms;
using Microsoft.Win32;

[assembly: AssemblyTitle("Harkness")]
[assembly: AssemblyProduct("Harkness")]
[assembly: AssemblyDescription("Abre a versão instalada do Harkness")]
[assembly: AssemblyVersion("1.0.0.0")]

static class Iniciador
{
    const string Programa = "OpenPeriferic";
    static readonly string Raiz = AppDomain.CurrentDomain.BaseDirectory.TrimEnd('\\');
    static readonly string Versoes = Path.Combine(Raiz, "versoes");
    static bool aviso = true;
    static int prazo = 180;  // Segundos. O antivírus pode demorar na primeira abertura.

    [STAThread]
    static int Main(string[] args)
    {
        // Sem isto, um arquivo estragado ou uma quebra abre um aviso do próprio Windows, que segura a volta.
        SetErrorMode(3);
        var passar = new List<string>();
        foreach (var a in args)
        {
            if (a == "--sem-aviso") aviso = false;
            else if (a.StartsWith("--prazo=")) int.TryParse(a.Substring(8), out prazo);
            else passar.Add(a);
        }
        var argumentos = string.Join(" ", passar.Select(Citar));
        var nova = Ler("nova.txt");
        if (nova == null || nova == Ler("atual.txt"))
        {
            if (nova != null) Apagar("nova.txt");
            return AbrirAnterior(null, argumentos) ? 0 : Falhar("O Harkness não foi encontrado. Instale de novo.");
        }
        bool primeiro;
        using (new Mutex(true, "Local\\Harkness.Iniciador." + Raiz.ToLowerInvariant().Replace('\\', '/'), out primeiro))
        {
            // Segundo clique durante o teste: a versão nova só traz a própria janela para a frente.
            if (!primeiro) return Abrir(nova, argumentos) == null ? 1 : 0;
            return Experimentar(nova, argumentos);
        }
    }

    static int Experimentar(string nova, string argumentos)
    {
        var p = Abrir(nova, argumentos);
        var relogio = Stopwatch.StartNew();
        double sozinha = -1;
        while (p != null)
        {
            if (Ler("atual.txt") == nova) { Apagar("nova.txt"); return 0; }
            if (p.HasExited)
            {
                if (p.ExitCode != 0 && Abertos(nova).Count == 0) break;
                // Saída normal sem confirmar: outra janela elevada assumiu, ou a versão anterior ainda está aberta.
                if (Abertos(nova).Count > 0) sozinha = -1;
                else if (Abertos(null).Count > 0) return 0;
                else if (sozinha < 0) sozinha = relogio.Elapsed.TotalSeconds;
                else if (relogio.Elapsed.TotalSeconds - sozinha > 3) break;
            }
            if (relogio.Elapsed.TotalSeconds > prazo) break;
            Thread.Sleep(100);
        }
        if (Ler("atual.txt") == nova) { Apagar("nova.txt"); return 0; }
        foreach (var aberto in Abertos(nova))
        {
            try { aberto.Kill(); aberto.WaitForExit(5000); } catch (Exception) { }
        }
        if (Abertos(nova).Count > 0) return 1;  // Sem permissão para encerrar: duas janelas seriam piores.
        var anterior = Anterior(nova);
        if (anterior == null) return Falhar("O Harkness " + nova + " não abriu, e não há versão anterior neste PC. Instale de novo.");
        File.WriteAllText(Path.Combine(Raiz, "recusada.txt"), nova);
        Apagar("nova.txt");
        CorrigirRegistro(nova, anterior);
        AbrirAnterior(nova, argumentos);
        if (aviso)
            MessageBox.Show("O Harkness " + nova + " não abriu neste PC.\n\nVoltamos para a versão " + anterior +
                            ". Suas configurações não mudaram.", "Harkness", MessageBoxButtons.OK, MessageBoxIcon.Warning);
        return 0;
    }

    static bool AbrirAnterior(string menos, string argumentos)
    {
        var v = Anterior(menos);
        return v != null && Abrir(v, argumentos) != null;
    }

    /// <summary>A confirmada; sem ela, a mais nova das que estão na pasta.</summary>
    static string Anterior(string menos)
    {
        var atual = Ler("atual.txt");
        if (atual != null && atual != menos && File.Exists(Exe(atual))) return atual;
        if (!Directory.Exists(Versoes)) return null;
        return Directory.GetDirectories(Versoes).Select(Path.GetFileName)
            .Where(v => Valida(v) && v != menos && File.Exists(Exe(v)))
            .OrderByDescending(v => new Version(v)).FirstOrDefault();
    }

    static Process Abrir(string versao, string argumentos)
    {
        try
        {
            var info = new ProcessStartInfo(Exe(versao), argumentos) { UseShellExecute = false, WorkingDirectory = Path.GetDirectoryName(Exe(versao)) };
            info.EnvironmentVariables["PYINSTALLER_RESET_ENVIRONMENT"] = "1";
            return Process.Start(info);
        }
        catch (Exception) { return null; }  // Arquivo ausente, estragado ou bloqueado.
    }

    /// <summary>Processos desta instalação: os da versão pedida ou, com null, os de todas.</summary>
    static List<Process> Abertos(string versao)
    {
        var pasta = (versao == null ? Versoes : Path.Combine(Versoes, versao)) + "\\";
        return Process.GetProcesses().Where(p => p.ProcessName.StartsWith(Programa, StringComparison.OrdinalIgnoreCase)
            && Caminho(p.Id).StartsWith(pasta, StringComparison.OrdinalIgnoreCase)).ToList();
    }

    static string Caminho(int pid)
    {
        var h = OpenProcess(0x1000, false, pid);  // Leitura limitada: funciona até com o aplicativo elevado.
        if (h == IntPtr.Zero) return "";
        try
        {
            var texto = new StringBuilder(1024);
            var tamanho = texto.Capacity;
            return QueryFullProcessImageName(h, 0, texto, ref tamanho) ? texto.ToString() : "";
        }
        finally { CloseHandle(h); }
    }

    /// <summary>"Aplicativos instalados" volta a mostrar a versão que está em uso.</summary>
    static void CorrigirRegistro(string nova, string anterior)
    {
        try
        {
            using (var lista = Registry.CurrentUser.OpenSubKey(@"Software\Microsoft\Windows\CurrentVersion\Uninstall"))
                foreach (var nome in lista.GetSubKeyNames().Where(n => n.EndsWith("_is1")))
                {
                    using (var k = lista.OpenSubKey(nome))
                        if (!string.Equals(((k.GetValue("InstallLocation") as string) ?? "").TrimEnd('\\'), Raiz, StringComparison.OrdinalIgnoreCase)) continue;
                    using (var k = lista.OpenSubKey(nome, true))
                        foreach (var campo in new[] { "DisplayName", "DisplayVersion" })
                        {
                            var valor = k.GetValue(campo) as string;
                            if (valor != null) k.SetValue(campo, valor.Replace(nova, anterior));
                        }
                }
        }
        catch (Exception) { }
    }

    static bool Valida(string v) { return v != null && Regex.IsMatch(v, @"^\d{1,9}\.\d{1,9}\.\d{1,9}\z"); }

    static string Exe(string versao) { return Path.Combine(Versoes, versao, Programa + ".exe"); }

    static string Ler(string nome)
    {
        try
        {
            var v = File.ReadAllText(Path.Combine(Raiz, nome)).Trim();
            return Valida(v) ? v : null;
        }
        catch (Exception) { return null; }
    }

    static void Apagar(string nome)
    {
        try { File.Delete(Path.Combine(Raiz, nome)); } catch (Exception) { }
    }

    static int Falhar(string texto)
    {
        if (aviso) MessageBox.Show(texto, "Harkness", MessageBoxButtons.OK, MessageBoxIcon.Error);
        return 1;
    }

    static string Citar(string a)
    {
        if (a.Length > 0 && !Regex.IsMatch(a, "[\\s\"]")) return a;
        return "\"" + Regex.Replace(Regex.Replace(a, "(\\\\*)\"", "$1$1\\\""), "(\\\\+)$", "$1$1") + "\"";
    }

    [DllImport("kernel32.dll")] static extern int SetErrorMode(int modo);
    [DllImport("kernel32.dll")] static extern IntPtr OpenProcess(int acesso, bool herdar, int pid);
    [DllImport("kernel32.dll")] static extern bool CloseHandle(IntPtr h);
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode)]
    static extern bool QueryFullProcessImageName(IntPtr h, int formato, StringBuilder texto, ref int tamanho);
}
