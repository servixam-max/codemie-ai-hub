import fs from 'fs';
import path from 'path';

function writeBat(filename, lines) {
  const content = lines.join('\r\n') + '\r\n';
  const filePath = path.join(process.cwd(), filename);
  fs.writeFileSync(filePath, content, { encoding: 'utf8' });
  console.log(`✓ Creado ${filename} (${content.length} bytes, CRLF)`);
}

// ==========================================
// OPENCODE
// ==========================================
writeBat('Abrir-OpenCode.bat', [
  '@echo off',
  'chcp 65001 >nul',
  'title OpenCode Desktop',
  'color 0A',
  'cls',
  'echo ======================================================================',
  'echo    🚀 Abriendo OpenCode Desktop con modelos de CodeMie...',
  'echo ======================================================================',
  'echo.',
  'if exist "%LOCALAPPDATA%\\Programs\\@opencode-aidesktop\\OpenCode.exe" (',
  '    echo Iniciando aplicacion OpenCode Desktop...',
  '    start "" "%LOCALAPPDATA%\\Programs\\@opencode-aidesktop\\OpenCode.exe"',
  '    exit /b 0',
  ')',
  'if exist "%LOCALAPPDATA%\\Programs\\OpenCode\\OpenCode.exe" (',
  '    echo Iniciando aplicacion OpenCode Desktop...',
  '    start "" "%LOCALAPPDATA%\\Programs\\OpenCode\\OpenCode.exe"',
  '    exit /b 0',
  ')',
  'if exist "%LOCALAPPDATA%\\opencode\\OpenCode.exe" (',
  '    echo Iniciando aplicacion OpenCode Desktop...',
  '    start "" "%LOCALAPPDATA%\\opencode\\OpenCode.exe"',
  '    exit /b 0',
  ')',
  'if exist "%APPDATA%\\Microsoft\\Windows\\Start Menu\\Programs\\OpenCode.lnk" (',
  '    echo Iniciando OpenCode Desktop desde acceso directo...',
  '    start "" "%APPDATA%\\Microsoft\\Windows\\Start Menu\\Programs\\OpenCode.lnk"',
  '    exit /b 0',
  ')',
  'where opencode >nul 2>nul',
  'if %errorlevel% equ 0 (',
  '    echo [AVISO] OpenCode Desktop no encontrado. Iniciando OpenCode CLI...',
  '    start "" cmd /k opencode',
  '    exit /b 0',
  ')',
  'echo [ERROR] No se encontro instalacion de OpenCode Desktop.',
  'pause',
  'exit /b 1'
]);

writeBat('Sincronizar-OpenCode.bat', [
  '@echo off',
  'chcp 65001 >nul',
  'title OpenCode & CodeMie - Sincronizar Modelos',
  'color 0A',
  'cls',
  'where node >nul 2>nul',
  'if %errorlevel% neq 0 (',
  '    color 0C',
  '    echo [ERROR] Node.js no esta instalado o no se encuentra en el PATH.',
  '    pause',
  '    exit /b 1',
  ')',
  'node sync_opencode_configs.mjs "%~1"',
  'echo.',
  'if "%~2"=="--no-pause" exit /b 0',
  'pause'
]);

// ==========================================
// HERMES
// ==========================================
writeBat('Sincronizar-Hermes.bat', [
  '@echo off',
  'chcp 65001 >nul',
  'title Hermes Desktop & CodeMie - Sincronizar Modelos',
  'color 0D',
  'cls',
  'where node >nul 2>nul',
  'if %errorlevel% neq 0 (',
  '    color 0C',
  '    echo [ERROR] Node.js no esta instalado o no se encuentra en el PATH.',
  '    pause',
  '    exit /b 1',
  ')',
  'node sync_hermes_configs.mjs "%~1"',
  'echo.',
  'if "%~2"=="--no-pause" exit /b 0',
  'pause'
]);

