# ScriptRunnerGui — Beginner's Tutorial (Debian / .NET 8 + Avalonia)

A simple desktop GUI built with **C# (.NET 8 and Avalonia UI)** that loads Python scripts defined in `scripts/scripts.json`, shows their descriptions when you hover over them, and runs them with live output inside an embedded terminal window.

---

## 1. Project Structure

Inside your `ScriptRunnerGui` folder, the layout looks like this:

```text
ScriptRunnerGui/
├── ScriptRunnerGui.csproj
├── Program.cs
├── App.axaml
├── App.axaml.cs
├── ScriptItem.cs
├── MainWindow.axaml
├── MainWindow.axaml.cs
└── scripts/
    ├── scripts.json
    ├── web_audit.py
    └── sample_counter.py
```

* `scripts/` holds both the JSON configuration (`scripts.json`) and your Python scripts.
* When a script creates output files (such as `.txt` reports), they are written relative to the working directory of the running script (`scripts/`), unless your script specifies another path.

---

## 2. How to Run the Application on Debian

1. Open a terminal in the project folder:
   ```bash
   cd ~/Downloads/ScriptRunnerGui
   ```
   *(Or `~/Letöltések/ScriptRunnerGui` if your folder is named in Hungarian.)*

2. Restore packages (first time only) and run the app:
   ```bash
   dotnet restore
   dotnet run
   ```

3. **Tip for lower-RAM laptops:** Avoid running heavy browser tabs or virtual machines at the same time as `dotnet restore` or `dotnet run`, and keep the laptop plugged in during builds if possible.

---

## 3. How to Use the Interface

* **Browse scripts:** The left panel lists all entries loaded from `scripts/scripts.json` (showing each script's display name and filename).
* **Read the description (Hover):** Move your mouse cursor over a script item in the list to view its `description` tooltip.
* **Run a script (Double-click):** Double-click any script in the list to start it with `python3 -u`. The `-u` flag disables output buffering so lines appear in real time.
* **Send interactive input (`stdin`):** If a script asks for user input (such as `input()` in Python), type your response in the bottom text box and press **Enter** or click **Send**.
* **Stop a running script:** Click **Stop Process** to terminate the active script and any child processes it spawned.
* **Clear the console:** Click **Clear Output** to wipe the terminal area before or after a run.
* **Reload configuration:** After editing `scripts/scripts.json`, click **Reload JSON** to refresh the list without restarting the GUI.

---

## 4. How to Edit `scripts/scripts.json`

`scripts/scripts.json` is a JSON array of script objects. Each entry supports four fields:

* `name` (string): The label shown in the list (for example, `"Web Audit"`).
* `script` (string): The Python filename inside the `scripts/` folder (for example, `"web_audit.py"`).
* `description` (string): The text displayed when hovering the mouse over the item.
* `args` (array of strings): Optional command-line arguments passed automatically to the script when launched.

### Example `scripts/scripts.json`

```json
[
  {
    "name": "Web Audit",
    "script": "web_audit.py",
    "description": "Scans a website or local IP for HTTP security headers, TLS certificate status, open web ports, and exposed paths, saving a readable .txt report.",
    "args": []
  },
  {
    "name": "Web Audit (Local Lab)",
    "script": "web_audit.py",
    "description": "Runs Web Audit automatically against a local lab target passed via command-line arguments.",
    "args": ["192.168.1.50:8080"]
  },
  {
    "name": "Sample Live Counter",
    "script": "sample_counter.py",
    "description": "Quick test script that prints live progress lines every second to verify real-time terminal streaming.",
    "args": []
  }
]
```

**Important JSON rules:**
* Use double quotes (`"..."`) around keys and string values.
* Separate items and fields with commas (`,`), and **do not** put a trailing comma after the last item in a list `[...]` or object `{...}`.

---

## 5. How to Add Your Own Python Scripts

1. **Place your `.py` file inside `scripts/`** (for example, `scripts/port_check.py`).
2. **Make sure `python3` is in the first line (shebang)** and make the file executable if you also run it from the shell:
   ```bash
   #!/usr/bin/env python3
   ```
   ```bash
   chmod +x scripts/port_check.py
   ```
3. **Prefer `print(..., flush=True)`** in long-running scripts if you print progress updates without newlines or custom buffering.
4. **Register the script in `scripts/scripts.json`** with a clear `name`, `script`, `description`, and `args`.
5. **Click `Reload JSON`** in the GUI and double-click your new script to test it.

---

## 6. Important Practical Notes & Safety

* **Authorized testing only:** Only run network or web auditing scripts against systems and networks you own or have explicit permission to test.
* **Plain-text terminal view:** The built-in output viewer displays plain text lines (`stdout` and `stderr`) and is best suited for logs, status updates, and text reports rather than full-screen curses/ANSI terminal apps.
* **Root / `sudo` scripts:** The GUI runs as your normal user account. If a script requires root privileges for raw sockets or system changes, test it carefully in a controlled lab environment and avoid running untrusted scripts.
