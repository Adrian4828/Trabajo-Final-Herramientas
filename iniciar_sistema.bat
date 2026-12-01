@echo off
echo ========================================================
echo   Tiendas Mass - Sistema Inteligente de Vencimientos
echo ========================================================
echo.
echo 1. Iniciando Bot de Telegram (@asistente211_bot)...
start "Bot Telegram Mass" cmd /k "node bot_telegram_runner.js"
echo.
echo 2. Iniciando Interfaz Web Streamlit...
echo Abre tu navegador en: http://localhost:8501
echo.
streamlit run app.py
pause
