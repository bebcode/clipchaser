# What a new user does, on a clean Windows: install, start, open the sample, remove. For CI: it ends every pythonw.exe.
$ErrorActionPreference = 'Stop'
$app = "$env:TEMP\Kanal Şık & Co\ClipChaser"  # names of people have spaces and Turkish letters
$env:PATH = "$env:SystemRoot\System32;$env:SystemRoot;$env:SystemRoot\System32\WindowsPowerShell\v1.0"  # no Python, no uv

$from = Get-Date
$setup = Start-Process dist/ClipChaser-Setup.exe "/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /DIR=`"$app`"" -Wait -PassThru
if ($setup.ExitCode) { throw "setup ended with $($setup.ExitCode)" }
"setup: $([int]((Get-Date) - $from).TotalSeconds) s"
foreach ($link in "$env:APPDATA\Microsoft\Windows\Start Menu\Programs\ClipChaser.lnk", "$env:USERPROFILE\Desktop\ClipChaser.lnk") {
  if (-not (Test-Path $link)) { throw "no shortcut: $link" }
}

$from = Get-Date
$env:CLIPCHASER_DATA = "$env:TEMP\Kanal Şık & Co's data"
# not WScript.Shell: it loses the Turkish letters in the path
$link = (New-Object -ComObject Shell.Application).Namespace("$env:USERPROFILE\Desktop").ParseName('ClipChaser.lnk').GetLink
if ($link.Path -notlike '*pythonw.exe') { throw "the shortcut starts $($link.Path)" }
Start-Process $link.Path "$($link.Arguments) --no-browser" -WorkingDirectory $link.WorkingDirectory
$log = "$env:CLIPCHASER_DATA\clipchaser.log"
$url = 'http://localhost:4747/api'
while ($true) {
  try { Invoke-RestMethod "$url/health" | Out-Null; break } catch { Start-Sleep 2 }
  if (((Get-Date) - $from).TotalMinutes -gt 3) { Get-Content $log; throw 'did not start' }
}
"start: $([int]((Get-Date) - $from).TotalSeconds) s"

Invoke-RestMethod "$url/sample" -Method Post | Out-Null
$id = (Invoke-RestMethod "$url/streams")[0].id
for ($i = 0; $i -lt 60; $i++) {
  $clips = @((Invoke-RestMethod "$url/streams/$id").items)
  if ($clips.Count -and -not ($clips | Where-Object { -not $_.ready })) { break }
  Start-Sleep 2
}
"clips in the sample: $($clips.Count)"
if (-not $clips.Count -or ($clips | Where-Object { -not $_.ready })) { Get-Content $log; throw 'the sample gave no clips' }
$clip = $clips[0].id
Invoke-RestMethod "$url/clips/$clip/render" -Method Post | Out-Null
for ($i = 0; $i -lt 90; $i++) {
  $made = (Invoke-RestMethod "$url/clips/$clip").output
  if ($made) { break }
  Start-Sleep 2
}
if (-not $made) { Get-Content $log; throw 'the clip was not rendered' }
"finished video: $([int]($made.size / 1MB)) MB"
Invoke-WebRequest "$url/clips/$clip/cover" -OutFile "$env:TEMP\cover.jpg" -UseBasicParsing
"cover: $([int]((Get-Item "$env:TEMP\cover.jpg").Length / 1KB)) KB"
if (Select-String $log -Pattern 'no cover for' -Quiet) { Get-Content $log; throw 'the cover was not made' }
# the cache of uv holds the same files once more, as links that take no room
"installed: $([int]((Get-ChildItem $app -Recurse -Force -File | Where-Object FullName -notlike '*\.uv\cache\*' | Measure-Object Length -Sum).Sum / 1MB)) MB"

# the button that updates: ClipChaser ends, the setup runs over it, the new ClipChaser opens
Get-Process pythonw -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep 3
$script = (Resolve-Path installer/check_update.py).Path
$newer = (Resolve-Path dist/ClipChaser-Setup.exe).Path
Start-Process $link.Path "`"$script`" `"$newer`" --app" -WorkingDirectory $link.WorkingDirectory
for ($i = 0; $i -lt 90; $i++) {
  try { $news = Invoke-RestMethod "$url/version"; break } catch { Start-Sleep 2 }
}
if (-not $news.one_click) { Get-Content $log; throw "no button to update: $($news | ConvertTo-Json)" }
Start-Sleep 10  # its window
$before = (Get-NetTCPConnection -LocalPort 4747 -State Listen).OwningProcess
"window open before the update: $([bool](Get-Process | Where-Object MainWindowTitle -eq 'ClipChaser'))"
$from = Get-Date
Invoke-RestMethod "$url/version" -Method Post | Out-Null
while ($true) {
  Start-Sleep 2
  $after = (Get-NetTCPConnection -LocalPort 4747 -State Listen -ErrorAction SilentlyContinue).OwningProcess
  if ($after -and $after -ne $before) { break }
  if (((Get-Date) - $from).TotalMinutes -gt 5) { Get-Content $log; Get-Process | Out-String; throw 'did not come back after the update' }
}
"update: $([int]((Get-Date) - $from).TotalSeconds) s"
if (-not (Invoke-RestMethod "$url/streams").Count) { throw 'the streams are gone after the update' }

$remove = Start-Process "$app\unins000.exe" '/VERYSILENT /SUPPRESSMSGBOXES' -Wait -PassThru
if (-not $remove.ExitCode) { throw 'was removed while it was open' }
Get-Process pythonw, uv -ErrorAction SilentlyContinue | Stop-Process -Force
$keys = 'HKCU:\Software\Classes\clipchaser', 'HKCU:\Software\Classes\AppUserModelId\BEBCODE.ClipChaser'
$keys | ForEach-Object { New-Item $_ -Force | Out-Null }  # as notify.py leaves them
Start-Sleep 3
Start-Process "$app\unins000.exe" '/VERYSILENT /SUPPRESSMSGBOXES' -Wait
Start-Sleep 3
if (Test-Path $app) { Get-ChildItem $app -Recurse -Force | Select-Object -First 20 FullName; throw 'something stayed behind' }
if ($keys | Where-Object { Test-Path $_ }) { throw 'the notification keys stayed behind' }
if (-not (Test-Path $env:CLIPCHASER_DATA)) { throw 'the data of the user is gone' }
'removed, the data stayed'