writeBat('Abrir-Hermes.bat', [
  '@echo off',
  'chcp 65001 >nul',
  'title Hermes Desktop',
  'color 0D',
  'cls',
  'echo ======================================================================',
  'echo    🚀 Abriendo Hermes Desktop con modelos de CodeMie...',
  'echo ======================================================================',
  'echo.',
  'set "HERMES_DESKTOP_EXE=%LOCALAPPDATA%\\hermes\\hermes-agent\\apps\\desktop\\release\\win-unpacked\\Hermes.exe"',
  'if exist "%HERMES_DESKTOP_EXE%" (',
  '    echo Iniciando aplicacion nativa Hermes Desktop...',
  '    start "" "%HERMES_DESKTOP_EXE%"',
  '    exit /b 0',
  ')',
  'if exist "%APPDATA%\\Microsoft\\Windows\\Start Menu\\Programs\\Hermes.lnk" (',
  '    echo Iniciando Hermes Desktop desde acceso directo...',
  '    start "" "%APPDATA%\\Microsoft\\Windows\\Start Menu\\Programs\\Hermes.lnk"',
  '    exit /b 0',
  ')',
  'if exist "%LOCALAPPDATA%\\Programs\\hermes\\Hermes.exe" (',
  '    echo Iniciando Hermes Desktop...',
  '    start "" "%LOCALAPPDATA%\\Programs\\hermes\\Hermes.exe"',
  '    exit /b 0',
  ')',
  'if exist "%LOCALAPPDATA%\\hermes\\Hermes.exe" (',
  '    echo Iniciando Hermes Desktop...',
  '    start "" "%LOCALAPPDATA%\\hermes\\Hermes.exe"',
  '    exit /b 0',
  ')',
  'where hermes >nul 2>nul',
  'if %errorlevel% equ 0 (',
  '    echo Lanzando Hermes Desktop mediante comando CLI...',
  '    start "" cmd /c hermes desktop',
  '    exit /b 0',
  ')',
  'if exist "%LOCALAPPDATA%\\hermes\\hermes-agent\\venv\\Scripts\\hermes.exe" (',
  '    echo [AVISO] Ejecutable desktop no encontrado. Iniciando interfaz TUI de Hermes...',
  '    start "" "%LOCALAPPDATA%\\hermes\\hermes-agent\\venv\\Scripts\\hermes.exe" --tui',
  '    exit /b 0',
  ')',
  'echo [ERROR] No se encontro instalacion de Hermes Desktop.',
  'pause',
  'exit /b 1'
]);

// ==========================================
// ==========================================
// CLAUDE DESKTOP
// ==========================================
writeBat('Sincronizar-ClaudeDesktop.bat', [
  '@echo off',
  'chcp 65001 >nul',
  'title Claude Desktop ^& CodeMie - Sincronizar Modelos',
  'color 06',
  'cls',
  'where node >nul 2>nul',
  'if %errorlevel% neq 0 (',
  '    color 0C',
  '    echo [ERROR] Node.js no esta instalado o no se encuentra en el PATH.',
  '    pause',
  '    exit /b 1',
  ')',
  'node sync_claude_configs.mjs "%~1"',
  'echo.',
  'if "%~2"=="--no-pause" exit /b 0',
  'pause'
]);

// Keep alias for backwards compatibility
writeBat('Sincronizar-ClaudeCode.bat', [
  '@echo off',
  'call Sincronizar-ClaudeDesktop.bat'
]);

writeBat('Abrir-ClaudeDesktop.bat', [
  '@echo off',
  'chcp 65001 >nul',
  'title Claude Desktop ^(CodeMie Models^)',
  'color 06',
  'cls',
  'echo ======================================================================',
  'echo    🚀 Abriendo Claude Desktop con modelos de CodeMie...',
  'echo ======================================================================',
  'echo.',
  'start claude: 2>nul',
  'if %errorlevel% equ 0 exit /b 0',
  'start "" "shell:AppsFolder\\Claude_pzs8sxrjxfjjc!Claude" 2>nul',
  'if %errorlevel% equ 0 exit /b 0',
  'if exist "%LOCALAPPDATA%\\Microsoft\\WindowsApps\\claude-desktop.exe" (',
  '    start "" "%LOCALAPPDATA%\\Microsoft\\WindowsApps\\claude-desktop.exe"',
  '    exit /b 0',
  ')',
  'if exist "%APPDATA%\\Microsoft\\Windows\\Start Menu\\Programs\\Claude.lnk" (',
  '    start "" "%APPDATA%\\Microsoft\\Windows\\Start Menu\\Programs\\Claude.lnk"',
  '    exit /b 0',
  ')',
  'echo [ERROR] No se pudo encontrar Claude Desktop instalado.',
  'pause',
  'exit /b 1'
]);

