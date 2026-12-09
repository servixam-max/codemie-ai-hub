import { execSync } from 'child_process';
import fs from 'fs';
import path from 'path';
import os from 'os';
import { patchClaudeProxy } from './patch_claude_proxy.mjs';

console.log('======================================================================');
console.log('    Sincronizador: Claude Desktop + CodeMie Hub');
console.log('======================================================================\n');

function formatModelName(id) {
  const map = {
    'gpt-6-luna': 'GPT-6 Luna',
    'gpt-6-sol': 'GPT-6 Sol',
    'gpt-6.1-sol': 'GPT-6.1 Sol',
    'gpt-5.6-luna-2026-07-09': 'GPT-5.6 Luna',
    'gpt-5.6-sol-2026-07-09': 'GPT-5.6 Sol',
    'gpt-5.6-terra-2026-07-09': 'GPT-5.6 Terra',
    'gpt-5.5-2026-04-24': 'GPT-5.5',
    'gpt-5.4-2026-03-05': 'GPT-5.4',
    'gpt-5-2025-08-07': 'GPT-5 (Flagship)',
    'gpt-5-mini-2025-08-07': 'GPT-5 Mini',
    'gpt-5-nano-2025-08-07': 'GPT-5 Nano',
    'gpt-5-1-codex-2025-11-13': 'GPT-5.1 Codex',
    'gpt-5-2-2025-12-11': 'GPT-5.2',
    'gpt-4.1': 'GPT-4.1',
    'gpt-4.1-mini': 'GPT-4.1 Mini',
    'o1': 'OpenAI o1',
    'o3-2025-04-16': 'OpenAI o3',
    'o3-mini': 'OpenAI o3 Mini',
    'o4-mini-2025-04-16': 'OpenAI o4 Mini',
    'claude-sonnet-4-5-20250929': 'Claude Sonnet 4.5',
    'claude-4-5-sonnet': 'Claude 4.5 Sonnet',
    'claude-sonnet-5': 'Claude Sonnet 5',
    'claude-sonnet-5-5': 'Claude Sonnet 5.5',
    'claude-opus-4-5-20251101': 'Claude Opus 4.5',
    'claude-opus-4-6-20260205': 'Claude Opus 4.6',
    'claude-opus-5': 'Claude Opus 5',
    'claude-opus-5-5': 'Claude Opus 5.5',
    'claude-haiku-4-5-20251001': 'Claude Haiku 4.5',
    'claude-haiku-5-5': 'Claude Haiku 5.5',
    'gemini-3.8-flash': 'Gemini 3.8 Flash',
    'gemini-3.7-flash': 'Gemini 3.7 Flash',
    'gemini-3.6-flash': 'Gemini 3.6 Flash',
    'gemini-3.1-pro': 'Gemini 3.1 Pro',
    'gemini-4-argon': 'Gemini 4 Argon',
    'deepseek-v4-pro': 'DeepSeek V4 Pro',
    'grok-4.6': 'Grok 4.6',
  };
  if (map[id]) return map[id];
  return id
    .replace(/-/g, ' ')
    .replace(/\b\w/g, l => l.toUpperCase())
    .replace(/Gpt/g, 'GPT')
    .replace(/Claude/g, 'Claude')
    .replace(/Gemini/g, 'Gemini')
    .replace(/Deepseek/g, 'DeepSeek');
}

function loadHubTargetModel() {
  if (process.argv[2]) return process.argv[2];
  if (process.env.CODEMIE_MODEL) return process.env.CODEMIE_MODEL;
  try {
    const stateFile = path.join(process.cwd(), 'selected_model.json');
    if (fs.existsSync(stateFile)) {
      const data = JSON.parse(fs.readFileSync(stateFile, 'utf8'));
      if (data.model) return data.model;
    }
  } catch {}
  try {
    const cfgPath = path.join(os.homedir(), '.codemie', 'codemie-cli.config.json');
    if (fs.existsSync(cfgPath)) {
      const cfg = JSON.parse(fs.readFileSync(cfgPath, 'utf8'));
      const active = cfg.activeProfile || 'airun-assistant-vscode';
      const model = cfg.profiles?.[active]?.model;
      if (model) return model;
    }
  } catch {}
  return 'gpt-6-luna';
}

