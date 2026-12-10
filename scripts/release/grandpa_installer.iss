; Grandpa installer (Inno Setup 6, free: https://jrsoftware.org/isinfo.php).
;
; Wraps the folder made by scripts\release\build_exe.ps1 (dist\Grandpa) into
; one setup file: dist\installer\Grandpa-Setup-<version>.exe.
;
; Build:
;   powershell -ExecutionPolicy Bypass -File scripts\release\build_installer.ps1
;
; Installs for the current user only (no admin prompt), into
; %LOCALAPPDATA%\Programs\Grandpa, with Start-menu and optional desktop
; shortcuts. Settings, memory and chats live in %USERPROFILE%\.grandpa and are
; never touched by install or uninstall. Models stay in Ollama.

#ifndef AppVersion
  #define AppVersion "1.0.1"
#endif

[Setup]
AppId={{6C1E9B5A-3F0D-4E8B-9A57-1D2C3B4A5F60}
AppName=Grandpa
AppVersion={#AppVersion}
AppPublisher=Hari Hara Sudhan
AppPublisherURL=https://trhariharasudhan.github.io/Grandpa/
DefaultDirName={localappdata}\Programs\Grandpa
DefaultGroupName=Grandpa
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\..\dist\installer
OutputBaseFilename=Grandpa-Setup-{#AppVersion}
SetupIconFile=..\..\assets\brand\grandpa.ico
UninstallDisplayIcon={app}\Grandpa.exe
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ChangesEnvironment=yes
LicenseFile=..\..\LICENSE
ArchitecturesInstallIn64BitMode=x64compatible
ArchitecturesAllowed=x64compatible

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"

[Files]
Source: "..\..\dist\Grandpa\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Dirs]
Name: "{app}\bin"

[Code]
function NeedsAddPath(Param: string): boolean;
var OrigPath: string;
begin
  if not RegQueryStringValue(HKEY_CURRENT_USER, 'Environment', 'Path', OrigPath) then begin
    Result := True; exit;
  end;
  Result := Pos(';' + Uppercase(Param) + ';', ';' + Uppercase(OrigPath) + ';') = 0;
end;

procedure CurStepChanged(CurStep: TSetupStep);
var Shim: String;
begin
  if CurStep = ssPostInstall then begin
    Shim := '@echo off' + #13#10 + '"%~dp0..\grandpa-cli.exe" %*' + #13#10;
    SaveStringToFile(ExpandConstant('{app}\bin\grandpa.cmd'), Shim, False);
  end;
end;

[Registry]
; `grandpa` in any new terminal (user PATH; nothing system-wide)
Root: HKCU; Subkey: "Environment"; ValueType: expandsz; ValueName: "Path"; ValueData: "{olddata};{app}\bin"; Check: NeedsAddPath(ExpandConstant('{app}\bin'))

[Icons]
Name: "{userprograms}\Grandpa"; Filename: "{app}\Grandpa.exe"; IconFilename: "{app}\Grandpa.exe"
Name: "{userdesktop}\Grandpa"; Filename: "{app}\Grandpa.exe"; Tasks: desktopicon

[Run]
; Start with Windows: the background server, the orb and its Ctrl+Alt+A key.
Filename: "{app}\grandpa-cli.exe"; Parameters: "startup enable"; Flags: runhidden waituntilterminated
Filename: "{app}\Grandpa.exe"; Description: "Open Grandpa now"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{app}\grandpa-cli.exe"; Parameters: "startup disable"; Flags: runhidden waituntilterminated; RunOnceId: "GrandpaStartupOff"
