# Build Farmer Card Win7.exe (self-extracting launcher for Windows 7)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$Scripts = Join-Path $Root "scripts"
$Release = Join-Path $Root "release"
$Inst = Join-Path $Scripts "win7-installer"
$SevenZa = Join-Path $Scripts "7z-tools\x64\7za.exe"
$Python = Join-Path $Root "backend\python-win7\python.exe"

if (-not (Test-Path $Python)) {
    & (Join-Path $Scripts "bundle-python-win7.ps1")
}

Write-Host "=== Building frontend ==="
Push-Location (Join-Path $Root "frontend")
$env:VITE_API_URL = ""
npm run build | Out-Host
Pop-Location

Write-Host "=== Assembling release-win7 ==="
$Out = Join-Path $Root "release-win7"
if (Test-Path $Out) { Remove-Item $Out -Recurse -Force }
New-Item -ItemType Directory -Path "$Out\backend", "$Out\web" -Force | Out-Null
Copy-Item "$Root\backend\main.py", "$Root\backend\requirements-win7.txt" "$Out\backend\"
Copy-Item "$Root\backend\services", "$Root\backend\models", "$Root\backend\utils" "$Out\backend\" -Recurse
if (Test-Path "$Root\backend\assets") { Copy-Item "$Root\backend\assets" "$Out\backend\" -Recurse }
Copy-Item "$Root\backend\python-win7" "$Out\backend\python" -Recurse
Copy-Item "$Root\frontend\dist\*" "$Out\web\" -Recurse
@"
@echo off
title Mera Kisan Card Generator
cd /d "%~dp0backend"
echo.
echo  Mera Kisan Card Generator
echo  ========================
echo  Starting server... Do NOT close this window.
echo.
"%~dp0backend\python\python.exe" -m uvicorn main:app --host 127.0.0.1 --port 8000
echo.
echo Server stopped.
pause
"@ | Set-Content -Path "$Out\Farmer Card (Win7).bat" -Encoding ASCII

Write-Host "=== Creating payload.7z ==="
New-Item -ItemType Directory -Path $Inst -Force | Out-Null
$Payload = Join-Path $Inst "payload.7z"
if (Test-Path $Payload) { Remove-Item $Payload -Force }
& $SevenZa a -mx=5 $Payload "$Out\*" | Out-Host
Copy-Item $SevenZa (Join-Path $Inst "7za.exe") -Force

Write-Host "=== Installing PyInstaller (Python 3.8) ==="
& $Python -m pip install pyinstaller==6.3.0 --quiet --no-warn-script-location

Write-Host "=== Building Farmer Card Win7.exe ==="
New-Item -ItemType Directory -Path $Release -Force | Out-Null
$ExeOut = Join-Path $Release "Farmer Card Win7.exe"
if (Test-Path $ExeOut) { Remove-Item $ExeOut -Force }

& $Python -m PyInstaller `
    --onefile `
    --console `
    --name "Farmer Card Win7" `
    --distpath $Release `
    --workpath (Join-Path $Inst "pyi-work") `
    --specpath $Inst `
    --add-data "$(Join-Path $Inst '7za.exe');." `
    --add-data "$(Join-Path $Inst 'payload.7z');." `
    (Join-Path $Scripts "win7-launcher.py")

if (-not (Test-Path $ExeOut)) {
    throw "Build failed - $ExeOut not found"
}

$sizeMb = [math]::Round((Get-Item $ExeOut).Length / 1MB, 1)
Write-Host ""
Write-Host "============================================"
Write-Host " DONE!  $ExeOut  ($sizeMb MB)"
Write-Host " Copy to Windows 7 PC and double-click."
Write-Host "============================================"
