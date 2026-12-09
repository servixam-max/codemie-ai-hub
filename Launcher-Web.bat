@echo off
chcp 65001 >nul
title CodeMie AI Hub - Panel Web
color 0B
cls
cd /d "%~dp0"
echo ======================================================================
echo           🌐 CodeMie AI Hub - Panel Web (Navegador)
echo ======================================================================
echo.
where node >nul 2>nul
if %errorlevel% neq 0 (
    color 0C
    echo [ERROR] Node.js no está instalado o no se encuentra en el PATH.
    pause
    exit /b 1
)
echo Verificando servidor local en el puerto 3000...
start /min "CodeMie Service" node dist/index.js --no-open
timeout /t 2 /nobreak >nul
start "" "http://localhost:3000/launcher"
exit /b 0
