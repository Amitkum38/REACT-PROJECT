# Bundle portable Python 3.12 for Windows installer (works on other PCs)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$Backend = Join-Path $Root "backend"
$PythonDir = Join-Path $Backend "python"
$Version = "3.12.8"
$ZipName = "python-$Version-embed-amd64.zip"
$ZipUrl = "https://www.python.org/ftp/python/$Version/$ZipName"
$ZipPath = Join-Path $env:TEMP $ZipName

Write-Host "=== Bundling portable Python for Mera Kisan Card ==="

if (Test-Path $PythonDir) {
    Write-Host "Removing old backend\python ..."
    Remove-Item $PythonDir -Recurse -Force
}
New-Item -ItemType Directory -Path $PythonDir | Out-Null

Write-Host "Downloading Python $Version embeddable ..."
Invoke-WebRequest -Uri $ZipUrl -OutFile $ZipPath -UseBasicParsing
Expand-Archive -Path $ZipPath -DestinationPath $PythonDir -Force
Remove-Item $ZipPath -Force

$PthFile = Get-ChildItem $PythonDir -Filter "python*._pth" | Select-Object -First 1
if (-not $PthFile) { throw "python._pth not found" }
$pth = Get-Content $PthFile.FullName -Raw
$pth = $pth -replace "#import site", "import site"
if ($pth -notmatch "Lib\\site-packages") {
    $pth = $pth.TrimEnd() + "`nLib\site-packages`n"
}
Set-Content -Path $PthFile.FullName -Value $pth -NoNewline

New-Item -ItemType Directory -Path (Join-Path $PythonDir "Lib\site-packages") -Force | Out-Null

$GetPip = Join-Path $env:TEMP "get-pip.py"
Write-Host "Installing pip ..."
Invoke-WebRequest -Uri "https://bootstrap.pypa.io/get-pip.py" -OutFile $GetPip -UseBasicParsing
& (Join-Path $PythonDir "python.exe") $GetPip --no-warn-script-location
Remove-Item $GetPip -Force

Write-Host "Installing backend dependencies (may take a few minutes) ..."
$Req = Join-Path $Backend "requirements.txt"
& (Join-Path $PythonDir "python.exe") -m pip install -r $Req --no-warn-script-location

Write-Host "Portable Python ready at backend\python"
& (Join-Path $PythonDir "python.exe") -c "import fastapi, uvicorn, fitz; print('Backend deps OK')"
