import fs from 'fs';
import path from 'path';
import os from 'os';

const MARKER = '// CodeMie Hub Keep-Alive Stability Patch';

export function patchProxyStability() {
  const appData = process.env.APPDATA || path.join(os.homedir(), 'AppData', 'Roaming');
  const proxyPath = path.join(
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
    'sso.proxy.js'
  );

  if (!fs.existsSync(proxyPath)) {
    console.warn('sso.proxy.js not found at:', proxyPath);
    return { patched: false, changed: false };
  }

  let content = fs.readFileSync(proxyPath, 'utf8');
  if (content.includes(MARKER)) {
    console.log('✓ sso.proxy.js ya tiene el parche de estabilidad Keep-Alive.');
    return { patched: true, changed: false };
  }

  const anchor = '            let eaddrinuseRetries = 0;';
  if (!content.includes(anchor)) {
    console.warn('No se encontró el ancla esperada en sso.proxy.js para aplicar el parche Keep-Alive.');
    return { patched: false, changed: false };
  }

  const patchBlock = [
    `            ${MARKER}`,
    '            this.server.keepAliveTimeout = 120000;',
    '            this.server.headersTimeout = 125000;',
    '            this.server.requestTimeout = 0;',
    anchor
  ].join('\n');

  content = content.replace(anchor, patchBlock);
  fs.writeFileSync(proxyPath, content, 'utf8');
  console.log('✓ sso.proxy.js parcheado con Keep-Alive estable (120s) para evitar cortes de conexión.');
  return { patched: true, changed: true };
}

if (process.argv[1] && process.argv[1].endsWith('patch_proxy_stability.mjs')) {
  patchProxyStability();
}
