import fs from 'fs';
import path from 'path';
import os from 'os';
import { execSync } from 'child_process';
import YAML from 'yaml';

function checkCli(cmd) {
  try {
    execSync(process.platform === 'win32' ? `where ${cmd}` : `which ${cmd}`, { stdio: 'ignore' });
    return true;
  } catch {
    return false;
  }
}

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
    'claude-sonnet-4-6': 'Claude Sonnet 4.6',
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
    .replace(/\b\w/g, (l) => l.toUpperCase())
    .replace(/Gpt/g, 'GPT')
    .replace(/Claude/g, 'Claude')
    .replace(/Gemini/g, 'Gemini')
    .replace(/Deepseek/g, 'DeepSeek');
}

function supportsReasoningEffort(modelId) {
  if (/^(gpt-4(\.1|o)?|gpt-3\.5|text-|whisper|dall-e|tts|.*image)/i.test(modelId)) {
    return false;
  }
  return true;
}

async function fetchProxyModels() {
  try {
    const res = await fetch('http://127.0.0.1:4001/v1/models', {
      headers: { Authorization: 'Bearer codemie-proxy' },
      signal: AbortSignal.timeout(2000),
    });
    if (res.ok) {
      const data = await res.json();
      return data.data || [];
    }
  } catch {}
  return null;
}

async function ensureProxyAndModels() {
  let models = await fetchProxyModels();
  if (models) {
    console.log(`✓ CodeMie Connect / Proxy activo en 127.0.0.1:4001 (${models.length} modelos detectados).`);
    return { baseUrl: 'http://127.0.0.1:4001/v1', apiKey: 'codemie-proxy', models };
  }

  if (checkCli('codemie')) {
    console.log('Iniciando servicio proxy local CodeMie (puerto 4001)...');
    try {
      execSync('codemie proxy start --port 4001', { stdio: 'ignore' });
    } catch {}

    for (let i = 0; i < 12; i++) {
      await new Promise((r) => setTimeout(r, 500));
      models = await fetchProxyModels();
      if (models) {
        console.log(`✓ Proxy local CodeMie activo en 127.0.0.1:4001 (${models.length} modelos listos).`);
        return { baseUrl: 'http://127.0.0.1:4001/v1', apiKey: 'codemie-proxy', models };
      }
    }
  }

  console.warn('⚠️ Proxy 4001 no respondió; usando catálogo estándar de CodeMie.');
  const defaultList = [
    'gpt-6-luna',
    'claude-sonnet-4-5-20250929',
    'claude-4-5-sonnet',
    'claude-sonnet-4-6',
    'claude-sonnet-5',
    'claude-sonnet-5-5',
    'claude-opus-4-6-20260205',
    'claude-opus-5',
    'claude-opus-5-5',
    'claude-haiku-4-5-20251001',
    'gpt-5-2025-08-07',
    'gpt-5-mini-2025-08-07',
    'gpt-4.1',
    'gpt-4.1-mini',
    'gemini-3.8-flash',
    'gemini-3.7-flash',
    'deepseek-v4-pro',
    'o3-mini',
    'o1',
  ];
  return {
    baseUrl: 'http://127.0.0.1:4001/v1',
    apiKey: 'codemie-proxy',
    models: defaultList.map((id) => ({ id })),
  };
}

function writeAtomic(filePath, content) {
  const dir = path.dirname(filePath);
  if (!fs.existsSync(dir)) {
    fs.mkdirSync(dir, { recursive: true });
  }
  const tmpPath = `${filePath}.tmp-${process.pid}-${Date.now()}`;
  try {
    fs.writeFileSync(tmpPath, content, 'utf8');
    fs.renameSync(tmpPath, filePath);
  } catch {
    try {
      if (fs.existsSync(tmpPath)) fs.unlinkSync(tmpPath);
    } catch {}
    fs.writeFileSync(filePath, content, 'utf8');
  }
}

