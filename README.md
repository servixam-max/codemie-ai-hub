# CodeMie AI Hub v10.0

Suite nativa de escritorio para Windows (Edge WebView2 + bandeja del sistema + Guardián 24/7 con **0 subprocesos en reposo**) que mantiene activo el proxy local de CodeMie (`http://127.0.0.1:4001`) y unifica modelos, resiliencia automática, servidores MCP, instrucciones globales, skills y actualizaciones en todas tus herramientas de IA.

[![Release](https://img.shields.io/github/v/release/servixam-max/codemie-ai-hub?style=flat-square)](https://github.com/servixam-max/codemie-ai-hub/releases/latest)
[![Platform](https://img.shields.io/badge/platform-Windows%2010%20%2F%2011-0078D4?style=flat-square)](https://github.com/servixam-max/codemie-ai-hub/releases/latest)
[![License: MIT](https://img.shields.io/badge/license-MIT-green?style=flat-square)](./LICENSE)

---

## Capturas

| Tema Obsidian · Panel principal | Tema Aurora + Acento Índigo |
| :---: | :---: |
| ![Obsidian Hero & Apps](docs/screenshots/hub-obsidian.png) | ![Aurora Theme & Indigo Accent](docs/screenshots/hub-aurora.png) |

| Actualizaciones e indicación integrada | Diagnóstico, Resiliencia y Telemetría local |
| :---: | :---: |
| ![Updates View](docs/screenshots/hub-updates.png) | ![Diagnostics & Telemetry](docs/screenshots/hub-diag.png) |

---

## Instalación en Windows 10 / 11

### Opción 1: Instalador guiado de 1 clic (Recomendado)
1. Descarga **`Instalador-CodeMie-AI-Hub-v10.0.3.exe`** desde **[Releases](https://github.com/servixam-max/codemie-ai-hub/releases/latest)**.
2. Ejecútalo (en 4 idiomas: **ES / EN / PT / DE**) y pulsa **Instalar ahora**.
   - Instala `CodeMie-AI-Hub.exe` en `%LOCALAPPDATA%\Programs\CodeMie AI Hub`.
   - Comprueba e instala automáticamente **Edge WebView2, Node.js LTS, `@codemieai/code` y los parches de resiliencia** si faltan.
   - Crea accesos directos en Escritorio y Menú Inicio, entrada de desinstalación limpia en Windows y arranque silencioso en `HKCU\...\Run`.
   - Si falta alguna credencial o herramienta, abre directamente el asistente **Zero-to-Ready** al terminar.

### Opción 2: Script rápido en PowerShell (verifica SHA-256 automáticamente)
```powershell
irm https://raw.githubusercontent.com/servixam-max/codemie-ai-hub/main/scripts/install.ps1 | iex
```

### Opción 3: Paquete portátil `.zip`
Descarga **`CodeMie-AI-Hub-v10.0.3-Windows.zip`**, extráelo y ejecuta **`Instalar-Windows.ps1`** (o abre directamente **`CodeMie-AI-Hub.exe`**).

---

## Code signing policy

Free code signing provided by [SignPath.io](https://about.signpath.io/), certificate by [SignPath Foundation](https://signpath.org/).

- **Estado**: integración configurada para obtención del certificado gratuito Open Source de **SignPath Foundation** mediante builds verificados en GitHub Actions (`.github/workflows/release.yml`). Consulta los roles y el alcance completo en **[CODE_SIGNING_POLICY.md](./CODE_SIGNING_POLICY.md)**.
- **Aviso de Windows SmartScreen y verificación SHA-256**: mientras no haya un certificado activo en la release, Windows SmartScreen puede mostrar *"Windows protegió su PC"* la primera vez (*Más información -> Ejecutar de todas formas*). Para verificar la integridad bit a bit contra **`SHA256SUMS.txt`**:

```powershell
Get-FileHash .\Instalador-CodeMie-AI-Hub-v10.0.3.exe -Algorithm SHA256
Get-Content .\SHA256SUMS.txt
```

Además, al actualizar el Hub desde su propia pestaña **Actualizaciones**, la aplicación descarga y verifica automáticamente `SHA256SUMS.txt` antes de iniciar el instalador.

---

## Qué incluye v10.0 (Public GA Edition)

- **Asistente Zero-to-Ready**: en un único flujo seleccionas idioma (`ES / EN / PT / DE`), tema (`Obsidian`, `Midnight`, `Aurora`, `Graphite`, `Daylight`) y acento (`Mono`, `Índigo`, `Esmeralda`, `Ámbar`, `Rosa`), preparas Node.js + `@codemieai/code` + parches, validas SSO y sincronizas todas tus apps detectadas.
- **Resiliencia inteligente y Telemetría local (`patch_proxy_resilience.mjs`)**:
  - Saneamiento automático de parámetros incompatibles (`reasoning_effort`, `reasoningSummary`, `thinking`) ante errores `400/422`.
  - **Smart Failover** configurable ante errores `429 / 5xx` siguiendo tu cadena de modelos de respaldo.
  - Contadores locales en `~/.codemie/hub-telemetry.json` visibles en *Diagnóstico* (peticiones, parámetros saneados, failovers y modelo principal) sin almacenar prompts ni tokens.
- **8 aplicaciones soportadas de forma nativa**: OpenCode Desktop/CLI, Hermes Agent & Desktop, DeepSeek Harness, Claude Desktop, Visual Studio Code, Claude Code CLI, OpenAI Codex CLI y Aider CLI (con backups previos automáticos e Inspector de archivos JSON/YAML/TOML en vivo).
- **Vista de Flujo / Topología en vivo + Quick Bar (`Ctrl+Alt+M`)**: diagrama interactivo `SSO -> Proxy :4001 -> Apps` y lanzador flotante rápido para cambiar modelo o abrir apps desde cualquier lugar de Windows.
- **MCP, Instrucciones Globales y Skills multi-agente**: sincroniza servidores MCP, bloques gestionados de `CLAUDE.md` / `AGENTS.md` y carpetas `SKILL.md`.
- **Paquete de soporte anónimo en 1 clic**: exporta un informe JSON sanitizado en `Descargas` (ocultando usuario, `%USERPROFILE%`, rutas de OneDrive, tokens Bearer, JWT y claves `sk-`) y lo copia al portapapeles.

---

## Compilar desde código fuente

```powershell
# 1. Entorno virtual Python y dependencias
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt

# 2. Verificar integridad estática, i18n (4 idiomas) y API
.\.venv\Scripts\python.exe scripts\verify_release.py

# 3. Compilar aplicación principal (CodeMie-AI-Hub.exe)
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean CodeMie-AI-Hub.spec

# 4. Empaquetar payload + ZIP portátil + instalador 1-clic y SHA256SUMS.txt
.\.venv\Scripts\python.exe scripts\package_release.py --version v10.0.3
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean Instalador-CodeMie-AI-Hub.spec
Copy-Item -Force dist\Instalador-CodeMie-AI-Hub.exe dist\releases\Instalador-CodeMie-AI-Hub-v10.0.3.exe
.\.venv\Scripts\python.exe scripts\package_release.py --version v10.0.3 --checksums-only
```

---

## Estructura del proyecto

```text
├── .github/workflows/
│   ├── ci.yml                     # Verificación automática (verify_release.py) en push/PR
│   └── release.yml                # Build Windows + SHA256SUMS.txt + GitHub Release
├── hub/
│   ├── __init__.py                # Versión, repo y ruta base
│   ├── win32_utils.py             # Toolhelp32 API (0 subprocesos), DWM Mica, Snap, HTTP
│   ├── registry.py                # Catálogo nativo, detección de versiones y perfiles
│   ├── sync_engine.py             # Motor de sincronización + backups e Inspector en vivo
│   ├── updaters.py                # Feeds HTTPS oficiales y verificación SHA-256
│   ├── mcp_manager.py             # Gestor unificado multi-app de servidores MCP
│   ├── agents_sync.py             # Sincronizador de Instrucciones Globales y Skills
│   ├── i18n_backend.py            # Mensajes de bandeja localizados (ES/EN/PT/DE)
│   └── backend.py                 # API pywebview, telemetría, soporte anónimo y Guardián 24/7
├── ui/
│   ├── index.html                 # Shell Edge WebView2 sin bordes
│   ├── styles.css                 # 5 temas + 5 acentos, Telemetry KPIs y Topology
│   ├── icons.js                   # Iconografía SVG inline (0 dependencias externas)
│   ├── i18n.js                    # Diccionario completo ES / EN / PT / DE
│   └── app.js                     # Controlador reactivo de interfaz
├── scripts/
│   ├── verify_release.py          # Suite de verificación CI sin dependencias externas
│   ├── package_release.py         # Empaquetado portátil, payload.zip y SHA256SUMS.txt
│   ├── install.ps1                # Instalador remoto en PowerShell con verificación SHA-256
│   └── make_icon.py               # Generador del icono vectorial multi-resolución
├── installer_gui.py               # Instalador/Desinstalador gráfico Windows en 4 idiomas
├── install_to_system.py           # Instalador directo en %LOCALAPPDATA%
├── sync_*_configs.mjs             # Sincronizadores Node por aplicación
├── patch_*.mjs                    # Parches Keep-Alive 120s, Claude Normalizer y Resiliencia v2
├── CodeMie-AI-Hub.spec            # Especificación PyInstaller de la aplicación principal
├── Instalador-CodeMie-AI-Hub.spec # Especificación PyInstaller del instalador autocontenido
├── CHANGELOG.md                   # Histórico de versiones
└── LICENSE                        # Licencia MIT
```
