import fs from 'fs';
import path from 'path';
import os from 'os';

const batLines = [
  '@echo off',
  'chcp 65001 >nul',
  'title CodeMie AI Launcher - Suite Multi-App',
  'color 0B',
  'cls',
  '',
  'echo ======================================================================',
  'echo           🚀 CodeMie AI Launcher - Suite Multi-App Hub',
  'echo ======================================================================',
  'echo.',
  '',
  'cd /d "%~dp0"',
  '',
  'where node >nul 2>nul',
  'if %errorlevel% neq 0 (',
  '    color 0C',
  '    echo [ERROR] Node.js no está instalado o no se encuentra en el PATH.',
  '    echo Por favor instala Node.js desde https://nodejs.org',
  '    echo.',
  '    pause',
  '    exit /b 1',
  ')',
  '',
  'echo [1/2] Verificando servicio CodeMie Proxy (puerto 3000)...',
  'powershell -NoProfile -ExecutionPolicy Bypass -Command "try { $r = Invoke-WebRequest -Uri \'http://localhost:3000/launcher\' -TimeoutSec 2 -UseBasicParsing; exit 0 } catch { exit 1 }" >nul 2>nul',
  'if %errorlevel% neq 0 (',
  '    echo     Servidor no detectado. Iniciando servidor en segundo plano...',
  '    start /min "CodeMie Service" node dist/index.js --no-open',
  '    timeout /t 2 /nobreak >nul',
  ') else (',
  '    echo     Servidor activo y respondiendo.',
  ')',
  '',
  'echo [2/2] Abriendo Lanzador en tu navegador...',
  'start "" "http://localhost:3000/launcher"',
  'echo.',
  'echo ======================================================================',
  'echo  Panel Web: http://localhost:3000/launcher',
  'echo  Acciones de sincronización y apertura rápida:',
  'echo ======================================================================',
  'echo  [1] Sincronizar OpenCode        [a] Abrir OpenCode',
  'echo  [2] Sincronizar Hermes          [b] Abrir Hermes Desktop',
  'echo  [3] Sincronizar Claude Code     [c] Abrir Claude Code',
  'echo  [4] Sincronizar VS Code (BYOK)  [d] Abrir VS Code',
  'echo  [5] Sincronizar Cursor IDE      [e] Abrir Cursor IDE',
  'echo  [6] Sincronizar Aider / Codex   [f] Abrir Aider',
  'echo ----------------------------------------------------------------------',
  'echo  [7] 🚀 SINCRONIZAR TODAS LAS 6 APLICACIONES',
  'echo  [8] Reabrir Lanzador Web',
  'echo  [9] Salir',
  'echo ======================================================================',
  'echo.',
  '',
  ':menu',
  'set /p opt="Elige una opción (1-9 o a-f): "',
  'if /i "%opt%"=="1" ( call Sincronizar-OpenCode.bat & goto menu )',
  'if /i "%opt%"=="2" ( call Sincronizar-Hermes.bat & goto menu )',
  'if /i "%opt%"=="3" ( call Sincronizar-ClaudeCode.bat & goto menu )',
  'if /i "%opt%"=="4" ( call Sincronizar-VSCode.bat & goto menu )',
  'if /i "%opt%"=="5" ( call Sincronizar-Cursor.bat & goto menu )',
  'if /i "%opt%"=="6" ( call Sincronizar-Aider.bat & goto menu )',
  'if /i "%opt%"=="7" ( call Sincronizar-Todo.bat & goto menu )',
  'if /i "%opt%"=="8" ( start "" "http://localhost:3000/launcher" & goto menu )',
  'if /i "%opt%"=="9" ( exit /b 0 )',
  'if /i "%opt%"=="a" ( call Abrir-OpenCode.bat & goto menu )',
  'if /i "%opt%"=="b" ( call Abrir-Hermes.bat & goto menu )',
  'if /i "%opt%"=="c" ( call Abrir-ClaudeCode.bat & goto menu )',
  'if /i "%opt%"=="d" ( call Abrir-VSCode.bat & goto menu )',
  'if /i "%opt%"=="e" ( call Abrir-Cursor.bat & goto menu )',
  'if /i "%opt%"=="f" ( call Abrir-Aider.bat & goto menu )',
  'echo Opción inválida.',
  'goto menu',
  ''
];

const batContent = batLines.join('\r\n');
const projectBat = path.join(process.cwd(), 'Launcher.bat');
fs.writeFileSync(projectBat, batContent, 'utf-8');
console.log('✓ Actualizado project Launcher.bat');

const home = os.homedir();
const projectDir = process.cwd();
const desktopBatLines = batLines.map(line => {
  if (line === 'cd /d "%~dp0"') {
    return `cd /d "${projectDir}"`;
  }
  return line;
});
const desktopBatContent = desktopBatLines.join('\r\n');

const d1 = path.join(home, 'Desktop', 'CodeMie-AI-Launcher.bat');
const d2 = path.join(home, 'OneDrive - EPAM', 'Desktop', 'CodeMie-AI-Launcher.bat');

if (fs.existsSync(path.join(home, 'Desktop'))) {
  fs.writeFileSync(d1, desktopBatContent, 'utf-8');
  console.log('✓ Actualizado acceso directo en Escritorio');
}
if (fs.existsSync(path.join(home, 'OneDrive - EPAM', 'Desktop'))) {
  fs.writeFileSync(d2, desktopBatContent, 'utf-8');
  console.log('✓ Actualizado acceso directo en OneDrive Escritorio');
}