async function main() {
  console.log('======================================================================');
  console.log('    🔄 Sincronizador: DeepSeek Harness + CodeMie Hub');
  console.log('======================================================================\n');

  const homeDir = os.homedir();
  const dshDir = path.join(homeDir, '.dsh');
  const credsPath = path.join(dshDir, '.credentials.yaml');
  const patchPath = path.join(dshDir, 'profiles', 'desktop', 'cordis.patch.yml');

  const { baseUrl, apiKey, models } = await ensureProxyAndModels();

  const targetModel = process.argv[2] || process.env.CODEMIE_MODEL || 'gpt-6-luna';

  let chatModels = models
    .map((m) => (typeof m === 'object' && m ? m.id || m.name : m))
    .filter((id) => Boolean(id) && !/embedding/i.test(id));

  chatModels = Array.from(new Set(chatModels));
  if (!chatModels.includes(targetModel)) {
    chatModels.unshift(targetModel);
  }

  // 1. Actualizar ~/.dsh/.credentials.yaml conservando records y otras refs
  let credsDoc;
  if (fs.existsSync(credsPath)) {
    try {
      const raw = fs.readFileSync(credsPath, 'utf8');
      credsDoc = YAML.parseDocument(raw);
      if (!credsDoc || credsDoc.errors?.length) {
        credsDoc = new YAML.Document({ version: 1, refs: {}, records: {} });
      }
    } catch {
      credsDoc = new YAML.Document({ version: 1, refs: {}, records: {} });
    }
  } else {
    credsDoc = new YAML.Document({ version: 1, refs: {}, records: {} });
  }

  credsDoc.setIn(['version'], 1);
  credsDoc.setIn(['refs', 'CODEMIE_PROXY_API_KEY'], apiKey);
  writeAtomic(credsPath, credsDoc.toString());
  console.log(`✓ Credenciales de DeepSeek Harness actualizadas: ${credsPath}`);

  // 2. Actualizar ~/.dsh/profiles/desktop/cordis.patch.yml conservando entradas existentes
  let entries = [];
  if (fs.existsSync(patchPath)) {
    try {
      const raw = fs.readFileSync(patchPath, 'utf8');
      const parsed = YAML.parse(raw);
      if (Array.isArray(parsed)) {
        entries = parsed;
      }
    } catch (e) {
      console.warn(`Aviso leyendo ${patchPath}: ${e.message}`);
    }
  }

  // Preservar configuración existente de llm-pi-ai y otros proveedores
  const piAiIdx = entries.findIndex((e) => e && e.id === 'llm-pi-ai');
  const existingPiAi = piAiIdx >= 0 ? entries[piAiIdx] : {};
  const existingProviders =
    existingPiAi?.config?.providers && typeof existingPiAi.config.providers === 'object'
      ? { ...existingPiAi.config.providers }
      : {};

  existingProviders.codemie = {
    displayName: 'CodeMie Hub',
    api: 'openai-completions',
    baseURL: baseUrl,
    apiKeyEnv: 'CODEMIE_PROXY_API_KEY',
    streamIdleTimeoutMs: 300000,
    defaultContextWindow: 200000,
    defaultMaxTokens: 32768,
    models: chatModels.map((id) => ({
      id,
      name: formatModelName(id),
      reasoningEfforts: supportsReasoningEffort(id)
        ? {
            off: null,
            low: 'low',
            medium: 'medium',
            high: 'high',
          }
        : false,
    })),
  };

  const nextPiAiEntry = {
    id: 'llm-pi-ai',
    name: '@deepseek-ai/dsh-llm-pi-ai',
    config: {
      ...(existingPiAi?.config && typeof existingPiAi.config === 'object' ? existingPiAi.config : {}),
      providers: existingProviders,
    },
  };

  if (piAiIdx >= 0) {
    entries[piAiIdx] = nextPiAiEntry;
  } else {
    entries.unshift(nextPiAiEntry);
  }

  // Upsert agent-default-model
  const defaultIdx = entries.findIndex((e) => e && e.id === 'agent-default-model');
  const existingDefault = defaultIdx >= 0 ? entries[defaultIdx] : {};
  const allowedEfforts = ['off', 'low', 'medium', 'high'];
  const rawEffort = existingDefault?.config?.reasoningEffort || 'high';
  const clampedEffort = allowedEfforts.includes(rawEffort) ? rawEffort : 'high';

  const defaultConfig = {
    provider: 'codemie',
    model: targetModel,
  };
  if (supportsReasoningEffort(targetModel)) {
    defaultConfig.reasoningEffort = clampedEffort;
  }

  const nextDefaultEntry = {
    id: 'agent-default-model',
    name: '@deepseek-ai/dsh-agent-default-model',
    config: defaultConfig,
  };

  if (defaultIdx >= 0) {
    entries[defaultIdx] = nextDefaultEntry;
  } else {
    entries.unshift(nextDefaultEntry);
  }

  const headerComment = [
    '# Your patch layer for this dsh profile, applied after every bundle layer:',
    '# a top-level YAML array of loader patch entries (id-targeted config',
    '# overrides, disables, and insert lists; `!!js` expressions allowed).',
    '',
  ].join('\n');

  const yamlOut = headerComment + YAML.stringify(entries, { lineWidth: 0 });
  writeAtomic(patchPath, yamlOut);
  console.log(`✓ Perfil DeepSeek Harness configurado: ${patchPath}`);

  console.log('\n======================================================================');
  console.log('✨ DeepSeek Harness sincronizado con éxito con CodeMie Hub.');
  console.log(`   Endpoint: ${baseUrl}`);
  console.log(`   Proveedor: codemie (CodeMie Hub)`);
  console.log(`   Modelo predeterminado: ${targetModel}`);
  console.log(`   Total modelos vinculados: ${chatModels.length}`);
  console.log('======================================================================\n');
}

main().catch((err) => {
  console.error('Error sincronizando DeepSeek Harness:', err);
  process.exit(1);
});
