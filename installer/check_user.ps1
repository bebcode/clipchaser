# The setup for most people: no admin rights and no Python. The CI machine has a Python that uv would take, and then uv makes
# none of the folder links that the guard of Inno Setup refuses (os error 448). For CI.
$ErrorActionPreference = 'Stop'
$box = 'C:\Users\Public\ClipChaser check'
New-Item $box, "$box\temp" -ItemType Directory -Force | Out-Null
icacls $box /grant '*S-1-5-32-545:(OI)(CI)F' | Out-Null
Copy-Item dist/ClipChaser-Setup.exe $box

$password = ConvertTo-SecureString "Cc1!$([guid]::NewGuid())" -AsPlainText -Force
New-LocalUser plain -Password $password | Out-Null
Add-LocalGroupMember -SID 'S-1-5-32-545' -Member plain
# the new process gets the variables of this one, which point into the folders of the admin
Set-Content "$box\run.bat" -Encoding ascii -Value @"
@echo off
set "TEMP=$box\temp"
set "TMP=$box\temp"
set "USERPROFILE=C:\Users\plain"
set "APPDATA=C:\Users\plain\AppData\Roaming"
set "LOCALAPPDATA=C:\Users\plain\AppData\Local"
set "UV_PYTHON_PREFERENCE=only-managed"
whoami /groups | findstr /c:"S-1-5-32-544" && exit /b 77
"$box\ClipChaser-Setup.exe" /VERYSILENT /SUPPRESSMSGBOXES /NORESTART "/DIR=$box\app" "/LOG=$box\inno.log" %*
exit /b %errorlevel%
"@
function Install($options) {
  $run = Start-Process "$env:SystemRoot\System32\cmd.exe" "/c `"`"$box\run.bat`" $options`"" -Credential ([pscredential]::new('plain', $password)) -LoadUserProfile -WorkingDirectory $box -WindowStyle Hidden -PassThru
  $run.Handle | Out-Null  # without it the exit code is lost
  if (-not $run.WaitForExit(600000)) { throw 'the setup did not end in 10 minutes' }
  $run.ExitCode
}
$code = Install '/REDIRECTIONGUARD'
"with the guard: $code"
Select-String "$box\inno.log" -Pattern 'redirection|448' | ForEach-Object Line
Get-Content "$box\app\engine\setup.log" -ErrorAction SilentlyContinue
Get-ChildItem "$box\app\.uv\python" -Force | Format-Table Name, LinkType, Target
if (-not $code) { throw 'the guard stopped nothing, so this check proves nothing' }
Remove-Item "$box\app" -Recurse -Force
$code = Install ''
Select-String "$box\inno.log" -Pattern 'redirection|448' | ForEach-Object Line
if ($code -or -not (Test-Path "$box\app\engine\.venv\Scripts\pythonw.exe")) {
  Get-Content "$box\app\engine\setup.log" -ErrorAction SilentlyContinue
  throw "without admin rights the setup ended with $code"
}
'installed without admin rights'
