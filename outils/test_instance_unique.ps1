# Lance la vraie fenêtre Atlas-IA.exe plusieurs fois (CI Windows). Données et réglages dans un dossier temporaire.
$ErrorActionPreference = "Stop"
$app = Resolve-Path "$PSScriptRoot/../Atlas_Transfert_Claude"
$exe = "$app/Atlas-IA.exe"
$log = "$app/atlas-bureau.log"
$env:LOCALAPPDATA = Join-Path $env:RUNNER_TEMP "atlas-instance"
$env:ATLAS_UPDATE_AUTO = "0"
New-Item -ItemType Directory -Force $env:LOCALAPPDATA | Out-Null
python -m venv "$app/.venv"
& "$app/.venv/Scripts/python.exe" -m pip install -q -r "$app/requirements.txt"

function Starts { if (Test-Path $log) { @(Select-String -Path $log -Pattern "interface : http" -Encoding utf8).Count } else { 0 } }
function Windows { @(Get-Process "Atlas-IA" -ErrorAction SilentlyContinue).Count }
function Servers { @(Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like "*lancer.py*" }).Count }
function Activity { @(Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like "*atlas.activity*" }).Count }
function Wait-For($what, [scriptblock]$test, $seconds = 60) {
  for ($i = 0; $i -lt $seconds * 2; $i++) { if (& $test) { Write-Host "OK  $what"; return }; Start-Sleep -Milliseconds 500 }
  if (Test-Path $log) { Get-Content $log -Tail 40 }
  Write-Host "Fenêtres : $(Windows)  Serveurs : $(Servers)  Démarrages : $(Starts)"
  throw "ECHEC  $what"
}

try {
  $first = Start-Process $exe -PassThru
  Wait-For "premier lancement : Atlas s'ouvre" { (Starts) -eq 1 }
  Wait-For "la fenêtre d'activité s'ouvre" { (Activity) -ge 1 } 20
  Wait-For "son journal se remplit" { (Test-Path "$env:LOCALAPPDATA/Atlas IA Local/activite.log") -and (Select-String -Path "$env:LOCALAPPDATA/Atlas IA Local/activite.log" -Pattern "PC : m" -Encoding utf8) } 30
  Get-Content "$env:LOCALAPPDATA/Atlas IA Local/activite.log" -Encoding utf8
  Start-Sleep 3
  $second = Start-Process $exe -PassThru
  Wait-For "second lancement : il s'efface" { $second.HasExited } 20
  Start-Sleep 2
  Wait-For "une seule fenêtre et un seul démarrage" { (Windows) -eq 1 -and (Starts) -eq 1 -and -not $first.HasExited } 5
  Stop-Process -Id $first.Id -Force     # plantage simulé : aucun nettoyage par Atlas lui-même
  Wait-For "fenêtre plantée : son serveur s'arrête aussi" { (Servers) -eq 0 } 20
  Wait-For "sa fenêtre d'activité se ferme aussi" { (Activity) -eq 0 } 20
  Start-Process $exe
  Wait-For "après un plantage : Atlas se rouvre" { (Starts) -eq 2 -and (Windows) -eq 1 }
} finally {
  Get-Process "Atlas-IA" -ErrorAction SilentlyContinue | Stop-Process -Force
  Start-Sleep 2
  Remove-Item -Recurse -Force "$app/.venv" -ErrorAction SilentlyContinue
  Remove-Item -Recurse -Force "$app/.venv_neural" -ErrorAction SilentlyContinue
  Remove-Item -Force $log -ErrorAction SilentlyContinue
}
