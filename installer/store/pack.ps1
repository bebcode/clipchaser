# The package for the Microsoft Store: ClipChaser with its own Python and every library, because nothing in it can change later.
# Needs uv, the Windows SDK and the zip of pack.py. The Store signs it, so the package itself is not signed here.
param(
  [Parameter(Mandatory)] [string]$Zip,
  [string]$Name = 'BEBCODE.ClipChaserTest',
  [string]$Publisher = 'CN=ClipChaser test',
  [string]$PublisherName = 'BEBCODE'
)
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
$root = (Resolve-Path "$PSScriptRoot/../..").Path
$work = "$root/dist/store"
if (Test-Path $work) { Remove-Item $work -Recurse -Force }
New-Item "$work/logo" -ItemType Directory | Out-Null
$version = [IO.Path]::GetFileNameWithoutExtension($Zip) -replace 'ClipChaser-'

Expand-Archive $Zip "$root/dist/unzipped" -Force
$engine = "$root/dist/unzipped/ClipChaser/engine"
$wanted = (Get-Content "$engine/.python-version").Trim()
uv python install $wanted --install-dir "$root/dist/python"
$from = Get-ChildItem "$root/dist/python" -Directory | Where-Object { -not $_.LinkType -and (Test-Path "$($_.FullName)/pythonw.exe") } | Select-Object -First 1
Copy-Item $from.FullName "$work/python" -Recurse
$python = "$work/python/python.exe"

uv export --project $engine --locked --no-dev --no-emit-project -o "$root/dist/store.txt" | Out-Null
uv pip install --python $python --break-system-packages --link-mode copy --require-hashes -r "$root/dist/store.txt"
Copy-Item "$engine/clipchaser" "$work/python/Lib/site-packages/clipchaser" -Recurse
Copy-Item "$root/LICENSE" $work
foreach ($unused in 'include', 'libs', 'Lib/test', 'Lib/idlelib', 'Lib/ensurepip', 'Lib/venv', 'Lib/site-packages/pip', 'Scripts') {
  if (Test-Path "$work/python/$unused") { Remove-Item "$work/python/$unused" -Recurse -Force }
}

# test data of numpy: the certification wants no archives in the package
Get-ChildItem "$work/python/Lib/site-packages/numpy" -Directory -Recurse -Filter tests | Remove-Item -Recurse -Force

$draw = "import cv2, sys; icon = cv2.imread(sys.argv[1], cv2.IMREAD_UNCHANGED); [cv2.imwrite(f'{sys.argv[2]}/{name}.png', " +
  "cv2.resize(icon, (size, size), interpolation=cv2.INTER_AREA)) for name, size in (('store', 50), ('44', 44), ('150', 150))]"
& $python -c $draw "$engine/clipchaser/assets/icon.png" "$work/logo"

# compiled now, because Python cannot do it in the installed package; unpacking changes the dates of the files
& $python -m compileall -q --invalidation-mode unchecked-hash "$work/python/Lib"
$manifest = Get-Content "$PSScriptRoot/AppxManifest.xml" -Raw
foreach ($word in @{ Name = $Name; Publisher = $Publisher; PublisherName = $PublisherName; Version = $version }.GetEnumerator()) {
  $manifest = $manifest.Replace("@$($word.Key)@", [Security.SecurityElement]::Escape($word.Value))
}
Set-Content "$work/AppxManifest.xml" $manifest -Encoding utf8

$sdk = Get-ChildItem "${env:ProgramFiles(x86)}/Windows Kits/10/bin/10.*/x64/makeappx.exe" | Sort-Object { [version]$_.Directory.Parent.Name } | Select-Object -Last 1
$out = "$root/dist/ClipChaser-$version.msix"
& $sdk.FullName pack /o /d $work /p $out | Select-Object -Last 3
"{0}: {1:N0} MB, {2:N0} MB installed" -f $out, ((Get-Item $out).Length / 1MB), ((Get-ChildItem $work -Recurse -File | Measure-Object Length -Sum).Sum / 1MB)
