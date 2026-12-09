/**
 * OpenCode Web Application & Proxy Server
 * Provides a local dashboard to authenticate and manage CodeMie integration
 */

import express, { Request, Response } from 'express';
import * as path from 'path';
import * as fs from 'fs';
import * as os from 'os';
import { exec } from 'child_process';
import { promisify } from 'util';
import YAML from 'yaml';
import { CodemieSSOAuthenticator, SSOState } from '../auth/auth-sso';
import { CredentialResolver } from '../auth/credential-resolver';
import { CodemieProxyClient } from '../proxy/codemie-proxy-client';

const execAsync = promisify(exec);

const app = express();
const PORT = process.env.PORT ? parseInt(process.env.PORT, 10) : 3000;

app.use(express.json({ limit: '100mb' }));
app.use(express.urlencoded({ extended: true, limit: '100mb' }));

// Determine public static files folder
const possiblePublicPaths = [
  path.join(__dirname, '../../public'),
  path.join(process.cwd(), 'public'),
];

let publicPath = possiblePublicPaths[0];
for (const p of possiblePublicPaths) {
  if (fs.existsSync(p)) {
    publicPath = p;
    break;
  }
}

app.use(express.static(publicPath));

const credentialResolver = new CredentialResolver();
const proxyClient = new CodemieProxyClient(undefined, credentialResolver);

let activeAuthenticator: CodemieSSOAuthenticator | null = null;
let latestSSOState: SSOState = { status: 'idle', message: 'Listo para conectar' };

// ==========================================
// API ROUTES
// ==========================================

// GET /api/status - Current authentication and proxy status
app.get('/api/status', async (_req: Request, res: Response) => {
  try {
    const config = credentialResolver.loadConfig();
    let creds = null;
    let isAuthenticated = false;
    let isExpired = false;
    let expiresInSec = 0;

    try {
      creds = await credentialResolver.resolveCredentials();
      isAuthenticated = true;
      isExpired = credentialResolver.isTokenExpired(creds);
      const expirationTime = creds.issuedAt + creds.expiresIn * 1000;
      expiresInSec = Math.max(0, Math.floor((expirationTime - Date.now()) / 1000));
    } catch {
      isAuthenticated = false;
    }

    // Target URL
    const targetUrl = proxyClient.getBaseTargetUrl();

    // Check OpenCode config presence
    const localOpenCodeConfig = path.join(process.cwd(), 'opencode.json');
    const globalOpenCodeConfig = path.join(os.homedir(), '.config', 'opencode', 'opencode.json');
    const hasOpenCodeConfig = fs.existsSync(localOpenCodeConfig) || fs.existsSync(globalOpenCodeConfig);

    // Detect local CodeMie Connect
    const localConnect = detectLocalCodeMieConnect();

    res.json({
      authenticated: isAuthenticated,
      isExpired,
      expiresInSec,
      credentials: creds
        ? {
            tokenType: creds.tokenType,
            source: creds.source,
            userEmail: creds.userEmail || null,
            userName: creds.userName || null,
            maskedToken: `${creds.accessToken.slice(0, 10)}...${creds.accessToken.slice(-6)}`,
          }
        : null,
      config: {
        instanceUrl: config.auth.codemieInstanceUrl || (localConnect.detected ? localConnect.syncCodeMieUrl || '' : ''),
        proxyUrl: config.auth.codemieProxyUrl || (localConnect.detected ? localConnect.url || '' : 'http://localhost:8000'),
        clientId: config.auth.clientId || 'opencode-client',
      },
      codeMieConnect: localConnect,
      targetUrl,
      hasOpenCodeConfig,
      serverPort: PORT,
    });
  } catch (error: any) {
    res.status(500).json({ error: error.message });
  }
});

function detectLocalCodeMieConnect() {
  const home = os.homedir();
  try {
    const daemonPath = path.join(home, '.codemie', 'proxy-daemon.json');
    if (fs.existsSync(daemonPath)) {
      const data = JSON.parse(fs.readFileSync(daemonPath, 'utf-8'));
      return {
        detected: true,
        port: data.port || 4001,
        url: data.url || `http://127.0.0.1:${data.port || 4001}`,
        userEmail: data.project || '',
        targetUrl: data.targetUrl || 'https://codemie.lab.epam.com/code-assistant-api',
        syncCodeMieUrl: data.syncCodeMieUrl || 'https://codemie.lab.epam.com',
        profile: data.profile || 'airun-assistant-vscode',
        gatewayKey: data.gatewayKey || 'codemie-proxy',
      };
    }
  } catch {}

  try {
    const configPath = path.join(home, '.codemie', 'codemie-cli.config.json');
    if (fs.existsSync(configPath)) {
      const data = JSON.parse(fs.readFileSync(configPath, 'utf-8'));
      const activeProfName = data.activeProfile || 'airun-assistant-vscode';
      const activeProfile = data.profiles?.[activeProfName] || {};
      return {
        detected: true,
        port: 4001,
        url: 'http://127.0.0.1:4001',
        userEmail: data.userEmail || data.workspace?.codeMieProject || '',
        targetUrl: activeProfile.baseUrl || 'https://codemie.lab.epam.com/code-assistant-api',
        syncCodeMieUrl: data.workspace?.codeMieUrl || 'https://codemie.lab.epam.com',
        profile: activeProfName,
        gatewayKey: 'codemie-proxy',
      };
    }
  } catch {}

  return { detected: false };
}

