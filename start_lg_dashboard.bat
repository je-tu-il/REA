@echo off
title LG Climate Dashboard
cd /d "%~dp0"
echo ========================================================
echo        LANCEMENT DU DASHBOARD LG CLIMATE THINQ
echo ========================================================
echo.
echo Le dashboard LG est accessible sur : http://localhost:8001
echo.
python lg_app.py
pause
