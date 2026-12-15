import fs from 'fs';
import os from 'os';
import path from 'path';

const MARKER_V1 = '// CodeMie Hub Resilience Patch v1';
const MARKER_V2 = '// CodeMie Hub Resilience Patch v2';
const TELEMETRY_CALL = '        _recordHubRequestFromContext(context);';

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
  if (content.includes(MARKER_V2)) {
    console.log('✓ request-sanitizer.plugin.js ya tiene el parche de resiliencia v2 (Failover + Sanitizado + Telemetría).');
    return { patched: true, changed: false };
  }

  // Limpiar parche v1 previo si existiera para actualizar limpiamente a v2
  if (content.includes(MARKER_V1)) {
    content = content.replace(
      /\n\/\/ CodeMie Hub Resilience Patch v1[\s\S]*?(?=\nclass RequestSanitizerInterceptor \{)/,
      '\n'
    );
    content = content.replace(
      /\n    async onUpstreamResponse\(context, response, tools\) \{[\s\S]*?\n    \}\n(?=\})/,
      '\n'
    );
  }

  if (!content.includes("import fs from 'fs';")) {
    content = "import fs from 'fs';\nimport os from 'os';\nimport path from 'path';\n" + content;
  }

  content = content.replace(
    /clients\s*=\s*ALLOWED_AGENTS\s*;/,
    'clients = undefined; // CodeMie Hub: active for all proxy clients'
  );

  const onReqAnchor = '    async onRequest(context) {';
  if (content.includes(onReqAnchor)) {
    let injected = '';
    if (!content.includes('_recordHubRequestFromContext(context)')) {
      injected += `${TELEMETRY_CALL}\n`;
    }
    if (!content.includes('if (!ALLOWED_AGENTS.includes(context.agentName))')) {
      injected += '        if (!ALLOWED_AGENTS.includes(context.agentName)) return;\n';
    }
    if (injected) {
      content = content.replace(onReqAnchor, `${onReqAnchor}\n${injected.trimEnd()}`);
    }
  }

  const helperAndHook = `
${MARKER_V2}
let _hubResCache = null;
let _hubResCacheTs = 0;
let _hubTelState = null;
let _hubTelMtime = 0;
let _hubTelTimer = null;
function _hubTelemetryPath() {
    return path.join(os.homedir(), '.codemie', 'hub-telemetry.json');
}
function _freshTelemetryState() {
    return {
        session_started: new Date().toISOString(),
        last_event_at: '',
        requests_total: 0,
        sanitized_count: 0,
        failovers_count: 0,
        errors_total: 0,
        by_model: {}
    };
}
function _flushHubTelemetry() {
    if (!_hubTelState) return;
    try {
        const telFile = _hubTelemetryPath();
        fs.mkdirSync(path.dirname(telFile), { recursive: true });
        const tmp = telFile + '.tmp';
        fs.writeFileSync(tmp, JSON.stringify(_hubTelState, null, 2), 'utf8');
        fs.renameSync(tmp, telFile);
        try { _hubTelMtime = fs.statSync(telFile).mtimeMs; } catch {}
    } catch {}
}
function _recordHubTelemetry(eventType, modelName) {
    try {
        const telFile = _hubTelemetryPath();
        let diskMtime = 0;
        try { diskMtime = fs.statSync(telFile).mtimeMs; } catch {}
        if (!_hubTelState || (diskMtime && diskMtime !== _hubTelMtime)) {
            if (diskMtime) {
                try {
                    const raw = JSON.parse(fs.readFileSync(telFile, 'utf8'));
                    _hubTelState = { ..._freshTelemetryState(), ...(raw && typeof raw === 'object' ? raw : {}) };
                    if (!_hubTelState.by_model || typeof _hubTelState.by_model !== 'object') _hubTelState.by_model = {};
                    _hubTelMtime = diskMtime;
                } catch {
                    _hubTelState = _freshTelemetryState();
                }
            } else {
                _hubTelState = _freshTelemetryState();
            }
        }
        const m = String(modelName || '').trim().slice(0, 96);
        _hubTelState.last_event_at = new Date().toISOString();
        if (eventType === 'request') {
            _hubTelState.requests_total = (_hubTelState.requests_total || 0) + 1;
            if (m) _hubTelState.by_model[m] = (_hubTelState.by_model[m] || 0) + 1;
        } else if (eventType === 'sanitized') {
            _hubTelState.sanitized_count = (_hubTelState.sanitized_count || 0) + 1;
        } else if (eventType === 'failover') {
            _hubTelState.failovers_count = (_hubTelState.failovers_count || 0) + 1;
            if (m) _hubTelState.by_model[m] = (_hubTelState.by_model[m] || 0) + 1;
        } else if (eventType === 'error') {
            _hubTelState.errors_total = (_hubTelState.errors_total || 0) + 1;
        }
        if (eventType !== 'request' || _hubTelState.requests_total <= 2) {
            if (_hubTelTimer) { clearTimeout(_hubTelTimer); _hubTelTimer = null; }
            _flushHubTelemetry();
        } else if (!_hubTelTimer) {
            _hubTelTimer = setTimeout(() => { _hubTelTimer = null; _flushHubTelemetry(); }, 1000);
            if (_hubTelTimer.unref) _hubTelTimer.unref();
        }
    } catch {}
}
function _recordHubRequestFromContext(context) {
    try {
        const urlPath = String(context?.url || '').split('?')[0].replace(/\\/+$/, '');
        if (!urlPath.endsWith('/chat/completions') && !urlPath.endsWith('/messages') && !urlPath.endsWith('/responses')) return;
        let modelName = '';
        if (context?.requestBody) {
            try {
                const parsed = JSON.parse(context.requestBody.toString('utf8'));
                if (parsed && typeof parsed.model === 'string') modelName = parsed.model;
            } catch {}
        }
        _recordHubTelemetry('request', modelName);
    } catch {}
}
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
                        _recordHubTelemetry('sanitized', origBody.model);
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
                        _recordHubTelemetry('failover', fb);
                        return rFb;
                    }
                    if (rFb) {
                        curResp = rFb;
                        try { errBuf = await tools.readBody(rFb); } catch {}
                    }
                } catch {}
            }
        }

        _recordHubTelemetry('error', origBody.model);
        return tools.fromBuffer(curResp, errBuf);
    }
`;

  const anchorEnd = '\n}\n//# sourceMappingURL=';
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
  console.log('✓ request-sanitizer.plugin.js parcheado con resiliencia v2 CodeMie Hub (Failover + Sanitizado + Telemetría).');
  return { patched: true, changed: true };
}

if (process.argv[1] && process.argv[1].endsWith('patch_proxy_resilience.mjs')) {
  patchProxyResilience();
}
