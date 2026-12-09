@echo off
chcp 65001 >nul
title DeepSeek Harness Desktop
color 0B
cls
echo ======================================================================
echo    🐋 Abriendo DeepSeek Harness con modelos de CodeMie...
echo ======================================================================
echo.
set "DSH_EXE=%LOCALAPPDATA%\Programs\DeepSeek Harness\DeepSeek Harness.exe"
if exist "%DSH_EXE%" (
    echo Iniciando aplicacion nativa DeepSeek Harness...
    start "" "%DSH_EXE%"
    exit /b 0
)
if exist "%APPDATA%\Microsoft\Windows\Start Menu\Programs\DeepSeek Harness.lnk" (
    echo Iniciando DeepSeek Harness desde acceso directo...
    start "" "%APPDATA%\Microsoft\Windows\Start Menu\Programs\DeepSeek Harness.lnk"
    exit /b 0
)
echo [ERROR] No se encontro instalacion de DeepSeek Harness.
pause
exit /b 1
