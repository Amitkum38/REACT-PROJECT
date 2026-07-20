@echo off
setlocal
cd /d "%~dp0\.."

echo ============================================
echo  Mera Kisan Card - Windows EXE Builder
echo ============================================

where node >nul 2>&1
if errorlevel 1 (
    echo ERROR: Node.js required. Install from https://nodejs.org
    exit /b 1
)

echo [1/5] Installing npm dependencies...
call npm install
if errorlevel 1 exit /b 1

cd frontend
call npm install
if errorlevel 1 exit /b 1
cd ..

echo [2/5] Bundling portable Python for other PCs...
powershell -ExecutionPolicy Bypass -File "%~dp0bundle-python.ps1"
if errorlevel 1 (
    echo ERROR: Python bundle failed
    exit /b 1
)

echo [3/5] Building frontend...
cd frontend
call npm run build
if errorlevel 1 exit /b 1
cd ..

echo [4/5] Building Windows installer...
call npx electron-builder --win --x64
if errorlevel 1 exit /b 1

echo.
echo ============================================
echo  DONE!
echo  Installer: release\Mera Kisan Card Generator Setup *.exe
echo  Copy this file to any Windows PC and install.
echo ============================================
echo.
echo Note: For OCR, install Tesseract on the other PC from:
echo   https://github.com/UB-Mannheim/tesseract/wiki
echo.
pause
