; ClipChaser-Setup.exe. Build it with: iscc /DVersion=x.y.z /DSource=<the unzipped release folder> /DUv=<uv.exe> clipchaser.iss
; With /DUpdate it becomes update.exe, which goes into the zip: the same setup without the files. updates.py unzips a new
; version, tries it out and starts update.exe in that folder. It takes the files from there, so nothing is downloaded twice.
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
; uv reaches Python through a folder link that the user's own account made. The guard, on by default,
; is handed down to uv and refuses such links (os error 448), so the setup could not finish. It protects setups that run as admin.
RedirectionGuard=no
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
#ifdef Update
OutputBaseFilename=update
#else
OutputBaseFilename=ClipChaser-Setup
#endif

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "tr"; MessagesFile: "compiler:Languages\Turkish.isl"

[CustomMessages]
en.Downloading=Downloading the rest. This takes a few minutes, longer with an NVIDIA card.
tr.Downloading=Kalan parçalar iniyor. Birkaç dakika sürer, NVIDIA kartı varsa daha uzun.
en.DeleteData=Delete your streams, clips and settings too? (%1)%n%n They stay for a new installation if you say no. Videos you saved to other folders stay in any case.
tr.DeleteData=Yayınların, kliplerin ve ayarların da silinsin mi? (%1)%n%n Hayır dersen yeniden kurduğunda yerinde olurlar. Başka klasörlere kaydettiğin videolar her durumda kalır.
; the numbers: web/src/lib/errors.ts and docs/hata-kodlari.md
en.Error401=The rest could not be downloaded. Check your internet connection and try again.%n%nError code: CC-401
tr.Error401=Kalan parçalar indirilemedi. İnternet bağlantını kontrol edip yeniden dene.%n%nHata kodu: CC-401
en.Error402=There is not enough free space on the disk. Free about 4 GB and try again.%n%nError code: CC-402
tr.Error402=Diskte yeterli boş yer yok. Yaklaşık 4 GB yer açıp yeniden dene.%n%nHata kodu: CC-402
en.Error403=Windows did not let a file be written. Another program, often the antivirus, may be using it. Wait a moment and try again.%n%nError code: CC-403
tr.Error403=Windows bir dosyanın yazılmasına izin vermedi. Dosyayı başka bir program, çoğu zaman antivirüs kullanıyor olabilir. Biraz bekleyip yeniden dene.%n%nHata kodu: CC-403
en.Error404=The setup could not be completed. Try again. If it happens again, write to info@bebcode.com and attach this file:%n%1%n%nError code: CC-404
tr.Error404=Kurulum tamamlanamadı. Yeniden dene. Yine olursa info@bebcode.com adresine yaz ve şu dosyayı ekle:%n%1%n%nHata kodu: CC-404
en.NotFinished=ClipChaser is not ready yet (CC-%1). Run this setup again to complete it. What has been downloaded is kept.
tr.NotFinished=ClipChaser henüz hazır değil (CC-%1). Tamamlamak için bu kurulumu yeniden çalıştır. İnen parçalar yerinde kalır.
en.OnlyUpdate=This file belongs to the updates of ClipChaser. To install it, download ClipChaser-Setup.exe from clipchaser.app.
tr.OnlyUpdate=Bu dosya ClipChaser güncellemelerinin parçasıdır. Kurmak için clipchaser.app adresinden ClipChaser-Setup.exe'yi indir.

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"

[InstallDelete]
Type: filesandordirs; Name: "{app}\engine\clipchaser"

[Files]
#ifdef Update
Source: "{src}\*"; DestDir: "{app}"; Excludes: "start.sh,update.exe,.venv,*.egg-info,__pycache__,setup.*"; Flags: external ignoreversion recursesubdirs
#else
Source: "{#Source}\*"; DestDir: "{app}"; Excludes: "start.sh"; Flags: ignoreversion recursesubdirs
Source: "{#Uv}"; DestDir: "{app}\.uv"; Flags: ignoreversion
#endif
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

; startup.py: opening with the computer
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: none; ValueName: "ClipChaser"; Flags: dontcreatekey uninsdeletevalue

[UninstallDelete]
; downloaded by the setup. The clips and settings live elsewhere: CurUninstallStepChanged asks about them
Type: filesandordirs; Name: "{app}\.uv"
Type: filesandordirs; Name: "{app}\engine"
Type: dirifempty; Name: "{app}"

[Code]
function CreateMutexW(Security: LongWord; Owner: Boolean; Name: String): LongWord;
external 'CreateMutexW@kernel32.dll stdcall';

var
  Done: Boolean;
  Trouble: Integer;  // of ClipChaser.bat, or 0

