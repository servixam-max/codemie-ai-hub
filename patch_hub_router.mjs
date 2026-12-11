import fs from 'fs';
import os from 'os';
import path from 'path';

const ROUTER_PLUGIN_CODE = `/**
 * CodeMie Hub Router Plugin v6
 * Priority: 12 (after AuthInjection & SSOSessionExpiry, before RequestNormalizers)
 *
 * Provides:
 * 1. Dynamic Model Aliases (e.g. codemie-default -> @active, codemie-fast, codemie-code)
 * 2. Automatic Fallback Chain on 429/5xx/unsupported-reasoning errors
 * 3. Lightweight non-blocking JSONL telemetry (~/.codemie/hub-telemetry.jsonl)
 */
import fs from 'fs';
import os from 'os';
import path from 'path';
import zlib from 'zlib';
import { logger } from '../../../../../utils/logger.js';

const HOME = os.homedir();
const ROUTER_CFG_PATH = path.join(HOME, '.codemie', 'hub-router.json');
const TELEMETRY_LOG_PATH = path.join(HOME, '.codemie', 'hub-telemetry.jsonl');

const DEFAULT_CFG = {
  enabled: true,
  expose_aliases_in_models: true,
  fallback_enabled: true,
  strip_unsupported_reasoning: true,
  telemetry_enabled: true,
  aliases: {
    'codemie-default': '@active',
    'codemie-fast': 'gpt-5-mini-2025-08-07',
    'codemie-code': 'claude-sonnet-4-5-20250929',
    'codemie-reasoning': 'gpt-6-luna',
  },
  fallback_chain: [
    'gpt-6-luna',
    'claude-sonnet-4-5-20250929',
    'gpt-5-2025-08-07',
  ],
};

let cachedMtime = -1;
let cachedCfg = { ...DEFAULT_CFG };
let writesSinceTrim = 0;

function loadRouterConfig() {
  try {
    const st = fs.statSync(ROUTER_CFG_PATH);
    if (st.mtimeMs !== cachedMtime) {
      const raw = JSON.parse(fs.readFileSync(ROUTER_CFG_PATH, 'utf8'));
      cachedCfg = {
        ...DEFAULT_CFG,
        ...(raw && typeof raw === 'object' ? raw : {}),
        aliases: {
          ...DEFAULT_CFG.aliases,
          ...(raw?.aliases && typeof raw.aliases === 'object' ? raw.aliases : {}),
        },
        fallback_chain: Array.isArray(raw?.fallback_chain) ? raw.fallback_chain : DEFAULT_CFG.fallback_chain,
      };
      cachedMtime = st.mtimeMs;
    }
  } catch {
    cachedCfg = { ...DEFAULT_CFG };
    cachedMtime = -1;
  }
  return cachedCfg;
}

function resolveActiveModel() {
  try {
    const hubFile = path.join(HOME, '.claude', 'hub-model.json');
    if (fs.existsSync(hubFile)) {
      const data = JSON.parse(fs.readFileSync(hubFile, 'utf8'));
      if (data.targetModel) return String(data.targetModel);
    }
  } catch {}
  try {
    const localApp = process.env.LOCALAPPDATA || path.join(HOME, 'AppData', 'Local');
    const stateFile = path.join(localApp, 'Programs', 'CodeMie AI Hub', 'selected_model.json');
    if (fs.existsSync(stateFile)) {
      const data = JSON.parse(fs.readFileSync(stateFile, 'utf8'));
      if (data.model) return String(data.model);
    }
  } catch {}
  try {
    const cfgFile = path.join(HOME, '.codemie', 'codemie-cli.config.json');
    if (fs.existsSync(cfgFile)) {
      const cfg = JSON.parse(fs.readFileSync(cfgFile, 'utf8'));
      const active = cfg.activeProfile || 'airun-assistant-vscode';
      const model = cfg.profiles?.[active]?.model;
      if (model) return String(model);
    }
  } catch {}
  return process.env.CODEMIE_MODEL || 'gpt-6-luna';
}

function decodeBodyIfCompressed(buf, headers) {
  const enc = String(headers?.['content-encoding'] || headers?.['Content-Encoding'] || '').toLowerCase();
  if (enc.includes('gzip')) return zlib.gunzipSync(buf);
  if (enc.includes('br')) return zlib.brotliDecompressSync(buf);
  if (enc.includes('deflate')) return zlib.inflateSync(buf);
  return buf;
}

function clonePlainHeaders(headers) {
  const out = {};
  for (const [k, v] of Object.entries(headers || {})) {
    const kl = k.toLowerCase();
    if (kl !== 'content-encoding' && kl !== 'content-length' && kl !== 'transfer-encoding') {
      out[k] = v;
    }
  }
  return out;
}

function isInferenceEndpoint(url) {
  return /\\/(chat\\/completions|messages|responses|completions)(?:\\?|$)/i.test(String(url || ''));
}

function appendTelemetry(entry) {
  try {
    const dir = path.dirname(TELEMETRY_LOG_PATH);
    if (!fs.existsSync(dir)) fs.mkdirSync(dir, { recursive: true });
    fs.appendFileSync(TELEMETRY_LOG_PATH, JSON.stringify(entry) + '\\n', 'utf8');
    writesSinceTrim++;
    if (writesSinceTrim >= 50) {
      writesSinceTrim = 0;
      const st = fs.statSync(TELEMETRY_LOG_PATH);
      if (st.size > 400 * 1024) {
        const lines = fs.readFileSync(TELEMETRY_LOG_PATH, 'utf8').trim().split('\\n');
        const kept = lines.slice(-400).join('\\n') + '\\n';
        fs.writeFileSync(TELEMETRY_LOG_PATH, kept, 'utf8');
      }
    }
  } catch {}
}

export class CodeMieHubRouterPlugin {
  id = '@codemie/proxy-hub-router';
  name = 'CodeMie Hub Router';
  version = '1.0.0';
  priority = 12;

  async createInterceptor(context) {
    return new CodeMieHubRouterInterceptor(context);
  }
}

class CodeMieHubRouterInterceptor {
  name = 'codemie-hub-router';
  constructor(context) {
    this.context = context;
  }

  async onRequest(ctx) {
    const cfg = loadRouterConfig();
    if (!cfg.enabled) return;
    if (ctx.method !== 'POST' || !isInferenceEndpoint(ctx.url)) return;
    if (!ctx.requestBody) return;

    let body;
    try {
      body = JSON.parse(ctx.requestBody.toString('utf-8'));
    } catch {
      return;
    }
    if (!body || typeof body !== 'object') return;

    const requestedModel = typeof body.model === 'string' ? body.model.trim() : '';
    const clientHeader = String(ctx.headers?.['user-agent'] || ctx.agentName || 'unknown').slice(0, 60);
    const meta = {
      requestedModel,
      resolvedModel: requestedModel,
      aliasUsed: null,
      fallbackUsed: null,
      client: clientHeader,
      path: String(ctx.url || '').split('?')[0],
      startedAt: Date.now(),
      promptTokens: 0,
      completionTokens: 0,
      totalTokens: 0,
      error: '',
    };
    ctx.metadata.hubRouter = meta;

    const rawTarget = requestedModel ? cfg.aliases?.[requestedModel] : null;
    if (typeof rawTarget === 'string' && rawTarget.trim()) {
      const target = rawTarget.trim() === '@active' ? resolveActiveModel() : rawTarget.trim();
      if (target && target !== requestedModel) {
        body.model = target;
        meta.aliasUsed = requestedModel;
        meta.resolvedModel = target;
        const newBuf = Buffer.from(JSON.stringify(body), 'utf-8');
        ctx.requestBody = newBuf;
        ctx.headers['content-length'] = String(newBuf.length);
        logger.info(\`[codemie-hub-router] Alias \${requestedModel} -> \${target}\`);
      }
    }
  }

  async onUpstreamResponse(ctx, response, tools) {
    const cfg = loadRouterConfig();

    // 1. Inject virtual aliases into GET /v1/models list
    if (
      cfg.enabled &&
      cfg.expose_aliases_in_models !== false &&
      ctx.method === 'GET' &&
      /^\\/v1\\/models\\/?(?:\\?|$)/i.test(String(ctx.url || '')) &&
      response.statusCode === 200
    ) {
      try {
        const rawBuf = await tools.readBody(response);
        const plainBuf = decodeBodyIfCompressed(rawBuf, response.headers);
        const parsed = JSON.parse(plainBuf.toString('utf-8'));
        if (parsed && Array.isArray(parsed.data)) {
          const existingIds = new Set(parsed.data.map((m) => m && m.id).filter(Boolean));
          for (const [aliasName, target] of Object.entries(cfg.aliases || {})) {
            if (aliasName && !existingIds.has(aliasName)) {
              parsed.data.unshift({
                id: aliasName,
                object: 'model',
                owned_by: 'codemie-hub-alias',
                mode: 'chat',
                target_model: target,
              });
              existingIds.add(aliasName);
            }
          }
          const outBuf = Buffer.from(JSON.stringify(parsed), 'utf-8');
          const cleanResp = {
            statusCode: response.statusCode,
            statusMessage: response.statusMessage,
            headers: clonePlainHeaders(response.headers),
          };
          return tools.fromBuffer(cleanResp, outBuf);
        }
        return tools.fromBuffer(
          { statusCode: response.statusCode, statusMessage: response.statusMessage, headers: clonePlainHeaders(response.headers) },
          plainBuf
        );
      } catch (e) {
        logger.debug('[codemie-hub-router] Failed to inject aliases in /v1/models:', e);
        return response;
      }
    }

    // 2. Fallback & Reasoning-strip recovery on upstream inference errors
    const meta = ctx.metadata.hubRouter;
    if (!meta || response.statusCode < 400) {
      return response;
    }

    let origBuf;
    let errText = '';
    try {
      origBuf = await tools.readBody(response);
      const plainErr = decodeBodyIfCompressed(origBuf, response.headers);
      errText = plainErr.toString('utf-8');
    } catch {
      return response;
    }

    const basePlainResp = {
      statusCode: response.statusCode,
      statusMessage: response.statusMessage,
      headers: clonePlainHeaders(response.headers),
    };

    let reqBody = null;
    try {
      if (ctx.requestBody) reqBody = JSON.parse(ctx.requestBody.toString('utf-8'));
    } catch {}

    const reasoningRejected =
      response.statusCode === 400 &&
      /reasoning|UNSUPPORTED_REASONING_EFFORT|unsupported_parameter/i.test(errText);

    if (cfg.enabled && cfg.fallback_enabled && reqBody && typeof reqBody === 'object') {
      // Retry A: Strip unsupported reasoning params on same model first
      if (reasoningRejected && cfg.strip_unsupported_reasoning !== false && ('reasoning_effort' in reqBody || 'reasoning' in reqBody)) {
        try {
          const strippedBody = { ...reqBody };
          delete strippedBody.reasoning_effort;
          delete strippedBody.reasoning;
          const retryBuf = Buffer.from(JSON.stringify(strippedBody), 'utf-8');
          ctx.headers['content-length'] = String(retryBuf.length);
          const retryResp = await tools.retry(retryBuf);
          if (retryResp.statusCode < 400) {
            meta.fallbackUsed = \`\${meta.resolvedModel} (sin reasoning)\`;
            logger.info(\`[codemie-hub-router] Recovered \${meta.resolvedModel} by stripping reasoning params\`);
            return retryResp;
          }
          await tools.readBody(retryResp).catch(() => null);
        } catch {}
      }

      // Retry B: Walk configured fallback chain for transient/model errors
      const shouldChain =
        [429, 500, 502, 503, 504].includes(response.statusCode) ||
        (response.statusCode === 400 && /reasoning|model_not_found|does not support|unavailable|invalid model/i.test(errText));

      if (shouldChain && Array.isArray(cfg.fallback_chain)) {
        const tried = new Set([meta.resolvedModel, meta.requestedModel].filter(Boolean));
        for (const candidateRaw of cfg.fallback_chain) {
          const candidate = String(candidateRaw || '').trim();
          if (!candidate || tried.has(candidate)) continue;
          tried.add(candidate);
          try {
            const nextBody = { ...reqBody, model: candidate };
            if (reasoningRejected) {
              delete nextBody.reasoning_effort;
              delete nextBody.reasoning;
            }
            const nextBuf = Buffer.from(JSON.stringify(nextBody), 'utf-8');
            ctx.headers['content-length'] = String(nextBuf.length);
            logger.info(\`[codemie-hub-router] Fallback \${meta.resolvedModel} -> \${candidate} (upstream \${response.statusCode})\`);
            const nextResp = await tools.retry(nextBuf);
            if (nextResp.statusCode < 400) {
              meta.fallbackUsed = candidate;
              meta.resolvedModel = candidate;
              meta.error = \`\${response.statusCode} recuperado\`;
              return nextResp;
            }
            await tools.readBody(nextResp).catch(() => null);
          } catch {}
        }
      }
    }

    meta.error = errText.replace(/\\s+/g, ' ').trim().slice(0, 180);
    return tools.fromBuffer(basePlainResp, decodeBodyIfCompressed(origBuf, response.headers));
  }

  async onResponseChunk(ctx, chunk) {
    const meta = ctx.metadata.hubRouter;
    if (meta && chunk && chunk.length > 0) {
      try {
        const s = chunk.toString('utf8');
        if (s.includes('tokens') || s.includes('usage')) {
          const mp = s.match(/"(?:prompt_tokens|input_tokens)"\\s*:\\s*(\\d+)/);
          const mc = s.match(/"(?:completion_tokens|output_tokens)"\\s*:\\s*(\\d+)/);
          const mt = s.match(/"total_tokens"\\s*:\\s*(\\d+)/);
          if (mp) meta.promptTokens = Math.max(meta.promptTokens, Number(mp[1]) || 0);
          if (mc) meta.completionTokens = Math.max(meta.completionTokens, Number(mc[1]) || 0);
          if (mt) meta.totalTokens = Math.max(meta.totalTokens, Number(mt[1]) || 0);
        }
      } catch {}
    }
    return chunk;
  }

  async onResponseComplete(ctx, metadata) {
    const cfg = loadRouterConfig();
    if (cfg.telemetry_enabled === false) return;
    const meta = ctx.metadata.hubRouter;
    if (!meta) return;
    const total = meta.totalTokens || (meta.promptTokens + meta.completionTokens);
    appendTelemetry({
      ts: new Date().toISOString(),
      path: meta.path,
      client: meta.client,
      requestedModel: meta.requestedModel,
      resolvedModel: meta.resolvedModel,
      aliasUsed: meta.aliasUsed,
      fallbackUsed: meta.fallbackUsed,
      status: Number(metadata?.statusCode || 200),
      latencyMs: Number(metadata?.durationMs || (Date.now() - meta.startedAt)),
      promptTokens: meta.promptTokens,
      completionTokens: meta.completionTokens,
      totalTokens: total,
      error: meta.error || '',
    });
  }

  async onError(ctx, error) {
    const cfg = loadRouterConfig();
    if (cfg.telemetry_enabled === false) return;
    const msg = String(error?.message || error || 'Proxy error').slice(0, 180);
    appendTelemetry({
      ts: new Date().toISOString(),
      path: String(ctx?.url || '/').split('?')[0],
      client: String(ctx?.agentName || 'unknown').slice(0, 60),
      requestedModel: ctx?.metadata?.hubRouter?.requestedModel || '',
      resolvedModel: ctx?.metadata?.hubRouter?.resolvedModel || '',
      aliasUsed: ctx?.metadata?.hubRouter?.aliasUsed || null,
      fallbackUsed: ctx?.metadata?.hubRouter?.fallbackUsed || null,
      status: 502,
      latencyMs: Date.now() - (ctx?.requestStartTime || Date.now()),
      promptTokens: 0,
      completionTokens: 0,
      totalTokens: 0,
      error: msg,
    });
  }
}
`;

