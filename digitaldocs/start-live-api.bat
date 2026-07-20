@echo off
cd /d "%~dp0"
echo Starting Python card API on port 8000...
start "digitaldocs-api" cmd /c "cd /d "%~dp0farmer-card\backend" && start.bat"
timeout /t 5 /nobreak >nul
echo Starting Cloudflare HTTPS tunnel for live Netlify...
"%~dp0tools\cloudflared.exe" tunnel --url http://127.0.0.1:8000 --no-autoupdate
