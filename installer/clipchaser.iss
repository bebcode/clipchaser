; ClipChaser-Setup.exe. Build it with: iscc /DVersion=x.y.z /DSource=<the unzipped release folder> /DUv=<uv.exe> clipchaser.iss
; It carries the program and uv. Python and the libraries are downloaded at the first start (ClipChaser.bat).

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
SetupIconFile=clipchaser.ico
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

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"

[InstallDelete]
Type: filesandordirs; Name: "{app}\engine\clipchaser"

[Files]
Source: "{#Source}\*"; DestDir: "{app}"; Excludes: "start.sh"; Flags: ignoreversion recursesubdirs
Source: "{#Uv}"; DestDir: "{app}\.uv"; Flags: ignoreversion
Source: "clipchaser.ico"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\ClipChaser"; Filename: "{app}\ClipChaser.bat"; IconFilename: "{app}\clipchaser.ico"
Name: "{autodesktop}\ClipChaser"; Filename: "{app}\ClipChaser.bat"; IconFilename: "{app}\clipchaser.ico"; Tasks: desktopicon

[Run]
Filename: "{app}\ClipChaser.bat"; Description: "{cm:LaunchProgram,ClipChaser}"; Flags: postinstall shellexec nowait skipifsilent

[UninstallDelete]
; downloaded at the first start. The clips and settings live elsewhere and stay
Type: filesandordirs; Name: "{app}\.uv"
Type: filesandordirs; Name: "{app}\engine"
Type: dirifempty; Name: "{app}"