// Keep alias for backwards compatibility
writeBat('Abrir-ClaudeCode.bat', [
  '@echo off',
  'call Abrir-ClaudeDesktop.bat'
]);

// ==========================================
// VISUAL STUDIO CODE (COPILOT & BYOK)
// ==========================================
writeBat('Sincronizar-VSCode.bat', [
  '@echo off',
  'chcp 65001 >nul',
  'title VS Code Copilot ^& CodeMie - Sincronizar Modelos',
  'color 09',
  'cls',
  'where node >nul 2>nul',
  'if %errorlevel% neq 0 (',
  '    color 0C',
  '    echo [ERROR] Node.js no esta instalado o no se encuentra en el PATH.',
  '    pause',
  '    exit /b 1',
  ')',
  'node sync_vscode_configs.mjs "%~1"',
  'echo.',
  'if "%~2"=="--no-pause" exit /b 0',
  'pause'
]);

writeBat('Abrir-VSCode.bat', [
  '@echo off',
  'chcp 65001 >nul',
  'title Abriendo Visual Studio Code ^(BYOK CodeMie^)',
  'color 09',
  'cls',
  'echo ======================================================================',
  'echo    🚀 Abriendo Visual Studio Code con configuracion BYOK CodeMie...',
  'echo ======================================================================',
  'echo.',
  'where code >nul 2>nul',
  'if %errorlevel% equ 0 (',
  '    start "" code .',
  '    exit /b 0',
  ')',
  'if exist "%LOCALAPPDATA%\\Programs\\Microsoft VS Code\\Code.exe" (',
  '    start "" "%LOCALAPPDATA%\\Programs\\Microsoft VS Code\\Code.exe" .',
  '    exit /b 0',
  ')',
  'if exist "%ProgramFiles%\\Microsoft VS Code\\Code.exe" (',
  '    start "" "%ProgramFiles%\\Microsoft VS Code\\Code.exe" .',
  '    exit /b 0',
  ')',
  'echo [ERROR] No se pudo encontrar instalacion de Visual Studio Code.',
  'pause',
  'exit /b 1'
]);

// ==========================================
// CURSOR IDE
// ==========================================
writeBat('Sincronizar-Cursor.bat', [
  '@echo off',
  'chcp 65001 >nul',
  'title Cursor IDE ^& CodeMie - Sincronizar Modelos',
  'color 0B',
  'cls',
  'where node >nul 2>nul',
  'if %errorlevel% neq 0 (',
  '    color 0C',
  '    echo [ERROR] Node.js no esta instalado o no se encuentra en el PATH.',
  '    pause',
  '    exit /b 1',
  ')',
  'node sync_cursor_configs.mjs "%~1"',
  'echo.',
  'if "%~2"=="--no-pause" exit /b 0',
  'pause'
]);

writeBat('Abrir-Cursor.bat', [
  '@echo off',
  'chcp 65001 >nul',
  'title Abriendo Cursor IDE ^(CodeMie Models^)',
  'color 0B',
  'cls',
  'echo ======================================================================',
  'echo    🚀 Abriendo Cursor IDE con modelos de CodeMie...',
  'echo ======================================================================',
  'echo.',
  'where cursor >nul 2>nul',
  'if %errorlevel% equ 0 (',
  '    start "" cursor .',
  '    exit /b 0',
  ')',
  'if exist "%LOCALAPPDATA%\\Programs\\cursor\\Cursor.exe" (',
  '    start "" "%LOCALAPPDATA%\\Programs\\cursor\\Cursor.exe" .',
  '    exit /b 0',
  ')',
  'echo [ERROR] No se pudo encontrar instalacion de Cursor.',
  'pause',
  'exit /b 1'
]);

