@echo off
setlocal
chcp 65001 >nul
title Abrir Codex Desktop

echo ======================================================================
echo    Iniciando Codex / ChatGPT Desktop...
echo ======================================================================

set "EXE_PATH1=%LOCALAPPDATA%\Programs\ChatGPT\ChatGPT.exe"
set "EXE_PATH2=%ProgramFiles%\ChatGPT\ChatGPT.exe"

if exist "%EXE_PATH1%" (
    echo Iniciando desde %EXE_PATH1%...
    start "" "%EXE_PATH1%"
    exit /b 0
)

if exist "%EXE_PATH2%" (
    echo Iniciando desde %EXE_PATH2%...
    start "" "%EXE_PATH2%"
    exit /b 0
)

:: Intentar via protocolo de Windows
start "" "chatgpt:" 2>nul
if %ERRORLEVEL% EQU 0 (
    echo Iniciada aplicacion a traves de Windows.
    exit /b 0
)

echo.
echo No se encontro la aplicacion de escritorio instalada todavia.
echo Abriendo pagina oficial para descargar Codex / ChatGPT Desktop...
start "" "https://chatgpt.com/download"
echo.
echo Una vez instalada, ya estara preconfigurada para conectar con CodeMie.
if "%~1"=="--no-pause" exit /b 0
pause
