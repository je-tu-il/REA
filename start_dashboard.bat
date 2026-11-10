@echo off
title Daikin Home Dashboard
cd /d "%~dp0"
echo ========================================================
echo        LANCEMENT DU DASHBOARD DAIKIN CLIMATE
echo ========================================================
echo.
echo Le dashboard sera accessible sur : http://localhost:8000
echo.
python app.py
pause
