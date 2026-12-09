import { execSync } from 'child_process';
import fs from 'fs';
import path from 'path';
import os from 'os';

console.log('======================================================================');
console.log('    Sincronizador: Claude Code CLI + CodeMie');
console.log('======================================================================\n');

const home = os.homedir();
const targetModel = process.argv[2] || process.env.CODEMIE_MODEL || 'claude-sonnet-5-5';
const bridgeUrl = 'http://127.0.0.1:4001';

try {
  console.log(`[1/3] Configurando proxy de CodeMie para Claude Code (Modelo: ${targetModel})...`);
  try {
    const cmd = 'codemie proxy connect --vscode-claude-code';
    const out = execSync(cmd, { encoding: 'utf-8' });
    console.log(out.trim());
  } catch (err) {
    console.warn('Aviso al ejecutar codemie CLI:', err.message);
  }

  console.log('\n[2/3] Configurando variables de entorno de Claude Code...');
  const claudeDir = path.join(home, '.claude');
  if (!fs.existsSync(claudeDir)) {
    fs.mkdirSync(claudeDir, { recursive: true });
  }

  const envContent = [
    '# CodeMie Configuration for Claude Code',
    `ANTHROPIC_BASE_URL=${bridgeUrl}`,
    'ANTHROPIC_API_KEY=codemie-proxy',
    `CLAUDE_BASE_URL=${bridgeUrl}`,
    `CLAUDE_MODEL=${targetModel}`,
    ''
  ].join('\r\n');

  fs.writeFileSync(path.join(claudeDir, '.env'), envContent, 'utf-8');
  console.log('✓ Archivo .env configurado en:', path.join(claudeDir, '.env'));

  console.log('\n[3/3] Verificando salud de Claude Code con CodeMie...');
  try {
    const health = execSync('codemie-claude health', { encoding: 'utf-8' });
    console.log(health.trim());
  } catch (err) {
    console.warn('Aviso verificando salud de Claude Code:', err.message);
  }

  console.log('\n======================================================================');
  console.log('✨ Claude Code sincronizado con éxito.');
  console.log('   Endpoint Anthropic compatible:', bridgeUrl);
  console.log('   Modelo activo:', targetModel);
  console.log('   (Ejecuta codemie-claude o Abrir-ClaudeCode.bat para usarlo)');
  console.log('======================================================================\n');
} catch (err) {
  console.error('Error sincronizando Claude Code:', err.message);
  process.exit(1);
}
