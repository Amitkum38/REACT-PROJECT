@echo off

setlocal

cd /d "%~dp0\.."



echo ============================================

echo  Farmer Card - Windows 7 Portable Package

echo ============================================



where node >nul 2>&1

if errorlevel 1 (

    echo ERROR: Node.js required to build the web UI.

    echo Install from https://nodejs.org then run this again.

    exit /b 1

)



if not exist "backend\python-win7\python.exe" (

    echo Bundling Python 3.8 for Windows 7...

    powershell -ExecutionPolicy Bypass -File "%~dp0bundle-python-win7.ps1"

    if errorlevel 1 exit /b 1

)



echo Building frontend for Win7 package...

cd frontend

set VITE_API_URL=

call npm run build

if errorlevel 1 exit /b 1

cd ..



set OUT=release-win7

if exist "%OUT%" rmdir /s /q "%OUT%"

mkdir "%OUT%"

mkdir "%OUT%\backend"

mkdir "%OUT%\web"



echo Copying backend...

xcopy /E /I /Y "backend\services" "%OUT%\backend\services" >nul

xcopy /E /I /Y "backend\models" "%OUT%\backend\models" >nul

xcopy /E /I /Y "backend\utils" "%OUT%\backend\utils" >nul

if exist "backend\assets" xcopy /E /I /Y "backend\assets" "%OUT%\backend\assets" >nul

copy /Y "backend\main.py" "%OUT%\backend\" >nul

copy /Y "backend\requirements-win7.txt" "%OUT%\backend\" >nul

xcopy /E /I /Y "backend\python-win7" "%OUT%\backend\python" >nul



echo Copying web UI...

xcopy /E /I /Y "frontend\dist\*" "%OUT%\web\" >nul



echo Creating launcher...

(

echo @echo off

echo title Mera Kisan Card Generator

echo cd /d "%%~dp0backend"

echo echo Starting Mera Kisan Card Generator...

echo start "" cmd /c "timeout /t 3 /nobreak ^>nul ^& start http://127.0.0.1:8000"

echo "%%~dp0backend\python\python.exe" -m uvicorn main:app --host 127.0.0.1 --port 8000

echo pause

) > "%OUT%\Farmer Card (Win7).bat"



echo.

echo ============================================

echo  DONE!

echo  Folder: %OUT%

echo  Copy the whole folder to Windows 7 PC.

echo  Double-click: Farmer Card (Win7).bat

echo  Use Chrome or Firefox browser.

echo ============================================

pause

