# Someone still has an older version and presses its button to update: it has to become the new one, with everything in place.
param([string]$Old = '1.2.2')
$ErrorActionPreference = 'Stop'
$app = "$env:TEMP\old\ClipChaser"
$env:PATH = "$env:SystemRoot\System32;$env:SystemRoot;$env:SystemRoot\System32\WindowsPowerShell\v1.0"
$env:CLIPCHASER_DATA = "$env:TEMP\old data"
Invoke-WebRequest "https://github.com/bebcode/clipchaser/releases/download/v$Old/ClipChaser-Setup.exe" -OutFile "$env:TEMP\old.exe" -UseBasicParsing
$setup = Start-Process "$env:TEMP\old.exe" "/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /DIR=`"$app`"" -Wait -PassThru
if ($setup.ExitCode) { throw "the setup of $Old ended with $($setup.ExitCode)" }

# the old program itself, only its answer from GitHub is replaced
$script = "$env:TEMP\old_update.py"
@'
import hashlib, sys
from pathlib import Path
from clipchaser import __main__, updates
setup = Path(sys.argv.pop(1))
updates.latest = lambda: {"version": "99.0.0", "setup": setup.as_uri(), "sha256": hashlib.sha256(setup.read_bytes()).hexdigest()}
__main__.main()
'@ | Set-Content $script
$new = (Resolve-Path dist/ClipChaser-Setup.exe).Path
$url = 'http://localhost:4747/api'
Start-Process "$app\engine\.venv\Scripts\pythonw.exe" "`"$script`" `"$new`" --app" -WorkingDirectory $app
for ($i = 0; $i -lt 90; $i++) { try { $was = (Invoke-RestMethod "$url/health").version; break } catch { Start-Sleep 2 } }
if ($was -ne $Old) { throw "$was is open instead of $Old" }
Invoke-RestMethod "$url/sample" -Method Post | Out-Null
for ($i = 0; $i -lt 90; $i++) {
  Start-Sleep 2
  try { Invoke-RestMethod "$url/version" -Method Post | Out-Null; break } catch {}  # refused while the sample is scanned
}
$want = (Select-String engine/clipchaser/__init__.py -Pattern '"(.+)"').Matches[0].Groups[1].Value
$from = Get-Date
do {
  Start-Sleep 2
  $is = try { (Invoke-RestMethod "$url/health").version } catch { '' }
  if (((Get-Date) - $from).TotalMinutes -gt 5) { Get-Content "$env:CLIPCHASER_DATA\clipchaser.log", "$app\engine\setup.log"; throw "still $is" }
} until ($is -eq $want -and $is -ne $Old)
"$Old became $is in $([int]((Get-Date) - $from).TotalSeconds) s"
if (-not (Invoke-RestMethod "$url/streams").Count) { throw 'the streams are gone' }
if ((Invoke-RestMethod "$url/version").parts) { throw 'something is missing' }
Get-Process pythonw -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep 3
Start-Process "$app\unins000.exe" '/VERYSILENT /SUPPRESSMSGBOXES' -Wait
