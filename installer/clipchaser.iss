; ClipChaser-Setup.exe. Build it with: iscc /DVersion=x.y.z /DSource=<the unzipped release folder> /DUv=<uv.exe> clipchaser.iss
; It carries the program and uv. Python and the libraries are downloaded at the end of the setup (ClipChaser.bat --setup).

#define Start "{app}\engine\.venv\Scripts\pythonw.exe"

[Setup]
AppId={{6B0E4C1B-6E0D-4D0C-9A57-0C5E3E6E9B41}
AppName=ClipChaser
AppVersion={#Version}
AppPublisher=BEBCODE
VersionInfoVersion={#Version}
DefaultDirName={autopf}\ClipChaser
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
DisableProgramGroupPage=yes
LicenseFile={#Source}\LICENSE
SetupIconFile=..\engine\clipchaser\assets\clipchaser.ico
UninstallDisplayIcon={app}\clipchaser.ico
UninstallDisplayName=ClipChaser
; __main__.py holds this while ClipChaser is open: updating or removing it then would leave half of it behind
AppMutex=ClipChaser
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
OutputDir=..\dist
OutputBaseFilename=ClipChaser-Setup

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "tr"; MessagesFile: "compiler:Languages\Turkish.isl"

[CustomMessages]
en.Downloading=Downloading the rest. This takes a few minutes, longer with an NVIDIA card.
tr.Downloading=Kalan parçalar iniyor. Birkaç dakika sürer, NVIDIA kartı varsa daha uzun.
en.NotReady=The rest could not be downloaded. Check your internet connection and run this setup again.
tr.NotReady=Kalan parçalar inmedi. İnternet bağlantını kontrol edip bu kurulumu yeniden çalıştır.

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"

[InstallDelete]
Type: filesandordirs; Name: "{app}\engine\clipchaser"

[Files]
Source: "{#Source}\*"; DestDir: "{app}"; Excludes: "start.sh"; Flags: ignoreversion recursesubdirs
Source: "{#Uv}"; DestDir: "{app}\.uv"; Flags: ignoreversion
Source: "..\engine\clipchaser\assets\clipchaser.ico"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
; pythonw: no console window
Name: "{autoprograms}\ClipChaser"; Filename: "{#Start}"; Parameters: "-m clipchaser --app"; WorkingDir: "{app}"; IconFilename: "{app}\clipchaser.ico"
Name: "{autodesktop}\ClipChaser"; Filename: "{#Start}"; Parameters: "-m clipchaser --app"; WorkingDir: "{app}"; IconFilename: "{app}\clipchaser.ico"; Tasks: desktopicon

[Run]
Filename: "{#Start}"; Parameters: "-m clipchaser --app"; WorkingDir: "{app}"; Description: "{cm:LaunchProgram,ClipChaser}"; Flags: postinstall nowait skipifsilent; Check: Ready

[Registry]
; notify.py writes these when the streamer wants notifications
Root: HKCU; Subkey: "Software\Classes\clipchaser"; Flags: dontcreatekey uninsdeletekey
Root: HKCU; Subkey: "Software\Classes\AppUserModelId\BEBCODE.ClipChaser"; Flags: dontcreatekey uninsdeletekey

[UninstallDelete]
; downloaded by the setup. The clips and settings live elsewhere and stay
Type: filesandordirs; Name: "{app}\.uv"
Type: filesandordirs; Name: "{app}\engine"
Type: dirifempty; Name: "{app}"

[Code]
var
  Done: Boolean;

function Ready: Boolean;
begin
  Result := Done;
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  Code: Integer;
begin
  if CurStep <> ssPostInstall then exit;
  WizardForm.StatusLabel.Caption := CustomMessage('Downloading');
  WizardForm.FilenameLabel.Caption := '';
  WizardForm.ProgressGauge.Style := npbstMarquee;
  Done := Exec(ExpandConstant('{app}\ClipChaser.bat'), '--setup', ExpandConstant('{app}'), SW_HIDE, ewWaitUntilTerminated, Code) and (Code = 0);
  WizardForm.ProgressGauge.Style := npbstNormal;
  if not Done then
    SuppressibleMsgBox(CustomMessage('NotReady'), mbError, MB_OK, IDOK)
  else if ExpandConstant('{param:REOPEN|0}') = '1' then  // updates.py: ClipChaser closed itself for this
    Exec(ExpandConstant('{#Start}'), '-m clipchaser --app', ExpandConstant('{app}'), SW_SHOWNORMAL, ewNoWait, Code);
end;
