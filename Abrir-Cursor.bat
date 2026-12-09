@echo off
chcp 65001 >nul
title Abriendo Cursor IDE ^(CodeMie Models^)
color 0B
cls
echo ======================================================================
echo    🚀 Abriendo Cursor IDE con modelos de CodeMie...
echo ======================================================================
echo.
where cursor >nul 2>nul
if %errorlevel% equ 0 (
    start "" cursor .
    exit /b 0
)
if exist "%LOCALAPPDATA%\Programs\cursor\Cursor.exe" (
    start "" "%LOCALAPPDATA%\Programs\cursor\Cursor.exe" .
    exit /b 0
)
echo [ERROR] No se pudo encontrar instalacion de Cursor.
pause
exit /b 1
