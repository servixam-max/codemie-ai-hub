@echo off
chcp 65001 >nul
title OpenCode Desktop
color 0A
cls
echo ======================================================================
echo    🚀 Abriendo OpenCode Desktop con modelos de CodeMie...
echo ======================================================================
echo.
if exist "%LOCALAPPDATA%\Programs\@opencode-aidesktop\opencode-desktop.exe" (
    echo Iniciando aplicacion OpenCode Desktop...
    start "" "%LOCALAPPDATA%\Programs\@opencode-aidesktop\opencode-desktop.exe"
    exit /b 0
)
if exist "%LOCALAPPDATA%\Programs\@opencode-aidesktop\OpenCode.exe" (
    echo Iniciando aplicacion OpenCode Desktop...
    start "" "%LOCALAPPDATA%\Programs\@opencode-aidesktop\OpenCode.exe"
    exit /b 0
)
if exist "%LOCALAPPDATA%\Programs\OpenCode\OpenCode.exe" (
    echo Iniciando aplicacion OpenCode Desktop...
    start "" "%LOCALAPPDATA%\Programs\OpenCode\OpenCode.exe"
    exit /b 0
)
if exist "%LOCALAPPDATA%\opencode\OpenCode.exe" (
    echo Iniciando aplicacion OpenCode Desktop...
    start "" "%LOCALAPPDATA%\opencode\OpenCode.exe"
    exit /b 0
)
if exist "%APPDATA%\Microsoft\Windows\Start Menu\Programs\OpenCode.lnk" (
    echo Iniciando OpenCode Desktop desde acceso directo...
    start "" "%APPDATA%\Microsoft\Windows\Start Menu\Programs\OpenCode.lnk"
    exit /b 0
)
where opencode >nul 2>nul
if %errorlevel% equ 0 (
    echo [AVISO] OpenCode Desktop no encontrado. Iniciando OpenCode CLI...
    start "" cmd /k opencode
    exit /b 0
)
echo [ERROR] No se encontro instalacion de OpenCode Desktop.
pause
exit /b 1