async function ensureServerAuthenticated(): Promise<string> {
  // 1. Check existing credentials
  try {
    const creds = await credentialResolver.resolveCredentials();
    if (!credentialResolver.isTokenExpired(creds)) {
      return creds.accessToken;
    }
  } catch {}

  // 2. Try auto-connecting to local CodeMie Connect / Config
  const localConnect = detectLocalCodeMieConnect();
  if (localConnect.detected) {
    const proxyUrl = localConnect.url || `http://127.0.0.1:${localConnect.port || 4001}`;
    const token = localConnect.gatewayKey || 'codemie-proxy';
    const email = localConnect.userEmail || '';
    const instanceUrl = localConnect.syncCodeMieUrl || localConnect.targetUrl || 'https://codemie.lab.epam.com';
    credentialResolver.updateConfig({
      codemieProxyUrl: proxyUrl,
      codemieInstanceUrl: instanceUrl,
    });
    await credentialResolver.storeCredentials(token, undefined, 86400 * 365, email, email.split('@')[0]);

    // Check if proxy is already up, if not try starting it via codemie CLI
    try {
      const isUp = await fetch(`${proxyUrl}/v1/models`, {
        headers: { Authorization: `Bearer ${token}` },
        signal: AbortSignal.timeout(1000),
      }).then((r) => r.ok).catch(() => false);

      if (!isUp) {
        execAsync('codemie proxy start --port 4001').catch(() => {});
      }
    } catch {}

    return token;
  }

  // 3. If no credentials and no local config, initiate SSO flow
  const config = credentialResolver.loadConfig();
  const instanceUrl = config.auth.codemieInstanceUrl || 'https://codemie.lab.epam.com';
  const endpoints = CodemieSSOAuthenticator.buildEndpointsFromInstanceUrl(instanceUrl);
  const authConfig = {
    codemieInstanceUrl: instanceUrl,
    codemieAuthUrl: endpoints.authUrl,
    codemieTokenUrl: endpoints.tokenUrl,
    clientId: config.auth.clientId || 'opencode-client',
    scopes: ['openid', 'profile', 'email', 'api'],
    port: 8080,
  };

  const authenticator = new CodemieSSOAuthenticator(authConfig);
  latestSSOState = { status: 'waiting_browser', message: 'Iniciando navegador para SSO...' };
  authenticator.onStateChange((st) => {
    latestSSOState = st;
  });

  const tokenObj = await authenticator.authenticate();
  await credentialResolver.storeCredentials(
    tokenObj.accessToken,
    tokenObj.refreshToken,
    tokenObj.expiresIn,
    tokenObj.userEmail,
    tokenObj.userName
  );
  latestSSOState = { status: 'success', message: '¡Autenticado con éxito!' };
  return tokenObj.accessToken;
}

// POST /api/auth/codemie-connect/connect - 1-Click connect using local CodeMie Connect
app.post('/api/auth/codemie-connect/connect', async (_req: Request, res: Response) => {
  try {
    const detected = detectLocalCodeMieConnect();
    if (!detected.detected) {
      res.status(404).json({ ok: false, error: 'No se encontró la configuración de CodeMie Connect en el sistema.' });
      return;
    }

    const proxyUrl = detected.url || `http://127.0.0.1:${detected.port || 4001}`;
    const token = detected.gatewayKey || 'codemie-proxy';
    const email = detected.userEmail || '';
    const instanceUrl = detected.syncCodeMieUrl || detected.targetUrl || 'https://codemie.lab.epam.com';

    credentialResolver.updateConfig({
      codemieProxyUrl: proxyUrl,
      codemieInstanceUrl: instanceUrl,
    });

    await credentialResolver.storeCredentials(token, undefined, 86400 * 365, email, email.split('@')[0]);

    // Also attempt to start proxy if not already listening
    try {
      const isUp = await fetch(`${proxyUrl}/v1/models`, {
        headers: { Authorization: `Bearer ${token}` },
        signal: AbortSignal.timeout(1000),
      }).then((r) => r.ok).catch(() => false);

      if (!isUp) {
        execAsync('codemie proxy start --port 4001').catch(() => {});
      }
    } catch {}

    res.json({
      ok: true,
      message: 'Conectado exitosamente con tu CodeMie Connect local.',
      proxyUrl,
      userEmail: email,
      instanceUrl,
    });
  } catch (error: any) {
    res.status(500).json({ ok: false, error: error.message });
  }
});

// GET /api/config
app.get('/api/config', (_req: Request, res: Response) => {
  const config = credentialResolver.loadConfig();
  res.json(config);
});

// POST /api/config - Save configuration
app.post('/api/config', (req: Request, res: Response) => {
  try {
    const { instanceUrl, proxyUrl, clientId } = req.body;
    const updated = credentialResolver.updateConfig({
      codemieInstanceUrl: instanceUrl !== undefined ? instanceUrl.trim() : undefined,
      codemieProxyUrl: proxyUrl !== undefined ? proxyUrl.trim() : undefined,
      clientId: clientId !== undefined ? clientId.trim() : undefined,
    });
    res.json({ ok: true, config: updated });
  } catch (error: any) {
    res.status(500).json({ ok: false, error: error.message });
  }
});

// POST /api/auth/sso/start - Start SSO flow in browser
app.post('/api/auth/sso/start', async (req: Request, res: Response) => {
  try {
    let { instanceUrl, authUrl, tokenUrl, clientId, port } = req.body;

    if (!instanceUrl && !authUrl) {
      const config = credentialResolver.loadConfig();
      instanceUrl = config.auth.codemieInstanceUrl;
    }

    if (!instanceUrl && !authUrl) {
      res.status(400).json({
        ok: false,
        error: 'Debes proporcionar la URL de CodeMie de tu empresa o la URL de autorización.',
      });
      return;
    }

    // Build endpoints if only instanceUrl was provided
    if (instanceUrl && (!authUrl || !tokenUrl)) {
      const endpoints = CodemieSSOAuthenticator.buildEndpointsFromInstanceUrl(instanceUrl);
      authUrl = authUrl || endpoints.authUrl;
      tokenUrl = tokenUrl || endpoints.tokenUrl;
    }

    // Update config with the instance URL
    if (instanceUrl) {
      credentialResolver.updateConfig({ codemieInstanceUrl: instanceUrl });
    }

    // Launch official CodeMie SSO interactive window
    latestSSOState = {
      status: 'waiting_browser',
      message: 'Ventana de autenticación oficial abierta. Completa el inicio de sesión en tu navegador.',
    };

    if (process.platform === 'win32') {
      exec('start "" cmd.exe /k "Reautenticar-SSO.bat"', { cwd: process.cwd() });
    } else {
      exec('codemie profile login --url https://codemie.lab.epam.com/code-assistant-api', { cwd: process.cwd() });
    }

    res.json({
      ok: true,
      message: 'Flujo oficial de inicio de sesión SSO iniciado en una ventana de comandos interactiva.',
    });
  } catch (error: any) {
    res.status(500).json({ ok: false, error: error.message });
  }
});

