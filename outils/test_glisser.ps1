# Glisse de vrais fichiers, à la souris, sur la vraie fenêtre Atlas-IA.exe (CI Windows, Windows PowerShell).
# Vérifie que la fenêtre les laisse passer (dragDropEnabled) et que leurs miniatures sont faites.
$ErrorActionPreference = "Stop"
$app = (Resolve-Path "$PSScriptRoot/../Atlas_Transfert_Claude").Path
$exe = "$app\Atlas-IA.exe"
$log = "$app\atlas-bureau.log"
$work = Join-Path $env:RUNNER_TEMP "atlas-glisser"
$env:LOCALAPPDATA = $work
$env:ATLAS_UPDATE_AUTO = "0"
$joined = "$work\Atlas IA Local\fichiers"
New-Item -ItemType Directory -Force $work, "$work\Atlas IA Local", "$PSScriptRoot/../dist" | Out-Null

# La fenêtre d'activité s'ouvrirait par-dessus Atlas et recevrait les fichiers à sa place.
[IO.File]::WriteAllText("$work\Atlas IA Local\activite.json", '{"at_start": false}')

Add-Type -ReferencedAssemblies System.Windows.Forms, System.Drawing -TypeDefinition @"
using System;
using System.Collections.Specialized;
using System.Drawing;
using System.Drawing.Imaging;
using System.Runtime.InteropServices;
using System.Threading;
using System.Windows.Forms;
public static class Glisser {
  [DllImport("user32.dll")] static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] static extern void mouse_event(uint flags, int dx, int dy, uint data, UIntPtr extra);
  [DllImport("user32.dll")] static extern bool SetWindowPos(IntPtr h, IntPtr after, int x, int y, int w, int hh, uint flags);
  [DllImport("user32.dll")] static extern bool ShowWindow(IntPtr h, int how);
  // Atlas au premier plan, dans l'écran : rien ne doit le couvrir à l'endroit du dépôt.
  public static void Front(IntPtr h) { ShowWindow(h, 9); SetWindowPos(h, new IntPtr(-1), 0, 0, 1000, 700, 0x40); }
  public static void Photo(string path) {
    Rectangle r = Screen.PrimaryScreen.Bounds;
    using (Bitmap b = new Bitmap(r.Width, r.Height)) { using (Graphics g = Graphics.FromImage(b)) g.CopyFromScreen(0, 0, 0, 0, r.Size); b.Save(path, ImageFormat.Png); }
  }
  [DllImport("user32.dll")] static extern IntPtr WindowFromPoint(Point p);
  [DllImport("user32.dll")] static extern IntPtr GetAncestor(IntPtr h, uint flags);
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetWindowText(IntPtr h, System.Text.StringBuilder s, int max);
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetClassName(IntPtr h, System.Text.StringBuilder s, int max);
  static string Under(int x, int y) {
    IntPtr h = WindowFromPoint(new Point(x, y)); System.Text.StringBuilder c = new System.Text.StringBuilder(200), t = new System.Text.StringBuilder(200);
    GetClassName(h, c, 200); GetWindowText(GetAncestor(h, 2), t, 200); return c + " / " + t;
  }
  // Photo réduite, en base64 : lisible depuis le journal quand l'essai échoue.
  public static string Small(string path) {
    using (Image i = Image.FromFile(path)) using (Bitmap b = new Bitmap(i, 800, 800 * i.Height / i.Width)) using (System.IO.MemoryStream m = new System.IO.MemoryStream()) {
      b.Save(m, ImageFormat.Jpeg); return Convert.ToBase64String(m.ToArray());
    }
  }
  public static string Drop(string[] files, int x, int y, string during) {
    DragDropEffects result = DragDropEffects.None;
    Form f = new Form();
    f.FormBorderStyle = FormBorderStyle.None; f.StartPosition = FormStartPosition.Manual; f.TopMost = true; f.ShowInTaskbar = false;
    f.BackColor = Color.Orange; f.Bounds = new Rectangle(0, 0, 90, 90);
    string trace = "clic non reçu";
    f.GiveFeedback += delegate(object o, GiveFeedbackEventArgs e) { string now = e.Effect.ToString(); if (!trace.EndsWith(now)) trace += " > " + now; };
    f.MouseDown += delegate {
      trace = "glisser commencé";
      StringCollection list = new StringCollection(); list.AddRange(files);
      DataObject data = new DataObject(); data.SetFileDropList(list);
      result = f.DoDragDrop(data, DragDropEffects.Copy);
      f.Close();
    };
    f.Shown += delegate {
      Thread t = new Thread(delegate() {
        Thread.Sleep(500); SetCursorPos(40, 40); Thread.Sleep(200); mouse_event(2, 0, 0, 0, UIntPtr.Zero); Thread.Sleep(400);
        for (int i = 1; i <= 40; i++) { SetCursorPos(40 + (x - 40) * i / 40, 40 + (y - 40) * i / 40); mouse_event(1, 0, 0, 0, UIntPtr.Zero); Thread.Sleep(30); }
        for (int i = 0; i < 10; i++) { mouse_event(1, i % 2 == 0 ? 2 : -2, 0, 0, UIntPtr.Zero); Thread.Sleep(60); }
        Console.WriteLine("Sous la souris : " + Under(x, y) + " ; position " + Cursor.Position);
        Photo(during); mouse_event(1, 2, 0, 0, UIntPtr.Zero); Thread.Sleep(100);
        mouse_event(4, 0, 0, 0, UIntPtr.Zero); Thread.Sleep(3000);
        if (!f.IsDisposed) f.BeginInvoke(new MethodInvoker(f.Close));
      });
      t.IsBackground = true; t.Start();
    };
    Application.Run(f);
    return result + " (" + trace + ")";
  }
}
"@

