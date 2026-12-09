@echo off
chcp 65001 >nul
title VS Code Copilot ^& CodeMie - Sincronizar Modelos
color 09
cls
if exist "C:\Program Files\nodejs\node.exe" set "PATH=C:\Program Files\nodejs;%PATH%"
if exist "%APPDATA%\npm\codemie.cmd" set "PATH=%APPDATA%\npm;%PATH%"
where node >nul 2>nul
if %errorlevel% neq 0 (
    color 0C
    echo [ERROR] Node.js no esta instalado o no se encuentra en el PATH.
    if not "%~2"=="--no-pause" pause
    exit /b 1
)
node sync_vscode_configs.mjs "%~1"
echo.
if "%~2"=="--no-pause" exit /b 0
pause