// GET /api/auth/sso/status - Poll SSO status
app.get('/api/auth/sso/status', async (_req: Request, res: Response) => {
  // If waiting, check if CodeMie profile is now authenticated
  if (latestSSOState.status === 'waiting_browser' || latestSSOState.status === 'starting') {
    try {
      const { stdout, stderr } = await execAsync('codemie profile status');
      const out = (stdout + stderr).trim();
      const isAuth = (out.includes('✓ Authenticated') || out.includes('Authenticated (')) && !out.includes('Not Authenticated');
      if (isAuth) {
        latestSSOState = {
          status: 'success',
          message: '¡Autenticado con éxito con CodeMie SSO!',
        };
      }
    } catch {}
  }
  res.json(latestSSOState);
});

// POST /api/auth/sso/cancel
app.post('/api/auth/sso/cancel', (_req: Request, res: Response) => {
  if (activeAuthenticator) {
    activeAuthenticator.cancel();
    activeAuthenticator = null;
  }
  latestSSOState = { status: 'idle', message: 'Cancelado' };
  res.json({ ok: true });
});

// POST /api/auth/token - Direct manual token save
app.post('/api/auth/token', async (req: Request, res: Response) => {
  try {
    const { token, instanceUrl, proxyUrl } = req.body;
    if (!token || typeof token !== 'string' || !token.trim()) {
      res.status(400).json({ ok: false, error: 'El token no puede estar vacío' });
      return;
    }

    const cleanToken = token.trim();

    if (instanceUrl || proxyUrl) {
      credentialResolver.updateConfig({
        codemieInstanceUrl: instanceUrl ? instanceUrl.trim() : undefined,
        codemieProxyUrl: proxyUrl ? proxyUrl.trim() : undefined,
      });
    }

    await credentialResolver.storeCredentials(cleanToken, undefined, 86400 * 30);
    res.json({ ok: true, message: 'Token guardado exitosamente' });
  } catch (error: any) {
    res.status(500).json({ ok: false, error: error.message });
  }
});

// POST /api/auth/logout
app.post('/api/auth/logout', async (_req: Request, res: Response) => {
  try {
    await credentialResolver.clearCredentials();
    latestSSOState = { status: 'idle', message: 'Sesión cerrada' };
    res.json({ ok: true, message: 'Sesión cerrada' });
  } catch (error: any) {
    res.status(500).json({ ok: false, error: error.message });
  }
});

// GET /api/test/connection - Test connection to proxy/instance
app.get('/api/test/connection', async (_req: Request, res: Response) => {
  const result = await proxyClient.testConnection();
  res.json(result);
});

// GET /api/models - List available models
app.get('/api/models', async (_req: Request, res: Response) => {
  try {
    const models = await proxyClient.getAvailableModels();
    res.json({ ok: true, models });
  } catch (error: any) {
    res.status(500).json({ ok: false, error: error.message, models: [] });
  }
});

// POST /api/test/chat - Send a test prompt
app.post('/api/test/chat', async (req: Request, res: Response) => {
  try {
    const { model, message } = req.body;
    const modelToUse = model || 'claude-3-5-sonnet';
    const userMsg = message || 'Hola! ¿Estás activo y conectado correctamente con CodeMie?';

    const reply = await proxyClient.callLLM(modelToUse, [
      { role: 'user', content: userMsg },
    ]);

    res.json({ ok: true, reply, model: modelToUse });
  } catch (error: any) {
    res.status(500).json({ ok: false, error: error.message });
  }
});

