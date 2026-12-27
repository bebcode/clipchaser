# For Windows PowerShell: the commands for packages belong to it.
# What a user of the Store does: install, start, open the sample, make a video, remove. For CI: it trusts a certificate made here.
param([Parameter(Mandatory)] [string]$Package)
$ErrorActionPreference = 'Stop'
$url = 'http://localhost:4747/api'
[xml]$manifest = Get-Content "$PSScriptRoot/../../dist/store/AppxManifest.xml"
$name, $publisher = $manifest.Package.Identity.Name, $manifest.Package.Identity.Publisher

$certificate = New-SelfSignedCertificate -Type Custom -KeyUsage DigitalSignature -Subject $publisher -CertStoreLocation Cert:\CurrentUser\My `
  -TextExtension @('2.5.29.37={text}1.3.6.1.5.5.7.3.3', '2.5.29.19={text}')
Export-Certificate -Cert $certificate -FilePath "$env:TEMP\store.cer" | Out-Null
Import-Certificate -FilePath "$env:TEMP\store.cer" -CertStoreLocation Cert:\LocalMachine\TrustedPeople | Out-Null
$signtool = Get-ChildItem "${env:ProgramFiles(x86)}/Windows Kits/10/bin/10.*/x64/signtool.exe" | Sort-Object { [version]$_.Directory.Parent.Name } | Select-Object -Last 1
& $signtool.FullName sign /fd SHA256 /sha1 $certificate.Thumbprint $Package | Out-Null
if ($LASTEXITCODE) { throw 'the package could not be signed' }

$from = Get-Date
Add-AppxPackage $Package
$app = Get-AppxPackage $name
"installed in $([int]((Get-Date) - $from).TotalSeconds) s: $($app.PackageFullName)"
$data = "$env:LOCALAPPDATA\Packages\$($app.PackageFamilyName)\LocalCache\Local\clipchaser"
$log = "$data\clipchaser.log"

function Fail($why) {
  if (Test-Path $log) { Get-Content $log }
  Get-WinEvent -LogName 'Microsoft-Windows-AppModel-Runtime/Admin' -MaxEvents 10 -ErrorAction SilentlyContinue | Format-List TimeCreated, Message
  throw $why
}
function Wait-For($what, $seconds, $test) {
  $until = (Get-Date).AddSeconds($seconds)
  while ((Get-Date) -lt $until) {
    $found = try { & $test } catch { $null }
    if ($found) { return $found }
    Start-Sleep 1
  }
  Fail "not within $seconds s: $what"
}

$from = Get-Date
Start-Process "shell:AppsFolder\$($app.PackageFamilyName)!ClipChaser"
$health = Wait-For 'the start' 120 { Invoke-RestMethod "$url/health" }
"start: $([int]((Get-Date) - $from).TotalSeconds) s"
if ($health.data -ne $data) { Fail "the data is in $($health.data)" }
if ($health.can_start) { Fail 'offers to open with the computer, which a package cannot do this way' }
$news = Invoke-RestMethod "$url/version"
if (-not $news.store -or $news.newest -or $news.own) { Fail "updates itself: $($news | ConvertTo-Json)" }
Wait-For 'its window' 60 { Get-Process | Where-Object MainWindowTitle -like '*ClipChaser*' } | Select-Object ProcessName, MainWindowTitle | Out-String

Invoke-RestMethod "$url/sample" -Method Post | Out-Null
$id = (Invoke-RestMethod "$url/streams")[0].id
$clips = Wait-For 'the clips of the sample' 180 {
  $all = @((Invoke-RestMethod "$url/streams/$id").items)
  if ($all.Count -and -not ($all | Where-Object { -not $_.ready })) { , $all }
}
$clip = $clips[0].id
Invoke-RestMethod "$url/clips/$clip/render" -Method Post | Out-Null
$made = Wait-For 'the finished video' 240 { (Invoke-RestMethod "$url/clips/$clip").output }
"finished video: $([math]::Round($made.size / 1MB, 1)) MB"
if (-not (Test-Path "$data\clipchaser.db")) { Fail 'the data is not where others can find it' }

# the speech model is loaded inside the package; the smallest one is enough for that
Set-Content "$env:TEMP\hear.py" @"
import pathlib, sys, traceback
out = pathlib.Path(sys.argv[1])
try:
    from clipchaser import config, pick, tray
    from faster_whisper import WhisperModel
    model = WhisperModel('tiny', device='cpu', compute_type='int8')
    words = ' '.join(s.text for s in model.transcribe(str(config.ASSETS / 'sample' / 'video.mp4'))[0])
    from huggingface_hub.constants import HF_HUB_CACHE
    out.write_text(f'ok {HF_HUB_CACHE} | {words}', 'utf-8')
except BaseException:
    out.write_text(traceback.format_exc(), 'utf-8')
"@
Invoke-CommandInDesktopPackage -PackageFamilyName $app.PackageFamilyName -AppId ClipChaser -Command "$($app.InstallLocation)\python\python.exe" `
  -Args "`"$env:TEMP\hear.py`" `"$env:TEMP\heard.txt`""
$heard = Wait-For 'the speech model' 180 { Get-Content "$env:TEMP\heard.txt" -Raw }
"speech: $heard"
if ($heard -notlike "ok $data*") { Fail 'the speech model does not work in the package' }

Get-Process pythonw -ErrorAction SilentlyContinue | Where-Object Path -like "$($app.InstallLocation)*" | Stop-Process -Force
Start-Sleep 2
Start-Process 'clipchaser:anything'
Wait-For 'the start from a notification' 90 { Invoke-RestMethod "$url/health" } | Out-Null
if (-not (Invoke-RestMethod "$url/streams").Count) { Fail 'the streams are gone after a new start' }
'opens from a notification, the streams are there'

Get-Process pythonw -ErrorAction SilentlyContinue | Where-Object Path -like "$($app.InstallLocation)*" | Stop-Process -Force
Remove-AppxPackage $app.PackageFullName
if (Get-AppxPackage $name) { throw 'still installed' }
if (Test-Path "$data\clipchaser.db") { throw 'the data was left behind' }
'removed, with its data'