function Ready: Boolean;
begin
  Result := Done;
end;

// Without this a setup that failed would end with 0, as if everything were in place.
function GetCustomSetupExitCode: Integer;
begin
  if Done then Result := 0 else Result := Trouble;
end;

// Open without a window there is nothing that the user could close. api.py refuses while a panel is open or something is being made.
procedure QuitBackground;
var
  Http: Variant;
  I: Integer;
begin
  if not CheckForMutexes('ClipChaser') then exit;
  try
    Http := CreateOleObject('WinHttp.WinHttpRequest.5.1');
    Http.SetTimeouts(2000, 2000, 5000, 5000);
    Http.Open('POST', 'http://127.0.0.1:4747/api/quit', False);
    Http.Send('');
    if Http.Status <> 204 then exit;
  except
    exit;
  end;
  for I := 1 to 60 do begin
    if not CheckForMutexes('ClipChaser') then exit;
    Sleep(250);
  end;
end;

function InitializeSetup: Boolean;
begin
#ifdef Update
  Result := ExpandConstant('{param:HOME|}') <> '';
  if not Result then begin
    MsgBox(CustomMessage('OnlyUpdate'), mbInformation, MB_OK);
    exit;
  end;
#endif
  QuitBackground;
  Result := True;
end;

function InitializeUninstall: Boolean;
begin
  QuitBackground;
  Result := True;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  Usual, Data: String;
  Lines: TArrayOfString;
begin
  if (CurUninstallStep <> usPostUninstall) or UninstallSilent or (GetEnv('CLIPCHASER_DATA') <> '') then exit;
  Usual := ExpandConstant('{localappdata}\clipchaser');  // config.py: BASE
  Data := Usual;
  if LoadStringsFromFile(Usual + '\location.txt', Lines) and (GetArrayLength(Lines) > 0) then
    Data := Lines[0];  // place.py: the folder that was chosen
  if not FileExists(Data + '\clipchaser.db') then exit;
  if MsgBox(FmtMessage(CustomMessage('DeleteData'), [Data]), mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then begin
    DelTree(Data, True, True, True);
    DelTree(Usual, True, True, True);
  end;
end;

function Reason: String;
begin
  case Trouble of
    401, 402, 403: Result := CustomMessage('Error' + IntToStr(Trouble));
  else
    Result := FmtMessage(CustomMessage('Error404'), [ExpandConstant('{app}\engine\setup.log')]);
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if (CurStep = ssInstall) and WizardSilent then
    CreateMutexW(0, False, 'ClipChaser setup');  // __main__.py: opened now, ClipChaser waits until we have ended
  if CurStep <> ssPostInstall then exit;
  WizardForm.StatusLabel.Caption := CustomMessage('Downloading');
  WizardForm.FilenameLabel.Caption := '';
  WizardForm.ProgressGauge.Style := npbstMarquee;
  repeat
    if not Exec(ExpandConstant('{app}\ClipChaser.bat'), '--setup', ExpandConstant('{app}'), SW_HIDE, ewWaitUntilTerminated, Trouble) then
      Trouble := 404;
    Done := (Trouble = 0) or (Trouble = 405);  // 405: only the files for the NVIDIA card are missing, ClipChaser offers them
  until Done or (SuppressibleMsgBox(Reason, mbError, MB_RETRYCANCEL, IDCANCEL) <> IDRETRY);
  WizardForm.ProgressGauge.Style := npbstNormal;
  if Done then  // updates.py looks for these
    RenameFile(ExpandConstant('{app}\engine\update.txt'), ExpandConstant('{app}\engine\updated.txt'));
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  if (CurPageID = wpFinished) and not Done then
    WizardForm.FinishedLabel.Caption := FmtMessage(CustomMessage('NotFinished'), [IntToStr(Trouble)]);
end;

// ClipChaser closed itself for the update: it comes back in any case, and says what went wrong. 1.2.1 to 1.2.4 send only REOPEN=1.
procedure DeinitializeSetup;
var
  Reopen, Home, Options: String;
  Code: Integer;
begin
  Reopen := ExpandConstant('{param:REOPEN|0}');
  if Reopen = '0' then exit;
  try
    Home := ExpandConstant('{app}');
  except  // it ended before the folder was known
    Home := ExpandConstant('{param:HOME|}');
  end;
  if Home = '' then exit;
  Options := '-m clipchaser --app';
  if Reopen = 'background' then Options := Options + ' --background';
  Exec(Home + '\engine\.venv\Scripts\pythonw.exe', Options, Home, SW_SHOWNORMAL, ewNoWait, Code);
end;