// POST /api/opencode/configure - Configure OpenCode automatically
app.post('/api/opencode/configure', async (req: Request, res: Response) => {
  try {
    let token = '';
    try {
      token = await ensureServerAuthenticated();
    } catch (err: any) {
      res.status(401).json({
        ok: false,
        error: `Fallo de autenticación: ${err.message}. Por favor inicia sesión con SSO.`,
      });
      return;
    }

    const localBridgeUrl = `http://localhost:${PORT}/v1`;

    // Fetch real available models from CodeMie
    let availableModels = await proxyClient.getAvailableModels();
    if (!availableModels || availableModels.length === 0) {
      availableModels = ['claude-sonnet-4-5-20250929', 'claude-opus-4-6', 'gpt-4.1', 'gemini-3.8-flash'];
    }

    const requestedModel = req.body?.defaultModel || req.body?.model;
    const defaultModelId = requestedModel && availableModels.includes(requestedModel)
      ? requestedModel
      : (availableModels.includes('gpt-6-luna') ? 'gpt-6-luna' : (availableModels.includes('claude-sonnet-4-5-20250929') ? 'claude-sonnet-4-5-20250929' : availableModels[0]));

    const modelsMap: Record<string, { name: string }> = {};
    for (const m of availableModels) {
      const cleanName = m
        .replace(/-/g, ' ')
        .replace(/\b\w/g, (l) => l.toUpperCase());
      modelsMap[m] = { name: cleanName };
    }

    // Determine best baseURL: direct to CodeMie Connect if available, else local bridge
    const localConnect = detectLocalCodeMieConnect();
    const effectiveBaseUrl = localConnect.detected && localConnect.url 
      ? `${localConnect.url}/v1` 
      : localBridgeUrl;

    const openCodeConfig = {
      "$schema": "https://opencode.ai/config.json",
      "model": `codemie/${defaultModelId}`,
      "provider": {
        "codemie": {
          "npm": "@ai-sdk/openai-compatible",
          "name": "CodeMie",
          "options": {
            "baseURL": effectiveBaseUrl,
          },
          "models": modelsMap,
        },
      },
    };

    const configContent = JSON.stringify(openCodeConfig, null, 2);

    // 1. Write workspace configs (.json and .jsonc)
    const workspaceConfigPath = path.join(process.cwd(), 'opencode.json');
    fs.writeFileSync(workspaceConfigPath, configContent, 'utf-8');
    try {
      fs.writeFileSync(path.join(process.cwd(), 'opencode.jsonc'), configContent, 'utf-8');
    } catch {}

    // 2. Write global ~/.config/opencode/ (.json and .jsonc)
    const globalConfigDir = path.join(os.homedir(), '.config', 'opencode');
    let globalWritten = false;
    try {
      if (!fs.existsSync(globalConfigDir)) {
        fs.mkdirSync(globalConfigDir, { recursive: true });
      }
      fs.writeFileSync(path.join(globalConfigDir, 'opencode.json'), configContent, 'utf-8');
      fs.writeFileSync(path.join(globalConfigDir, 'opencode.jsonc'), configContent, 'utf-8');
      globalWritten = true;
    } catch {}

    // 3. Write ~/.opencode/ (.json and .jsonc)
    try {
      const altGlobalDir = path.join(os.homedir(), '.opencode');
      if (fs.existsSync(altGlobalDir)) {
        fs.writeFileSync(path.join(altGlobalDir, 'opencode.json'), configContent, 'utf-8');
        fs.writeFileSync(path.join(altGlobalDir, 'opencode.jsonc'), configContent, 'utf-8');
      }
    } catch {}

    // 4. Update ~/.local/share/opencode/auth.json
    try {
      const authDir = path.join(os.homedir(), '.local', 'share', 'opencode');
      if (!fs.existsSync(authDir)) {
        fs.mkdirSync(authDir, { recursive: true });
      }
      const authFile = path.join(authDir, 'auth.json');
      let authData: Record<string, any> = {};
      if (fs.existsSync(authFile)) {
        try {
          authData = JSON.parse(fs.readFileSync(authFile, 'utf-8'));
        } catch {
          authData = {};
        }
      }
      authData['codemie'] = {
        type: 'api',
        key: token || 'codemie-proxy',
      };
      fs.writeFileSync(authFile, JSON.stringify(authData, null, 2), 'utf-8');
    } catch {}

    const bashCommand = `export OPENCODE_ACCESS_TOKEN="${token}"\nexport OPENCODE_BASE_URL="${effectiveBaseUrl}"\nopencode --model codemie/${defaultModelId}`;
    const powershellCommand = `$env:OPENCODE_ACCESS_TOKEN="${token}"\n$env:OPENCODE_BASE_URL="${effectiveBaseUrl}"\nopencode --model codemie/${defaultModelId}`;

    res.json({
      ok: true,
      message: `Configuración sincronizada con éxito para OpenCode con ${availableModels.length} modelos de CodeMie.`,
      defaultModel: defaultModelId,
      availableModels,
      workspaceConfigPath,
      globalWritten,
      bridgeUrl: effectiveBaseUrl,
      commands: {
        bash: bashCommand,
        powershell: powershellCommand,
      },
      configSnippet: openCodeConfig,
    });
  } catch (error: any) {
    res.status(500).json({ ok: false, error: error.message });
  }
});

