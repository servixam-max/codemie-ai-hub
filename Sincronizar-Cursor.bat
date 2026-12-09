@echo off
chcp 65001 >nul
title Cursor IDE ^& CodeMie - Sincronizar Modelos
color 0B
cls
where node >nul 2>nul
if %errorlevel% neq 0 (
    color 0C
    echo [ERROR] Node.js no esta instalado o no se encuentra en el PATH.
    pause
    exit /b 1
)
node sync_cursor_configs.mjs "%~1"
echo.
if "%~2"=="--no-pause" exit /b 0
pause
