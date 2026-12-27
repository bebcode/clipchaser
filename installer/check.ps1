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

# the button that updates: the new version is tried out, ClipChaser ends, update.exe runs over it, the new ClipChaser opens
Get-Process pythonw -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep 3
$script = (Resolve-Path installer/check_update.py).Path
$newer = (Resolve-Path zip/*.zip).Path
Start-Process $link.Path "`"$script`" `"$newer`" --app" -WorkingDirectory $link.WorkingDirectory
for ($i = 0; $i -lt 90; $i++) {
  try { $news = Invoke-RestMethod "$url/version"; break } catch { Start-Sleep 2 }
}
if (-not $news.one_click) { Get-Content $log; throw "no button to update: $($news | ConvertTo-Json)" }
Start-Sleep 10  # its window
$before = (Get-NetTCPConnection -LocalPort 4747 -State Listen).OwningProcess
"window open before the update: $([bool](Get-Process | Where-Object MainWindowTitle -eq 'ClipChaser'))"
$from = Get-Date
$gone = $null
Invoke-RestMethod "$url/version" -Method Post | Out-Null
while ($true) {
  Start-Sleep -Milliseconds 500
  if (-not $gone) {
    $now = try { Invoke-RestMethod "$url/version" } catch { $null }
    if (-not $now) { $gone = Get-Date } elseif ($now.error) { Get-Content $log; throw "the update failed: $($now.error)" }
  }
  $after = (Get-NetTCPConnection -LocalPort 4747 -State Listen -ErrorAction SilentlyContinue).OwningProcess
  if ($after -and $after -ne $before) { break }
  if (((Get-Date) - $from).TotalMinutes -gt 5) { Get-Content $log; Get-Process | Out-String; throw 'did not come back after the update' }
}
if (-not $gone) { $gone = Get-Date }  # it came back between two looks
"update: $([int]((Get-Date) - $from).TotalSeconds) s, closed for $([int]((Get-Date) - $gone).TotalSeconds) s of them"
if (-not (Invoke-RestMethod "$url/streams").Count) { throw 'the streams are gone after the update' }
$now = Invoke-RestMethod "$url/version"
if ($now.error -or $now.parts -or (Test-Path "$app\engine\update.txt")) { Get-Content $log; throw "the update left something: $($now | ConvertTo-Json)" }

# an update that is ready is installed when the window is closed, and ClipChaser stays closed
Get-Process pythonw -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep 3
Remove-Item "$app\engine\updated.txt" -ErrorAction SilentlyContinue
Start-Process $link.Path "`"$script`" `"$newer`" --app" -WorkingDirectory $link.WorkingDirectory
for ($i = 0; $i -lt 120; $i++) {
  Start-Sleep 2
  $now = try { Invoke-RestMethod "$url/version" } catch { $null }
  if ($now.error) { Get-Content $log; throw "the update failed: $($now.error)" }
  if ($now.ready) { break }
}
if (-not $now.ready) { Get-Content $log; throw 'the update was not prepared by itself' }
$window = Get-Process | Where-Object MainWindowTitle -eq 'ClipChaser'
if (-not $window) { throw 'no window to close' }
$window | ForEach-Object { $_.CloseMainWindow() | Out-Null }
for ($i = 0; $i -lt 60; $i++) { if (Test-Path "$app\engine\updated.txt") { break }; Start-Sleep 2 }
if (-not (Test-Path "$app\engine\updated.txt")) {
  Get-Content $log
  # still open, or did the setup not end? What keeps ClipChaser open: a panel, work, or the update itself
  Get-Process pythonw, update* -ErrorAction SilentlyContinue | Format-Table Id, StartTime, MainWindowTitle | Out-String
  try { Invoke-RestMethod "$url/version" | ConvertTo-Json; Invoke-RestMethod "$url/streams" | ConvertTo-Json -Depth 5 } catch { "closed: $_" }
  Get-ChildItem "$app\engine\*.txt", "$app\engine\setup.*" | Format-Table Name, LastWriteTime | Out-String
  throw 'the update was not installed on closing'
}
Start-Sleep 5
if (Get-NetTCPConnection -LocalPort 4747 -State Listen -ErrorAction SilentlyContinue) { throw 'opened by itself after it was closed' }
'installed on closing'

# what cannot be downloaded has its own number, and ClipChaser works without the files for the NVIDIA card
$env:HTTPS_PROXY = 'http://127.0.0.1:9'
$env:UV_HTTP_RETRIES = '0'
Expand-Archive $newer "$env:TEMP\no network"
New-Item "$env:TEMP\no network\ClipChaser\.uv" -ItemType Directory | Out-Null
Copy-Item "$app\.uv\uv.exe" "$env:TEMP\no network\ClipChaser\.uv"
& "$env:TEMP\no network\ClipChaser\ClipChaser.bat" --setup
if ($LASTEXITCODE -ne 401) { Get-Content "$env:TEMP\no network\ClipChaser\engine\setup.log"; throw "without a network the setup ends with $LASTEXITCODE" }
$path = $env:PATH
New-Item "$env:TEMP\card" -ItemType Directory | Out-Null
Set-Content "$env:TEMP\card\nvidia-smi.cmd" '@exit /b 0'
$env:PATH = "$env:TEMP\card;$path"
& "$app\ClipChaser.bat" --setup
if ($LASTEXITCODE -ne 405) { Get-Content "$app\engine\setup.log"; throw "without the files for the card the setup ends with $LASTEXITCODE" }
$env:PATH = $path
& "$app\ClipChaser.bat" --setup
if ($LASTEXITCODE -or (Test-Path "$app\engine\setup.code")) { Get-Content "$app\engine\setup.log"; throw "with everything here it still needs the network: $LASTEXITCODE" }
Remove-Item Env:HTTPS_PROXY, Env:UV_HTTP_RETRIES
'errors have their own numbers'

# another folder for everything: ClipChaser ends, starts again from there and empties the old one
$python = "$app\engine\.venv\Scripts\python.exe"
& $python -c "import tkinter; tkinter.Tcl()"
if ($LASTEXITCODE) { throw 'the window that asks for a folder cannot open' }
Get-Process pythonw -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep 3
$usual = "$env:LOCALAPPDATA\clipchaser"
$data = $env:CLIPCHASER_DATA
Remove-Item Env:CLIPCHASER_DATA
New-Item $usual -ItemType Directory -Force | Out-Null
Copy-Item "$data\*" $usual -Recurse -Force
$disk = "$env:TEMP\Öteki disk"
New-Item $disk -ItemType Directory -Force | Out-Null
function Wait-Up { for ($i = 0; $i -lt 60; $i++) { try { return Invoke-RestMethod "$url/health" } catch { Start-Sleep 2 } }; Get-Content "$usual\clipchaser.log"; throw 'did not start' }
Start-Process $link.Path $link.Arguments -WorkingDirectory $link.WorkingDirectory
Wait-Up | Out-Null
Start-Sleep 10  # its window
$body = [Text.Encoding]::UTF8.GetBytes((@{ path = $disk } | ConvertTo-Json))
Invoke-RestMethod "$url/place" -Method Post -Body $body -ContentType 'application/json' | Out-Null
for ($i = 0; $i -lt 60; $i++) {
  Start-Sleep 2
  try { $now = (Invoke-RestMethod "$url/health").data } catch { $now = '' }
  if ($now -and $now -ne $usual) { break }
}
"moved to: $now"
if (-not $now) { Get-Content "$usual\clipchaser.log"; throw 'did not start from the new folder' }
if (-not (Test-Path "$disk\ClipChaser\clipchaser.db") -or (Test-Path "$usual\streams")) { Get-Content "$usual\clipchaser.log"; throw 'the data was not moved' }
if (-not (Invoke-RestMethod "$url/streams").Count) { throw 'the streams are gone after the move' }

$remove = Start-Process "$app\unins000.exe" '/VERYSILENT /SUPPRESSMSGBOXES' -Wait -PassThru
if (-not $remove.ExitCode) { throw 'was removed while it was open' }

# opened by Windows, without a window: it stays open, and makes way for the setup and the uninstaller
Invoke-RestMethod "$url/startup" -Method Put -Body '{"on":true}' -ContentType 'application/json' | Out-Null
$run = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run'
$command = (Get-ItemProperty $run).ClipChaser
"with the computer: $command"
Get-Process pythonw -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep 3
Start-Process ($command -split '"')[1] ($command -split '"')[2].Trim() -WorkingDirectory $env:SystemRoot
Wait-Up | Out-Null
Start-Sleep 30
if (-not (Wait-Up).starts) { throw 'does not know that it opens with the computer' }
if (Get-Process | Where-Object MainWindowTitle -eq 'ClipChaser') { throw 'opened a window by itself' }
if (Select-String "$usual\clipchaser.log" -Pattern 'no icon next to the clock' -Quiet) { Get-Content "$usual\clipchaser.log"; throw 'no icon next to the clock' }
$over = Start-Process dist/ClipChaser-Setup.exe "/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /DIR=`"$app`"" -Wait -PassThru
if ($over.ExitCode) { throw "the setup did not go over ClipChaser in the background: $($over.ExitCode)" }
Start-Process ($command -split '"')[1] ($command -split '"')[2].Trim() -WorkingDirectory $env:SystemRoot
Wait-Up | Out-Null
$keys = 'HKCU:\Software\Classes\clipchaser', 'HKCU:\Software\Classes\AppUserModelId\BEBCODE.ClipChaser'
$keys | ForEach-Object { New-Item $_ -Force | Out-Null }  # as notify.py leaves them
Start-Sleep 3
Start-Process "$app\unins000.exe" '/VERYSILENT /SUPPRESSMSGBOXES' -Wait
Start-Sleep 3
if (Test-Path $app) { Get-ChildItem $app -Recurse -Force | Select-Object -First 20 FullName; throw 'something stayed behind' }
if ($keys | Where-Object { Test-Path $_ }) { throw 'the notification keys stayed behind' }
if ((Get-ItemProperty $run).ClipChaser) { throw 'it would still open with the computer' }
if (-not (Test-Path "$disk\ClipChaser\clipchaser.db")) { throw 'the data of the user is gone' }
'removed, the data stayed'