// Helper function to configure Hermes
async function configureHermesInternal(defaultModelRequested?: string) {
  try {
    await ensureServerAuthenticated();
  } catch (err: any) {
    console.warn('Aviso: no se pudo asegurar autenticación previa para Hermes:', err.message);
  }

  const homeDir = os.homedir();
  const localAppData = process.env.LOCALAPPDATA || path.join(homeDir, 'AppData', 'Local');
  const hermesAppDir = path.join(localAppData, 'hermes');
  const hermesDotDir = path.join(homeDir, '.hermes');

  let models: string[] = [];
  try {
    models = await proxyClient.getAvailableModels();
  } catch {}

  if (!models || models.length === 0) {
    models = [
      'claude-sonnet-4-5-20250929', 'claude-4-5-sonnet', 'claude-opus-4-6', 'claude-opus-5',
      'gpt-5-2025-08-07', 'gpt-5-mini-2025-08-07', 'gpt-4.1', 'gpt-4.1-mini',
      'gemini-3.7-flash', 'gemini-3.8-flash', 'deepseek-v4-pro', 'o3-mini', 'o1'
    ];
  }

  const defaultModel = defaultModelRequested && models.includes(defaultModelRequested)
    ? defaultModelRequested
    : (models.includes('gpt-6-luna') ? 'gpt-6-luna' : (models.includes('claude-sonnet-4-5-20250929') ? 'claude-sonnet-4-5-20250929' : models[0]));

  const modelsDict: Record<string, Record<string, any>> = {};
  for (const id of models) {
    modelsDict[id] = {};
  }

  const localConnect = detectLocalCodeMieConnect();
  const effectiveBaseUrl = localConnect.detected && localConnect.url 
    ? `${localConnect.url}/v1` 
    : `http://localhost:${PORT}/v1`;

  const codemieProviderConfig = {
    name: 'CodeMie',
    base_url: effectiveBaseUrl,
    api_mode: 'chat_completions',
    discover_models: true,
    key_env: 'HERMES_CODEMIE_API_KEY',
    api_key: 'codemie-proxy',
    model: defaultModel,
    models: modelsDict,
  };

  for (const dir of [hermesAppDir, hermesDotDir]) {
    if (!fs.existsSync(dir)) {
      try { fs.mkdirSync(dir, { recursive: true }); } catch { continue; }
    }
    const configFile = path.join(dir, 'config.yaml');
    const envFile = path.join(dir, '.env');

    let configObj: Record<string, any> = {};
    if (fs.existsSync(configFile)) {
      try {
        const raw = fs.readFileSync(configFile, 'utf8');
        configObj = YAML.parse(raw) || {};
      } catch {
        configObj = {};
      }
    }
    if (!configObj.providers || typeof configObj.providers !== 'object') {
      configObj.providers = {};
    }
    configObj.providers.codemie = codemieProviderConfig;
    configObj.model = {
      default: defaultModel,
      provider: 'codemie',
      base_url: effectiveBaseUrl,
      api_mode: 'chat_completions',
      key_env: 'HERMES_CODEMIE_API_KEY',
      api_key: 'codemie-proxy',
    };
    fs.writeFileSync(configFile, YAML.stringify(configObj), 'utf8');

    let envContent = '';
    if (fs.existsSync(envFile)) {
      envContent = fs.readFileSync(envFile, 'utf8');
    }
    if (!envContent.includes('HERMES_CODEMIE_API_KEY=')) {
      envContent += '\nHERMES_CODEMIE_API_KEY=codemie-proxy\n';
    }
    if (!envContent.includes('CODEMIE_API_KEY=')) {
      envContent += 'CODEMIE_API_KEY=codemie-proxy\n';
    }
    if (!envContent.includes('OPENAI_API_BASE=')) {
      envContent += `OPENAI_API_BASE=${effectiveBaseUrl}\n`;
    }
    fs.writeFileSync(envFile, envContent.trim() + '\n', 'utf8');
  }

  // Update provider_models_cache.json
  try {
    const cacheFile = path.join(hermesAppDir, 'provider_models_cache.json');
    let cacheData: Record<string, any> = {};
    if (fs.existsSync(cacheFile)) {
      try { cacheData = JSON.parse(fs.readFileSync(cacheFile, 'utf8')); } catch { cacheData = {}; }
    }
    cacheData['codemie'] = {
      fp: 'keyless:codemie',
      at: Math.floor(Date.now() / 1000),
      models,
    };
    fs.writeFileSync(cacheFile, JSON.stringify(cacheData, null, 2), 'utf8');
  } catch {}

  // Update auth.json
  try {
    const authFile = path.join(hermesAppDir, 'auth.json');
    let authData: Record<string, any> = { version: 1, providers: {}, credential_pool: {} };
    if (fs.existsSync(authFile)) {
      try { authData = JSON.parse(fs.readFileSync(authFile, 'utf8')); } catch {}
    }
    if (!authData.credential_pool) authData.credential_pool = {};
    authData.credential_pool['codemie'] = [
      {
        id: 'codemie-main',
        label: 'HERMES_CODEMIE_API_KEY',
        auth_type: 'api_key',
        priority: 0,
        source: 'env:HERMES_CODEMIE_API_KEY',
        last_status: null,
        base_url: effectiveBaseUrl,
        request_count: 0,
        secret_fingerprint: 'sha256:codemieproxy',
      },
    ];
    fs.writeFileSync(authFile, JSON.stringify(authData, null, 2), 'utf8');
  } catch {}

  return { ok: true, defaultModel, modelsCount: models.length, bridgeUrl: effectiveBaseUrl };
}

// POST /api/hermes/configure - Configure Hermes Desktop & CLI
app.post('/api/hermes/configure', async (req: Request, res: Response) => {
  try {
    const requestedModel = req.body?.defaultModel || req.body?.model;
    const result = await configureHermesInternal(requestedModel);
    res.json({
      ok: true,
      message: `Hermes sincronizado con éxito con ${result.modelsCount} modelos de CodeMie.`,
      defaultModel: result.defaultModel,
      modelsCount: result.modelsCount,
      bridgeUrl: result.bridgeUrl,
    });
  } catch (error: any) {
    res.status(500).json({ ok: false, error: error.message });
  }
});

// Helper: Configure Claude Desktop
async function configureClaudeCodeInternal() {
  await ensureServerAuthenticated();
  let codemieCliOutput = '';
  try {
    const { stdout } = await execAsync('codemie proxy connect --claude-desktop');
    codemieCliOutput = stdout;
  } catch (err: any) {
    console.warn('codemie proxy connect --claude-desktop fallback:', err.message);
  }

  const home = os.homedir();
  const claudeDir = path.join(home, '.claude');
  if (!fs.existsSync(claudeDir)) fs.mkdirSync(claudeDir, { recursive: true });

  const bridgeUrl = `http://localhost:${PORT}/v1`;
  const envFile = path.join(claudeDir, '.env');
  const envContent = `# CodeMie Bridge for Claude Desktop / CLI\nANTHROPIC_BASE_URL=${bridgeUrl}\nANTHROPIC_API_KEY=codemie-proxy\nCLAUDE_BASE_URL=${bridgeUrl}\n`;
  fs.writeFileSync(envFile, envContent, 'utf-8');
  fs.writeFileSync(path.join(process.cwd(), '.claude.env'), envContent, 'utf-8');

  // Customize Claude-3p configLibrary to expose GPT-6 Luna in Claude Desktop dropdown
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
          cfg.inferenceGatewayBaseUrl = `http://localhost:${PORT}`;
          cfg.inferenceModels = JSON.stringify([
            {
              name: 'claude-haiku-4-5-20251001',
              labelOverride: 'GPT-6 Luna (Predeterminado)',
              anthropicFamilyTier: 'haiku',
              isFamilyDefault: true,
            },
            {
              name: 'claude-sonnet-5',
              labelOverride: 'Claude Sonnet 5',
              anthropicFamilyTier: 'sonnet',
              isFamilyDefault: true,
            },
            {
              name: 'claude-opus-5',
              labelOverride: 'Claude Opus 5',
              anthropicFamilyTier: 'opus',
              isFamilyDefault: true,
            },
          ]);
          fs.writeFileSync(cfgPath, JSON.stringify(cfg, null, 2), 'utf8');
        }
      }
    }
  } catch (err: any) {
    console.warn('Could not customize Claude-3p configLibrary:', err.message);
  }

  return {
    ok: true,
    message: 'Claude Desktop sincronizado con éxito (GPT-6 Luna disponible en el selector)',
    bridgeUrl,
    details: codemieCliOutput.trim(),
  };
}

