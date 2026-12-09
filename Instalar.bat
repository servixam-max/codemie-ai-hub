@echo off
chcp 65001 >nul
title Instalador de CodeMie AI Hub
cd /d "%~dp0"

if exist "Instalador-CodeMie-AI-Hub.exe" (
    start "" "Instalador-CodeMie-AI-Hub.exe"
    exit /b 0
)

where pythonw >nul 2>nul
if %errorlevel% equ 0 if exist "installer_gui.py" (
    start "" pythonw installer_gui.py
    exit /b 0
)

if exist "Instalar-Windows.ps1" (
    powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0Instalar-Windows.ps1"
    exit /b %errorlevel%
)

where python >nul 2>nul
if %errorlevel% equ 0 if exist "install_to_system.py" (
    python install_to_system.py
    pause
    exit /b %errorlevel%
)

echo [ERROR] No se encontro el instalador ni el entorno PowerShell/Python.
pause
exit /b 1
