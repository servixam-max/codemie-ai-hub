import { execSync } from 'child_process';
import fs from 'fs';
import path from 'path';
import os from 'os';

console.log('======================================================================');
console.log('    Sincronizador: Codex Desktop + CodeMie');
console.log('======================================================================\n');

const home = os.homedir();
const targetModel = process.argv[2] || process.env.CODEMIE_MODEL || 'gpt-6.1-sol';

try {
  console.log(`[1/2] Conectando Codex Desktop con CodeMie Proxy (Modelo: ${targetModel})...`);
  try {
    const cmd = `codemie proxy connect --codex-desktop --force --model ${targetModel}`;
    const out = execSync(cmd, { encoding: 'utf-8' });
    console.log(out.trim());
  } catch (err) {
    console.warn('Aviso al ejecutar codemie CLI:', err.message);
  }

  console.log('\n[2/2] Verificando configuración ~/.codex/config.toml...');
  const codexDir = path.join(home, '.codex');
  const configPath = path.join(codexDir, 'config.toml');

  if (!fs.existsSync(codexDir)) {
    fs.mkdirSync(codexDir, { recursive: true });
  }

  // Si no se hubiera creado, crear configuración estándar compatible
  if (!fs.existsSync(configPath) || fs.readFileSync(configPath, 'utf-8').trim().length === 0) {
    const tomlContent = [
      '# CodeMie Configuration for Codex Desktop',
      `model = "${targetModel}"`,
      'model_provider = "codemie"',
      '',
      '[model_providers.codemie]',
      'base_url = "http://127.0.0.1:4001/v1"',
      'wire_specification = "openai"',
      'api_key = "codemie-proxy"',
      ''
    ].join('\n');
    fs.writeFileSync(configPath, tomlContent, 'utf-8');
    console.log('✓ Archivo config.toml creado:', configPath);
  } else {
    console.log('✓ Archivo config.toml verificado:', configPath);
  }

  console.log('\n======================================================================');
  console.log('✨ Codex Desktop sincronizado con éxito.');
  console.log('   Endpoint OpenAI compatible: http://127.0.0.1:4001/v1');
  console.log('   Modelo activo:', targetModel);
  console.log('   (Descarga o abre la app de escritorio de Codex / ChatGPT para usarlo)');
  console.log('======================================================================\n');
} catch (err) {
  console.error('Error sincronizando Codex Desktop:', err.message);
  process.exit(1);
}
