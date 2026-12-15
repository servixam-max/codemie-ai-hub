import fs from 'fs';
import os from 'os';
import path from 'path';

const MARKER = '// CodeMie Hub Resilience Patch v1';

export function getResiliencePluginPath() {
  const appData = process.env.APPDATA || path.join(os.homedir(), 'AppData', 'Roaming');
  return path.join(
    appData,
    'npm',
    'node_modules',
    '@codemieai',
    'code',
    'dist',
    'providers',
    'plugins',
    'sso',
    'proxy',
    'plugins',
    'request-sanitizer.plugin.js'
  );
}

export function patchProxyResilience() {
  const pluginPath = getResiliencePluginPath();
  if (!fs.existsSync(pluginPath)) {
    console.warn('request-sanitizer.plugin.js not found at:', pluginPath);
    return { patched: false, changed: false };
  }

  let content = fs.readFileSync(pluginPath, 'utf8');
  if (content.includes(MARKER)) {
    console.log('✓ request-sanitizer.plugin.js ya tiene el parche de resiliencia (Failover + Reasoning Sanitizer).');
    return { patched: true, changed: false };
  }

  if (!content.includes("import fs from 'fs';")) {
    content = "import fs from 'fs';\nimport os from 'os';\nimport path from 'path';\n" + content;
  }

  content = content.replace(
    /clients\s*=\s*ALLOWED_AGENTS\s*;/,
    'clients = undefined; // CodeMie Hub: active for all proxy clients'
  );

  const onReqAnchor = '    async onRequest(context) {';
  if (content.includes(onReqAnchor) && !content.includes('if (!ALLOWED_AGENTS.includes(context.agentName))')) {
    content = content.replace(
      onReqAnchor,
      `    async onRequest(context) {\n        if (!ALLOWED_AGENTS.includes(context.agentName)) return;`
    );
  }

  const helperAndHook = `
${MARKER}
let _hubResCache = null;
let _hubResCacheTs = 0;
function _loadHubResilienceCfg() {
    const now = Date.now();
    if (_hubResCache && (now - _hubResCacheTs) < 2000) return _hubResCache;
    const defaults = {
        sanitize_reasoning_on_error: true,
        failover_enabled: true,
        fallback_chain: ['claude-sonnet-5-5', 'gemini-3.8-flash', 'gpt-6-luna']
    };
    try {
        const cfgFile = path.join(os.homedir(), '.codemie', 'hub-resilience.json');
        if (fs.existsSync(cfgFile)) {
            const parsed = JSON.parse(fs.readFileSync(cfgFile, 'utf8'));
            _hubResCache = {
                sanitize_reasoning_on_error: parsed.sanitize_reasoning_on_error !== false,
                failover_enabled: parsed.failover_enabled !== false,
                fallback_chain: Array.isArray(parsed.fallback_chain) ? parsed.fallback_chain.map(String) : defaults.fallback_chain
            };
            _hubResCacheTs = now;
            return _hubResCache;
        }
    } catch {}
    _hubResCache = defaults;
    _hubResCacheTs = now;
    return defaults;
}
function _stripUnsupportedParams(body) {
    const removed = [];
    for (const k of ['reasoning_effort', 'reasoning', 'reasoningSummary', 'reasoning_summary', 'thinking']) {
        if (k in body) {
            delete body[k];
            removed.push(k);
        }
    }
    return removed;
}
`;

  const classMarker = 'class RequestSanitizerInterceptor {';
  if (!content.includes(classMarker)) {
    console.warn('No se encontró RequestSanitizerInterceptor en request-sanitizer.plugin.js');
    return { patched: false, changed: false };
  }
  content = content.replace(classMarker, `${helperAndHook}\n${classMarker}`);

  const upstreamMethod = `    async onUpstreamResponse(context, response, tools) {
        if (!response || response.statusCode < 400 || !context?.requestBody) {
            return response;
        }
        const urlPath = String(context.url || '').split('?')[0].replace(/\\/+$/, '');
        if (!urlPath.endsWith('/chat/completions') && !urlPath.endsWith('/messages') && !urlPath.endsWith('/responses')) {
            return response;
        }
        let origBody;
        try {
            origBody = JSON.parse(context.requestBody.toString('utf-8'));
        } catch {
            return response;
        }
        if (!origBody || typeof origBody !== 'object' || !origBody.model) {
            return response;
        }
        const cfg = _loadHubResilienceCfg();
        let errBuf;
        try {
            errBuf = await tools.readBody(response);
        } catch {
            return response;
        }
        const errTxt = errBuf.toString('utf-8');
        let curResp = response;

        // 1. Sanitización automática ante error de parámetros de razonamiento / desconocidos
        if (
            cfg.sanitize_reasoning_on_error &&
            (curResp.statusCode === 400 || curResp.statusCode === 422) &&
            /reasoning_effort|UNSUPPORTED_REASONING_EFFORT|reasoningSummary|reasoning_summary|unsupported.*reasoning|thinking|Unknown parameter/i.test(errTxt)
        ) {
            try {
                const cleanBody = { ...origBody };
                const removed = _stripUnsupportedParams(cleanBody);
                if (removed.length > 0) {
                    const retryBuf = Buffer.from(JSON.stringify(cleanBody), 'utf-8');
                    delete context.headers['Content-Length'];
                    context.headers['content-length'] = String(retryBuf.length);
                    logger.info(\`[hub-resilience] Retrying \${origBody.model} without: \${removed.join(', ')}\`);
                    const r1 = await tools.retry(retryBuf);
                    if (r1 && r1.statusCode < 400) {
                        return r1;
                    }
                    if (r1) {
                        curResp = r1;
                        try { errBuf = await tools.readBody(r1); } catch {}
                    }
                }
            } catch {}
        }

        // 2. Smart Failover ante saturación o caída (429 / 5xx)
        if (
            cfg.failover_enabled &&
            [429, 500, 502, 503, 504].includes(curResp.statusCode) &&
            Array.isArray(cfg.fallback_chain)
        ) {
            const candidates = cfg.fallback_chain
                .map((m) => String(m || '').trim())
                .filter((m) => m && m !== origBody.model)
                .slice(0, 2);
            for (const fb of candidates) {
                try {
                    const fbBody = { ...origBody, model: fb };
                    _stripUnsupportedParams(fbBody);
                    const fbBuf = Buffer.from(JSON.stringify(fbBody), 'utf-8');
                    delete context.headers['Content-Length'];
                    context.headers['content-length'] = String(fbBuf.length);
                    logger.info(\`[hub-resilience] Failover \${origBody.model} -> \${fb} (status \${curResp.statusCode})\`);
                    const rFb = await tools.retry(fbBuf);
                    if (rFb && rFb.statusCode < 400) {
                        return rFb;
                    }
                    if (rFb) {
                        curResp = rFb;
                        try { errBuf = await tools.readBody(rFb); } catch {}
                    }
                } catch {}
            }
        }

        return tools.fromBuffer(curResp, errBuf);
    }
`;

  const anchorEnd = '\n}\n//# sourceMappingURL=';
  const fallbackEnd = '\n}\n';
  if (content.includes(anchorEnd)) {
    content = content.replace(anchorEnd, `\n${upstreamMethod}}${anchorEnd.slice(2)}`);
  } else {
    const lastBrace = content.lastIndexOf('}');
    if (lastBrace < 0) {
      console.warn('No se encontró cierre de RequestSanitizerInterceptor');
      return { patched: false, changed: false };
    }
    content = content.slice(0, lastBrace) + '\n' + upstreamMethod + '}\n' + content.slice(lastBrace + 1);
  }

  fs.writeFileSync(pluginPath, content, 'utf8');
  console.log('✓ request-sanitizer.plugin.js parcheado con resiliencia CodeMie Hub (Failover + Reasoning Sanitizer).');
  return { patched: true, changed: true };
}

if (process.argv[1] && process.argv[1].endsWith('patch_proxy_resilience.mjs')) {
  patchProxyResilience();
}
