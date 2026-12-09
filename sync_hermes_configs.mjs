import fs from "fs";
import path from "path";
import os from "os";
import http from "http";
import { execSync, spawn } from "child_process";
import YAML from "yaml";
import { patchProxyStability } from "./patch_proxy_stability.mjs";

function checkCli(cmd) {
  try {
    execSync(process.platform === "win32" ? `where ${cmd}` : `which ${cmd}`, { stdio: "ignore" });
    return true;
  } catch {
    return false;
  }
}

function openBrowser(url) {
  try {
    if (process.platform === "win32") {
      spawn("explorer.exe", [url], { detached: true, stdio: "ignore" }).unref();
    } else if (process.platform === "darwin") {
      spawn("open", [url], { detached: true, stdio: "ignore" }).unref();
    } else {
      spawn("xdg-open", [url], { detached: true, stdio: "ignore" }).unref();
    }
  } catch (err) {
    console.warn("Aviso al abrir navegador:", err.message);
  }
}

function startNativeSSO(timeoutMs = 120000) {
  return new Promise((resolve) => {
    let resolved = false;
    let server;

    server = http.createServer((req, res) => {
      try {
        const port = server.address().port;
        const url = new URL(req.url || "/", `http://localhost:${port}`);

        let tokenRaw = url.searchParams.get("token") || url.searchParams.get("auth") || url.searchParams.get("data");
        if (!tokenRaw && url.search) {
          const decoded = decodeURIComponent(url.search);
          const match = /(?:^|[?&])token=([^&]+)/.exec(decoded);
          if (match && match[1]) tokenRaw = match[1];
        }

        if (tokenRaw) {
          try {
            const tokenObj = JSON.parse(Buffer.from(tokenRaw, "base64").toString("utf-8"));
            const accessToken = tokenObj?.cookies?.codemie_access_token || tokenObj?.accessToken || tokenObj?.token;

            if (accessToken) {
              res.writeHead(200, { "Content-Type": "text/html; charset=utf-8" });
              res.end(`
                <!DOCTYPE html>
                <html lang="es">
                <head>
                  <meta charset="utf-8">
                  <title>Autenticado - Hermes & CodeMie</title>
                  <style>
                    body { font-family: system-ui, sans-serif; background: #0b0f19; color: #f8fafc; display: flex; align-items: center; justify-content: center; height: 100vh; margin: 0; }
                    .box { background: #1e293b; padding: 2.5rem; border-radius: 1rem; border: 1px solid #10b981; max-width: 480px; text-align: center; box-shadow: 0 10px 25px rgba(0,0,0,0.5); }
                    h1 { color: #34d399; margin-top: 0; }
                    p { color: #94a3b8; line-height: 1.5; }
                  </style>
                </head>
                <body>
                  <div class="box">
                    <h1>✅ ¡Autenticación Exitosa!</h1>
                    <p>Tu cuenta corporativa de <strong>CodeMie</strong> ha sido conectada con Hermes.</p>
                    <p>Puedes cerrar esta pestaña y volver a la terminal.</p>
                  </div>
                  <script>setTimeout(() => { window.close(); }, 2500);</script>
                </body>
                </html>
              `);

              resolved = true;
              setTimeout(() => {
                try { server.close(); } catch {}
              }, 1000);

              resolve({ success: true, accessToken, cookies: tokenObj.cookies });
              return;
            }
          } catch (e) {
            console.error("Error al procesar token:", e.message);
          }
        }

        res.writeHead(400, { "Content-Type": "text/plain; charset=utf-8" });
        res.end("Esperando token de autenticación válido...");
      } catch (err) {
        res.writeHead(500, { "Content-Type": "text/plain; charset=utf-8" });
        res.end("Error procesando solicitud.");
      }
    });

    server.listen(0, "127.0.0.1", () => {
      const port = server.address().port;
      const ssoUrl = `https://codemie.lab.epam.com/code-assistant-api/v1/auth/login/${port}`;
      console.log(`\n======================================================`);
      console.log(`🔐 Abriendo navegador para autenticación SSO con CodeMie...`);
      console.log(`   URL: ${ssoUrl}`);
      console.log(`   (Si tu sesión corporativa está activa, se autenticará automáticamente)`);
      console.log(`======================================================\n`);
      openBrowser(ssoUrl);
    });

    setTimeout(() => {
      if (!resolved) {
        try { server.close(); } catch {}
        resolve(null);
      }
    }, timeoutMs);
  });
}