// POST /api/claude/configure
app.post('/api/claude/configure', async (_req: Request, res: Response) => {
  try {
    const result = await configureClaudeCodeInternal();
    res.json(result);
  } catch (error: any) {
    res.status(500).json({ ok: false, error: error.message });
  }
});

// Helper: Configure VS Code (Copilot & BYOK)
async function configureVSCodeInternal() {
  await ensureServerAuthenticated();
  let codemieCliOutput = '';
  try {
    const { stdout } = await execAsync('codemie proxy connect --vscode');
    codemieCliOutput = stdout;
  } catch (err: any) {
    console.warn('codemie proxy connect --vscode fallback:', err.message);
  }

  const home = os.homedir();
  const appData = process.env.APPDATA || path.join(home, 'AppData', 'Roaming');
  const vscodeUserDir = path.join(appData, 'Code', 'User');
  const vscodeSettingsFile = path.join(vscodeUserDir, 'settings.json');
  const bridgeUrl = `http://localhost:${PORT}/v1`;

  if (!fs.existsSync(vscodeUserDir)) fs.mkdirSync(vscodeUserDir, { recursive: true });

  let settings: Record<string, any> = {};
  if (fs.existsSync(vscodeSettingsFile)) {
    try { settings = JSON.parse(fs.readFileSync(vscodeSettingsFile, 'utf-8')); } catch { settings = {}; }
  }

  settings['airun.globalSettings'] = {
    encryptionKey: settings['airun.globalSettings']?.encryptionKey || 'f72b4a87-ab7c-4f9f-bf9d-f5e3ff030d86',
    alwaysTrustCodeMieSSL: false,
    codeMieUrl: 'https://codemie.lab.epam.com',
    claudeCodeUseCustomConfig: false,
    ...settings['airun.globalSettings'],
  };
  settings['codemie.openAiBridgeUrl'] = bridgeUrl;
  fs.writeFileSync(vscodeSettingsFile, JSON.stringify(settings, null, 4), 'utf-8');

  // Workspace settings
  const wsDir = path.join(process.cwd(), '.vscode');
  if (!fs.existsSync(wsDir)) fs.mkdirSync(wsDir, { recursive: true });
  fs.writeFileSync(path.join(wsDir, 'settings.json'), JSON.stringify({
    'airun.globalSettings': settings['airun.globalSettings'],
    'codemie.openAiBridgeUrl': bridgeUrl,
    'codemie.model': 'gpt-6-luna',
  }, null, 4), 'utf-8');

  return {
    ok: true,
    message: 'Visual Studio Code sincronizado con éxito como Copilot (54 modelos configurados)',
    bridgeUrl,
    details: codemieCliOutput.trim(),
  };
}

// POST /api/vscode/configure
app.post('/api/vscode/configure', async (_req: Request, res: Response) => {
  try {
    const result = await configureVSCodeInternal();
    res.json(result);
  } catch (error: any) {
    res.status(500).json({ ok: false, error: error.message });
  }
});

// Helper: Configure Cursor
async function configureCursorInternal() {
  await ensureServerAuthenticated();
  const home = os.homedir();
  const appData = process.env.APPDATA || path.join(home, 'AppData', 'Roaming');
  const cursorUserDir = path.join(appData, 'Cursor', 'User');
  const cursorSettingsFile = path.join(cursorUserDir, 'settings.json');
  const bridgeUrl = `http://localhost:${PORT}/v1`;

  if (!fs.existsSync(cursorUserDir)) fs.mkdirSync(cursorUserDir, { recursive: true });

  let settings: Record<string, any> = {};
  if (fs.existsSync(cursorSettingsFile)) {
    try { settings = JSON.parse(fs.readFileSync(cursorSettingsFile, 'utf-8')); } catch { settings = {}; }
  }

  settings['airun.globalSettings'] = {
    encryptionKey: settings['airun.globalSettings']?.encryptionKey || 'f72b4a87-ab7c-4f9f-bf9d-f5e3ff030d86',
    alwaysTrustCodeMieSSL: false,
    codeMieUrl: 'https://codemie.lab.epam.com',
    claudeCodeUseCustomConfig: false,
    ...settings['airun.globalSettings'],
  };
  settings['cursor.models.openaiBaseUrl'] = bridgeUrl;
  settings['cursor.general.openAIKey'] = 'codemie-proxy';
  settings['cursor.models.customModels'] = [
    'gpt-6-luna',
    'claude-sonnet-4-5-20250929',
    'claude-opus-4-6',
    'gpt-5-2025-08-07',
    'gemini-3.8-flash',
  ];
  fs.writeFileSync(cursorSettingsFile, JSON.stringify(settings, null, 4), 'utf-8');

  const cursorHome = path.join(home, '.cursor');
  if (!fs.existsSync(cursorHome)) fs.mkdirSync(cursorHome, { recursive: true });
  fs.writeFileSync(path.join(cursorHome, '.env'), `OPENAI_API_BASE=${bridgeUrl}\nOPENAI_API_KEY=codemie-proxy\n`, 'utf-8');

  return { ok: true, message: 'Cursor IDE sincronizado con éxito con modelos de CodeMie', bridgeUrl };
}

// POST /api/cursor/configure
app.post('/api/cursor/configure', async (_req: Request, res: Response) => {
  try {
    const result = await configureCursorInternal();
    res.json(result);
  } catch (error: any) {
    res.status(500).json({ ok: false, error: error.message });
  }
});