// ==========================================
// AIDER / OPENAI CODEX
// ==========================================
writeBat('Sincronizar-Aider.bat', [
  '@echo off',
  'chcp 65001 >nul',
  'title Aider ^/ Codex ^& CodeMie - Sincronizar',
  'color 02',
  'cls',
  'where node >nul 2>nul',
  'if %errorlevel% neq 0 (',
  '    color 0C',
  '    echo [ERROR] Node.js no esta instalado o no se encuentra en el PATH.',
  '    pause',
  '    exit /b 1',
  ')',
  'node sync_aider_configs.mjs "%~1"',
  'echo.',
  'if "%~2"=="--no-pause" exit /b 0',
  'pause'
]);

writeBat('Abrir-Aider.bat', [
  '@echo off',
  'chcp 65001 >nul',
  'title Aider AI Pair-Programmer ^(CodeMie Models^)',
  'color 02',
  'cls',
  'echo ======================================================================',
  'echo    🚀 Iniciando Aider CLI con GPT-6 Luna de CodeMie...',
  'echo ======================================================================',
  'echo.',
  'set OPENAI_API_BASE=http://localhost:3000/v1',
  'set OPENAI_API_KEY=codemie-proxy',
  'where aider >nul 2>nul',
  'if %errorlevel% neq 0 (',
  '    if exist "%USERPROFILE%\\.local\\bin\\aider.exe" (',
  '        start "" cmd /k "%USERPROFILE%\\.local\\bin\\aider.exe --model openai/gpt-6-luna"',
  '        exit /b 0',
  '    )',
  '    echo [AVISO] El ejecutable "aider" no se encuentra en el PATH.',
  '    echo Puedes instalarlo con: pip install aider-chat',
  '    pause',
  '    exit /b 1',
  ')',
  'start "" cmd /k aider --model openai/gpt-6-luna',
  'exit /b 0'
]);

// ==========================================
// MASTER SINCRONIZAR-TODO.BAT
// ==========================================
writeBat('Sincronizar-Todo.bat', [
  '@echo off',
  'chcp 65001 >nul',
  'title Suite CodeMie - Sincronizar Todo (4 Aplicaciones)',
  'color 0E',
  'cls',
  'set "TARGET_MODEL=%~1"',
  'if "%TARGET_MODEL%"=="" set "TARGET_MODEL=gpt-6-luna"',
  '',
  'echo ======================================================================',
  'echo    🚀 Sincronizador Maestro: Suite CodeMie AI (4 Aplicaciones)',
  'echo    OpenCode + Hermes + Claude Desktop + Visual Studio Code',
  'echo    Modelo Objetivo: %TARGET_MODEL%',
  'echo ======================================================================',
  'echo.',
  'where node >nul 2>nul',
  'if %errorlevel% neq 0 (',
  '    color 0C',
  '    echo [ERROR] Node.js no esta instalado o no se encuentra en el PATH.',
  '    pause',
  '    exit /b 1',
  ')',
  'echo [1/4] Sincronizando OpenCode Desktop...',
  'node sync_opencode_configs.mjs "%TARGET_MODEL%"',
  'echo.',
  'echo [2/4] Sincronizando Hermes Desktop...',
  'node sync_hermes_configs.mjs "%TARGET_MODEL%"',
  'echo.',
  'echo [3/4] Sincronizando Claude Desktop...',
  'node sync_claude_configs.mjs "%TARGET_MODEL%"',
  'echo.',
  'echo [4/4] Sincronizando Visual Studio Code (Copilot/BYOK)...',
  'node sync_vscode_configs.mjs "%TARGET_MODEL%"',
  'echo.',
  'echo ======================================================================',
  'echo ✨ ¡Todas las 4 aplicaciones han sido sincronizadas con exito!',
  'echo ======================================================================',
  'echo.',
  'if "%~2"=="--no-pause" exit /b 0',
  'pause'
]);