async function ensureAuthenticated() {
  // 1. Probar si el daemon local de CodeMie Connect / proxy ya responde en el puerto 4001
  try {
    const res = await fetch("http://127.0.0.1:4001/v1/models", {
      headers: { Authorization: "Bearer codemie-proxy" },
      signal: AbortSignal.timeout(2000)
    });
    if (res.ok) {
      const data = await res.json();
      const models = data.data || [];
      console.log(`✓ CodeMie Connect / Proxy activo en 127.0.0.1:4001 (${models.length} modelos detectados).`);
      return {
        type: "proxy",
        baseUrl: "http://127.0.0.1:4001/v1",
        apiKey: "codemie-proxy",
        models
      };
    }
  } catch {}

  // 2. Si no responde en 4001, comprobar si el CLI 'codemie' está instalado en el sistema
  const hasCodemieCli = checkCli("codemie");
  if (hasCodemieCli) {
    console.log("Comprobando estado de sesión con CodeMie CLI...");
    let needsLogin = false;
    try {
      const statusOut = execSync("codemie profile status", { encoding: "utf-8" });
      const isAuth = (statusOut.includes("✓ Authenticated") || statusOut.includes("Authenticated (")) && !statusOut.includes("Not Authenticated");
      if (!isAuth && (statusOut.includes("No SSO credentials") || statusOut.includes("Authentication required") || statusOut.includes("Not Authenticated"))) {
        needsLogin = true;
      }
    } catch (e) {
      const out = (e.stdout || e.message || "").toString();
      const isAuth = (out.includes("✓ Authenticated") || out.includes("Authenticated (")) && !out.includes("Not Authenticated");
      if (!isAuth && (out.includes("No SSO credentials") || out.includes("Authentication required") || out.includes("Not Authenticated"))) {
        needsLogin = true;
      }
    }

    if (needsLogin) {
      console.log("\n=======================================================");
      console.log("🔐 Autenticación requerida para CodeMie.");
      console.log("   Abriendo navegador para inicio de sesión corporativo SSO...");
      console.log("=======================================================\n");
      try {
        execSync("codemie profile login --url https://codemie.lab.epam.com/code-assistant-api", { stdio: "inherit" });
        console.log("✓ Autenticación SSO completada con éxito.");
      } catch (err) {
        console.warn("Aviso durante 'codemie profile login':", err.message);
      }
    }

    // Iniciar el demonio proxy local en el puerto 4001
    try {
      console.log("Iniciando servicio proxy local CodeMie (puerto 4001)...");
      try {
        execSync("codemie proxy start --port 4001", { stdio: "ignore" });
      } catch {}

      // Esperar hasta 6 segundos a que levante
      for (let i = 0; i < 12; i++) {
        await new Promise(r => setTimeout(r, 500));
        try {
          const check = await fetch("http://127.0.0.1:4001/v1/models", {
            headers: { Authorization: "Bearer codemie-proxy" },
            signal: AbortSignal.timeout(1000)
          });
          if (check.ok) {
            const data = await check.json();
            const models = data.data || [];
            console.log(`✓ Proxy local CodeMie activo en 127.0.0.1:4001 (${models.length} modelos listos).`);
            return {
              type: "proxy",
              baseUrl: "http://127.0.0.1:4001/v1",
              apiKey: "codemie-proxy",
              models
            };
          }
        } catch {}
      }
    } catch (err) {
      console.warn("Aviso al iniciar proxy:", err.message);
    }
  }

  // 3. Fallback SSO directo (funciona en cualquier equipo, sin CLI 'codemie')
  console.log("Iniciando flujo de auto-autenticación SSO directa...");
  const ssoResult = await startNativeSSO(90000);

  if (ssoResult && ssoResult.accessToken) {
    console.log("✓ ¡Credenciales SSO corporativas obtenidas con éxito!");
    let models = [];
    try {
      const res = await fetch("https://codemie.lab.epam.com/code-assistant-api/v1/models", {
        headers: { Authorization: `Bearer ${ssoResult.accessToken}` },
        signal: AbortSignal.timeout(5000)
      });
      if (res.ok) {
        const data = await res.json();
        models = data.data || [];
      }
    } catch {}

    return {
      type: "direct",
      baseUrl: "https://codemie.lab.epam.com/code-assistant-api/v1",
      apiKey: ssoResult.accessToken,
      models
    };
  }

  console.warn("⚠️ No se pudo completar la autenticación interactiva. Se usará la configuración local existente.");
  return null;
}