export function patchHubRouter() {
  const appDataDir = process.env.APPDATA || path.join(os.homedir(), 'AppData', 'Roaming');
  const pluginsDir = path.join(
    appDataDir,
    'npm',
    'node_modules',
    '@codemieai',
    'code',
    'dist',
    'providers',
    'plugins',
    'sso',
    'proxy',
    'plugins'
  );

  if (!fs.existsSync(pluginsDir)) {
    console.warn('No se encontró la carpeta de plugins del proxy:', pluginsDir);
    return { patched: false, changed: false };
  }

  const pluginFile = path.join(pluginsDir, 'codemie-hub-router.plugin.js');
  const indexFile = path.join(pluginsDir, 'index.js');

  let changed = false;
  const prevPlugin = fs.existsSync(pluginFile) ? fs.readFileSync(pluginFile, 'utf8') : '';
  if (prevPlugin !== ROUTER_PLUGIN_CODE) {
    fs.writeFileSync(pluginFile, ROUTER_PLUGIN_CODE, 'utf8');
    changed = true;
  }

  if (fs.existsSync(indexFile)) {
    let idxContent = fs.readFileSync(indexFile, 'utf8');
    if (!idxContent.includes('./codemie-hub-router.plugin.js')) {
      const importLine = "import { CodeMieHubRouterPlugin } from './codemie-hub-router.plugin.js';\n";
      const regAnchor = '    registry.register(new AuthInjectionPlugin());';
      const regLine =
        '    registry.register(new AuthInjectionPlugin());\n' +
        '    // CodeMie Hub Router Plugin v6\n' +
        '    registry.register(new CodeMieHubRouterPlugin());';

      if (idxContent.includes("import { AuthInjectionPlugin } from './auth-injection.plugin.js';")) {
        idxContent = idxContent.replace(
          "import { AuthInjectionPlugin } from './auth-injection.plugin.js';",
          "import { AuthInjectionPlugin } from './auth-injection.plugin.js';\n" + importLine.trimEnd()
        );
      } else {
        idxContent = importLine + idxContent;
      }

      if (idxContent.includes(regAnchor)) {
        idxContent = idxContent.replace(regAnchor, regLine);
      } else {
        idxContent = idxContent.replace(
          'export function registerCorePlugins() {\n    const registry = getPluginRegistry();',
          'export function registerCorePlugins() {\n    const registry = getPluginRegistry();\n    registry.register(new CodeMieHubRouterPlugin());'
        );
      }

      fs.writeFileSync(indexFile, idxContent, 'utf8');
      changed = true;
    }
  }

  console.log('✓ Plugin CodeMie Hub Router v6 instalado y registrado en el proxy.');
  return { patched: true, changed };
}

if (process.argv[1] && process.argv[1].endsWith('patch_hub_router.mjs')) {
  patchHubRouter();
}
