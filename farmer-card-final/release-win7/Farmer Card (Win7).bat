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
