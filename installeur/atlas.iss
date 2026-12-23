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
Name: "prepare"; Description: "Préparer Python et lancer les tests maintenant (recommandé, Internet requis)"; GroupDescription: "Installation :"
Name: "prepare\neural"; Description: "Installer le moteur neuronal PyTorch adapté à ce PC (CPU ~200 Mo, ou CUDA ~2,5 Go avec NVIDIA)"
Name: "prepare\evolutive"; Description: "Activer l'intelligence évolutive (ACEE, DNGE, ANRE sous ATLAS Guardian)"
Name: "prepare\modele"; Description: "Installer Ollama et le modèle Atlas adapté à la mémoire du PC (taille confirmée avant téléchargement)"

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; \
  Excludes: "historique_versions,.venv,.venv_pipeline,.venv_neural,__pycache__,*.pyc,_backups,.env"; \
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
  StatusMsg: "Installation automatique : moteur neuronal, intelligence évolutive, modèle Atlas (peut être long)..."; \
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
  if WizardSilent then Result := Result + ' --oui';
end;

var
  KeepData: Boolean;

procedure CurStepChanged(CurStep: TSetupStep);
var
  EnvFile: String;
begin
  if CurStep = ssPostInstall then
  begin
    EnvFile := ExpandConstant('{app}\.env');
    if not FileExists(EnvFile) then
      SaveStringToFile(EnvFile,
        '# Genere par l''installeur Atlas. Voir .env.example pour toutes les options.' + #13#10 +
        'ATLAS_UPDATE_REPO=stefankgeek/atlas-ia' + #13#10 +
        'ATLAS_UPDATE_CANAL=auto' + #13#10 +
        'ATLAS_UPDATE_AUTO=1' + #13#10, False);
  end;
end;

{ Supprime le contenu d'un dossier. Si Keep est vrai, garde _backups et .env. }
procedure CleanFolder(Dir: String; Keep: Boolean);
var
  FindRec: TFindRec;
  Name: String;
begin
  if FindFirst(Dir + '\*', FindRec) then
  try
    repeat
      Name := FindRec.Name;
      if (Name <> '.') and (Name <> '..') and
         not (Keep and ((CompareText(Name, '_backups') = 0) or (CompareText(Name, '.env') = 0))) then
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

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usUninstall then
  begin
    KeepData := True;
    if not UninstallSilent then
      KeepData := MsgBox('Garder tes données personnelles ?' + #13#10#13#10 +
        'Mémoire, coffre, modèles entraînés, réglages, sauvegardes (_backups) et clés (.env).' + #13#10 +
        'Oui = les garder (conseillé, pour réinstaller plus tard).' + #13#10 +
        'Non = tout supprimer définitivement.' + #13#10#13#10 +
        'Les modèles Ollama ne sont jamais supprimés.',
        mbConfirmation, MB_YESNO or MB_DEFBUTTON1) = IDYES;
  end;
  if CurUninstallStep = usPostUninstall then
  begin
    { Environnements Python, fichiers ajoutés par les mises à jour, caches. }
    CleanFolder(ExpandConstant('{app}'), KeepData);
    if not KeepData then
    begin
      DelTree(ExpandConstant('{localappdata}\Atlas IA Local'), True, True, True);
      DelTree(ExpandConstant('{localappdata}\Atlas IA Worker'), True, True, True);
      DelTree(ExpandConstant('{%USERPROFILE}\.atlas-mobile'), True, True, True);
    end;
  end;
end;
