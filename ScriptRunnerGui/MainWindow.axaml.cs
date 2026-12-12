using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Avalonia.Controls;
using Avalonia.Input;
using Avalonia.Threading;

namespace ScriptRunnerGui;

public partial class MainWindow : Window
{
    private readonly StringBuilder _outputBuffer = new();
    private Process? _runningProcess;
    private string _scriptsFolder = string.Empty;

    public MainWindow()
    {
        InitializeComponent();
        LoadScriptsConfig();
    }

    private string FindScriptsDirectory()
    {
        string[] candidates =
        {
            Path.Combine(AppContext.BaseDirectory, "scripts"),
            Path.Combine(Directory.GetCurrentDirectory(), "scripts"),
            Path.GetFullPath(Path.Combine(AppContext.BaseDirectory, "..", "..", "..", "scripts"))
        };

        foreach (var path in candidates)
        {
            if (Directory.Exists(path) && File.Exists(Path.Combine(path, "scripts.json")))
                return path;
        }

        var fallback = Path.Combine(Directory.GetCurrentDirectory(), "scripts");
        Directory.CreateDirectory(fallback);
        return fallback;
    }

    private void LoadScriptsConfig()
    {
        _scriptsFolder = FindScriptsDirectory();
        var jsonPath = Path.Combine(_scriptsFolder, "scripts.json");

        if (!File.Exists(jsonPath))
        {
            var sample = new List<ScriptItem>
            {
                new()
                {
                    Name = "Web Audit",
                    Script = "web_audit.py",
                    Description = "Checks HTTP headers, TLS certificate, open web ports, and sensitive paths, then saves a .txt report.",
                    Args = new List<string>()
                }
            };
            File.WriteAllText(jsonPath, JsonSerializer.Serialize(sample, new JsonSerializerOptions { WriteIndented = true }));
        }

        try
        {
            var rawJson = File.ReadAllText(jsonPath);
            var items = JsonSerializer.Deserialize<List<ScriptItem>>(rawJson) ?? new List<ScriptItem>();
            ScriptsListBox.ItemsSource = items;
            StatusText.Text = $"Loaded {items.Count} script(s) from {jsonPath}";
        }
        catch (Exception ex)
        {
            StatusText.Text = $"Failed to parse scripts.json: {ex.Message}";
        }
    }

    private void OnReloadClick(object? sender, Avalonia.Interactivity.RoutedEventArgs e)
    {
        LoadScriptsConfig();
    }

    private void OnClearClick(object? sender, Avalonia.Interactivity.RoutedEventArgs e)
    {
        _outputBuffer.Clear();
        OutputTextBlock.Text = string.Empty;
    }

    private void OnStopClick(object? sender, Avalonia.Interactivity.RoutedEventArgs e)
    {
        StopRunningProcess();
    }

    private void OnScriptDoubleTapped(object? sender, TappedEventArgs e)
    {
        if (ScriptsListBox.SelectedItem is ScriptItem item)
        {
            StartPythonScript(item);
        }
    }

    private void StartPythonScript(ScriptItem item)
    {
        if (_runningProcess is { HasExited: false })
        {
            AppendTerminalLine("[!] A script is already running. Stop it first before starting another.");
            return;
        }

        var scriptPath = Path.Combine(_scriptsFolder, item.Script);
        if (!File.Exists(scriptPath))
        {
            AppendTerminalLine($"[-] Script file not found: {scriptPath}");
            return;
        }

        _outputBuffer.Clear();
        OutputTextBlock.Text = string.Empty;

        var psi = new ProcessStartInfo
        {
            FileName = "python3",
            WorkingDirectory = _scriptsFolder,
            UseShellExecute = false,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            RedirectStandardInput = true,
            CreateNoWindow = true
        };

        psi.ArgumentList.Add("-u");
        psi.ArgumentList.Add(scriptPath);
        foreach (var arg in item.Args)
        {
            psi.ArgumentList.Add(arg);
        }

        try
        {
            _runningProcess = new Process
            {
                StartInfo = psi,
                EnableRaisingEvents = true
            };

            _runningProcess.OutputDataReceived += (_, args) =>
            {
                if (args.Data is not null)
                    AppendTerminalLine(args.Data);
            };

            _runningProcess.ErrorDataReceived += (_, args) =>
            {
                if (args.Data is not null)
                    AppendTerminalLine($"[STDERR] {args.Data}");
            };

            _runningProcess.Exited += (_, _) =>
            {
                var exitCode = _runningProcess?.ExitCode ?? -1;
                Dispatcher.UIThread.Post(() =>
                {
                    StopButton.IsEnabled = false;
                    SendInputButton.IsEnabled = false;
                    ActiveScriptLabel.Text = $"TERMINAL OUTPUT (EXITED WITH CODE {exitCode})";
                    StatusText.Text = $"Finished '{item.Name}' (exit code {exitCode}).";
                    AppendTerminalLine(string.Empty);
                    AppendTerminalLine($"--- Process finished with exit code {exitCode} ---");
                });
                _runningProcess?.Dispose();
                _runningProcess = null;
            };

            ActiveScriptLabel.Text = $"RUNNING: {item.Name} ({item.Script})";
            StatusText.Text = $"Executing {item.Script}...";
            StopButton.IsEnabled = true;
            SendInputButton.IsEnabled = true;

            AppendTerminalLine($"$ python3 -u {item.Script} {string.Join(" ", item.Args)}");
            AppendTerminalLine(string.Empty);

            _runningProcess.Start();
            _runningProcess.BeginOutputReadLine();
            _runningProcess.BeginErrorReadLine();
        }
        catch (Exception ex)
        {
            AppendTerminalLine($"[-] Failed to start process: {ex.Message}");
            StopButton.IsEnabled = false;
            SendInputButton.IsEnabled = false;
        }
    }

    private void StopRunningProcess()
    {
        try
        {
            if (_runningProcess is { HasExited: false })
            {
                _runningProcess.Kill(entireProcessTree: true);
                AppendTerminalLine(string.Empty);
                AppendTerminalLine("[!] Process killed by user.");
            }
        }
        catch (Exception ex)
        {
            AppendTerminalLine(string.Empty);
            AppendTerminalLine($"[-] Error stopping process: {ex.Message}");
        }
    }

    private void OnSendInputClick(object? sender, Avalonia.Interactivity.RoutedEventArgs e)
    {
        SendStdinLine();
    }

    private void OnStdinKeyDown(object? sender, KeyEventArgs e)
    {
        if (e.Key == Key.Enter)
        {
            e.Handled = true;
            SendStdinLine();
        }
    }

    private void SendStdinLine()
    {
        if (_runningProcess is not { HasExited: false })
            return;

        var text = StdinInputBox.Text ?? string.Empty;
        try
        {
            _runningProcess.StandardInput.WriteLine(text);
            _runningProcess.StandardInput.Flush();
            AppendTerminalLine($"> {text}");
            StdinInputBox.Text = string.Empty;
        }
        catch (Exception ex)
        {
            AppendTerminalLine($"[-] Failed to send input: {ex.Message}");
        }
    }

    private void AppendTerminalLine(string line)
    {
        Dispatcher.UIThread.Post(() =>
        {
            _outputBuffer.AppendLine(line);
            OutputTextBlock.Text = _outputBuffer.ToString();
            Task.Delay(10).ContinueWith(_ =>
            {
                Dispatcher.UIThread.Post(() => OutputScrollViewer.ScrollToEnd());
            });
        });
    }
}
