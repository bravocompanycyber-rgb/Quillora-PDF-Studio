; Quillora PDF Studio — Inno Setup 6 installer
; Build the portable app first (PyInstaller), then compile this script.
; Expected layout after CI/local build:
;   dist\Quillora PDF Studio\Quillora PDF Studio.exe
;
; Compile with:
;   "C:\Users\bntcl\AppData\Local\Programs\Inno Setup 6\ISCC.exe" installer\quillora.iss

#define MyAppName "Quillora PDF Studio"
#define MyAppVersion "1.1.0"
#define MyAppPublisher "Bravo Company"
#define MyAppURL "https://github.com/bravocompanycyber-rgb/Quillora-PDF-Studio"
#define MyAppExeName "Quillora PDF Studio.exe"
#define MyAppSourceDir "..\dist\Quillora PDF Studio"

[Setup]
AppId={{B7E2C4A1-9F3D-4E8B-A6C2-1D5E8F0A2B3C}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}
DefaultDirName={localappdata}\Programs\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
LicenseFile=
InfoBeforeFile=
OutputDir=..\dist\installer
OutputBaseFilename=Quillora-PDF-Studio-Setup-{#MyAppVersion}
SetupIconFile=..\assets\logo.ico
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayIcon={app}\{#MyAppExeName}
VersionInfoVersion={#MyAppVersion}
VersionInfoCompany={#MyAppPublisher}
VersionInfoDescription={#MyAppName} installer
VersionInfoProductName={#MyAppName}
DisableWelcomePage=no
WizardSizePercent=100
CloseApplications=yes
RestartApplications=no
AllowNoIcons=yes
; Self-contained: no Python/Java/Ghostscript required on the target PC

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
; Entire PyInstaller COLLECT output (exe + _internal + bundled engines)
Source: "{#MyAppSourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\{cm:UninstallProgram,{#MyAppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#MyAppName}}"; Flags: nowait postinstall skipifsilent

[Code]
function InitializeSetup(): Boolean;
begin
  Result := True;
  if not DirExists(ExpandConstant('{#MyAppSourceDir}')) then
  begin
    MsgBox('Build output not found:' #13#10 + ExpandConstant('{#MyAppSourceDir}') + #13#10#13#10 +
           'Run the Windows CI build (or local PyInstaller) before compiling this installer.',
           mbError, MB_OK);
    Result := False;
  end;
end;
