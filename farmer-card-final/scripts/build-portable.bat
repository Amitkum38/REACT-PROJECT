@echo off
setlocal
cd /d "%~dp0\.."

echo ============================================
echo  Farmer Card - Portable EXE (No Install)
echo ============================================

where node >nul 2>&1
if errorlevel 1 (
    echo ERROR: Node.js required. Install from https://nodejs.org
    exit /b 1
)

if not exist "backend\python\python.exe" (
    echo Bundling portable Python first...
    powershell -ExecutionPolicy Bypass -File "%~dp0bundle-python.ps1"
    if errorlevel 1 exit /b 1
)

echo Building frontend...
cd frontend
call npm run build
if errorlevel 1 exit /b 1
cd ..

echo Building portable Farmer Card.exe ...
set CSC_IDENTITY_AUTO_DISCOVERY=false
call npx electron-builder --win portable --x64
if errorlevel 1 exit /b 1

echo.
echo ============================================
echo  DONE!
echo  File: release\Farmer Card.exe
echo  Copy to any Windows PC and double-click.
echo  No installation needed.
echo ============================================
pause
