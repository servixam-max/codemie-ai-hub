# CodeMie AI Hub

Suite de escritorio para Windows (WebView2 + bandeja del sistema + Guardián 24/7 sin subprocesos en reposo) que mantiene activo el proxy local de CodeMie (`http://127.0.0.1:4001`) y sincroniza modelos corporativos en las **5 aplicaciones** conectadas:

- **OpenCode Desktop** (`v2.5.x` + CLI)
- **Hermes Desktop** (con parche Keep-Alive 120s y pool saneado en todos los perfiles)
- **DeepSeek Harness** (con mapeo completo de `reasoningEfforts`)
- **Claude Desktop** (normalizador dinámico hacia modelos CodeMie)
- **Visual Studio Code** (Copilot Chat / BYOK + perfil CodeMie CLI)

---

## Descarga e Instalación Directa (Windows 10 / 11)

Ve a la sección **[Releases](https://github.com/servixam-max/codemie-ai-hub/releases/latest)** y elige una de las dos opciones:

1. **Instalador de 1 clic (Recomendado)**: descarga **`Instalador-CodeMie-AI-Hub-vX.Y.Z.exe`**, ejecútalo y pulsa **Instalar ahora**.
   - Instala `CodeMie-AI-Hub.exe` en `%LOCALAPPDATA%\Programs\CodeMie AI Hub`.
   - Crea accesos directos en Escritorio, Menú Inicio y arranque automático con Windows.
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
.\.venv\Scripts\python.exe scripts\package_release.py --version v4.2.0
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
git tag -a v4.1.1 -m "CodeMie AI Hub v4.1.1"
git push origin v4.1.1
```

- **Instancia única + Inicio silencioso (`v4.2.0`)**: Mutex Win32 de instancia única, monitor de procesos mediante Win32 Toolhelp32 API (sin `tasklist` ni consolas parpadeantes), catálogo dinámico con ventana de contexto desde `/v1/models`, modelos fijados en la barra superior y comprobación de nuevas versiones vía GitHub Releases.

## Estructura principal

```text
├── launcher_gui.py / .pyw        # Backend Python + API WebView2 + bandeja pystray + Guardián 24/7
├── ui/index.html                 # Interfaz monocromática Edge WebView2 (oscuro / claro + Ctrl+K)
├── installer_gui.py              # Instalador gráfico autocontenido (extrae payload.zip)
├── install_to_system.py          # Instalador CLI directo al sistema local
├── scripts/package_release.py    # Empaquetado de payload.zip y ZIP portátil
├── sync_*_configs.mjs            # Sincronizadores de configuración por aplicación
├── patch_proxy_stability.mjs     # Parche Keep-Alive 120s para sso.proxy.js
├── patch_claude_proxy.mjs        # Mapeo dinámico para Claude Desktop
├── CodeMie-AI-Hub.spec           # Especificación PyInstaller de la app principal
└── Instalador-CodeMie-AI-Hub.spec# Especificación PyInstaller del instalador 1-clic
```
