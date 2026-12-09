@echo off
chcp 65001 >nul
title Claude Desktop ^(CodeMie Models^)
color 06
cls
echo ======================================================================
echo    🚀 Abriendo Claude Desktop con modelos de CodeMie...
echo ======================================================================
echo.
start claude: 2>nul
if %errorlevel% equ 0 exit /b 0
start "" "shell:AppsFolder\Claude_pzs8sxrjxfjjc!Claude" 2>nul
if %errorlevel% equ 0 exit /b 0
if exist "%LOCALAPPDATA%\Microsoft\WindowsApps\claude-desktop.exe" (
    start "" "%LOCALAPPDATA%\Microsoft\WindowsApps\claude-desktop.exe"
    exit /b 0
)
if exist "%APPDATA%\Microsoft\Windows\Start Menu\Programs\Claude.lnk" (
    start "" "%APPDATA%\Microsoft\Windows\Start Menu\Programs\Claude.lnk"
    exit /b 0
)
echo [ERROR] No se pudo encontrar Claude Desktop instalado.
pause
exit /b 1
