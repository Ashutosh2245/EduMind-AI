@echo off
echo ============================================================
echo   EduMind AI - Worldwide Live Quiz Arena Launcher
echo ============================================================
echo.
echo [1/3] Building production React frontend (dist/)...
call npm run build
if errorlevel 1 (
  echo Build failed! Fix frontend errors first.
  pause
  exit /b 1
)

echo.
echo [2/3] Starting Single-Origin FastAPI + WebSocket + UI Server on port 8000...
start "EduMind AI Server" cmd /k "python -m uvicorn backend.api.main:app --host 0.0.0.0 --port 8000"

timeout /t 4 /nobreak >nul

echo.
echo [3/3] Opening Worldwide Public HTTPS URL...
where cloudflared >nul 2>nul
if %errorlevel%==0 (
  echo Using Cloudflare Tunnel - copy the https://*.trycloudflare.com URL below and share with anyone in the world!
  cloudflared tunnel --url http://localhost:8000
  goto :eof
)

where ngrok >nul 2>nul
if %errorlevel%==0 (
  echo Using ngrok - copy the https:// Forwarding URL below and share with anyone in the world!
  ngrok http 8000
  goto :eof
)

echo Cloudflare Tunnel / ngrok not found on PATH. Launching npx localtunnel...
echo Note: First-time visitors on localtunnel may be asked for your public IP once; for zero prompt install cloudflared:
echo   winget install --id Cloudflare.cloudflared
echo.
npx --yes localtunnel --port 8000
