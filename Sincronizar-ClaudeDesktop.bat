@echo off
chcp 65001 >nul
title Claude Desktop ^& CodeMie - Sincronizar Modelos
color 06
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
node sync_claude_configs.mjs "%~1"
echo.
if "%~2"=="--no-pause" exit /b 0
pause
