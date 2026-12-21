#ifndef Canal
#define Canal "beta"
#endif
#if Canal == "estavel"
#define Produto "OpenPeriferic"
#define Anterior "OpenPeriferic Beta"
#else
#define Produto "OpenPeriferic Beta"
#define Anterior "OpenPeriferic"
#endif
[Setup]
AppId=OpenPeriferic.Desktop
AppName={#Produto}
AppPublisher=euth006
UninstallDisplayName={#Produto} {#Versao}
SetupLogging=yes
AppVersion={#Versao}
DefaultDirName={localappdata}\Programs\OpenPeriferic
PrivilegesRequired=lowest
DisableProgramGroupPage=yes
SetupIconFile=interface\ui\OpenPeriferic.ico
UninstallDisplayIcon={app}\versoes\{#Versao}\OpenPeriferic.exe
OutputDir=dist
OutputBaseFilename=OpenPeriferic-Setup
Compression=lzma2
SolidCompression=yes
CloseApplications=yes
ArchitecturesAllowed=x64compatible
[Languages]
Name: "ptbr"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"
[Files]
Source: "dist\OpenPeriferic\*"; DestDir: "{app}\versoes\{#Versao}"; Flags: recursesubdirs ignoreversion
Source: "LICENSE"; DestDir: "{app}"
[InstallDelete]
Type: files; Name: "{autoprograms}\{#Anterior}.lnk"
Type: files; Name: "{userdesktop}\{#Anterior}.lnk"
[Icons]
Name: "{autoprograms}\{#Produto}"; Filename: "{app}\versoes\{#Versao}\OpenPeriferic.exe"; WorkingDir: "{app}\versoes\{#Versao}"
Name: "{userdesktop}\{#Produto}"; Filename: "{app}\versoes\{#Versao}\OpenPeriferic.exe"; WorkingDir: "{app}\versoes\{#Versao}"
[Run]
Filename: "{app}\versoes\{#Versao}\OpenPeriferic.exe"; Description: "Abrir OpenPeriferic"; Flags: nowait postinstall skipifsilent

[Code]
var
  Ultimo: Integer;

procedure CurInstallProgressChanged(CurProgress, MaxProgress: Integer);
var
  Nivel: Integer;
begin
  if (MaxProgress > 0) and (ExpandConstant('{param:OPINTERNO|0}') = '1') then
  begin
    Nivel := Round(100.0 * CurProgress / MaxProgress);
    if Nivel > Ultimo then
    begin
      Ultimo := Nivel;
      SaveStringToFile(ExpandConstant('{src}\progresso.txt'), IntToStr(Nivel), False);
    end;
  end;
end;
