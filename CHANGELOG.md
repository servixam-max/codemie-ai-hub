# Changelog — CodeMie AI Hub

Todas las versiones publicadas de **CodeMie AI Hub** para Windows (`100%` nativo sobre Edge WebView2 + bandeja del sistema con `0` subprocesos en reposo).

---

## [v10.0.5] — Detección precisa de versiones locales, lanzadores y reconciliación en vivo (2026-12-17)
- **OpenCode Desktop v2.x (`@opencode-aidesktop`)**:
  - Corregido el detector que leía una instalación heredada en `Programs\OpenCode\OpenCode.exe` (`1.18.2`) o el stub `opencode-desktop.exe` (`1.1.1`) en lugar de la versión real (`2.6.0`). Ahora agrega el Registro Uninstall (`ai.opencode.desktop`), `opencode-desktop.dll` y `opencode-cli.version`, eligiendo siempre la mayor versión semántica con `pick_higher_version`.
  - Actualizado `desktop_exe`, `resolve_app_desktop_exe`, `Abrir-OpenCode.bat` y `process_names` (`opencode-desktop.exe`) para lanzar y monitorizar siempre la instalación activa más reciente.
- **Comparador semver completo y detección unificada de las 8 apps + CLI (`hub/win32_utils.py`, `hub/registry.py`, `hub/updaters.py`)**:
  - Nuevo `semver_sort_key` / `pick_higher_version` con soporte de etapas prerelease (`dev < alpha < beta < rc < estable`).
  - **VS Code**: compara todas las instalaciones (User en `%LOCALAPPDATA%`, System en `Program Files` y Registro Uninstall) tanto para la versión como para el botón **Abrir**.
  - **Claude Code CLI, Codex CLI, OpenCode CLI, CodeMie CLI, Aider, DeepSeek Harness, Hermes y Claude Desktop**: resolución priorizada de `shutil.which` + fallback al Registro Uninstall de Windows y binarios nativos.
- **Reconciliación en vivo (`_reconcile_local_versions_sync`)**: al restaurar desde bandeja o en el refresco periódico, recalcula al instante las versiones locales y el estado de `Actualizaciones` si el usuario actualizó una app por su cuenta.

---

## [v10.0.4] — Fix `ERR_FILE_NOT_FOUND` en arranque `--startup` con Windows (2026-12-17)
- **Corregido fallo al abrir tras inicio automático de Windows (`--startup`)**: en `hub/backend.py`, `.as_uri() + "?startup=1"` provocaba que .NET `System.Uri` codificase `?` como `%3F` sobre rutas `file:///`, buscando un archivo inexistente (`ERR_FILE_NOT_FOUND`) al mostrar la ventana desde bandeja. Ahora usa fragmento `#startup=1` (reconocido también en `ui/index.html`) y `scripts/verify_release.py` bloquea cualquier regreso a `?` sobre `.as_uri()`.

---

## [v10.0.3] — Comprobación Automática Periódica y Banner de Actualización 1-Clic (2026-12-16)
- **Comprobación automática periódica cada 12 horas (y tras reanudar de suspensión si pasaron >= 6 h)** en el Guardián del backend (`_monitor_loop`).
- **Banner visible de nueva versión del Hub (`#hub-update-banner`)**: muestra en la vista principal cuando existe una nueva versión de CodeMie AI Hub con botones directos **Actualizar a vX.Y.Z** (descarga e instala validando `SHA256SUMS.txt`), **Ver detalles** y **Ocultar para esta versión**.

---

## [v10.0.2] — Quick Bar (`Ctrl+Alt+M`) No-Freeze Fix (2026-12-16)
- **Corregido bloqueo al abrir el modo Quick Bar (`Ctrl+Alt+M`)**:
  - `GlobalHotkeyListener` ahora aplica debounce de `0.28s` y despacha el callback en hilo daemon sin bloquear el bucle Win32 `GetMessageW`.
  - `HubBackend` serializa cambios de ventana WinForms mediante `_invoke_ui` (`BeginInvoke` sobre el hilo STA cuando `InvokeRequired`), evitando interbloqueos y mutaciones cross-thread de `MinimumSize`, `WindowState`, `TopMost` y `Bounds`.
  - Sincronización inmediata hacia WebView2 (`_push_quickbar_js` -> `window._onNativeQuickbar`), elevación de `z-index` en `#quickbar-shell` y preservación del filtro activo sin reconstruir la lista durante el polling periódico.

---

