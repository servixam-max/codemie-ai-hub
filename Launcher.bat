@echo off
chcp 65001 >nul
title CodeMie AI Hub - Suite Multi-App
color 0B
cls
cd /d "%~dp0"
echo ======================================================================
echo           🚀 CodeMie AI Hub - Suite Multi-App Launcher
echo ======================================================================
echo.
where pythonw >nul 2>nul
if %errorlevel% equ 0 (
    start "" pythonw launcher_gui.pyw
    exit
)
where python >nul 2>nul
if %errorlevel% equ 0 (
    start "" pythonw launcher_gui.py 2>nul || start "" python launcher_gui.py
    exit
)
echo [AVISO] Python no esta disponible en el PATH.
echo Iniciando interfaz Web alternativa en el navegador...
echo.
where node >nul 2>nul
if %errorlevel% neq 0 (
    color 0C
    echo [ERROR] Ni Python ni Node.js estan instalados en el PATH.
    pause
    exit /b 1
)
start /min "CodeMie Service" node dist/index.js --no-open
timeout /t 2 /nobreak >nul
start "" "http://localhost:3000/launcher"
exit /b 0
