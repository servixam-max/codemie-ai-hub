@echo off
chcp 65001 >nul
title Aider ^/ Codex ^& CodeMie - Sincronizar
color 02
cls
where node >nul 2>nul
if %errorlevel% neq 0 (
    color 0C
    echo [ERROR] Node.js no esta instalado o no se encuentra en el PATH.
    pause
    exit /b 1
)
node sync_aider_configs.mjs "%~1"
echo.
if "%~2"=="--no-pause" exit /b 0
pause