python -m venv "$app\.venv"
& "$app\.venv\Scripts\python.exe" -m pip install -q -r "$app\requirements.txt"
if ($LASTEXITCODE -ne 0) { throw "Installation des modules impossible" }
$make = "from PIL import Image, ImageDraw; import sys; im = Image.new('RGB', (900, 600), '#4a90c2'); ImageDraw.Draw(im).ellipse((300, 150, 600, 450), fill='#f2c14e'); im.save(sys.argv[1] + '/photo.png'); im.save(sys.argv[1] + '/document.pdf')"
& "$app\.venv\Scripts\python.exe" -c $make $work

try {
  Start-Process $exe
  $window = $null
  for ($i = 0; $i -lt 120; $i++) {
    if ((Test-Path $log) -and (Select-String -Path $log -Pattern "interface : http")) { $window = Get-Process "Atlas-IA" -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowHandle -ne 0 } | Select-Object -First 1; if ($window) { break } }
    Start-Sleep -Milliseconds 500
  }
  if (-not $window) { throw "ECHEC  la fenêtre ne s'est pas ouverte" }
  Start-Sleep 8        # le temps que la page s'affiche
  [Glisser]::Front($window.MainWindowHandle)
  Start-Sleep 2
  $answer = [Glisser]::Drop(@("$work\photo.png", "$work\document.pdf"), 620, 300, "$PSScriptRoot\..\dist\glisser-pendant.png")
  Write-Host "Réponse de la fenêtre au dépôt : $answer"
  $done = @()
  for ($i = 0; $i -lt 60; $i++) {
    $done = @(Get-ChildItem $joined -Recurse -Force -Filter ".miniature.webp" -ErrorAction SilentlyContinue)
    if ($done.Count -ge 2) { break }
    Start-Sleep -Milliseconds 500
  }
  Start-Sleep 2
  [Glisser]::Photo("$PSScriptRoot\..\dist\glisser-apres.png")
  if ($done.Count -ne 2) {
    foreach ($name in "pendant", "apres") { Write-Host "PHOTO $name $([Glisser]::Small("$PSScriptRoot\..\dist\glisser-$name.png"))" }
    throw "ECHEC  $($done.Count) miniature(s) au lieu de 2"
  }
  Write-Host "OK  les deux fichiers glissés sont dans Atlas, avec leur miniature"
} finally {
  if (Test-Path $log) { Get-Content $log -Tail 20 -Encoding UTF8 }
  Get-Process "Atlas-IA" -ErrorAction SilentlyContinue | Stop-Process -Force
  Start-Sleep 2
  Remove-Item -Recurse -Force "$app\.venv" -ErrorAction SilentlyContinue
  Remove-Item -Recurse -Force "$app\.venv_neural" -ErrorAction SilentlyContinue
  Remove-Item -Force $log -ErrorAction SilentlyContinue
}
