@echo off
setlocal
chcp 65001 >nul
title Sincronizador Codex Desktop + CodeMie

set "TARGET_MODEL=%~1"
if "%TARGET_MODEL%"=="" set "TARGET_MODEL=gpt-6.1-sol"

echo ======================================================================
echo    Sincronizando Codex Desktop con CodeMie (%TARGET_MODEL%)...
echo ======================================================================

node "%~dp0sync_codex_configs.mjs" "%TARGET_MODEL%"

if %ERRORLEVEL% NEQ 0 (
    echo.
    echo [ERROR] No se pudo sincronizar Codex Desktop.
    pause
    exit /b %ERRORLEVEL%
)

if "%~2"=="--no-pause" exit /b 0

echo.
echo Presione cualquier tecla para continuar...
pause >nul
