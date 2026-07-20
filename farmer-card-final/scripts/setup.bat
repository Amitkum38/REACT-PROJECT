@echo off
setlocal
cd /d "%~dp0"

echo ============================================
echo  Mera Kisan Card Generator - Setup
echo ============================================

where python >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python not found. Install Python 3.10+ from https://python.org
    exit /b 1
)

where node >nul 2>&1
if errorlevel 1 (
    echo ERROR: Node.js not found. Install from https://nodejs.org
    exit /b 1
)

echo [1/4] Installing root dependencies...
call npm install
if errorlevel 1 exit /b 1

echo [2/4] Installing frontend dependencies...
cd frontend
call npm install
if errorlevel 1 exit /b 1
cd ..

echo [3/4] Creating Python virtual environment...
cd backend
if not exist venv python -m venv venv
call venv\Scripts\activate.bat
pip install -r requirements.txt
if errorlevel 1 exit /b 1
cd ..

echo [4/4] Setup complete!
echo.
echo To run in development:
echo   npm run dev
echo.
echo To build Windows EXE:
echo   npm run build:win
echo.
pause
