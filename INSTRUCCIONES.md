# 🚀 OpenCode + Hermes Desktop + CodeMie Connect - Guía de Uso

Esta solución permite conectar tanto **OpenCode** (Desktop y CLI) como **Hermes Agent** (**Hermes Desktop** y CLI) con tu cuenta corporativa de **CodeMie**, dándote acceso inmediato a todos los modelos de IA disponibles (*Claude 4.5 Sonnet, GPT-5, Gemini 3.7 Flash, DeepSeek V4, o3-mini*, etc.).

---

## ⚡ Inicio Rápido (1 Clic)

### Requisitos previos:
1. Tener **CodeMie Connect** instalado y abierto en el ordenador (con tu sesión iniciada).
2. Tener instalado **Node.js** (v18 o superior). Si no lo tienes, descárgalo gratis en [nodejs.org](https://nodejs.org).

### Cómo usar:
1. **Descomprime** esta carpeta en el ordenador que quieras.
2. Haz doble clic en el archivo que prefieras según tu flujo de trabajo:

| Archivo | Qué hace |
| :--- | :--- |
| 👉 **`Iniciar-OpenCode-Auth.bat`** | Inicia el panel web completo en `http://localhost:3000` con botones visuales para sincronizar OpenCode, Hermes o ambos a la vez, probar modelos y chatear. |
| 👉 **`Sincronizar-Todo.bat`** | Sincroniza **OpenCode y Hermes simultáneamente** en 2 segundos sin abrir navegador. |
| 👉 **`Sincronizar-OpenCode.bat`** | Sincroniza exclusivamente **OpenCode Desktop y CLI**. |
| 👉 **`Sincronizar-Hermes.bat`** | Sincroniza exclusivamente **Hermes Desktop y CLI**. |

---

## 💻 Uso en Hermes Desktop y Hermes CLI

Una vez ejecutada la sincronización:

### En Hermes Desktop (App de escritorio):
1. Abre **Hermes Desktop**.
2. Ve a Ajustes / Selector de Modelos.
3. Verás el proveedor **CodeMie** como proveedor activo con todos sus modelos en caché.
4. Elige el modelo que desees (*Claude Sonnet 4.5, GPT-5, etc.*) y empieza a trabajar.

### En Hermes CLI (Terminal):
Puedes ejecutar consultas directamente con cualquier modelo:
```bash
hermes -z "Escribe una función en Python para ordenar una lista"
```
O especificar un modelo concreto:
```bash
hermes -m claude-sonnet-4-5-20250929 -z "Explica este código"
```

---

## 💻 Uso en OpenCode Desktop y CLI

### En OpenCode Desktop:
1. Abre **OpenCode Desktop** *(si ya estaba abierto, ciérralo y vuelve a abrirlo)*.
2. En el menú de modelos o en **Gestionar modelos**, verás la sección **CodeMie**.
3. Selecciona tu modelo favorito y disfruta de la asistencia de IA.

### En OpenCode CLI (Terminal):
```bash
opencode run -m codemie/claude-sonnet-4-5-20250929 "Tu consulta aquí"
```

---

## 📁 Archivos Clave del Paquete

- `Sincronizar-Todo.bat`: Sincronizador 1-clic universal para OpenCode y Hermes.
- `Sincronizar-Hermes.bat`: Sincronizador 1-clic específico para Hermes Desktop.
- `Sincronizar-OpenCode.bat`: Sincronizador 1-clic específico para OpenCode Desktop.
- `Iniciar-OpenCode-Auth.bat`: Panel de control web visual (`localhost:3000`).
- `sync_hermes_configs.mjs`: Lógica de sincronización universal para Hermes (YAML, `.env`, `auth.json`, caché de modelos).
- `sync_opencode_configs.mjs`: Lógica de sincronización universal para OpenCode.
- `dist/` & `node_modules/`: Código compilado y dependencias incluidas para uso inmediato sin necesidad de compilar.
