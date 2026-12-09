import fs from "fs";
import os from "os";
import path from "path";
import { execSync } from "child_process";

const rootDir = process.cwd();
const devDir = path.dirname(rootDir);
const stagingDir = path.join(devDir, "staging");
const desktopCandidates = [
  path.join(os.homedir(), "OneDrive - EPAM", "Desktop"),
  path.join(os.homedir(), "OneDrive", "Desktop"),
  path.join(os.homedir(), "Desktop"),
];
const desktopDir = desktopCandidates.find((d) => fs.existsSync(d)) || desktopCandidates[2];

function writeCrlf(filePath, lines) {
  const content = lines.join("\r\n") + "\r\n";
  fs.writeFileSync(filePath, content, { encoding: "utf8" });
  console.log(`✓ Creado ${path.basename(filePath)} con CRLF (${content.length} bytes)`);
}

function copyDirRecursive(src, dest) {
  if (!fs.existsSync(dest)) {
    fs.mkdirSync(dest, { recursive: true });
  }
  const entries = fs.readdirSync(src, { withFileTypes: true });
  for (const entry of entries) {
    const srcPath = path.join(src, entry.name);
    const destPath = path.join(dest, entry.name);
    if (entry.isDirectory()) {
      copyDirRecursive(srcPath, destPath);
    } else {
      fs.copyFileSync(srcPath, destPath);
    }
  }
}

