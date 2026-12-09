@echo off
chcp 65001 >nul
title OpenCode ^& CodeMie - Panel de Integracion
color 0B
cls

echo ======================================================================
echo    ____                    ______          __     
echo   / __ \____  ___  ____   / ____/___  ____/ /__   
echo  / / / / __ \/ _ \/ __ \ / /   / __ \/ __  / _ \  
echo / /_/ / /_/ /  __/ / / // /___/ /_/ / /_/ /  __/  
echo \____/ .___/\___/_/ /_/ \____/\____/\__,_/\___/   
echo     /_/  x  C O D E M I E   S T U D I O           
echo ======================================================================
echo.

echo [1/3] Verificando entorno Node.js...
where node >nul 2>nul
if %errorlevel% neq 0 (
    color 0C
    echo [ERROR] Node.js no esta instalado o no se encuentra en el PATH.
    echo Por favor instala Node.js desde https://nodejs.org
    echo.
    pause
    exit /b 1
)

echo [2/3] Sincronizando modelos con OpenCode...
node sync_opencode_configs.mjs

echo [3/3] Iniciando aplicacion...
node dist/index.js

pause
