@echo off
chcp 65001 >nul
title Suite CodeMie - Sincronizar Todo (5 Aplicaciones)
color 0E
cls
set "TARGET_MODEL=%~1"
if "%TARGET_MODEL%"=="" set "TARGET_MODEL=gpt-6-luna"

if exist "C:\Program Files\nodejs\node.exe" set "PATH=C:\Program Files\nodejs;%PATH%"
if exist "%APPDATA%\npm\codemie.cmd" set "PATH=%APPDATA%\npm;%PATH%"

echo ======================================================================
echo    🚀 Sincronizador Maestro: Suite CodeMie AI (5 Aplicaciones)
echo    OpenCode + Hermes + DeepSeek Harness + Claude Desktop + VS Code
echo    Modelo Objetivo: %TARGET_MODEL%
echo ======================================================================
echo.
where node >nul 2>nul
if %errorlevel% neq 0 (
    color 0C
    echo [ERROR] Node.js no esta instalado o no se encuentra en el PATH.
    if not "%~2"=="--no-pause" pause
    exit /b 1
)
echo [0/5] Verificando parches de estabilidad y compatibilidad del proxy...
node patch_proxy_stability.mjs
node patch_claude_proxy.mjs
echo.
echo [1/5] Sincronizando OpenCode Desktop...
node sync_opencode_configs.mjs "%TARGET_MODEL%"
echo.
echo [2/5] Sincronizando Hermes Desktop...
node sync_hermes_configs.mjs "%TARGET_MODEL%"
echo.
echo [3/5] Sincronizando Claude Desktop...
node sync_claude_configs.mjs "%TARGET_MODEL%"
echo.
echo [4/5] Sincronizando Visual Studio Code (Copilot/BYOK)...
node sync_vscode_configs.mjs "%TARGET_MODEL%"
echo.
echo [5/5] Sincronizando DeepSeek Harness...
node sync_deepseek_harness_configs.mjs "%TARGET_MODEL%"
echo.
echo ======================================================================
echo ✨ ¡Todas las 5 aplicaciones han sido sincronizadas con exito!
echo ======================================================================
echo.
if "%~2"=="--no-pause" exit /b 0
pause
