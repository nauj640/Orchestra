; Orchestra Studio for Windows. Per user, no administrator rights.
; ISCC /DAppVersion=x.y.z /DStage=..\build\stage /O..\build installer\orchestra.iss
[Setup]
AppId={{6F0E5B8A-2C57-4C1E-9D55-0E7C9A5B41D2}
AppName=Orchestra Studio
AppVersion={#AppVersion}
AppPublisher=Orchestra
DefaultDirName={localappdata}\Programs\Orchestra
DisableDirPage=yes
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputBaseFilename=Orchestra-Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayName=Orchestra Studio

[Languages]
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"

[Files]
Source: "{#Stage}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Orchestra Studio"; Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\launcher.py"""; WorkingDir: "{app}"
Name: "{autodesktop}\Orchestra Studio"; Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\launcher.py"""; WorkingDir: "{app}"

[Run]
Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\launcher.py"""; Description: "Abrir Orchestra Studio"; Flags: postinstall nowait skipifsilent

[InstallDelete]
; Files of an earlier installer must not survive under the new ones.
Type: filesandordirs; Name: "{app}\python"
Type: filesandordirs; Name: "{app}\git"
Type: filesandordirs; Name: "{app}\payload"

[UninstallDelete]
Type: filesandordirs; Name: "{app}"

[Code]
var
  Purge: Boolean;
  SetupFailed: Boolean;

function Launcher(Params: String): Boolean;
var
  Code: Integer;
begin
  Result := Exec(ExpandConstant('{app}\python\pythonw.exe'),
    '"' + ExpandConstant('{app}\launcher.py') + '" ' + Params,
    ExpandConstant('{app}'), SW_HIDE, ewWaitUntilTerminated, Code) and (Code = 0);
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := '';
  if FileExists(ExpandConstant('{app}\launcher.py')) and FileExists(ExpandConstant('{app}\python\pythonw.exe')) then
    if not Launcher('--stop') then
      Result := 'No se pudo cerrar Orchestra. Ciérralo y vuelve a ejecutar el instalador.';
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then
    if not Launcher('--setup') then
    begin
      SetupFailed := True;
      SuppressibleMsgBox('No se pudo preparar Orchestra. El registro está en la carpeta .orchestra-app\perfil\logs de tu usuario.',
        mbError, MB_OK, IDOK);
    end;
end;

function GetCustomSetupExitCode: Integer;
begin
  if SetupFailed then Result := 10 else Result := 0;
end;

function InitializeUninstall: Boolean;
begin
  { Silent uninstall keeps the data unless /PURGE is given. }
  Purge := Pos('/PURGE', Uppercase(GetCmdTail)) > 0;
  { Nothing is deleted while Orchestra is still running. }
  if FileExists(ExpandConstant('{app}\python\pythonw.exe')) and not Launcher('--stop') then
  begin
    SuppressibleMsgBox('No se pudo cerrar Orchestra. Cierra sus ventanas y vuelve a desinstalar.',
      mbError, MB_OK, IDOK);
    Result := False;
    exit;
  end;
  if not UninstallSilent then
    Purge := MsgBox('¿Borrar también tus ajustes y la lista de proyectos?' + #13#10 + #13#10 +
      'Tus carpetas de proyectos no se tocan en ningún caso.', mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES;
  Result := True;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  Params: String;
begin
  if CurUninstallStep = usUninstall then
  begin
    Params := '--uninstall';
    if Purge then Params := Params + ' --purge';
    if not Launcher(Params) then
      SuppressibleMsgBox('Algunos datos de Orchestra no se pudieron borrar. Ciérralo y revisa la carpeta .orchestra-app.',
        mbError, MB_OK, IDOK);
  end;
end;
