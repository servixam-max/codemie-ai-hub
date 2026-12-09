@echo off
chcp 65001 >nul
title CodeMie - Asistente de Autenticacion y Configuracion
color 0B
cls
echo ======================================================================
echo    🔐 Asistente de Autenticacion CodeMie: codemie setup
echo ======================================================================
echo.
echo Se iniciara el asistente oficial de configuracion y autenticacion de CodeMie.
echo.
if exist "C:\Program Files\nodejs\node.exe" set "PATH=C:\Program Files\nodejs;%PATH%"
if exist "%APPDATA%\npm\codemie.cmd" set "PATH=%APPDATA%\npm;%PATH%"
where codemie >nul 2>nul
if errorlevel 1 (
    color 0C
    echo [ERROR] No se encontro el comando codemie en el sistema.
    echo Asegurate de tener instalado el CLI de CodeMie.
    echo.
    pause
    exit /b 1
)
echo [1/3] Ejecutando: codemie setup...
echo.
call codemie setup
if errorlevel 1 call codemie setup --force
echo.
echo ======================================================================
echo [2/3] Verificando estado de la sesion...
echo ======================================================================
call codemie profile status
echo.
echo ======================================================================
echo [3/3] Iniciando daemon de proxy local: 127.0.0.1:4001...
echo ======================================================================
call codemie proxy stop >nul 2>nul
call codemie proxy start
echo.
color 0A
echo ======================================================================
echo ✨ ¡Proceso de autenticacion completado con exito!
echo    Regresando a la pantalla principal del Launcher en 2 segundos...
echo ======================================================================
echo.
timeout /t 2 >nul
exit