try {
  console.log('[1/4] Asegurando compatibilidad dinámica en CodeMie Proxy...');
  try {
    patchClaudeProxy();
  } catch (err) {
    console.warn('Aviso al parchear proxy:', err.message);
  }

  console.log('[2/4] Conectando con CodeMie Proxy para Claude Desktop...');
  try {
    const out = execSync('codemie proxy connect --claude-desktop', { encoding: 'utf-8' });
    console.log(out.trim());
  } catch (err) {
    console.warn('Aviso al ejecutar codemie CLI:', err.message);
  }

  console.log('\n[3/4] Actualizando variables de entorno y estado local del Hub...');
  const home = os.homedir();
  const claudeDir = path.join(home, '.claude');
  if (!fs.existsSync(claudeDir)) fs.mkdirSync(claudeDir, { recursive: true });

  const targetModel = loadHubTargetModel();
  const displayName = formatModelName(targetModel);
  const hubLabel = `${displayName} (CodeMie Hub)`;

  const bridgeUrl = 'http://127.0.0.1:4001';
  const envContent = [
    '# CodeMie Bridge for Claude Desktop',
    `ANTHROPIC_BASE_URL=${bridgeUrl}`,
    'ANTHROPIC_API_KEY=codemie-proxy',
    `CLAUDE_BASE_URL=${bridgeUrl}`,
    `CLAUDE_TARGET_MODEL=${targetModel}`,
    `CODEMIE_MODEL=${targetModel}`,
    ''
  ].join('\r\n');
  fs.writeFileSync(path.join(claudeDir, '.env'), envContent, 'utf-8');
  fs.writeFileSync(path.join(process.cwd(), '.claude.env'), envContent, 'utf-8');

  // Guardar configuración persistente para el proxy
  const hubInfo = {
    targetModel,
    displayName,
    hubLabel,
    updatedAt: new Date().toISOString()
  };
  fs.writeFileSync(path.join(claudeDir, 'hub-model.json'), JSON.stringify(hubInfo, null, 2), 'utf-8');
  console.log(`✓ Modelo de CodeMie Hub establecido: ${targetModel} (${displayName})`);

  console.log(`\n[4/4] Configurando "${hubLabel}" en el desplegable de Claude Desktop...`);
  try {
    const localAppData = process.env.LOCALAPPDATA || path.join(home, 'AppData', 'Local');
    const libDir = path.join(localAppData, 'Claude-3p', 'configLibrary');
    const metaPath = path.join(libDir, '_meta.json');
    if (fs.existsSync(metaPath)) {
      const meta = JSON.parse(fs.readFileSync(metaPath, 'utf8'));
      if (meta.appliedId) {
        const cfgPath = path.join(libDir, `${meta.appliedId}.json`);
        if (fs.existsSync(cfgPath)) {
          const cfg = JSON.parse(fs.readFileSync(cfgPath, 'utf8'));
          cfg.inferenceGatewayBaseUrl = 'http://127.0.0.1:4001';
          
          const claudeModelsList = [
            {
              name: 'claude-sonnet-5-5',
              labelOverride: hubLabel,
              anthropicFamilyTier: targetModel.includes('opus') ? 'opus' : targetModel.includes('haiku') ? 'haiku' : 'sonnet',
              isFamilyDefault: true,
            },
            {
              name: 'claude-sonnet-4-5-20250929',
              labelOverride: 'Claude Sonnet 4.5 (CodeMie)',
              anthropicFamilyTier: 'sonnet',
              isFamilyDefault: false,
            },
            {
              name: 'claude-opus-5-5',
              labelOverride: 'Claude Opus 5.5 (CodeMie)',
              anthropicFamilyTier: 'opus',
              isFamilyDefault: true,
            },
            {
              name: 'claude-haiku-4-5-20251001',
              labelOverride: 'Claude Haiku 4.5 (CodeMie)',
              anthropicFamilyTier: 'haiku',
              isFamilyDefault: true,
            },
          ];

          // Deduplicar por nombre
          const uniqueModels = [];
          const seen = new Set();
          for (const m of claudeModelsList) {
            if (!seen.has(m.name)) {
              seen.add(m.name);
              uniqueModels.push(m);
            }
          }

          cfg.inferenceModels = JSON.stringify(uniqueModels);
          fs.writeFileSync(cfgPath, JSON.stringify(cfg, null, 2), 'utf8');
          console.log(`✓ Claude Desktop configurado con éxito: "${hubLabel}" como primera opción.`);
        }
      }
    }
  } catch (e) {
    console.warn('Aviso personalizando modelos de Claude Desktop:', e.message);
  }

  console.log('\n======================================================================');
  console.log('✨ Claude Desktop sincronizado con éxito con CodeMie Hub.');
  console.log(`   Opción elegida en desplegable: "${hubLabel}"`);
  console.log(`   Modelo subyacente ejecutado en proxy: ${targetModel}`);
  console.log('   (Reinicia Claude Desktop si ya lo tenías abierto para ver los cambios)');
  console.log('======================================================================\n');
} catch (err) {
  console.error('Error sincronizando Claude Desktop:', err.message);
  process.exit(1);
}
