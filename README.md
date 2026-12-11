# CodeMie AI Hub v5.0

Suite modular de escritorio para Windows (Edge WebView2 + bandeja del sistema + Guardián 24/7 con **0 subprocesos en reposo**) que mantiene activo el proxy local de CodeMie (`http://127.0.0.1:4001`) y gestiona modelos corporativos en cualquier herramienta compatible.

### Novedades de la versión 5.0
- **Catálogo interactivo de 12+ aplicaciones + Auto-escáner de PC**: activa o desactiva con 1 clic **OpenCode Desktop**, **Hermes Desktop**, **DeepSeek Harness**, **Claude Desktop**, **Visual Studio Code**, **Cursor IDE**, **Claude Code CLI**, **OpenAI Codex CLI**, **Aider CLI**, **Continue.dev**, **Windsurf IDE** y **Cline / Roo Code**.
- **Asistente IA de Integraciones (con selector de modelo CodeMie)**: conversa con cualquier modelo disponible en tu proxy (`gpt-6-luna`, `claude-sonnet-5-5`, `gemini-3.8-flash`, etc.) para conectar herramientas nuevas y añadirlas al Hub como app personalizada en 1 clic.
- **Actualizaciones oficiales vía HTTPS puro**: feeds directos de GitHub Releases (`CodeMie AI Hub` con auto-actualización 1 clic, `Hermes`), `opencode.ai`, `download.deepseek.com`, `update.code.visualstudio.com`, `registry.npmjs.org` (`@codemieai/code`, `@openai/codex`, `@anthropic-ai/claude-code`) y PyPI (`aider-chat`).
- **Perfiles multi-modelo, test en vivo y copias de seguridad**: presets combinados por aplicación, prueba real de latencia (`Probar`) contra `:4001`, copia rápida de credenciales proxy y restauración automática de configuraciones previas.
- **Arquitectura modular (`hub/`) + Cero pantallazos**: monitorización mediante Win32 Toolhelp32 API, mutex de instancia única e inicio silencioso en bandeja.

---

## Descarga e Instalación Directa (Windows 10 / 11)

Ve a la sección **[Releases](https://github.com/servixam-max/codemie-ai-hub/releases/latest)** y elige una de las dos opciones:

1. **Instalador de 1 clic (Recomendado)**: descarga **`Instalador-CodeMie-AI-Hub-vX.Y.Z.exe`**, ejecútalo y pulsa **Instalar ahora**.
   - Instala `CodeMie-AI-Hub.exe` en `%LOCALAPPDATA%\Programs\CodeMie AI Hub`.
   - Crea accesos directos en Escritorio y Menú Inicio, y configura arranque automático silencioso en `HKCU\...\Run`.
   - Registra el desinstalador en *Aplicaciones instaladas* de Windows.
2. **Paquete portátil ZIP**: descarga **`CodeMie-AI-Hub-vX.Y.Z-Windows.zip`**, descomprímelo y ejecuta `Instalar.bat` (o abre directamente `CodeMie-AI-Hub.exe`).

### Requisitos en el equipo destino

- **Windows 10 / 11** con Microsoft Edge WebView2 Runtime (incluido de serie en Windows 11).
- **Node.js** y **`@codemieai/code`** instalados (`npm install -g @codemieai/code`) con sesión SSO iniciada (`codemie setup`).

---

## Compilar desde código fuente

```powershell
# 1. Dependencias Node y compilación del servidor web auxiliar
npm ci
npm run build

# 2. Entorno virtual Python aislado y dependencias
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt

# 3. Compilar aplicación principal (CodeMie-AI-Hub.exe)
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean CodeMie-AI-Hub.spec

# 4. Empaquetar payload + ZIP portátil y compilar instalador autocontenido
.\.venv\Scripts\python.exe scripts\package_release.py --version v5.0.0
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean Instalador-CodeMie-AI-Hub.spec
```

Para instalar directamente en el sistema desde el código local:

```powershell
.\.venv\Scripts\python.exe install_to_system.py
```

---

## Publicar una nueva versión en GitHub Releases

El workflow [release.yml](./.github/workflows/release.yml) compila y adjunta automáticamente `Instalador-CodeMie-AI-Hub-<tag>.exe` y `CodeMie-AI-Hub-<tag>-Windows.zip` al crear una etiqueta `v*`:

```powershell
git tag -a v5.0.1 -m "CodeMie AI Hub v5.0.1"
git push origin v5.0.1
```

## Estructura modular

```text
├── hub/
│   ├── __init__.py               # Versión, repositorio y ruta base
│   ├── win32_utils.py            # Toolhelp32 API (0 subprocesos), mutex, HTTP sin proxy
│   ├── registry.py               # Catálogo de 12+ apps, apps personalizadas y perfiles
│   ├── sync_engine.py            # Motor de sincronización + backups automáticos
│   ├── updaters.py               # Feeds HTTPS oficiales por app + GitHub Releases
│   ├── ai_assistant.py           # Asistente IA CodeMie + prueba de modelo en vivo
│   └── backend.py                # HubBackend (pywebview API), bandeja pystray y Guardián
├── ui/index.html                 # Interfaz WebView2 monocromática (oscuro / claro + Ctrl+K)
├── launcher_gui.py / .pyw        # Puntos de entrada ligeros
├── installer_gui.py              # Instalador gráfico autocontenido (extrae payload.zip)
├── install_to_system.py          # Instalador CLI directo al sistema local
├── scripts/package_release.py    # Empaquetado de payload.zip y ZIP portátil
├── sync_*_configs.mjs            # Sincronizadores de configuración por aplicación
├── patch_proxy_stability.mjs     # Parche Keep-Alive 120s para sso.proxy.js
├── patch_claude_proxy.mjs        # Mapeo dinámico para Claude Desktop
├── CodeMie-AI-Hub.spec           # Especificación PyInstaller de la app principal
└── Instalador-CodeMie-AI-Hub.spec# Especificación PyInstaller del instalador 1-clic
```
