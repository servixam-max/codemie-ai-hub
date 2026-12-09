@echo off
chcp 65001 >nul
title Hermes Desktop
color 0D
cls
echo ======================================================================
echo    🚀 Abriendo Hermes Desktop con modelos de CodeMie...
echo ======================================================================
echo.
set "HERMES_DESKTOP_EXE=%LOCALAPPDATA%\hermes\hermes-agent\apps\desktop\release\win-unpacked\Hermes.exe"
if exist "%HERMES_DESKTOP_EXE%" (
    echo Iniciando aplicacion nativa Hermes Desktop...
    start "" "%HERMES_DESKTOP_EXE%"
    exit /b 0
)
if exist "%APPDATA%\Microsoft\Windows\Start Menu\Programs\Hermes.lnk" (
    echo Iniciando Hermes Desktop desde acceso directo...
    start "" "%APPDATA%\Microsoft\Windows\Start Menu\Programs\Hermes.lnk"
    exit /b 0
)
if exist "%LOCALAPPDATA%\Programs\hermes\Hermes.exe" (
    echo Iniciando Hermes Desktop...
    start "" "%LOCALAPPDATA%\Programs\hermes\Hermes.exe"
    exit /b 0
)
if exist "%LOCALAPPDATA%\hermes\Hermes.exe" (
    echo Iniciando Hermes Desktop...
    start "" "%LOCALAPPDATA%\hermes\Hermes.exe"
    exit /b 0
)
where hermes >nul 2>nul
if %errorlevel% equ 0 (
    echo Lanzando Hermes Desktop mediante comando CLI...
    start "" cmd /c hermes desktop
    exit /b 0
)
if exist "%LOCALAPPDATA%\hermes\hermes-agent\venv\Scripts\hermes.exe" (
    echo [AVISO] Ejecutable desktop no encontrado. Iniciando interfaz TUI de Hermes...
    start "" "%LOCALAPPDATA%\hermes\hermes-agent\venv\Scripts\hermes.exe" --tui
    exit /b 0
)
echo [ERROR] No se encontro instalacion de Hermes Desktop.
pause
exit /b 1
