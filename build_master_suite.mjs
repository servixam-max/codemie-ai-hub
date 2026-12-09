import fs from 'fs';
import path from 'path';
import os from 'os';
import { execSync } from 'child_process';

const rootDir = 'c:/DeV/opencode-project';
const stagingDir = 'C:/DeV/staging/codemie-suite-completa';
const desktopDir1 = path.join(os.homedir(), 'Desktop');
const desktopDir2 = path.join(os.homedir(), 'OneDrive - EPAM', 'Desktop');

function copyDirRecursive(src, dest) {
  if (!fs.existsSync(dest)) {
    fs.mkdirSync(dest, { recursive: true });
  }
  const entries = fs.readdirSync(src, { withFileTypes: true });
  for (const entry of entries) {
    const srcPath = path.join(src, entry.name);
    const destPath = path.join(dest, entry.name);
    if (entry.isDirectory()) {
      copyDirRecursive(srcPath, destPath);
    } else {
      fs.copyFileSync(srcPath, destPath);
    }
  }
}

async function main() {
  console.log('======================================================================');
  console.log('📦 Generador de Suite Completa CodeMie AI Launcher');
  console.log('======================================================================\n');

  if (fs.existsSync(stagingDir)) {
    try {
      fs.rmSync(stagingDir, { recursive: true, force: true });
    } catch (e) {
      // Si la carpeta raíz está bloqueada por un CMD abierto, limpiar contenidos
      for (const item of fs.readdirSync(stagingDir)) {
        try {
          fs.rmSync(path.join(stagingDir, item), { recursive: true, force: true });
        } catch (_) {}
      }
    }
  }
  fs.mkdirSync(stagingDir, { recursive: true });

  // 1. Copy batch files
  const batFiles = [
    'Launcher.bat',
    'Launcher-Web.bat',
    'Reautenticar-SSO.bat',
    'Refrescar-SSO.bat',
    'Sincronizar-Todo.bat',
    'Sincronizar-OpenCode.bat',
    'Abrir-OpenCode.bat',
    'Sincronizar-Hermes.bat',
    'Abrir-Hermes.bat',
    'Sincronizar-ClaudeDesktop.bat',
    'Abrir-ClaudeDesktop.bat',
    'Sincronizar-ClaudeCode.bat',
    'Abrir-ClaudeCode.bat',
    'Sincronizar-VSCode.bat',
    'Abrir-VSCode.bat',
    'Sincronizar-Codex.bat',
    'Abrir-Codex.bat',
    'Sincronizar-Cursor.bat',
    'Abrir-Cursor.bat',
    'Sincronizar-Aider.bat',
    'Abrir-Aider.bat',
    'Iniciar-OpenCode-Auth.bat',
    'Instalar.bat'
  ];

  for (const b of batFiles) {
    const src = path.join(rootDir, b);
    if (fs.existsSync(src)) {
      fs.copyFileSync(src, path.join(stagingDir, b));
      console.log(`✓ Copiado script: ${b}`);
    }
  }

  // 1.1 Copy Python GUI, silent launchers, icon and installer
  for (const guiFile of ['launcher_gui.py', 'launcher_gui.pyw', 'Launcher.vbs', 'app_icon.ico', 'installer_gui.py']) {
    const src = path.join(rootDir, guiFile);
    if (fs.existsSync(src)) {
      fs.copyFileSync(src, path.join(stagingDir, guiFile));
      console.log(`✓ Copiado Launcher / Icono: ${guiFile}`);
    }
  }

  // Copiar Instalador-CodeMie-AI-Hub.exe compilado
  const installerExe = path.join(rootDir, 'dist', 'Instalador-CodeMie-AI-Hub.exe');
  if (fs.existsSync(installerExe)) {
    fs.copyFileSync(installerExe, path.join(stagingDir, 'Instalador-CodeMie-AI-Hub.exe'));
    console.log('✓ Copiado Instalador Oficial: Instalador-CodeMie-AI-Hub.exe');
  }

  // 2. Copy sync scripts
  const mjsFiles = [
    'sync_opencode_configs.mjs',
    'sync_hermes_configs.mjs',
    'sync_claude_configs.mjs',
    'patch_claude_proxy.mjs',
    'sync_claudecode_configs.mjs',
    'sync_vscode_configs.mjs',
    'sync_codex_configs.mjs',
    'sync_cursor_configs.mjs',
    'sync_aider_configs.mjs'
  ];

  for (const m of mjsFiles) {
    const src = path.join(rootDir, m);
    if (fs.existsSync(src)) {
      fs.copyFileSync(src, path.join(stagingDir, m));
      console.log(`✓ Copiado sync script: ${m}`);
    }
  }

  // 3. Copy dist, public, package.json
  console.log('\nCopiando runtime y archivos web...');
  copyDirRecursive(path.join(rootDir, 'dist'), path.join(stagingDir, 'dist'));
  copyDirRecursive(path.join(rootDir, 'public'), path.join(stagingDir, 'public'));
  fs.copyFileSync(path.join(rootDir, 'package.json'), path.join(stagingDir, 'package.json'));
  console.log('✓ Runtime compilado y panel web copiado');

  // 4. Copy node_modules
  console.log('Copiando dependencias preinstaladas (node_modules)...');
  copyDirRecursive(path.join(rootDir, 'node_modules'), path.join(stagingDir, 'node_modules'));
  console.log('✓ Dependencias copiadas');

  // 5. Create detailed README / Quick Start Guide
  const guideContent = [
    '======================================================================',
    '  🚀 CODEMIE AI LAUNCHER SUITE - GUÍA DE INICIO RÁPIDO',
    '======================================================================',
    '',
    'Este paquete contiene la suite completa para sincronizar y abrir tus',
    'herramientas de Inteligencia Artificial con los modelos corporativos',
    'de CodeMie (Modelo predeterminado: GPT-6 Luna).',
    '',
    '----------------------------------------------------------------------',
    'CÓMO INSTALAR Y EMPEZAR',
    '----------------------------------------------------------------------',
    'OPCIÓN A (RECOMENDADA): INSTALADOR OFICIAL DE WINDOWS',
    '1. Haz doble clic en "Instalador-CodeMie-AI-Hub.exe" (o "Instalar.bat").',
    '   - Instala CodeMie AI Hub en %LOCALAPPDATA%\\Programs\\CodeMie AI Hub.',
    '   - Crea accesos directos en el Escritorio y Menú Inicio con icono personalizado.',
    '   - Registra el desinstalador en "Aplicaciones Instaladas" de Windows.',
    '',
    'OPCIÓN B: MODO PORTABLE DIRECTO (SIN INSTALAR)',
    '1. Haz doble clic en "Launcher.vbs" (100% silencioso sin consola) o "Launcher.bat".',
    '   - Se abrirá la Interfaz Gráfica Nativa de Escritorio directamente.',
    '',
    '2. INICIO DE SESIÓN / AUTENTICACIÓN:',
    '   - Pulsa el botón "🔐 Autenticar (codemie setup)" o ejecuta "Reautenticar-SSO.bat".',
    '   - Se ejecutará el asistente oficial "codemie setup" para configurar tus credenciales.',
    '',
    '3. SI PREFIERES EL NAVEGADOR WEB:',
    '   - Haz doble clic en "Launcher-Web.bat" para abrir el panel en http://localhost:3000/launcher',
    '',
    '----------------------------------------------------------------------',
    'EN EL PANEL TIENES ACCESO A LAS 6 APLICACIONES:',
    '----------------------------------------------------------------------',
    '   - OpenCode               (Sincronizar / Arrancar BAT / Abrir App)',
    '   - Hermes Desktop         (Sincronizar / Arrancar BAT / Abrir App)',
    '   - Claude Code            (Sincronizar / Arrancar BAT / Abrir App)',
    '   - Visual Studio Code     (Sincronizar / Arrancar BAT / Abrir App)',
    '   - Cursor IDE             (Sincronizar / Arrancar BAT / Abrir App)',
    '   - OpenAI Codex / Aider   (Sincronizar / Arrancar BAT / Abrir App)',
    '',
    '----------------------------------------------------------------------',
    'EJECUTABLES DIRECTOS INCLUIDOS',
    '----------------------------------------------------------------------',
    '- Launcher.bat              : Panel web interactivo + menú de consola',
    '- Sincronizar-Todo.bat      : Sincroniza las 6 herramientas a la vez',
    '- Sincronizar-OpenCode.bat   : Sincroniza OpenCode (~/.config/opencode)',
    '- Abrir-OpenCode.bat        : Lanza OpenCode',
    '- Sincronizar-Hermes.bat    : Sincroniza Hermes (config.yaml, .env)',
    '- Abrir-Hermes.bat          : Lanza Hermes Desktop',
    '- Sincronizar-ClaudeCode.bat: Sincroniza Claude Code (~/.claude/config.json)',
    '- Abrir-ClaudeCode.bat      : Lanza Claude Code en terminal con proxy CodeMie',
    '- Sincronizar-VSCode.bat    : Sincroniza VS Code (BYOK settings.json)',
    '- Abrir-VSCode.bat          : Lanza Visual Studio Code',
    '- Sincronizar-Cursor.bat    : Sincroniza Cursor IDE (OpenAI Base URL y Key)',
    '- Abrir-Cursor.bat          : Lanza Cursor IDE',
    '- Sincronizar-Aider.bat     : Sincroniza Aider (.aider.conf.yml)',
    '- Abrir-Aider.bat           : Lanza Aider con Claude 4.5 Sonnet',
    '',
    '----------------------------------------------------------------------',
    'REQUISITOS',
    '----------------------------------------------------------------------',
    '- Windows 10/11',
    '- Node.js v18+ (https://nodejs.org)',
    '======================================================================'
  ].join('\r\n');

  fs.writeFileSync(path.join(stagingDir, 'LEEME-GUIA-RAPIDA.txt'), guideContent, 'utf-8');
  console.log('✓ Creada guía de inicio rápido');

  // 6. Compress with native Windows tar.exe (fast and optimal)
  const zipPath = 'C:/DeV/codemie-ai-suite-completa.zip';
  console.log('\nComprimiendo paquete ZIP...');
  if (fs.existsSync(zipPath)) fs.unlinkSync(zipPath);

  const tarCmd = `tar.exe -a -c -f "${zipPath}" -C "${stagingDir}" .`;
  execSync(tarCmd, { stdio: 'inherit' });

  const stats = fs.statSync(zipPath);
  const sizeMb = (stats.size / (1024 * 1024)).toFixed(2);
  console.log(`\n✓ Creado ${zipPath} (${sizeMb} MB)`);

  // Copy to Desktop
  if (fs.existsSync(desktopDir1)) {
    const dest1 = path.join(desktopDir1, 'codemie-ai-suite-completa.zip');
    fs.copyFileSync(zipPath, dest1);
    console.log(`✓ Copiado a Escritorio: ${dest1}`);
  }
  if (fs.existsSync(desktopDir2)) {
    const dest2 = path.join(desktopDir2, 'codemie-ai-suite-completa.zip');
    fs.copyFileSync(zipPath, dest2);
    console.log(`✓ Copiado a OneDrive Escritorio: ${dest2}`);
  }

  console.log('\n======================================================================');
  console.log('✨ ¡Paquete de Suite Completa generado con éxito!');
  console.log('======================================================================\n');
}

main().catch(err => {
  console.error('Error creando suite completa:', err);
  process.exit(1);
});
