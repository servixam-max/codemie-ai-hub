@echo off
chcp 65001 >nul
title CodeMie SSO - Refrescar Token
color 0B
cls
echo ======================================================================
echo    🔄 Refrescando Token de Sesion SSO - CodeMie
echo ======================================================================
echo.
if exist "C:\Program Files\nodejs\node.exe" set "PATH=C:\Program Files\nodejs;%PATH%"
if exist "%APPDATA%\npm\codemie.cmd" set "PATH=%APPDATA%\npm;%PATH%"
where codemie >nul 2>nul
if errorlevel 1 (
    color 0C
    echo [ERROR] No se encontro el comando codemie en el sistema.
    pause
    exit /b 1
)
call codemie profile refresh
echo.
call codemie profile status
echo.
call codemie proxy start
echo.
pause
