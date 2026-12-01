; Inno Setup Script - Tạo bộ cài đặt Windows DinoRacer_Setup_v1.0.exe
; Yêu cầu cài Inno Setup 6 (https://jrsoftware.org/isinfo.php) và chạy build_pc.ps1 trước.

#define MyAppName "DinoRacer Ultimate"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "DinoRacer Studio"
#define MyAppExeName "DinoRacer.exe"

[Setup]
AppId={{8F9C3A2B-4E12-4A9E-9D24-7A6E2C45B101}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\DinoRacer
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
OutputDir=..\dist
OutputBaseFilename=DinoRacer_Setup_v{#MyAppVersion}
SetupIconFile=..\assets\images\ui\app_icon.ico
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut"; GroupDescription: "Additional icons:"; Flags: unchecked

[Files]
Source: "..\dist\DinoRacer\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Launch {#MyAppName}"; Flags: nowait postinstall skipifsilent
