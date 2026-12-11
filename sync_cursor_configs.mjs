import fs from 'fs';
import path from 'path';
import os from 'os';

console.log('======================================================================');
console.log('    Sincronizador: Grok Build (ex-Cursor) + CodeMie');
console.log('======================================================================\n');

const home = os.homedir();
const appData = process.env.APPDATA || path.join(home, 'AppData', 'Roaming');
const cursorUserDir = path.join(appData, 'Cursor', 'User');
const cursorSettingsFile = path.join(cursorUserDir, 'settings.json');
const targetProxyUrl = 'http://127.0.0.1:4001/v1';

// Modelo objetivo recibido por argumento o entorno
const targetModel = process.argv[2] || process.env.CODEMIE_MODEL || 'gpt-6-luna';

try {
  if (!fs.existsSync(cursorUserDir)) {
    fs.mkdirSync(cursorUserDir, { recursive: true });
    console.log('✓ Creado directorio de configuración de Cursor:', cursorUserDir);
  }

  let settings = {};
  if (fs.existsSync(cursorSettingsFile)) {
    try {
      const raw = fs.readFileSync(cursorSettingsFile, 'utf-8');
      settings = JSON.parse(raw);
    } catch {
      settings = {};
    }
  }

  // AI Run global settings
  settings['airun.globalSettings'] = {
    encryptionKey: settings['airun.globalSettings']?.encryptionKey || 'f72b4a87-ab7c-4f9f-bf9d-f5e3ff030d86',
    alwaysTrustCodeMieSSL: false,
    codeMieUrl: 'https://codemie.lab.epam.com',
    claudeCodeUseCustomConfig: false,
    ...settings['airun.globalSettings'],
  };

  // Cursor custom OpenAI base URL and key override (Conexión directa al Proxy CodeMie 4001)
  settings['cursor.models.openaiBaseUrl'] = targetProxyUrl;
  settings['cursor.models.overrideOpenAIBaseUrl'] = true;
  settings['cursor.general.openAIKey'] = 'codemie-proxy';
  settings['cursor.chat.defaultModel'] = targetModel;
  settings['cursor.models.enableCustomModels'] = true;
  settings['cursor.models.useCustomModels'] = true;

  // Lista de modelos disponibles con el modelo activo en primer lugar
  const defaultModels = [
    targetModel,
    'gpt-6-luna',
    'claude-4-5-sonnet',
    'claude-sonnet-4-5-20250929',
    'claude-sonnet-5-5',
    'claude-opus-4-6-20260205',
    'claude-opus-5-5',
    'claude-haiku-4-5-20251001',
    'gpt-5-2025-08-07',
    'gpt-5.6-luna-2026-07-09',
    'gemini-3.8-flash',
    'gemini-3.1-pro',
    'deepseek-v4-pro',
    'o3-mini',
    'o1'
  ];
  settings['cursor.models.customModels'] = Array.from(new Set(defaultModels));
  settings['cursor.general.customModels'] = settings['cursor.models.customModels'];

  fs.writeFileSync(cursorSettingsFile, JSON.stringify(settings, null, 4), 'utf-8');
  console.log('✓ Configurado ajustes globales de Cursor:', cursorSettingsFile);
  console.log(`✓ Modelo predeterminado asignado: ${targetModel}`);

  // Configurar ~/.cursor/.env
  const cursorHome = path.join(home, '.cursor');
  if (!fs.existsSync(cursorHome)) {
    fs.mkdirSync(cursorHome, { recursive: true });
  }
  const cursorEnv = path.join(cursorHome, '.env');
  fs.writeFileSync(cursorEnv, `OPENAI_API_BASE=${targetProxyUrl}\nOPENAI_API_KEY=codemie-proxy\nCURSOR_DEFAULT_MODEL=${targetModel}\n`, 'utf-8');
  console.log('✓ Archivo de entorno de Cursor:', cursorEnv);

  // Actualizar base de datos reactiva de Cursor (state.vscdb)
  const dbPath = path.join(cursorUserDir, 'globalStorage', 'state.vscdb');
  if (fs.existsSync(dbPath)) {
    try {
      const { spawnSync } = await import('child_process');
      const pyCode = `
import sqlite3
import json

p = r"${dbPath}"
con = sqlite3.connect(p)
cur = con.cursor()
new_config = json.dumps({'selectedModels': [{'modelId': '${targetModel}', 'parameters': []}]})
cur.execute('UPDATE ItemTable SET value = ? WHERE key = ?', (new_config, 'cursor/applicationOpenModelAppliedConfig'))
row = cur.execute('SELECT value FROM ItemTable WHERE key = ?', ('src.vs.platform.reactivestorage.browser.reactiveStorageServiceImpl.persistentStorage.applicationUser',)).fetchone()
if row:
    d = json.loads(row[0])
    d['openAIBaseUrl'] = '${targetProxyUrl}'
    d['useOpenAIKey'] = True
    ai = d.setdefault('aiSettings', {})
    uam = ai.setdefault('userAddedModels', [])
    if '${targetModel}' not in uam:
        uam.append('${targetModel}')
    moe = ai.setdefault('modelOverrideEnabled', [])
    if '${targetModel}' not in moe:
        moe.append('${targetModel}')
    if 'featureModelConfigs' in d:
        for feat in ['composer', 'cmdK', 'backgroundComposer']:
            if feat in d['featureModelConfigs']:
                d['featureModelConfigs'][feat]['defaultModel'] = '${targetModel}'
    cur.execute('UPDATE ItemTable SET value = ? WHERE key = ?', (json.dumps(d), 'src.vs.platform.reactivestorage.browser.reactiveStorageServiceImpl.persistentStorage.applicationUser'))
con.commit()
con.close()
`;
      const res = spawnSync('python', ['-'], { input: pyCode, encoding: 'utf-8', windowsHide: true });
      if (res.status === 0) {
        console.log('✓ Base de datos interna de Cursor (state.vscdb) actualizada con éxito');
      }
    } catch (e) {
      // Ignorar si python o el db está ocupado
    }
  }

  // Actualizar también ~/.grok/config.toml si Grok Build CLI está presente o ya existe .grok
  const grokDir = path.join(home, '.grok');
  const grokToml = path.join(grokDir, 'config.toml');
  const hasGrokBin = fs.existsSync(path.join(grokDir, 'bin')) || fs.existsSync(grokToml);
  if (hasGrokBin) {
    let tomlRaw = fs.existsSync(grokToml) ? fs.readFileSync(grokToml, 'utf-8') : '';
    const keptLines = [];
    let curSection = '';
    for (const line of tomlRaw.split(/\r?\n/)) {
      const secMatch = line.match(/^\s*\[([^\]]+)\]\s*$/);
      if (secMatch) {
        curSection = secMatch[1].trim().toLowerCase();
        if (curSection === 'models' || curSection === 'model.codemie') continue;
        keptLines.push(line);
        continue;
      }
      if (curSection === 'models' || curSection === 'model.codemie') continue;
      if (!curSection && /^(?:model|base_url|api_key)\s*=/.test(line.trim())) continue;
      keptLines.push(line);
    }
    const restToml = keptLines.join('\n').trim();

    const codemieSections = [
      '[models]',
      'default = "codemie"',
      '',
      '[model.codemie]',
      `model = "${targetModel}"`,
      `base_url = "${targetProxyUrl}"`,
      'api_key = "codemie-proxy"',
      'name = "CodeMie Proxy"',
    ].join('\n');

    const finalToml = restToml ? `${codemieSections}\n\n${restToml}\n` : `${codemieSections}\n`;
    fs.writeFileSync(grokToml, finalToml, 'utf-8');
    console.log('✓ Configurado Grok Build CLI TOML ([models] + [model.codemie]):', grokToml);
  } else {
    console.log('ℹ Nota Cursor Desktop: su chat nativo enruta por nube (api2.cursor.sh); para 127.0.0.1:4001 usa Grok Build CLI (~/.grok) o Continue.dev/Cline dentro del editor.');
  }

  console.log('\n======================================================================');
  console.log('✨ Grok Build (ex-Cursor) sincronizado con éxito.');
  console.log('   Endpoint OpenAI compatible:', targetProxyUrl);
  console.log('   Modelo activo:', targetModel);
  console.log('======================================================================\n');
} catch (err) {
  console.error('Error sincronizando Grok Build (ex-Cursor):', err.message);
  process.exit(1);
}
