import fs from 'fs';
import os from 'os';
import path from 'path';

export function patchClaudeProxy() {
  const appDataDir = process.env.APPDATA || path.join(os.homedir(), 'AppData', 'Roaming');
  const pluginPath = path.join(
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
    'plugins',
    'claude-request-normalizer.plugin.js'
  );
  if (!fs.existsSync(pluginPath)) {
    console.warn('Proxy plugin not found at:', pluginPath);
    return false;
  }

  let content = fs.readFileSync(pluginPath, 'utf8');

  // 1. Add fs and path imports if missing
  if (!content.includes("import fs from 'fs';")) {
    content = "import fs from 'fs';\nimport path from 'path';\n" + content;
  }

  // 2. Expand ALLOWED_AGENTS to include all clients including codemie-daemon
  content = content.replace(
    /const ALLOWED_AGENTS = \[[^\]]+\];/,
    "const ALLOWED_AGENTS = ['codemie-claude', 'codemie-copilot', CLAUDE_DESKTOP, VSCODE_CLAUDE_CODE, 'claude-desktop', 'vscode-byok', 'codemie-daemon', 'generic'];"
  );

  // Also remove the throw from createInterceptor so it always activates for proxy
  content = content.replace(
    /if \(!clientType \|\| !ALLOWED_AGENTS\.includes\(clientType\)\) \{\s*throw new Error\([^)]+\);\s*\}/,
    "// Always enabled for CodeMie proxy daemon\n        // clientType check bypassed"
  );

  // 3. Add getHubTargetModel method to ClaudeRequestNormalizerInterceptor if not already present
  if (!content.includes('getHubTargetModel()')) {
    const methodCode = `    getHubTargetModel() {
        try {
            const home = process.env.USERPROFILE || process.env.HOME || '';
            const hubFile = path.join(home, '.claude', 'hub-model.json');
            if (fs.existsSync(hubFile)) {
                const data = JSON.parse(fs.readFileSync(hubFile, 'utf8'));
                if (data.targetModel) return data.targetModel;
            }
        } catch {}
        try {
            const localApp = process.env.LOCALAPPDATA || path.join(process.env.USERPROFILE || process.env.HOME || '', 'AppData', 'Local');
            const stateFile = path.join(localApp, 'Programs', 'CodeMie AI Hub', 'selected_model.json');
            if (fs.existsSync(stateFile)) {
                const data = JSON.parse(fs.readFileSync(stateFile, 'utf8'));
                if (data.model) return data.model;
            }
        } catch {}
        try {
            const home = process.env.USERPROFILE || process.env.HOME || '';
            const cfgFile = path.join(home, '.codemie', 'codemie-cli.config.json');
            if (fs.existsSync(cfgFile)) {
                const cfg = JSON.parse(fs.readFileSync(cfgFile, 'utf8'));
                const active = cfg.activeProfile || 'airun-assistant-vscode';
                const model = cfg.profiles?.[active]?.model;
                if (model) return model;
            }
        } catch {}
        return process.env.CODEMIE_MODEL || 'gpt-6-luna';
    }
`;
    content = content.replace('class ClaudeRequestNormalizerInterceptor {', 'class ClaudeRequestNormalizerInterceptor {\n' + methodCode);
  }

  // 4. In onRequest, check for hub alias
  if (!content.includes('// CodeMie Hub Dynamic Mapping')) {
    const targetHook = `            const requestedModel = typeof body.model === 'string' ? body.model : '';
            const model = requestedModel || this.context.config.model || '';
            if (!model) {
                return;
            }
            // CodeMie Hub Dynamic Mapping for Claude Desktop
            if (requestedModel === 'claude-sonnet-5-5' || requestedModel === 'claude-hub-model') {
                const hubModel = this.getHubTargetModel();
                if (hubModel && hubModel !== requestedModel) {
                    logger.info(\`[claude-request-normalizer] Remapping Hub alias \${requestedModel} -> \${hubModel}\`);
                    body.model = hubModel;
                    const targetCaps = capabilitiesFor(hubModel);
                    handleDeprecatedSamplingParams(body, targetCaps, hubModel);
                    handleUnsupportedEffort(body, targetCaps, hubModel);
                    if (body.thinking) {
                        handleThinkingField(body, targetCaps, hubModel);
                    }
                    const newBodyStr = JSON.stringify(body);
                    context.requestBody = Buffer.from(newBodyStr, 'utf-8');
                    context.headers['content-length'] = String(context.requestBody.length);
                    return;
                }
            }`;
    content = content.replace(
      /const requestedModel = typeof body\.model === 'string' \? body\.model : '';\s*const model = requestedModel \|\| this\.context\.config\.model \|\| '';\s*if \(!model\) \{\s*return;\s*\}/,
      targetHook
    );
  }

  fs.writeFileSync(pluginPath, content, 'utf8');
  console.log('✓ Proxy plugin claude-request-normalizer.plugin.js actualizado con soporte para modelo dinámico.');
  return true;
}

if (process.argv[1] && process.argv[1].endsWith('patch_claude_proxy.mjs')) {
  patchClaudeProxy();
}
