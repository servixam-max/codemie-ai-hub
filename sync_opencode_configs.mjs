import fs from "fs";
import path from "path";
import os from "os";
import http from "http";
import { execSync, spawn } from "child_process";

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
      // explorer.exe on Windows opens default user browser reliably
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
                  <title>Autenticado - OpenCode & CodeMie</title>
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
                    <p>Tu cuenta corporativa de <strong>CodeMie</strong> ha sido conectada correctamente.</p>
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
        execSync("codemie setup", { stdio: "inherit" });
        console.log("✓ Asistente codemie setup completado.");
      } catch (err) {
        console.warn("Aviso durante 'codemie setup':", err.message);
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
    // Consultar modelos directamente desde el endpoint upstream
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
  console.log("🔄 Sincronizador OpenCode <-> CodeMie Connect");
  console.log("=================================================");

  const homeDir = os.homedir();
  const cwd = process.cwd();

  // 1. Asegurar autenticación SSO
  const authInfo = await ensureAuthenticated();

  let models = authInfo?.models || [];
  let baseUrl = authInfo?.baseUrl || "http://127.0.0.1:4001/v1";
  let apiKey = authInfo?.apiKey || "codemie-proxy";

  // Si aún no tenemos modelos, intentar consulta rápida a 127.0.0.1:4001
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

  // Fallback de catálogo si estuviera fuera de línea
  if (models.length === 0) {
    console.log("Cargando catálogo estándar de modelos CodeMie...");
    const defaultList = [
      "gpt-6-luna",
      "claude-sonnet-4-5-20250929", "claude-4-5-sonnet", "claude-sonnet-4-6", "claude-sonnet-5",
      "claude-opus-4-6", "claude-opus-5", "claude-haiku-4-5-20251001",
      "gpt-5-2025-08-07", "gpt-5-mini-2025-08-07", "gpt-4.1", "gpt-4.1-mini",
      "gemini-3.8-flash", "gemini-3.7-flash", "deepseek-v4-pro", "o3-mini", "o1"
    ];
    models = defaultList.map(id => ({ id }));
  }

  console.log(`✓ Total de modelos CodeMie vinculados: ${models.length}`);

  const modelsDict = {};
  for (const m of models) {
    let friendlyName = m.id
      .replace(/-/g, " ")
      .replace(/\b\w/g, l => l.toUpperCase())
      .replace(/Gpt/g, "GPT")
      .replace(/Claude/g, "Claude")
      .replace(/Deepseek/g, "DeepSeek");
    modelsDict[m.id] = { name: friendlyName };
  }

  const requestedModel = process.argv[2] || process.env.CODEMIE_MODEL || "gpt-6-luna";
  if (requestedModel && !modelsDict[requestedModel]) {
    modelsDict[requestedModel] = { name: requestedModel };
  }
  const defaultModel = modelsDict[requestedModel] ? requestedModel : "gpt-6-luna";

  const opencodeConfig = {
    "$schema": "https://opencode.ai/config.json",
    "model": `codemie/${defaultModel}`,
    "provider": {
      "codemie": {
        "npm": "@ai-sdk/openai-compatible",
        "name": "CodeMie",
        "options": {
          "baseURL": baseUrl
        },
        "models": modelsDict
      }
    }
  };

  const configJson = JSON.stringify(opencodeConfig, null, 2);

  const targetFiles = [
    path.join(homeDir, ".config", "opencode", "opencode.json"),
    path.join(homeDir, ".config", "opencode", "opencode.jsonc"),
    path.join(homeDir, ".opencode", "opencode.json"),
    path.join(homeDir, ".opencode", "opencode.jsonc"),
    path.join(cwd, "opencode.json"),
    path.join(cwd, "opencode.jsonc")
  ];

  for (const file of targetFiles) {
    try {
      const dir = path.dirname(file);
      if (!fs.existsSync(dir)) {
        fs.mkdirSync(dir, { recursive: true });
      }
      fs.writeFileSync(file, configJson, "utf8");
      console.log(`✓ Archivo configurado: ${file}`);
    } catch (e) {
      console.warn(`  (Omitiendo ${file}: ${e.message})`);
    }
  }

  // Actualizar auth.json
  try {
    const authDir = path.join(homeDir, ".local", "share", "opencode");
    if (!fs.existsSync(authDir)) {
      fs.mkdirSync(authDir, { recursive: true });
    }
    const authPath = path.join(authDir, "auth.json");
    let authData = {};
    if (fs.existsSync(authPath)) {
      try {
        authData = JSON.parse(fs.readFileSync(authPath, "utf8"));
      } catch (e) {
        authData = {};
      }
    }

    authData["codemie"] = {
      "type": "api",
      "key": apiKey
    };

    fs.writeFileSync(authPath, JSON.stringify(authData, null, 2), "utf8");
    console.log(`✓ Credenciales guardadas en: ${authPath}`);
  } catch (e) {
    console.warn(`  (Aviso auth.json: ${e.message})`);
  }

  console.log("\n=================================================");
  console.log("✨ ¡Listo! OpenCode Desktop y CLI han sido configurados.");
  console.log(`   Endpoint: ${baseUrl}`);
  console.log(`   Modelo predeterminado: ${defaultModel}`);
  console.log("   Si tienes OpenCode Desktop abierto, reinícialo para ver los modelos.");
  console.log("=================================================");
}

main().catch(err => {
  console.error("Error al sincronizar:", err);
  process.exit(1);
});
