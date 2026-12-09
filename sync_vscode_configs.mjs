import { execSync } from 'child_process';
import fs from 'fs';
import path from 'path';
import os from 'os';

console.log('======================================================================');
console.log('    Sincronizador: Visual Studio Code (Copilot & BYOK) + CodeMie');
console.log('======================================================================\n');

try {
  console.log('[1/2] Conectando VS Code con CodeMie Proxy como Copilot...');
  try {
    const out = execSync('codemie proxy connect --vscode', { encoding: 'utf-8' });
    console.log(out.trim());
  } catch (err) {
    console.warn('Aviso al ejecutar codemie CLI:', err.message);
  }

  console.log('\n[2/2] Asegurando ajustes de workspace y airun.globalSettings...');
  const home = os.homedir();
  const appData = process.env.APPDATA || path.join(home, 'AppData', 'Roaming');
  const vscodeUserDir = path.join(appData, 'Code', 'User');
  const vscodeSettingsFile = path.join(vscodeUserDir, 'settings.json');

  if (fs.existsSync(vscodeSettingsFile)) {
    try {
      const raw = fs.readFileSync(vscodeSettingsFile, 'utf-8');
      const settings = JSON.parse(raw);
      settings['airun.globalSettings'] = {
        encryptionKey: settings['airun.globalSettings']?.encryptionKey || 'f72b4a87-ab7c-4f9f-bf9d-f5e3ff030d86',
        alwaysTrustCodeMieSSL: false,
        codeMieUrl: 'https://codemie.lab.epam.com',
        claudeCodeUseCustomConfig: false,
        ...settings['airun.globalSettings'],
      };
      fs.writeFileSync(vscodeSettingsFile, JSON.stringify(settings, null, 4), 'utf-8');
      console.log('✓ Configuración global de VS Code actualizada.');
    } catch {}
  }

  // Workspace settings
  const targetModel = process.argv[2] || process.env.CODEMIE_MODEL || 'gpt-6-luna';
  const wsDir = path.join(process.cwd(), '.vscode');
  if (!fs.existsSync(wsDir)) fs.mkdirSync(wsDir, { recursive: true });
  fs.writeFileSync(path.join(wsDir, 'settings.json'), JSON.stringify({
    'codemie.openAiBridgeUrl': 'http://127.0.0.1:4001/v1',
    'codemie.model': targetModel,
  }, null, 4), 'utf-8');
  console.log(`✓ Plantilla de workspace compartida actualizada con modelo: ${targetModel}`);

  console.log('\n======================================================================');
  console.log('✨ VS Code sincronizado exitosamente con CodeMie.');
  console.log('   Los modelos aparecen directamente en GitHub Copilot Chat.');
  console.log('======================================================================\n');
} catch (err) {
  console.error('Error sincronizando VS Code:', err.message);
  process.exit(1);
}
