@echo off
echo ========================================================
echo   Iniciando n8n con tunel publico para Telegram...
echo ========================================================
echo.
echo Presiona Ctrl+C cuando desees detener el servidor.
echo Abre tu navegador en: http://localhost:5678
echo.
npx -y n8n start --tunnel
pause
