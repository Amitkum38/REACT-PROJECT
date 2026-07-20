@echo off
setlocal
set APP=%LOCALAPPDATA%\MeraKisanCard
if not exist "%APP%\Farmer Card (Win7).bat" (
  echo Installing Mera Kisan Card Generator...
  if not exist "%APP%" mkdir "%APP%"
  "%~dp07za.exe" x -o"%APP%" -y "%~dp0payload.7z" >nul
  if errorlevel 1 (
    echo Extract failed. Try running as Administrator.
    pause
    exit /b 1
  )
)
cd /d "%APP%"
call "Farmer Card (Win7).bat"
