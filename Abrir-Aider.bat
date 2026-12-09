@echo off
chcp 65001 >nul
title Aider AI Pair-Programmer ^(CodeMie Models^)
color 02
cls
echo ======================================================================
echo    🚀 Iniciando Aider CLI con GPT-6 Luna de CodeMie...
echo ======================================================================
echo.
set OPENAI_API_BASE=http://localhost:3000/v1
set OPENAI_API_KEY=codemie-proxy
where aider >nul 2>nul
if %errorlevel% neq 0 (
    if exist "%USERPROFILE%\.local\bin\aider.exe" (
        start "" cmd /k "%USERPROFILE%\.local\bin\aider.exe --model openai/gpt-6-luna"
        exit /b 0
    )
    echo [AVISO] El ejecutable "aider" no se encuentra en el PATH.
    echo Puedes instalarlo con: pip install aider-chat
    pause
    exit /b 1
)
start "" cmd /k aider --model openai/gpt-6-luna
exit /b 0