async function main() {
  console.log("=================================================");
  console.log("🔄 Sincronizador Hermes Desktop <-> CodeMie Connect");
  console.log("=================================================");

  const homeDir = os.homedir();
  const localAppData = process.env.LOCALAPPDATA || path.join(homeDir, "AppData", "Local");
  const hermesAppDir = path.join(localAppData, "hermes");
  const hermesDotDir = path.join(homeDir, ".hermes");

  // 0. Aplicar parche de estabilidad Keep-Alive en sso.proxy.js antes de conectar
  try {
    patchProxyStability();
  } catch (e) {
    console.warn("Aviso al parchear estabilidad de proxy:", e.message);
  }

  // 1. Asegurar autenticación SSO
  const authInfo = await ensureAuthenticated();

  let models = authInfo?.models || [];
  let baseUrl = authInfo?.baseUrl || "http://127.0.0.1:4001/v1";
  let apiKey = authInfo?.apiKey || "codemie-proxy";

  if (models.length === 0) {
    try {
      const res = await fetch(`${baseUrl}/models`, {
        headers: { Authorization: `Bearer ${apiKey}` },
        signal: AbortSignal.timeout(2000)
      });
      if (res.ok) {
        const data = await res.json();
        models = data.data || [];
      }
    } catch {}
  }

  if (models.length === 0) {
    console.log("Usando catálogo estándar de modelos CodeMie...");
    const defaultList = [
      "gpt-6-luna",
      "claude-sonnet-4-5-20250929", "claude-4-5-sonnet", "claude-sonnet-4-6", "claude-sonnet-5",
      "claude-opus-4-6", "claude-opus-5", "claude-haiku-4-5-20251001",
      "gpt-5-2025-08-07", "gpt-5-mini-2025-08-07", "gpt-4.1", "gpt-4.1-mini",
      "gemini-3.8-flash", "gemini-3.7-flash", "deepseek-v4-pro", "o3-mini", "o1"
    ];
    models = defaultList.map(id => ({ id }));
  }

  const modelIds = models.map(m => (typeof m === 'object' && m ? (m.id || m.name) : m)).filter(Boolean);
  const requestedModel = process.argv[2] || process.env.CODEMIE_MODEL || "gpt-6-luna";
  if (requestedModel && !modelIds.includes(requestedModel)) {
    modelIds.unshift(requestedModel);
  }
  const defaultModel = requestedModel;

  const modelsDict = {};
  for (const id of modelIds) {
    modelsDict[id] = {};
  }

  const codemieProviderConfig = {
    name: "CodeMie",
    base_url: baseUrl,
    api_mode: "chat_completions",
    discover_models: true,
    key_env: "HERMES_CODEMIE_API_KEY",
    api_key: apiKey,
    model: defaultModel,
    models: modelsDict
  };

  // 2. Directorios donde configurar Hermes (raíz + todos los perfiles existentes)
  const targetDirs = [hermesAppDir, hermesDotDir];
  const profilesRoot = path.join(hermesAppDir, "profiles");
  if (fs.existsSync(profilesRoot)) {
    try {
      for (const entry of fs.readdirSync(profilesRoot, { withFileTypes: true })) {
        if (entry.isDirectory()) {
          const profDir = path.join(profilesRoot, entry.name);
          if (fs.existsSync(path.join(profDir, "config.yaml"))) {
            targetDirs.push(profDir);
          }
        }
      }
    } catch (e) {
      console.warn(`  (Aviso listando perfiles Hermes: ${e.message})`);
    }
  }

  for (const dir of targetDirs) {
    if (!fs.existsSync(dir)) {
      try {
        fs.mkdirSync(dir, { recursive: true });
      } catch (e) {
        continue;
      }
    }

    const isRootDir = dir === hermesAppDir || dir === hermesDotDir;
    const configFile = path.join(dir, "config.yaml");
    const envFile = path.join(dir, ".env");

    // A) Actualizar config.yaml (fusionando claves duplicadas como 'providers')
    let configObj = {};
    if (fs.existsSync(configFile)) {
      try {
        const raw = fs.readFileSync(configFile, "utf8");
        configObj = YAML.parse(raw, { uniqueKeys: false }) || {};
      } catch (e) {
        console.warn(`  (Aviso parseando ${configFile}: ${e.message})`);
        configObj = {};
      }
    }

    if (!configObj.providers || typeof configObj.providers !== "object") {
      configObj.providers = {};
    }

    configObj.providers.codemie = codemieProviderConfig;

    configObj.model = {
      default: defaultModel,
      provider: "codemie",
      base_url: baseUrl,
      api_mode: "chat_completions",
      key_env: "HERMES_CODEMIE_API_KEY",
      api_key: apiKey
    };

    if (!configObj.agent || typeof configObj.agent !== "object") {
      configObj.agent = {};
    }
    configObj.agent.api_max_retries = Math.max(Number(configObj.agent.api_max_retries || 0), 6);

    fs.writeFileSync(configFile, YAML.stringify(configObj), "utf8");
    console.log(`✓ Archivo config.yaml actualizado: ${configFile}`);

    // B) Actualizar .env (siempre en raíz, y en perfiles si existe)
    if (isRootDir || fs.existsSync(envFile)) {
      let envContent = "";
      if (fs.existsSync(envFile)) {
        envContent = fs.readFileSync(envFile, "utf8");
      }

      if (!envContent.includes("HERMES_CODEMIE_API_KEY=")) {
        envContent += `\nHERMES_CODEMIE_API_KEY=${apiKey}\n`;
      } else {
        envContent = envContent.replace(/HERMES_CODEMIE_API_KEY=.*/g, `HERMES_CODEMIE_API_KEY=${apiKey}`);
      }

      if (!envContent.includes("CODEMIE_API_KEY=")) {
        envContent += `CODEMIE_API_KEY=${apiKey}\n`;
      } else {
        envContent = envContent.replace(/CODEMIE_API_KEY=.*/g, `CODEMIE_API_KEY=${apiKey}`);
      }

      if (!envContent.includes("OPENAI_API_BASE=")) {
        envContent += `OPENAI_API_BASE=${baseUrl}\n`;
      } else {
        envContent = envContent.replace(/OPENAI_API_BASE=.*/g, `OPENAI_API_BASE=${baseUrl}`);
      }

      fs.writeFileSync(envFile, envContent.trim() + "\n", "utf8");
      console.log(`✓ Archivo .env actualizado: ${envFile}`);
    }
  }

  // 3. Actualizar provider_models_cache.json en Hermes AppDir
  try {
    const cacheFile = path.join(hermesAppDir, "provider_models_cache.json");
    let cacheData = {};
    if (fs.existsSync(cacheFile)) {
      try {
        cacheData = JSON.parse(fs.readFileSync(cacheFile, "utf8"));
      } catch (e) {
        cacheData = {};
      }
    }

    cacheData["codemie"] = {
      fp: apiKey === "codemie-proxy" ? "keyless:codemie" : `bearer:${apiKey.slice(0, 10)}`,
      at: Math.floor(Date.now() / 1000),
      models: modelIds
    };

    fs.writeFileSync(cacheFile, JSON.stringify(cacheData, null, 2), "utf8");
    console.log(`✓ Caché de modelos Hermes actualizada: ${cacheFile}`);
  } catch (e) {
    console.warn(`  (Aviso provider_models_cache.json: ${e.message})`);
  }

  // 4. Actualizar y sanear auth.json en Hermes AppDir (pool custom:codemie)
  try {
    const authFile = path.join(hermesAppDir, "auth.json");
    let authData = { version: 1, providers: {}, credential_pool: {} };
    if (fs.existsSync(authFile)) {
      try {
        authData = JSON.parse(fs.readFileSync(authFile, "utf8"));
      } catch (e) {}
    }

    if (!authData.credential_pool || typeof authData.credential_pool !== "object") {
      authData.credential_pool = {};
    }

    // Eliminar clave errónea 'codemie' que provocaba tormentas de bloqueo de log en Hermes
    if ("codemie" in authData.credential_pool) {
      delete authData.credential_pool["codemie"];
    }

    const existingPool = Array.isArray(authData.credential_pool["custom:codemie"])
      ? authData.credential_pool["custom:codemie"]
      : [];
    const existingEntry = existingPool[0] || {};

    authData.credential_pool["custom:codemie"] = [
      {
        id: existingEntry.id || "codemie-main",
        label: existingEntry.label || "CodeMie",
        auth_type: "api_key",
        priority: 0,
        source: existingEntry.source || "config:CodeMie",
        last_status: null,
        last_status_at: null,
        last_error_code: null,
        last_error_reason: null,
        last_error_message: null,
        last_error_reset_at: null,
        base_url: baseUrl,
        request_count: Number(existingEntry.request_count || 0),
        secret_fingerprint: existingEntry.secret_fingerprint || "sha256:codemieproxy"
      }
    ];
    authData.updated_at = new Date().toISOString();

    fs.writeFileSync(authFile, JSON.stringify(authData, null, 2), "utf8");
    console.log(`✓ auth.json de Hermes saneado (custom:codemie): ${authFile}`);
  } catch (e) {
    console.warn(`  (Aviso auth.json Hermes: ${e.message})`);
  }

  console.log("\n=================================================");
  console.log("✨ ¡Sincronización con Hermes Desktop completada!");
  console.log(`   Endpoint: ${baseUrl}`);
  console.log(`   Modelo por defecto: ${defaultModel}`);
  console.log(`   Total modelos CodeMie vinculados: ${modelIds.length}`);
  console.log("=================================================");
}

main().catch(err => {
  console.error("Error al sincronizar Hermes:", err);
  process.exit(1);
});
