; Inno Setup script for the TodoCheck Windows installer.
; Built by .github/workflows/build.yml after PyInstaller has produced
; dist\TodoCheck\. Pass the version on the command line:
;   ISCC /DMyAppVersion=0.2.0 packaging\windows\TodoCheck.iss

#ifndef MyAppVersion
  #define MyAppVersion "0.0.0"
#endif

[Setup]
AppId={{8C0E7B1E-5A7B-4C4B-9C6E-2D7C2B1A9F31}
AppName=TodoCheck
AppVersion={#MyAppVersion}
AppVerName=TodoCheck {#MyAppVersion}
AppPublisher=TodoCheck
; Per-user install: no administrator rights, matches the per-user data dir.
PrivilegesRequired=lowest
DefaultDirName={localappdata}\Programs\TodoCheck
DisableProgramGroupPage=yes
DisableDirPage=auto
OutputDir=..\..\dist
OutputBaseFilename=TodoCheck-{#MyAppVersion}-windows-setup
SetupIconFile=..\..\app\resources\chick.ico
UninstallDisplayIcon={app}\TodoCheck.exe
UninstallDisplayName=TodoCheck
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
; Ask a running TodoCheck to close before files are replaced.
CloseApplications=yes
RestartApplications=no

[Languages]
#if FileExists(CompilerPath + "Languages\ChineseSimplified.isl")
Name: "chinesesimplified"; MessagesFile: "compiler:Languages\ChineseSimplified.isl"
#endif
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "..\..\dist\TodoCheck\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
; Also place the license and notices at the top of the install folder.
Source: "..\..\LICENSE"; DestDir: "{app}"; DestName: "LICENSE.txt"; Flags: ignoreversion
Source: "..\..\THIRD_PARTY_NOTICES.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\..\licenses\*"; DestDir: "{app}\licenses"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\TodoCheck"; Filename: "{app}\TodoCheck.exe"
Name: "{autodesktop}\TodoCheck"; Filename: "{app}\TodoCheck.exe"; Tasks: desktopicon

[Registry]
; Created by the app's "开机启动" option; remove it on uninstall so Windows
; does not try to launch a deleted program at login. ValueType none means
; the installer itself never writes the value.
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueName: "TodoCheck"; ValueType: none; Flags: uninsdeletevalue

[Run]
Filename: "{app}\TodoCheck.exe"; Description: "{cm:LaunchProgram,TodoCheck}"; Flags: nowait postinstall skipifsilent

; User data in %LOCALAPPDATA%\TodoCheck (tasks, settings, logs) is kept on
; uninstall on purpose, so reinstalling restores everything.
