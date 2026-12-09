import fs from 'fs';
import path from 'path';
import os from 'os';

console.log('======================================================================');
console.log('    Sincronizador: Aider / OpenAI Codex + CodeMie');
console.log('======================================================================\n');

const home = os.homedir();
const targetModel = process.argv[2] || process.env.CODEMIE_MODEL || 'gpt-6-luna';
const bridgeUrl = 'http://127.0.0.1:4001/v1';

try {
  const aiderYamlContent = [
    '# Configuración generada para Aider + CodeMie Proxy',
    `openai-api-base: ${bridgeUrl}`,
    'openai-api-key: codemie-proxy',
    `model: openai/${targetModel}`,
    'edit-format: diff',
    'cache-prompts: true',
    'stream: true',
    'analytics-disable: true',
    ''
  ].join('\r\n');

  // 1. Write ~/.aider.conf.yml
  const globalYaml = path.join(home, '.aider.conf.yml');
  fs.writeFileSync(globalYaml, aiderYamlContent, 'utf-8');
  console.log('✓ Configurado global:', globalYaml);

  // 2. Write workspace .aider.conf.yml
  const localYaml = path.join(process.cwd(), '.aider.conf.yml');
  fs.writeFileSync(localYaml, aiderYamlContent, 'utf-8');
  console.log('✓ Configurado local:', localYaml);

  // 3. Write ~/.aider/.env
  const aiderDir = path.join(home, '.aider');
  if (!fs.existsSync(aiderDir)) {
    fs.mkdirSync(aiderDir, { recursive: true });
  }
  const envContent = [
    `OPENAI_API_BASE=${bridgeUrl}`,
    'OPENAI_API_KEY=codemie-proxy',
    `AIDER_MODEL=openai/${targetModel}`,
    ''
  ].join('\r\n');
  fs.writeFileSync(path.join(aiderDir, '.env'), envContent, 'utf-8');
  console.log('✓ Variables de entorno:', path.join(aiderDir, '.env'));
  console.log(`✓ Modelo configurado para Aider: openai/${targetModel}`);

  console.log('\n======================================================================');
  console.log('✨ Aider / Codex sincronizado con éxito.');
  console.log('   Modelo por defecto: openai/gpt-6-luna');
  console.log('======================================================================\n');
} catch (err) {
  console.error('Error sincronizando Aider:', err.message);
  process.exit(1);
}
