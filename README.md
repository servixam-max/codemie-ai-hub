# CodeMie AI Hub v6.0

Suite modular de escritorio para Windows (Edge WebView2 + bandeja del sistema + Guardián 24/7 con **0 subprocesos en reposo**) que mantiene activo el proxy local de CodeMie (`http://127.0.0.1:4001`) y gestiona modelos, enrutamiento, MCPs y configuraciones en cualquier herramienta compatible.

### Novedades de la versión 6.0
- **Enrutador Proxy v6 (Alias dinámicos + Fallback automático)**: define alias como `codemie-default`, `codemie-fast` o `codemie-code` para cambiar modelos al instante sin editar tus apps, con reintento automático quitando `reasoning_effort` no soportado y cadena de modelos de respaldo ante errores `429`/`5xx`.
- **Monitor ligero de tráfico, latencia y tokens**: historial reciente de peticiones sobre `:4001`, latencia media/P95, tokens de entrada/salida y errores en `~/.codemie/hub-telemetry.jsonl`.
- **Comparador / Benchmark paralelo de modelos**: lanza la misma prueba simultánea contra 2–6 modelos CodeMie para medir latencia real y tokens/s antes de elegirlos.
- **Gestor unificado de servidores MCP**: configura un servidor MCP una sola vez (plantillas rápidas o importación desde tu PC) y sincronízalo en **VS Code**, **Cursor**, **Claude Code CLI**, **OpenCode**, **Claude Desktop** y **Windsurf** sin sobrescribir tus entradas previas.
- **Paleta rápida `Ctrl+K`, menú rápido en bandeja, exportación/importación y alertas SSO**: salta entre acciones/modelos/apps por teclado, cambia modelo o perfil desde el icono de bandeja, exporta/importa tu configuración en JSON limpio y recibe avisos antes de que caduque tu sesión SSO.
- **Catálogo de 12+ aplicaciones + Asistente IA CodeMie + Actualizador HTTPS**: incluye detección automática, apps personalizadas en `user_apps.json`, feeds HTTPS oficiales y backups automáticos.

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
.\.venv\Scripts\python.exe scripts\package_release.py --version v6.0.0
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
git tag -a v6.0.1 -m "CodeMie AI Hub v6.0.1"
git push origin v6.0.1
```

## Estructura modular

```text
├── hub/
│   ├── __init__.py               # Versión, repositorio y ruta base
│   ├── win32_utils.py            # Toolhelp32 API (0 subprocesos), mutex, HTTP sin proxy
│   ├── registry.py               # Catálogo de 12+ apps, apps personalizadas y perfiles
│   ├── sync_engine.py            # Motor de sincronización + backups automáticos
│   ├── updaters.py               # Feeds HTTPS oficiales por app + GitHub Releases
│   ├── ai_assistant.py           # Asistente IA CodeMie + prueba y benchmark paralelo
│   ├── proxy_router.py           # Alias dinámicos, cadena fallback y telemetría
│   ├── mcp_manager.py            # Gestor unificado multi-app de servidores MCP
│   └── backend.py                # HubBackend (pywebview API), bandeja pystray y Guardián
├── ui/index.html                 # Interfaz WebView2 monocromática (oscuro / claro + Ctrl+K)
├── launcher_gui.py / .pyw        # Puntos de entrada ligeros
├── installer_gui.py              # Instalador gráfico autocontenido (extrae payload.zip)
├── install_to_system.py          # Instalador CLI directo al sistema local
├── scripts/package_release.py    # Empaquetado de payload.zip y ZIP portátil
├── sync_*_configs.mjs            # Sincronizadores de configuración por aplicación
├── patch_proxy_stability.mjs     # Parche Keep-Alive 120s para sso.proxy.js
├── patch_claude_proxy.mjs        # Mapeo dinámico para Claude Desktop
├── patch_hub_router.mjs          # Plugin enrutador v6 (alias + fallback + telemetría)
├── CodeMie-AI-Hub.spec           # Especificación PyInstaller de la app principal
└── Instalador-CodeMie-AI-Hub.spec# Especificación PyInstaller del instalador 1-clic
```
