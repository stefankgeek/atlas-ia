; Installeur Windows d'Atlas IA Local (Inno Setup 6, https://jrsoftware.org/isinfo.php)
; Compilation : iscc /DAppVersion=0.8.1-exp installeur\atlas.iss
; Le resultat est ecrit dans dist\Atlas-IA-Setup-<version>.exe.

#ifndef AppVersion
  #define AppVersion "0.0.0-dev"
#endif
#define AppName "Atlas IA"
#define SourceDir "..\Atlas_Transfert_Claude"

[Setup]
AppId={{0F64E7F4-4BB8-4F09-821D-A23B1003FDAA}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=stefankgeek
AppPublisherURL=https://github.com/stefankgeek/atlas-ia
; Installation pour l'utilisateur courant : aucun droit administrateur, dossier modifiable
; par la mise a jour automatique (%LOCALAPPDATA%\Programs\Atlas IA).
PrivilegesRequired=lowest
DefaultDirName={autopf}\Atlas IA
DefaultGroupName=Atlas IA
DisableProgramGroupPage=yes
UsePreviousAppDir=yes
OutputDir=..\dist
OutputBaseFilename=Atlas-IA-Setup-{#AppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayName={#AppName}
UninstallDisplayIcon={app}\Atlas-IA.exe
SetupIconFile=..\bureau\src-tauri\icons\icon.ico
SetupLogging=yes
CloseApplications=no

[Languages]
Name: "fr"; MessagesFile: "compiler:Languages\French.isl"

[Tasks]
Name: "desktopicon"; Description: "Créer un raccourci sur le Bureau"; GroupDescription: "Raccourcis :"
Name: "prepare"; Description: "Préparer Python et vérifier Atlas maintenant (recommandé, Internet requis)"; GroupDescription: "Installation :"
Name: "prepare\neural"; Description: "Installer le moteur neuronal PyTorch adapté à ce PC (CPU ~200 Mo, ou CUDA ~2,5 Go avec NVIDIA)"
Name: "prepare\evolutive"; Description: "Activer l'intelligence évolutive (ACEE, DNGE, ANRE sous ATLAS Guardian)"
Name: "prepare\modele"; Description: "Installer Ollama, le modèle Atlas et l'IA qui voit les images, adaptés à ce PC (tailles confirmées avant téléchargement)"
Name: "prepare\outils"; Description: "Dictée vocale, navigateur d'Atlas, contrôle du PC et 7-Zip (environ 620 Mo)"
Name: "prepare\docker"; Description: "WSL 2 et Docker, pour exécuter du code (environ 1,4 Go, autorisation et redémarrage de Windows)"
Name: "prepare\kicad"; Description: "KiCad, pour les cartes électroniques (1 Go à télécharger, 10 Go sur le disque, autorisation de Windows)"
Name: "prepare\telephone"; Description: "Tailscale, pour Atlas sur ton téléphone (environ 165 Mo, autorisation de Windows, compte gratuit à créer)"

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; \
  Excludes: "historique_versions,.venv,.venv_pipeline,.venv_neural,.venv_ancien,.venv_neural_ancien,__pycache__,*.pyc,_backups,.env"; \
  Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Atlas IA\Atlas IA"; Filename: "{app}\Atlas-IA.exe"; WorkingDir: "{app}"
Name: "{autoprograms}\Atlas IA\Atlas IA (mode console)"; Filename: "{app}\DEMARRER.bat"; Parameters: "/console"; WorkingDir: "{app}"; IconFilename: "{app}\Atlas-IA.exe"
Name: "{autoprograms}\Atlas IA\Mettre à jour Atlas"; Filename: "{app}\METTRE_A_JOUR.bat"; WorkingDir: "{app}"; IconFilename: "{sys}\shell32.dll"; IconIndex: 238
Name: "{autoprograms}\Atlas IA\Réparer l'installation"; Filename: "{app}\INSTALLER.bat"; WorkingDir: "{app}"
Name: "{autoprograms}\Atlas IA\Guide d'installation"; Filename: "{app}\GUIDE_INSTALLATION.md"
Name: "{autoprograms}\Atlas IA\Désinstaller Atlas"; Filename: "{uninstallexe}"
Name: "{autodesktop}\Atlas IA"; Filename: "{app}\Atlas-IA.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{cmd}"; Parameters: "/c call ""{app}\INSTALLER.bat"" /auto"; WorkingDir: "{app}"; \
  StatusMsg: "Préparation de Python et vérification d'Atlas (quelques minutes)..."; Flags: waituntilterminated; Tasks: prepare
Filename: "{app}\.venv\Scripts\python.exe"; Parameters: "-m atlas.setup_auto installer{code:SetupFlags}"; WorkingDir: "{app}"; \
  StatusMsg: "Installation des logiciels cochés (peut être long). Réponds Oui aux fenêtres d'autorisation de Windows..."; \
  Flags: waituntilterminated skipifdoesntexist; Tasks: prepare
Filename: "{app}\Atlas-IA.exe"; WorkingDir: "{app}"; Description: "Démarrer Atlas maintenant"; \
  Flags: postinstall nowait skipifsilent

[Code]
function SetupFlags(Param: String): String;
begin
  Result := '';
  if WizardIsTaskSelected('prepare\neural') then Result := Result + ' --neuronal';
  if WizardIsTaskSelected('prepare\evolutive') then Result := Result + ' --evolutive';
  if WizardIsTaskSelected('prepare\modele') then Result := Result + ' --modele';
  if WizardIsTaskSelected('prepare\outils') then Result := Result + ' --outils';
  if WizardIsTaskSelected('prepare\docker') then Result := Result + ' --docker';
  if WizardIsTaskSelected('prepare\kicad') then Result := Result + ' --kicad';
  if WizardIsTaskSelected('prepare\telephone') then Result := Result + ' --telephone';
  if WizardSilent then Result := Result + ' --oui';
end;

{ Place libre, montrée sous les cases et recalculée à chaque clic. Tailles arrondies, une fois installées, en Go. }
var
  SpaceLabel: TNewStaticText;

function NeededSpace: Integer;
begin
  Result := 1;
  if WizardIsTaskSelected('prepare\neural') then Result := Result + 3;
  if WizardIsTaskSelected('prepare\modele') then Result := Result + 14;
  if WizardIsTaskSelected('prepare\outils') then Result := Result + 1;
  if WizardIsTaskSelected('prepare\docker') then Result := Result + 4;
  if WizardIsTaskSelected('prepare\kicad') then Result := Result + 10;
  if WizardIsTaskSelected('prepare\telephone') then Result := Result + 1;
end;

{ En Go ; -1 si Windows ne répond pas. }
function FreeSpace: Integer;
var
  Free, Total: Int64;
begin
  Result := -1;
  if GetSpaceOnDisk64(ExtractFileDrive(ExpandConstant('{localappdata}')), Free, Total) then
    Result := Free div 1073741824;
end;

procedure ShowSpace(Sender: TObject);
begin
  if FreeSpace < 0 then
    SpaceLabel.Caption := 'Il faut environ ' + IntToStr(NeededSpace) + ' Go.'
  else
    SpaceLabel.Caption := 'Il faut environ ' + IntToStr(NeededSpace) + ' Go. Place libre : ' + IntToStr(FreeSpace) + ' Go.';
  if (FreeSpace >= 0) and (FreeSpace < NeededSpace) then
    SpaceLabel.Font.Color := clRed
  else
    SpaceLabel.Font.Color := clWindowText;
end;

procedure InitializeWizard;
begin
  SpaceLabel := TNewStaticText.Create(WizardForm);
  SpaceLabel.Parent := WizardForm.SelectTasksPage;
  SpaceLabel.Left := WizardForm.TasksList.Left;
  SpaceLabel.Font.Style := [fsBold];
  WizardForm.TasksList.Height := WizardForm.TasksList.Height - ScaleY(22);
  SpaceLabel.Top := WizardForm.TasksList.Top + WizardForm.TasksList.Height + ScaleY(5);
  SpaceLabel.Anchors := [akLeft, akBottom];
  WizardForm.TasksList.OnClickCheck := @ShowSpace;
end;

function NextButtonClick(CurPageID: Integer): Boolean;
begin
  Result := True;
  if (CurPageID = wpSelectTasks) and not WizardSilent and (FreeSpace >= 0) and (FreeSpace < NeededSpace) then
    Result := MsgBox('Il faut environ ' + IntToStr(NeededSpace) + ' Go et il reste ' + IntToStr(FreeSpace) + ' Go sur ce disque.' + #13#10#13#10 +
      'Tu peux décocher des cases, et les ajouter plus tard dans Atlas avec « Tout installer ». Continuer quand même ?',
      mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES;
end;

{ WebView2, de Microsoft, affiche la fenêtre d'Atlas. Windows 11 l'a toujours, Windows 10 presque toujours.
  /ATLASWEBVIEW=absent : fait comme s'il manquait (essais). }
function HasWebView: Boolean;
var
  Key, Version: String;
begin
  Key := 'Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}';
  Version := '';
  if not RegQueryStringValue(HKLM, 'SOFTWARE\WOW6432Node\' + Key, 'pv', Version) then
    if not RegQueryStringValue(HKLM, 'SOFTWARE\' + Key, 'pv', Version) then
      RegQueryStringValue(HKCU, 'Software\' + Key, 'pv', Version);
  Result := (Version <> '') and (Version <> '0.0.0.0') and (ExpandConstant('{param:ATLASWEBVIEW|}') <> 'absent');
end;

procedure InstallWebView;
var
  Setup: String;
  Code: Integer;
  Done: Boolean;
begin
  if HasWebView then
    Exit;
  Done := False;
  WizardForm.StatusLabel.Caption := 'Installation de WebView2, de Microsoft, pour la fenêtre d''Atlas...';
  try
    DownloadTemporaryFile('https://go.microsoft.com/fwlink/p/?LinkId=2124703', 'webview2.exe', '', nil);
    Setup := ExpandConstant('{tmp}\webview2.exe');
    { Signature de Windows valide et éditeur Microsoft, sinon rien n'est lancé.
      PSModulePath : lancé depuis PowerShell 7, Windows PowerShell chercherait Get-AuthenticodeSignature au mauvais endroit. }
    if Exec('powershell.exe', '-NoProfile -Command "$env:PSModulePath=$PSHOME+''\Modules'';$ErrorActionPreference=''Stop'';$s=Get-AuthenticodeSignature -LiteralPath ''' + Setup + '''; ' +
         'if($s.Status -ne ''Valid''){exit 2};if($s.SignerCertificate.Subject -notmatch ''O=Microsoft Corporation''){exit 3}"', '', SW_HIDE, ewWaitUntilTerminated, Code) and (Code = 0) then
    begin
      Log('WebView2 : signature valide');
      if Exec(Setup, '/silent /install', '', SW_SHOWNORMAL, ewWaitUntilTerminated, Code) then
        Log('WebView2 : code ' + IntToStr(Code));
      Done := HasWebView;
    end
    else
      Log('WebView2 : signature refusée, code ' + IntToStr(Code));
  except
    Log('WebView2 : ' + GetExceptionMessage);
  end;
  if not Done and not WizardSilent then
    MsgBox('WebView2, de Microsoft, manque et n''a pas pu être installé. Sans lui, la fenêtre d''Atlas ne s''ouvre pas.' + #13#10#13#10 +
      'Installe-le depuis https://developer.microsoft.com/microsoft-edge/webview2/ ou ouvre « Atlas IA (mode console) » dans le menu Démarrer.',
      mbInformation, MB_OK);
end;

{ WSL 2 et Docker finissent de s'installer après un redémarrage : la dernière page le propose, puis Atlas se rouvre et termine.
  L'événement NeedRestart d'Inno Setup ne convient pas : il est lu avant les étapes de [Run], donc avant l'installation de Docker. }
var
  RestartWindows: Boolean;

procedure CurPageChanged(CurPageID: Integer);
var
  Marker: String;
  I: Integer;
begin
  if CurPageID = wpSelectTasks then
    ShowSpace(nil);
  Marker := ExpandConstant('{localappdata}\Atlas IA Local\redemarrage_requis.txt');
  if (CurPageID <> wpFinished) or not FileExists(Marker) then
    Exit;
  DeleteFile(Marker);
  RestartWindows := SuppressibleMsgBox('Windows doit redémarrer pour finir d''installer WSL 2 et Docker.' + #13#10 + #13#10 +
    'Après le redémarrage, Atlas se rouvre tout seul et termine.' + #13#10 + #13#10 +
    'Enregistre ton travail. Redémarrer quand tu appuieras sur « Terminer » ?', mbConfirmation, MB_YESNO, IDNO) = IDYES;
  if RestartWindows then
    for I := 0 to WizardForm.RunList.Items.Count - 1 do
      WizardForm.RunList.Checked[I] := False;
end;

procedure DeinitializeSetup;
var
  Code: Integer;
begin
  if RestartWindows then
    Exec(ExpandConstant('{sys}\shutdown.exe'), '/r /t 10 /c "Atlas IA : Windows redémarre pour finir l''installation."', '', SW_HIDE, ewNoWait, Code);
end;

var
  { Désinstallation : plan choisi dans la fenêtre d'Atlas, ou question simple si elle ne peut pas s'ouvrir. }
  PlanFile, ResultFile, PythonCommand: String;
  HasPlan, KeepData, KeepEnv, KeepBackups: Boolean;

procedure CurStepChanged(CurStep: TSetupStep);
var
  EnvFile: String;
begin
  if CurStep = ssPostInstall then
  begin
    InstallWebView;
    EnvFile := ExpandConstant('{app}\.env');
    if not FileExists(EnvFile) then
      SaveStringToFile(EnvFile,
        '# Genere par l''installeur Atlas. Voir .env.example pour toutes les options.' + #13#10 +
        'ATLAS_UPDATE_REPO=stefankgeek/atlas-ia' + #13#10 +
        'ATLAS_UPDATE_CANAL=auto' + #13#10 +
        'ATLAS_UPDATE_AUTO=1' + #13#10, False);
  end;
end;

{ Supprime le contenu d'un dossier, sauf _backups et .env s'ils sont gardés. }
procedure CleanFolder(Dir: String; WithEnv, WithBackups: Boolean);
var
  FindRec: TFindRec;
  Name: String;
begin
  if FindFirst(Dir + '\*', FindRec) then
  try
    repeat
      Name := FindRec.Name;
      if (Name <> '.') and (Name <> '..') and
         not (WithBackups and (CompareText(Name, '_backups') = 0)) and
         not (WithEnv and (CompareText(Name, '.env') = 0)) then
      begin
        if (FindRec.Attributes and FILE_ATTRIBUTE_DIRECTORY) <> 0 then
          DelTree(Dir + '\' + Name, True, True, True)
        else
          DeleteFile(Dir + '\' + Name);
      end;
    until not FindNext(FindRec);
  finally
    FindClose(FindRec);
  end;
  RemoveDir(Dir);
end;

{ Lance « python -m atlas.uninstall … » et attend la fin. Renvoie -1 si Python ne peut pas être lancé. }
function RunAtlas(Params: String): Integer;
var
  Python, App: String;
begin
  App := ExpandConstant('{app}');
  Python := App + '\.venv\Scripts\pythonw.exe';
  if not FileExists(Python) then
    Result := -1
  else if not Exec(Python, '-B -m atlas.uninstall ' + Params, App, SW_SHOWNORMAL, ewWaitUntilTerminated, Result) then
    Result := -1;
  Log('atlas.uninstall ' + Params + ' : ' + IntToStr(Result));
end;

{ Avant tout : les choix. Rien n'est supprimé ici, et « Annuler » laisse Atlas en place.
  /ATLASPLAN=fichier.json : plan préparé à l'avance, pour une désinstallation sans fenêtre (tests, administrateurs). }
function InitializeUninstall: Boolean;
var
  Code: Integer;
begin
  Result := True;
  KeepData := True;
  ResultFile := ExpandConstant('{%TEMP}\atlas-desinstallation.ini');
  DeleteFile(ResultFile);
  PlanFile := ExpandConstant('{param:ATLASPLAN|}');
  HasPlan := PlanFile <> '';
  if HasPlan or UninstallSilent then
    exit;
  PlanFile := ExpandConstant('{%TEMP}\atlas-desinstallation.json');
  DeleteFile(PlanFile);
  Code := RunAtlas('choisir --plan "' + PlanFile + '"');
  if Code = 2 then
    Result := False
  else if (Code = 0) and FileExists(PlanFile) then
    HasPlan := True
  else
    KeepData := MsgBox('La fenêtre de désinstallation d''Atlas ne peut pas s''ouvrir. Garder tes données personnelles ?' + #13#10#13#10 +
      'Discussions, mémoire, projets, apprentissage, réglages, sauvegardes et clés.' + #13#10 +
      'Oui = les garder (conseillé, pour réinstaller plus tard).' + #13#10 +
      'Non = tout supprimer définitivement.' + #13#10#13#10 +
      'Ollama, Docker, WSL, Python et les modèles restent en place : retire-les dans les Paramètres de Windows.',
      mbConfirmation, MB_YESNO or MB_DEFBUTTON1) = IDYES;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  Params: String;
  Code, Tries: Integer;
begin
  if CurUninstallStep = usUninstall then
  begin
    KeepEnv := KeepData;
    KeepBackups := KeepData;
    if HasPlan then
    begin
      Params := 'executer --plan "' + PlanFile + '" --resultat "' + ResultFile + '"';
      if UninstallSilent then
        Params := Params + ' --silencieux';
      if (RunAtlas(Params) <> 0) or not FileExists(ResultFile) then
      begin
        Log('Plan refusé ou interrompu : Atlas reste installé.');
        Abort;
      end;
      KeepEnv := GetIniString('atlas', 'env', '1', ResultFile) = '1';
      KeepBackups := GetIniString('atlas', 'sauvegardes', '1', ResultFile) = '1';
      PythonCommand := GetIniString('atlas', 'python', '', ResultFile);
    end;
  end;
  if CurUninstallStep = usPostUninstall then
  begin
    { Environnements Python, fichiers ajoutés par les mises à jour, caches. }
    CleanFolder(ExpandConstant('{app}'), KeepEnv, KeepBackups);
    if not HasPlan and not KeepData then
    begin
      DelTree(ExpandConstant('{localappdata}\Atlas IA Local'), True, True, True);
      DelTree(ExpandConstant('{localappdata}\Atlas IA Worker'), True, True, True);
      DelTree(ExpandConstant('{%USERPROFILE}\.atlas-mobile'), True, True, True);
      DelTree(ExpandConstant('{localappdata}\fr.atlas.ia.local'), True, True, True);
    end;
    { En dernier : Python faisait tourner tout ce qui précède. }
    if PythonCommand <> '' then
      for Tries := 1 to 20 do
      begin
        Exec(ExpandConstant('{cmd}'), '/c "' + PythonCommand + '"', '', SW_HIDE, ewWaitUntilTerminated, Code);
        Log('Désinstallation de Python : code ' + IntToStr(Code));
        { 1618 : Windows termine déjà une autre installation. Attendre, puis réessayer (5 minutes au plus). }
        if Code <> 1618 then
          break;
        Sleep(15000);
      end;
    DeleteFile(ResultFile);
    if not UninstallSilent then
      DeleteFile(PlanFile);
  end;
end;
