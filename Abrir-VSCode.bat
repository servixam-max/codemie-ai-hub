@echo off
chcp 65001 >nul
title Abriendo Visual Studio Code ^(BYOK CodeMie^)
color 09
cls
echo ======================================================================
echo    🚀 Abriendo Visual Studio Code con configuracion BYOK CodeMie...
echo ======================================================================
echo.
where code >nul 2>nul
if %errorlevel% equ 0 (
    start "" code .
    exit /b 0
)
if exist "%LOCALAPPDATA%\Programs\Microsoft VS Code\Code.exe" (
    start "" "%LOCALAPPDATA%\Programs\Microsoft VS Code\Code.exe" .
    exit /b 0
)
if exist "%ProgramFiles%\Microsoft VS Code\Code.exe" (
    start "" "%ProgramFiles%\Microsoft VS Code\Code.exe" .
    exit /b 0
)
echo [ERROR] No se pudo encontrar instalacion de Visual Studio Code.
pause
exit /b 1
