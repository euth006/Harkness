[Setup]
AppId=OpenPeriferic.Desktop
AppName=OpenPeriferic
AppVersion={#Versao}
DefaultDirName={localappdata}\Programs\OpenPeriferic
PrivilegesRequired=lowest
DisableProgramGroupPage=yes
SetupIconFile=interface\ui\OpenPeriferic.ico
UninstallDisplayIcon={app}\OpenPeriferic.exe
OutputDir=dist
OutputBaseFilename=OpenPeriferic-Setup
Compression=lzma2
SolidCompression=yes
CloseApplications=yes
ArchitecturesAllowed=x64compatible
[Languages]
Name: "ptbr"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"
[Files]
Source: "dist\OpenPeriferic\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion
Source: "LICENSE"; DestDir: "{app}"
[Icons]
Name: "{autoprograms}\OpenPeriferic"; Filename: "{app}\OpenPeriferic.exe"
[Run]
Filename: "{app}\OpenPeriferic.exe"; Description: "Abrir OpenPeriferic"; Flags: nowait postinstall skipifsilent