## [v10.0.1] — Hotfix Instalador, Metadatos PE & SignPath Foundation (2026-12-15)
- **Corrección crítica del instalador GUI (`installer_gui.py`)**: reemplazados todos los tamaños de fuente decimales (`8.8`, `9.5`, etc.) por enteros compatibles con Tkinter / Tcl 8.6 en Python 3.13 (`_tkinter.TclError: expected integer but got "8.8"`).
- **Metadatos PE nativos y `upx=False`**: añadidos `version_hub.txt` y `version_installer.txt` y desactivada la compresión UPX en ambos `.spec` para evitar falsos positivos heurísticos.
- **CI en verde y preparación de firma SignPath Foundation**: escaneo de privacidad genérico en `scripts/verify_release.py` (sin falsos positivos en GitHub Actions), añadida `CODE_SIGNING_POLICY.md` y paso condicional de firma en `.github/workflows/release.yml`.

---

## [v10.0.0] — Public GA Edition (2026-12-15)
### Novedades principales
- **Asistente Zero-to-Ready (4 pasos)**: personalización en vivo de idioma (`ES/EN/PT/DE`), tema y acento antes de comprobar e instalar Node.js, `@codemieai/code`, parches de resiliencia, sesión SSO y sincronización inicial de apps.
- **Auto-actualización con verificación SHA-256**: al actualizar desde el Hub, descarga automáticamente `SHA256SUMS.txt` desde GitHub Releases y valida la integridad criptográfica del instalador antes de ejecutarlo.
- **Telemetría local de resiliencia v2 (`patch_proxy_resilience.mjs`)**: contadores locales en tiempo real (`~/.codemie/hub-telemetry.json`) visibles en *Diagnóstico* con peticiones procesadas, parámetros saneados, failovers aplicados y modelo más utilizado (sin almacenar prompts ni tokens).
- **Paquete de soporte anónimo en 1 clic**: genera `codemie-support-report-v10.json` en Descargas y lo copia al portapapeles con saneamiento automático de usuarios, rutas locales, OneDrive, tokens Bearer, JWT y claves API.
- **Instalador GUI v10 en 4 idiomas + desinstalación limpia**: selector `ES/EN/PT/DE` automático según idioma de Windows y botón integrado de desinstalación completa (cierra instancia, limpia `HKCU Run` / `Uninstall`, accesos directos y carpeta).
- **Repositorio y CI/CD listos para distribución pública**: limpieza de scripts heredados, añadido `LICENSE` (MIT), `CHANGELOG.md`, `scripts/verify_release.py`, workflow CI (`ci.yml`), `release.yml` actualizado con `SHA256SUMS.txt` y documentación con capturas reales.

---

## [v9.1.0] — Sculpted Glass, Aurora Theme & In-App Updates
- Nuevo **5.º tema `Aurora`** (resplandor profundo violeta/índigo + borde Win11 Mica tintado) y **5 acentos de interfaz** (`Mono`, `Índigo`, `Esmeralda`, `Ámbar`, `Rosa`).
- Hero del Gateway esculpido con sparkline Catmull-Rom suavizada, filtro SVG `spGlow` e inspección interactiva al pasar el ratón.
- Banner resumen en *Actualizaciones*, botón **Abrir app** y recordatorio de actualización integrada en aplicaciones de escritorio.
- Detección precisa de ventana por PID en `_find_window_hwnd` y envío no bloqueante (`SendMessageTimeoutW`) en Win32 Chrome.

---

## [v9.0.0] — Native Flagship & Live Topology
- Tema `Midnight` y soporte Native Win11 Mica (`DwmSetWindowAttribute`).
- Vista **Flujo / Topología en vivo** (`SSO -> Proxy :4001 -> Apps`), barra lateral colapsable (`Ctrl+B`) y **Quick Bar flotante** (`680x450`, atajo global `Ctrl+Alt+M`).
- Detección exacta de versiones locales (`install-stamp.json` para Hermes, `StringFileInfo` PE para DeepSeek Harness, `METADATA` para Aider).

---

## [v8.2.0] — Resilience, Parallel Benchmarks & Team Blueprints
- Parche de resiliencia (`patch_proxy_resilience.mjs`): saneamiento de `reasoning_effort` y Smart Failover ante `429/5xx`.
- Benchmark paralelo de modelos, vista previa de **Team Blueprints v2**, Snap nativo Win11, `scripts/install.ps1` y generación automática de `SHA256SUMS.txt`.

---

## [v8.1.0] — Atmospheric Glass UI
- Ventana sin bordes nativa Windows 11 (`frameless`), foco atmosférico por tarjeta (`.spotlight`), Gateway Hero y splash cinemático.