async function main() {
  console.log("==================================================");
  console.log("📦 Generador de Paquetes Separados (OpenCode / Hermes)");
  console.log("==================================================");

  // Limpiar staging anterior si existe
  if (fs.existsSync(stagingDir)) {
    fs.rmSync(stagingDir, { recursive: true, force: true });
  }
  fs.mkdirSync(stagingDir, { recursive: true });

  const stagingOpenCode = path.join(stagingDir, "opencode-codemie");
  const stagingHermes = path.join(stagingDir, "hermes-codemie");
  fs.mkdirSync(stagingOpenCode, { recursive: true });
  fs.mkdirSync(stagingHermes, { recursive: true });

  // ====================================================
  // 1. PAQUETE OPENCODE
  // ====================================================
  console.log("\n[1/2] Preparando paquete OpenCode...");

  // Iniciar-OpenCode.bat
  writeCrlf(path.join(stagingOpenCode, "Iniciar-OpenCode.bat"), [
    "@echo off",
    "chcp 65001 >nul",
    "title OpenCode ^& CodeMie - Panel de Integracion",
    "color 0B",
    "cls",
    "",
    "echo ======================================================================",
    "echo    ____                    ______          __     ",
    "echo   / __ \\____  ___  ____   / ____/___  ____/ /__   ",
    "echo  / / / / __ \\/ _ \\/ __ \\ / /   / __ \\/ __  / _ \\  ",
    "echo / /_/ / /_/ /  __/ / / // /___/ /_/ / /_/ /  __/  ",
    "echo \\____/ .___/\\___/_/ /_/ \\____/\\____/\\__,_/\\___/   ",
    "echo     /_/  x  C O D E M I E   S T U D I O           ",
    "echo ======================================================================",
    "echo.",
    "",
    "echo [1/3] Verificando entorno Node.js...",
    "where node >nul 2>nul",
    "if %errorlevel% neq 0 (",
    "    color 0C",
    "    echo [ERROR] Node.js no esta instalado o no se encuentra en el PATH.",
    "    echo Por favor instala Node.js (version 18 o superior) desde https://nodejs.org",
    "    echo.",
    "    pause",
    "    exit /b 1",
    ")",
    "echo       - Node.js detectado correctamente.",
    "",
    "echo [2/3] Sincronizando modelos con OpenCode Desktop y CLI...",
    "node sync_opencode_configs.mjs",
    "",
    "echo [3/3] Iniciando panel de control web y puente OpenAI...",
    "echo.",
    "echo ======================================================================",
    "echo   Panel Web:     http://localhost:3000",
    "echo   Puente OpenAI: http://localhost:3000/v1",
    "echo ======================================================================",
    "echo.",
    "echo Para detener la aplicacion, presiona Ctrl + C o cierra esta ventana.",
    "echo.",
    "node dist/index.js",
    "",
    "pause"
  ]);

  // Sincronizar-OpenCode.bat
  writeCrlf(path.join(stagingOpenCode, "Sincronizar-OpenCode.bat"), [
    "@echo off",
    "chcp 65001 >nul",
    "title OpenCode ^& CodeMie - Sincronizar Modelos",
    "color 0A",
    "cls",
    "",
    "echo ======================================================================",
    "echo    Sincronizador Rapido OpenCode + CodeMie",
    "echo ======================================================================",
    "echo.",
    "",
    "where node >nul 2>nul",
    "if %errorlevel% neq 0 (",
    "    color 0C",
    "    echo [ERROR] Node.js no esta instalado o no se encuentra en el PATH.",
    "    echo Por favor instala Node.js desde https://nodejs.org",
    "    echo.",
    "    pause",
    "    exit /b 1",
    ")",
    "",
    "node sync_opencode_configs.mjs",
    "",
    "echo.",
    "echo Presiona cualquier tecla para salir...",
    "pause >nul"
  ]);

  // Copiar archivos de soporte de OpenCode
  fs.copyFileSync(path.join(rootDir, "sync_opencode_configs.mjs"), path.join(stagingOpenCode, "sync_opencode_configs.mjs"));
  fs.copyFileSync(path.join(rootDir, "package.json"), path.join(stagingOpenCode, "package.json"));
  fs.copyFileSync(path.join(rootDir, "package-lock.json"), path.join(stagingOpenCode, "package-lock.json"));
  fs.copyFileSync(path.join(rootDir, "tsconfig.json"), path.join(stagingOpenCode, "tsconfig.json"));
  fs.copyFileSync(path.join(rootDir, "opencode.json"), path.join(stagingOpenCode, "opencode.json"));
  fs.copyFileSync(path.join(rootDir, "opencode.jsonc"), path.join(stagingOpenCode, "opencode.jsonc"));
  copyDirRecursive(path.join(rootDir, "dist"), path.join(stagingOpenCode, "dist"));
  copyDirRecursive(path.join(rootDir, "public"), path.join(stagingOpenCode, "public"));
  copyDirRecursive(path.join(rootDir, "src"), path.join(stagingOpenCode, "src"));
  copyDirRecursive(path.join(rootDir, "node_modules"), path.join(stagingOpenCode, "node_modules"));

  // INSTRUCCIONES-OPENCODE.md
  fs.writeFileSync(path.join(stagingOpenCode, "INSTRUCCIONES-OPENCODE.md"), `# 🚀 OpenCode + CodeMie Connect

Este paquete conecta **OpenCode** (Desktop y CLI) con tu cuenta de **CodeMie Connect** para darte acceso a todos tus modelos (Claude 4.5 Sonnet, GPT-5, Gemini 3.7 Flash, DeepSeek, etc.).

## ⚡ Inicio Rápido (1 Clic)
1. Asegúrate de tener **CodeMie Connect** abierto en tu PC con tu sesión iniciada.
2. Haz doble clic en:
   👉 **\`Iniciar-OpenCode.bat\`**
   *(Abre el panel de control web en http://localhost:3000 y sincroniza OpenCode automáticamente)*.

## 🛠️ ¿Solo quieres sincronizar sin abrir el navegador?
- Haz doble clic en:
   👉 **\`Sincronizar-OpenCode.bat\`**
- Abre **OpenCode Desktop**: ya verás **CodeMie** con todos tus modelos activos.

## 🖥️ Uso en Terminal (CLI)
\`\`\`bash
opencode models
opencode run -m codemie/claude-sonnet-4-5-20250929 "Tu consulta"
\`\`\`
`, "utf8");

  // ====================================================
  // 2. PAQUETE HERMES
  // ====================================================
  console.log("\n[2/2] Preparando paquete Hermes...");

  // Sincronizar-Hermes.bat
  writeCrlf(path.join(stagingHermes, "Sincronizar-Hermes.bat"), [
    "@echo off",
    "chcp 65001 >nul",
    "title Hermes Desktop ^& CodeMie - Sincronizar Modelos",
    "color 0B",
    "cls",
    "",
    "echo ======================================================================",
    "echo    ____  __                                    ",
    "echo   / / / / /___  _________ ___  ___  _____      ",
    "echo  / /_/ / / _ \\/ ___/ __ `__ \\/ _ \\/ ___/       ",
    "echo / __  / /  __/ /  / / / / / /  __(__  )        ",
    "echo/_/ /_/_/\\___/_/  /_/ /_/ /_/\\___/____/         ",
    "echo    x   C O D E M I E   S T U D I O             ",
    "echo ======================================================================",
    "echo.",
    "",
    "where node >nul 2>nul",
    "if %errorlevel% neq 0 (",
    "    color 0C",
    "    echo [ERROR] Node.js no esta instalado o no se encuentra en el PATH.",
    "    echo Por favor instala Node.js desde https://nodejs.org",
    "    echo.",
    "    pause",
    "    exit /b 1",
    ")",
    "",
    "echo Sincronizando CodeMie Connect con Hermes Desktop y CLI...",
    "echo.",
    "node sync_hermes_configs.mjs",
    "",
    "echo.",
    "echo Presiona cualquier tecla para salir...",
    "pause >nul"
  ]);

  // Probar-Hermes.bat
  writeCrlf(path.join(stagingHermes, "Probar-Hermes.bat"), [
    "@echo off",
    "chcp 65001 >nul",
    "title Hermes - Probar Conexion con CodeMie",
    "color 0A",
    "cls",
    "",
    "echo ======================================================================",
    "echo    Prueba de Conexion Hermes CLI + CodeMie Connect",
    "echo ======================================================================",
    "echo.",
    "",
    "echo Enviando prompt de prueba a traves de CodeMie...",
    "echo.",
    "hermes -z \"Responde unicamente: Conexion con CodeMie exitosa\"",
    "",
    "echo.",
    "pause"
  ]);

  // Copiar archivos de soporte de Hermes
  fs.copyFileSync(path.join(rootDir, "sync_hermes_configs.mjs"), path.join(stagingHermes, "sync_hermes_configs.mjs"));
  fs.copyFileSync(path.join(rootDir, "package.json"), path.join(stagingHermes, "package.json"));
  copyDirRecursive(path.join(rootDir, "node_modules"), path.join(stagingHermes, "node_modules"));

  // INSTRUCCIONES-HERMES.md
  fs.writeFileSync(path.join(stagingHermes, "INSTRUCCIONES-HERMES.md"), `# ☤ Hermes Desktop / Hermes Agent + CodeMie Connect

Este paquete conecta **Hermes Desktop** (y Hermes CLI) con tu cuenta de **CodeMie Connect** para darte acceso a todos tus modelos (Claude 4.5 Sonnet, GPT-5, Gemini 3.7 Flash, DeepSeek, etc.).

## ⚡ Inicio Rápido (1 Clic)
1. Asegúrate de tener **CodeMie Connect** abierto en tu PC con tu sesión iniciada.
2. Haz doble clic en:
   👉 **\`Sincronizar-Hermes.bat\`**
   *(Configura automáticamente \`config.yaml\`, credenciales \`.env\`, caché de modelos y \`auth.json\` de Hermes)*.

## 🧪 Comprobar que funciona
- Haz doble clic en:
   👉 **\`Probar-Hermes.bat\`**
   *(Envía una consulta de prueba a CodeMie y muestra la respuesta en pantalla)*.

## 💻 Uso en Hermes Desktop
1. Abre **Hermes Desktop**.
2. En el selector de modelos o en Ajustes verás **CodeMie** como proveedor activo con todos sus modelos.
3. ¡Listo para trabajar!

## 🖥️ Uso en Terminal (Hermes CLI)
\`\`\`bash
hermes -z "Tu consulta aquí"
hermes -m claude-sonnet-4-5-20250929 -z "Tu consulta aquí"
\`\`\`
`, "utf8");

  // También sincronizar las versiones de los .bat en la raíz de opencode-project con CRLF
  writeCrlf(path.join(rootDir, "Iniciar-OpenCode-Auth.bat"), [
    "@echo off",
    "chcp 65001 >nul",
    "title OpenCode ^& CodeMie - Panel de Integracion",
    "color 0B",
    "cls",
    "",
    "echo ======================================================================",
    "echo    ____                    ______          __     ",
    "echo   / __ \\____  ___  ____   / ____/___  ____/ /__   ",
    "echo  / / / / __ \\/ _ \\/ __ \\ / /   / __ \\/ __  / _ \\  ",
    "echo / /_/ / /_/ /  __/ / / // /___/ /_/ / /_/ /  __/  ",
    "echo \\____/ .___/\\___/_/ /_/ \\____/\\____/\\__,_/\\___/   ",
    "echo     /_/  x  C O D E M I E   S T U D I O           ",
    "echo ======================================================================",
    "echo.",
    "",
    "echo [1/3] Verificando entorno Node.js...",
    "where node >nul 2>nul",
    "if %errorlevel% neq 0 (",
    "    color 0C",
    "    echo [ERROR] Node.js no esta instalado o no se encuentra en el PATH.",
    "    echo Por favor instala Node.js desde https://nodejs.org",
    "    echo.",
    "    pause",
    "    exit /b 1",
    ")",
    "",
    "echo [2/3] Sincronizando modelos con OpenCode...",
    "node sync_opencode_configs.mjs",
    "",
    "echo [3/3] Iniciando aplicacion...",
    "node dist/index.js",
    "",
    "pause"
  ]);

  writeCrlf(path.join(rootDir, "Sincronizar-OpenCode.bat"), [
    "@echo off",
    "chcp 65001 >nul",
    "title OpenCode ^& CodeMie - Sincronizar Modelos",
    "color 0A",
    "cls",
    "",
    "where node >nul 2>nul",
    "if %errorlevel% neq 0 (",
    "    color 0C",
    "    echo [ERROR] Node.js no esta instalado o no se encuentra en el PATH.",
    "    pause",
    "    exit /b 1",
    ")",
    "",
    "node sync_opencode_configs.mjs",
    "echo.",
    "pause"
  ]);

  writeCrlf(path.join(rootDir, "Sincronizar-Hermes.bat"), [
    "@echo off",
    "chcp 65001 >nul",
    "title Hermes ^& CodeMie - Sincronizar Modelos",
    "color 0B",
    "cls",
    "",
    "where node >nul 2>nul",
    "if %errorlevel% neq 0 (",
    "    color 0C",
    "    echo [ERROR] Node.js no esta instalado o no se encuentra en el PATH.",
    "    pause",
    "    exit /b 1",
    ")",
    "",
    "node sync_hermes_configs.mjs",
    "echo.",
    "pause"
  ]);

  // ====================================================
  // 3. COMPRIMIR EN ZIP CADA PAQUETE
  // ====================================================
  console.log("\n[3/3] Comprimiendo archivos ZIP independientes...");

  const zipOpenCodeDev = path.join(devDir, "opencode-codemie.zip");
  const zipHermesDev = path.join(devDir, "hermes-codemie.zip");

  // Eliminar zips previos si existen
  [zipOpenCodeDev, zipHermesDev].forEach(z => {
    if (fs.existsSync(z)) fs.rmSync(z, { force: true });
  });

  execSync(`tar.exe -a -c -f "${zipOpenCodeDev}" -C "${stagingDir}" opencode-codemie`);
  console.log(`✓ Creado ${zipOpenCodeDev} (${(fs.statSync(zipOpenCodeDev).size / 1024 / 1024).toFixed(2)} MB)`);

  execSync(`tar.exe -a -c -f "${zipHermesDev}" -C "${stagingDir}" hermes-codemie`);
  console.log(`✓ Creado ${zipHermesDev} (${(fs.statSync(zipHermesDev).size / 1024 / 1024).toFixed(2)} MB)`);

  // Copiar al Escritorio
  const zipOpenCodeDesktop = path.join(desktopDir, "opencode-codemie.zip");
  const zipHermesDesktop = path.join(desktopDir, "hermes-codemie.zip");

  fs.copyFileSync(zipOpenCodeDev, zipOpenCodeDesktop);
  fs.copyFileSync(zipHermesDev, zipHermesDesktop);

  // Copiar también a la raíz de opencode-project para fácil acceso
  fs.copyFileSync(zipOpenCodeDev, path.join(rootDir, "opencode-codemie.zip"));
  fs.copyFileSync(zipHermesDev, path.join(rootDir, "hermes-codemie.zip"));

  console.log(`✓ Copiados al Escritorio:`);
  console.log(`   - ${zipOpenCodeDesktop}`);
  console.log(`   - ${zipHermesDesktop}`);

  console.log("\n==================================================");
  console.log("✨ ¡Proceso completado con éxito!");
  console.log("==================================================");
}

main().catch(err => {
  console.error("Error:", err);
  process.exit(1);
});
