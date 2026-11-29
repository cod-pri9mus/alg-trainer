using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;
using System.Diagnostics;

internal static class Program
{
    [STAThread]
    private static void Main(string[] args)
    {
        if (args.Length == 0)
        {
            LaunchTrainer();
            return;
        }
        if (args.Length != 2 || !Uri.TryCreate(args[0], UriKind.Absolute, out var url)
            || url.Scheme != "http" || url.Host != "127.0.0.1")
            return;

        ApplicationConfiguration.Initialize();
        using var window = new TrainerWindow();
        using var view = new WebView2 { Dock = DockStyle.Fill, DefaultBackgroundColor = window.BackColor };
        window.Controls.Add(view);
        view.BringToFront();
        window.Shown += async (_, _) =>
        {
            try
            {
                var environment = await CoreWebView2Environment.CreateAsync(userDataFolder: args[1]);
                if (window.IsDisposed) return;
                await view.EnsureCoreWebView2Async(environment);
                if (window.IsDisposed) return;
                view.CoreWebView2.Settings.AreDevToolsEnabled = false;
                view.CoreWebView2.NavigationStarting += (_, navigation) =>
                {
                    navigation.Cancel = !Uri.TryCreate(navigation.Uri, UriKind.Absolute, out var target)
                        || target.GetLeftPart(UriPartial.Authority) != url.GetLeftPart(UriPartial.Authority);
                };
                view.CoreWebView2.NewWindowRequested += (_, navigation) => navigation.Handled = true;
                view.Source = url;
                view.Focus();
            }
            catch (Exception error)
            {
                if (window.IsDisposed) return;
                MessageBox.Show(window, error.Message, "AlgTrain", MessageBoxButtons.OK, MessageBoxIcon.Error);
                window.Close();
            }
        };
        Application.Run(window);
    }

    private static void LaunchTrainer()
    {
        var root = Path.GetFullPath(Path.Combine(AppContext.BaseDirectory, "..", ".."));
        var start = new ProcessStartInfo(Path.Combine(root, ".venv", "Scripts", "pythonw.exe"))
        {
            WorkingDirectory = root,
            UseShellExecute = false
        };
        start.ArgumentList.Add(Path.Combine(root, "app.py"));
        start.ArgumentList.Add("--desktop");
        try
        {
            using var process = Process.Start(start);
        }
        catch (System.ComponentModel.Win32Exception error)
        {
            MessageBox.Show(error.Message, "AlgTrain", MessageBoxButtons.OK, MessageBoxIcon.Error);
        }
    }
}