// ==========================================
// REAUTENTICAR SSO & REFRESCAR TOKEN
// ==========================================
writeBat('Reautenticar-SSO.bat', [
  '@echo off',
  'chcp 65001 >nul',
  'title CodeMie - Asistente de Autenticacion y Configuracion',
  'color 0B',
  'cls',
  'echo ======================================================================',
  'echo    🔐 Asistente de Autenticacion CodeMie: codemie setup',
  'echo ======================================================================',
  'echo.',
  'echo Se iniciara el asistente oficial de configuracion y autenticacion de CodeMie.',
  'echo.',
  'where codemie >nul 2>nul',
  'if errorlevel 1 (',
  '    color 0C',
  '    echo [ERROR] No se encontro el comando codemie en el sistema.',
  '    echo Asegurate de tener instalado el CLI de CodeMie.',
  '    echo.',
  '    pause',
  '    exit /b 1',
  ')',
  'echo [1/3] Ejecutando: codemie setup...',
  'echo.',
  'call codemie setup',
  'if errorlevel 1 call codemie setup --force',
  'echo.',
  'echo ======================================================================',
  'echo [2/3] Verificando estado de la sesion...',
  'echo ======================================================================',
  'call codemie profile status',
  'echo.',
  'echo ======================================================================',
  'echo [3/3] Iniciando daemon de proxy local: 127.0.0.1:4001...',
  'echo ======================================================================',
  'call codemie proxy stop >nul 2>nul',
  'call codemie proxy start',
  'echo.',
  'color 0A',
  'echo ======================================================================',
  'echo ✨ ¡Proceso de autenticacion completado con exito!',
  'echo    Regresando a la pantalla principal del Launcher en 2 segundos...',
  'echo ======================================================================',
  'echo.',
  'timeout /t 2 >nul',
  'exit'
]);

writeBat('Refrescar-SSO.bat', [
  '@echo off',
  'chcp 65001 >nul',
  'title CodeMie SSO - Refrescar Token',
  'color 0B',
  'cls',
  'echo ======================================================================',
  'echo    🔄 Refrescando Token de Sesion SSO - CodeMie',
  'echo ======================================================================',
  'echo.',
  'where codemie >nul 2>nul',
  'if errorlevel 1 (',
  '    color 0C',
  '    echo [ERROR] No se encontro el comando codemie en el sistema.',
  '    pause',
  '    exit /b 1',
  ')',
  'call codemie profile refresh',
  'echo.',
  'call codemie profile status',
  'echo.',
  'call codemie proxy start',
  'echo.',
  'pause'
]);

// ==========================================
// LAUNCHERS
// ==========================================
writeBat('Launcher.bat', [
  '@echo off',
  'chcp 65001 >nul',
  'title CodeMie AI Hub - Suite Multi-App',
  'color 0B',
  'cls',
  'cd /d "%~dp0"',
  'echo ======================================================================',
  'echo           🚀 CodeMie AI Hub - Suite Multi-App Launcher',
  'echo ======================================================================',
  'echo.',
  'where pythonw >nul 2>nul',
  'if %errorlevel% equ 0 (',
  '    start "" pythonw launcher_gui.pyw',
  '    exit',
  ')',
  'where python >nul 2>nul',
  'if %errorlevel% equ 0 (',
  '    start "" pythonw launcher_gui.py 2>nul || start "" python launcher_gui.py',
  '    exit',
  ')',
  'echo [AVISO] Python no esta disponible en el PATH.',
  'echo Iniciando interfaz Web alternativa en el navegador...',
  'echo.',
  'where node >nul 2>nul',
  'if %errorlevel% neq 0 (',
  '    color 0C',
  '    echo [ERROR] Ni Python ni Node.js estan instalados en el PATH.',
  '    pause',
  '    exit /b 1',
  ')',
  'start /min "CodeMie Service" node dist/index.js --no-open',
  'timeout /t 2 /nobreak >nul',
  'start "" "http://localhost:3000/launcher"',
  'exit /b 0'
]);

writeBat('Launcher-Web.bat', [
  '@echo off',
  'chcp 65001 >nul',
  'title CodeMie AI Hub - Panel Web',
  'color 0B',
  'cls',
  'cd /d "%~dp0"',
  'echo ======================================================================',
  'echo           🌐 CodeMie AI Hub - Panel Web (Navegador)',
  'echo ======================================================================',
  'echo.',
  'where node >nul 2>nul',
  'if %errorlevel% neq 0 (',
  '    color 0C',
  '    echo [ERROR] Node.js no está instalado o no se encuentra en el PATH.',
  '    pause',
  '    exit /b 1',
  ')',
  'echo Verificando servidor local en el puerto 3000...',
  'start /min "CodeMie Service" node dist/index.js --no-open',
  'timeout /t 2 /nobreak >nul',
  'start "" "http://localhost:3000/launcher"',
  'exit /b 0'
]);
