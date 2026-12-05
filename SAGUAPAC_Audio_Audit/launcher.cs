using System;
using System.Diagnostics;
using System.IO;
using System.Net;
using System.Threading;
using System.Windows.Forms;

internal static class Launcher
{
    private const string Url = "http://127.0.0.1:8503/";

    private static void SetProjectEnvironment(ProcessStartInfo start, string root)
    {
        start.EnvironmentVariables["SAGUAPAC_PORT"] = "8503";
        start.EnvironmentVariables["SAGUAPAC_WHISPER_MODEL"] = "large-v3";
        start.EnvironmentVariables["HF_HOME"] = Path.Combine(root, "model_cache");
    }

    private static int RunAndWait(string executable, string arguments, string root, bool visible)
    {
        var start = new ProcessStartInfo(executable, arguments);
        SetProjectEnvironment(start, root);
        start.WorkingDirectory = root;
        start.UseShellExecute = false;
        start.CreateNoWindow = !visible;
        start.RedirectStandardOutput = !visible;
        start.RedirectStandardError = !visible;
        using (Process process = Process.Start(start))
        {
            if (!visible)
            {
                process.StandardOutput.ReadToEnd();
                process.StandardError.ReadToEnd();
            }
            process.WaitForExit();
            return process.ExitCode;
        }
    }

    private static bool IsReady()
    {
        try
        {
            var request = (HttpWebRequest)WebRequest.Create(Url);
            request.Timeout = 1200;
            request.Proxy = null;
            using (var response = request.GetResponse())
            using (var reader = new StreamReader(response.GetResponseStream()))
                return reader.ReadToEnd().Contains("surveyRows");
        }
        catch { return false; }
    }

    [STAThread]
    private static void Main()
    {
        try
        {
            string root = AppDomain.CurrentDomain.BaseDirectory;
            string script = Path.Combine(root, "app.py");
            if (!File.Exists(script))
                throw new Exception("Mantén SAGUAPAC.exe junto a app.py en la carpeta del proyecto.");
            if (!IsReady())
            {
                string python = Path.Combine(root, ".venv", "Scripts", "python.exe");
                if (!File.Exists(python)) python = @"C:\Program Files\Python314\python.exe";
                if (!File.Exists(python)) python = "python.exe";
            if (RunAndWait(python, "-c \"import faster_whisper\"", root, false) != 0)
            {
                string requirements = Path.Combine(root, "requirements.txt");
                if (!File.Exists(requirements)) throw new Exception("No se encontró requirements.txt.");
                MessageBox.Show("Instalaré el motor de transcripción. Necesita conexión a Internet y puede tardar unos minutos.", "SAGUAPAC", MessageBoxButtons.OK, MessageBoxIcon.Information);
                int installCode = RunAndWait(python, "-m pip install -r \"" + requirements + "\"", root, true);
                if (installCode != 0) throw new Exception("No se pudieron instalar las dependencias. Revisa la conexión a Internet y vuelve a abrir SAGUAPAC.exe.");
            }
                var start = new ProcessStartInfo(python, "-u \"" + script + "\"");
                SetProjectEnvironment(start, root);
                start.WorkingDirectory = root;
                start.UseShellExecute = false;
                start.CreateNoWindow = true;
                Process process = Process.Start(start);
                bool ready = false;
                for (int attempt = 0; attempt < 35; attempt++)
                {
                    if (IsReady()) { ready = true; break; }
                    if (process.HasExited) throw new Exception("La app no pudo iniciar. Comprueba que el puerto 8501 esté libre y que Python esté instalado.");
                    Thread.Sleep(300);
                }
                if (!ready) throw new Exception("La app no respondió a tiempo en " + Url);
            }
            Process.Start(new ProcessStartInfo(Url) { UseShellExecute = true });
        }
        catch (Exception error)
        {
            MessageBox.Show(error.Message, "SAGUAPAC", MessageBoxButtons.OK, MessageBoxIcon.Error);
        }
    }
}