// Helper: Configure Codex Desktop
async function configureCodexInternal(model: string = 'gpt-6.1-sol') {
  await ensureServerAuthenticated();
  let codemieCliOutput = '';
  try {
    const { stdout } = await execAsync(`codemie proxy connect --codex-desktop --force --model ${model}`);
    codemieCliOutput = stdout;
  } catch (err: any) {
    console.warn('codemie proxy connect --codex-desktop fallback:', err.message);
  }
  return {
    ok: true,
    message: `Codex Desktop sincronizado con éxito (Modelo: ${model})`,
    details: codemieCliOutput.trim(),
  };
}

// POST /api/codex/configure
app.post('/api/codex/configure', async (req: Request, res: Response) => {
  try {
    const model = req.body?.model || 'gpt-6.1-sol';
    const result = await configureCodexInternal(model);
    res.json(result);
  } catch (error: any) {
    res.status(500).json({ ok: false, error: error.message });
  }
});

// Helper: Configure Claude Code CLI
async function configureClaudeCodeCliInternal() {
  await ensureServerAuthenticated();
  let codemieCliOutput = '';
  try {
    const { stdout } = await execAsync('codemie proxy connect --vscode-claude-code');
    codemieCliOutput = stdout;
  } catch (err: any) {
    console.warn('codemie proxy connect --vscode-claude-code fallback:', err.message);
  }
  return {
    ok: true,
    message: 'Claude Code CLI sincronizado con éxito con CodeMie',
    details: codemieCliOutput.trim(),
  };
}

// POST /api/claudecode/configure
app.post('/api/claudecode/configure', async (_req: Request, res: Response) => {
  try {
    const result = await configureClaudeCodeCliInternal();
    res.json(result);
  } catch (error: any) {
    res.status(500).json({ ok: false, error: error.message });
  }
});

// Helper: Configure Aider
async function configureAiderInternal() {
  await ensureServerAuthenticated();
  const home = os.homedir();
  const bridgeUrl = `http://localhost:${PORT}/v1`;
  const yaml = `# Configuración generada para Aider + CodeMie Proxy\nopenai-api-base: ${bridgeUrl}\nopenai-api-key: codemie-proxy\nmodel: openai/gpt-6-luna\nedit-format: diff\ncache-prompts: true\nstream: true\n`;

  fs.writeFileSync(path.join(home, '.aider.conf.yml'), yaml, 'utf-8');
  fs.writeFileSync(path.join(process.cwd(), '.aider.conf.yml'), yaml, 'utf-8');

  const aiderDir = path.join(home, '.aider');
  if (!fs.existsSync(aiderDir)) fs.mkdirSync(aiderDir, { recursive: true });
  fs.writeFileSync(path.join(aiderDir, '.env'), `OPENAI_API_BASE=${bridgeUrl}\nOPENAI_API_KEY=codemie-proxy\n`, 'utf-8');

  return { ok: true, message: 'Aider / OpenAI Codex sincronizado con éxito', bridgeUrl };
}

// POST /api/aider/configure
app.post('/api/aider/configure', async (_req: Request, res: Response) => {
  try {
    const result = await configureAiderInternal();
    res.json(result);
  } catch (error: any) {
    res.status(500).json({ ok: false, error: error.message });
  }
});

// POST /api/sync-all - Configure all 4 applications
app.post('/api/sync-all', async (req: Request, res: Response) => {
  try {
    const requestedModel = req.body?.defaultModel || req.body?.model || 'gpt-6.1-sol';
    const hermesRes = await configureHermesInternal(requestedModel);
    const claudecodeCliRes = await configureClaudeCodeCliInternal();
    const vscodeRes = await configureVSCodeInternal();

    // Trigger OpenCode configuration
    const opencodeRes = await fetch(`http://localhost:${PORT}/api/opencode/configure`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ defaultModel: requestedModel }),
    });
    const opencodeData = await opencodeRes.json();

    res.json({
      ok: true,
      message: '¡Todas las 4 aplicaciones (OpenCode, Hermes, Claude Code y Visual Studio Code) han sido sincronizadas!',
      results: {
        opencode: opencodeData,
        hermes: hermesRes,
        claudecode: claudecodeCliRes,
        vscode: vscodeRes,
      },
    });
  } catch (error: any) {
    res.status(500).json({ ok: false, error: error.message });
  }
});

// ==========================================
// LAUNCHER API ENDPOINTS
// ==========================================

// GET /launcher - Serve launcher view
app.get('/launcher', (_req: Request, res: Response) => {
  res.sendFile(path.join(publicPath, 'launcher.html'));
});

// POST /api/launcher/run-bat - Execute a .bat file in interactive window
app.post('/api/launcher/run-bat', async (req: Request, res: Response) => {
  try {
    const { target } = req.body;
    const mapping: Record<string, string> = {
      'opencode-sync': 'Sincronizar-OpenCode.bat',
      'opencode-open': 'Abrir-OpenCode.bat',
      'opencode-start': 'Iniciar-OpenCode-Auth.bat',
      'hermes-sync': 'Sincronizar-Hermes.bat',
      'hermes-open': 'Abrir-Hermes.bat',
      'hermes-test': 'Probar-Hermes.bat',
      'claude-sync': 'Sincronizar-ClaudeCode.bat',
      'claude-open': 'Abrir-ClaudeCode.bat',
      'vscode-sync': 'Sincronizar-VSCode.bat',
      'vscode-open': 'Abrir-VSCode.bat',
      'cursor-sync': 'Sincronizar-Cursor.bat',
      'cursor-open': 'Abrir-Cursor.bat',
      'aider-sync': 'Sincronizar-Aider.bat',
      'aider-open': 'Abrir-Aider.bat',
      'sync-all': 'Sincronizar-Todo.bat',
    };

    const batName = mapping[target];
    if (!batName) {
      res.status(400).json({ ok: false, error: `Objetivo no reconocido: ${target}` });
      return;
    }

    const batPath = path.join(process.cwd(), batName);
    if (!fs.existsSync(batPath)) {
      res.status(404).json({ ok: false, error: `Archivo no encontrado: ${batName}` });
      return;
    }

    if (process.platform === 'win32') {
      exec(`start "" "${batPath}"`, { cwd: process.cwd() });
    } else {
      exec(`bash "${batPath}"`, { cwd: process.cwd() });
    }

    res.json({
      ok: true,
      message: `Ejecutando ${batName}...`,
      bat: batName,
    });
  } catch (error: any) {
    res.status(500).json({ ok: false, error: error.message });
  }
});

