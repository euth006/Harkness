#ifndef Canal
#define Canal "beta"
#endif
#if Canal == "estavel"
#define Produto "Harkness"
#define Anterior "Harkness Beta"
#else
#define Produto "Harkness Beta"
#define Anterior "Harkness"
#endif
#define Id "OpenPeriferic.Desktop"
; Com /DTeste, nomes à parte: instala e remove sem tocar na instalação de verdade nem nos atalhos dela.
#ifdef Teste
#undef Id
#define Id "Harkness.Teste"
#undef Produto
#define Produto "Harkness Teste"
#undef Anterior
#define Anterior "Harkness Teste antigo"
#endif
[Setup]
AppId={#Id}
AppName={#Produto}
AppPublisher=euth006
UninstallDisplayName={#Produto} {#Versao}
SetupLogging=yes
AppVersion={#Versao}
DefaultDirName={localappdata}\Programs\OpenPeriferic
PrivilegesRequired=lowest
DisableProgramGroupPage=yes
SetupIconFile=interface\ui\OpenPeriferic.ico
UninstallDisplayIcon={app}\Harkness.exe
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
Source: "dist\Harkness.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "LICENSE"; DestDir: "{app}"
[InstallDelete]
Type: files; Name: "{autoprograms}\{#Anterior}.lnk"
Type: files; Name: "{userdesktop}\{#Anterior}.lnk"
#ifndef Teste
; O programa se chamava OpenPeriferic, e os atalhos daquela época abririam uma versão antiga.
Type: files; Name: "{autoprograms}\OpenPeriferic.lnk"
Type: files; Name: "{userdesktop}\OpenPeriferic.lnk"
Type: files; Name: "{autoprograms}\OpenPeriferic Beta.lnk"
Type: files; Name: "{userdesktop}\OpenPeriferic Beta.lnk"
#endif
[Icons]
Name: "{autoprograms}\{#Produto}"; Filename: "{app}\Harkness.exe"; WorkingDir: "{app}"; AppUserModelID: "OpenPeriferic.Desktop"
Name: "{userdesktop}\{#Produto}"; Filename: "{app}\Harkness.exe"; WorkingDir: "{app}"; AppUserModelID: "OpenPeriferic.Desktop"
[UninstallDelete]
Type: files; Name: "{app}\atual.txt"
Type: files; Name: "{app}\nova.txt"
Type: files; Name: "{app}\recusada.txt"
[Run]
Filename: "{app}\Harkness.exe"; Description: "Abrir Harkness"; Flags: nowait postinstall skipifsilent

[Code]
var
  Ultimo: Integer;

{ O iniciador testa a versão de nova.txt e só então ela substitui a atual. }
procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then
    if not SaveStringToFile(ExpandConstant('{app}\nova.txt'), '{#Versao}', False) then
      RaiseException('Não foi possível registrar a versão nova.');
end;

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
