# Lit le texte des images d'un dossier avec la reconnaissance de texte de Windows 10 et 11.
# Tout reste sur ce PC. Pour chaque image, le texte est ecrit a cote, dans un fichier .txt.
param([Parameter(Mandatory=$true)][string]$Dossier)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
$null = [Windows.Storage.Streams.IRandomAccessStream, Windows.Storage.Streams, ContentType = WindowsRuntime]
$null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics, ContentType = WindowsRuntime]
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Attendre($operation, $type) {
    $tache = $asTask.MakeGenericMethod($type).Invoke($null, @($operation))
    $null = $tache.Wait(-1)
    $tache.Result
}
$moteur = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
if ($null -eq $moteur) {
    $langue = [Windows.Media.Ocr.OcrEngine]::AvailableRecognizerLanguages | Select-Object -First 1
    if ($null -eq $langue) { Write-Error 'Aucune langue de reconnaissance installee.'; exit 3 }
    $moteur = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage($langue)
}
$utf8 = New-Object System.Text.UTF8Encoding($false)
foreach ($image in Get-ChildItem -LiteralPath $Dossier -Filter '*.png' | Sort-Object Name) {
    $fichier = Attendre ([Windows.Storage.StorageFile]::GetFileFromPathAsync($image.FullName)) ([Windows.Storage.StorageFile])
    $flux = Attendre ($fichier.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
    $decodeur = Attendre ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($flux)) ([Windows.Graphics.Imaging.BitmapDecoder])
    $dessin = Attendre ($decodeur.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
    $lu = Attendre ($moteur.RecognizeAsync($dessin)) ([Windows.Media.Ocr.OcrResult])
    $texte = ($lu.Lines | ForEach-Object { $_.Text }) -join "`n"
    [System.IO.File]::WriteAllText($image.FullName + '.txt', $texte, $utf8)
    $flux.Dispose()
}