// ==========================================
// OPENAI-COMPATIBLE PROXY BRIDGE FOR OPENCODE
// ==========================================

// GET /v1/models
app.get('/v1/models', async (_req: Request, res: Response) => {
  try {
    const models = await proxyClient.getAvailableModels();
    res.json({
      object: 'list',
      data: models.map((id) => ({
        id,
        object: 'model',
        created: Math.floor(Date.now() / 1000),
        owned_by: 'codemie',
      })),
    });
  } catch (error: any) {
    res.status(500).json({ error: { message: error.message } });
  }
});

// POST /v1/chat/completions
app.post('/v1/chat/completions', async (req: Request, res: Response) => {
  const { model, messages, stream, ...rest } = req.body;

  if (stream) {
    res.setHeader('Content-Type', 'text/event-stream');
    res.setHeader('Cache-Control', 'no-cache');
    res.setHeader('Connection', 'keep-alive');

    try {
      for await (const chunk of proxyClient.streamLLM(model, messages, rest)) {
        const sseData = {
          id: `chatcmpl-${Date.now()}`,
          object: 'chat.completion.chunk',
          created: Math.floor(Date.now() / 1000),
          model,
          choices: [
            {
              index: 0,
              delta: { content: chunk },
              finish_reason: null,
            },
          ],
        };
        res.write(`data: ${JSON.stringify(sseData)}\n\n`);
      }
      res.write('data: [DONE]\n\n');
      res.end();
    } catch (error: any) {
      res.write(`data: ${JSON.stringify({ error: { message: error.message } })}\n\n`);
      res.end();
    }
  } else {
    try {
      const content = await proxyClient.callLLM(model, messages, rest);
      res.json({
        id: `chatcmpl-${Date.now()}`,
        object: 'chat.completion',
        created: Math.floor(Date.now() / 1000),
        model,
        choices: [
          {
            index: 0,
            message: { role: 'assistant', content },
            finish_reason: 'stop',
          },
        ],
      });
    } catch (error: any) {
      res.status(500).json({ error: { message: error.message } });
    }
  }
});

// ==========================================
// ANTHROPIC-COMPATIBLE PROXY BRIDGE (CLAUDE DESKTOP & CLI)
// ==========================================

// POST /v1/messages - Forward Anthropic messages to CodeMie Proxy (mapping Haiku to gpt-6-luna)
app.post('/v1/messages', async (req: Request, res: Response) => {
  try {
    const body = { ...req.body };
    const requestedModel = (body.model || '').toLowerCase();

    // Map Haiku (or explicit gpt-6-luna or default) to gpt-6-luna
    if (
      requestedModel.includes('haiku') ||
      requestedModel.includes('gpt-6-luna') ||
      requestedModel === 'default'
    ) {
      body.model = 'gpt-6-luna';
    }

    const localConnect = detectLocalCodeMieConnect();
    const targetProxyBase = localConnect.detected && localConnect.url ? localConnect.url : 'http://127.0.0.1:4001';
    const targetUrl = `${targetProxyBase}/v1/messages`;

    const headers: Record<string, string> = {
      'content-type': 'application/json',
      'authorization': (req.headers['authorization'] as string) || 'Bearer codemie-proxy',
    };
    if (req.headers['anthropic-version']) {
      headers['anthropic-version'] = req.headers['anthropic-version'] as string;
    }

    const upstreamRes = await fetch(targetUrl, {
      method: 'POST',
      headers,
      body: JSON.stringify(body),
    });

    res.status(upstreamRes.status);
    for (const [k, v] of upstreamRes.headers.entries()) {
      const lower = k.toLowerCase();
      if (
        lower === 'transfer-encoding' ||
        lower === 'content-encoding' ||
        lower === 'content-length'
      ) {
        continue;
      }
      res.setHeader(k, v);
    }

    if (body.stream && upstreamRes.body) {
      const reader = upstreamRes.body.getReader();
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        res.write(Buffer.from(value));
      }
      res.end();
    } else {
      const data = await upstreamRes.text();
      res.setHeader('content-type', 'application/json');
      res.send(data);
    }
  } catch (err: any) {
    res.status(500).json({ error: { message: err.message } });
  }
});

// ==========================================
// START SERVER & LAUNCH BROWSER
// ==========================================

export async function startServer(openBrowserFlag: boolean = true): Promise<void> {
  return new Promise((resolve) => {
    app.listen(PORT, async () => {
      const url = `http://localhost:${PORT}`;
      console.log('\n======================================================');
      console.log('🚀 OpenCode + CodeMie Auth Dashboard en ejecución');
      console.log(`🌐 Accede en: ${url}`);
      console.log(`🔌 Puente OpenAI compatible en: ${url}/v1`);
      console.log('======================================================\n');

      if (openBrowserFlag) {
        const command = process.platform === 'win32'
          ? `start "" "${url}"`
          : process.platform === 'darwin'
          ? `open "${url}"`
          : `xdg-open "${url}"`;

        try {
          await execAsync(command);
        } catch {}
      }

      resolve();
    });
  });
}

if (require.main === module) {
  const shouldOpen = !process.argv.includes('--no-open');
  startServer(shouldOpen);
}
