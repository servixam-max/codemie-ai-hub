# 🚀 OpenCode - Quick Start Guide

## 📋 Prerequisites

- Node.js 16+ installed
- npm or yarn
- Codemie running locally (`http://localhost:8000`)

## 🎯 Paso a Paso para Ejecutar

### 1. Instalar dependencias

```bash
cd opencode-project
npm install
```

**Esperado:** Se instalan todas las librerías (tarda ~2-3 minutos)

### 2. Compilar TypeScript a JavaScript

```bash
npm run build
```

**Esperado:** Se crea carpeta `dist/` con archivos .js compilados

### 3. Configurar OpenCode

```bash
npm run auth:setup
```

**Salida:**
```
🚀 OpenCode Setup

This will configure OpenCode to use your Codemie account.
✅ Config created at: /Users/username/.opencode/opencode-cli.config.json

Config initialized. Next, you need to authenticate.

Run: npm run auth:login
```

### 4. Autenticarse con Codemie

```bash
npm run auth:login
```

**¿Qué sucede?**
1. Se abre tu navegador automáticamente
2. Ves pantalla de Codemie pidiendo permisos
3. Haces clic en "Autorizar"
4. Vuelves a la terminal
5. Token se guarda automáticamente en Keychain

**Salida esperada:**
```
🔐 OpenCode Login

Using Codemie proxy: http://localhost:8000

🔐 Abriendo navegador para autenticación con Codemie...

✅ Successfully authenticated with Codemie!

✅ Connected to Codemie proxy

📦 Available models:
   - claude-opus
   - claude-sonnet
   - claude-haiku
   - gpt-4
   - gpt-3.5-turbo
```

### 5. Verificar que funciona

```bash
npm run auth:status
```

**Salida esperada:**
```
📊 OpenCode Authentication Status

✅ Authenticated
   Source: keychain
   Token Type: Bearer
   Expires in: 11h 45m

Proxy Status: ✅ Connected
Available Models: 5
  - claude-opus
  - claude-sonnet
  - claude-haiku
  - gpt-4
  - gpt-3.5-turbo
```

### 6. Probar conexión al proxy

```bash
npm run auth:test
```

**Salida esperada:**
```
🔗 Testing Codemie proxy connection...

✅ Successfully connected to Codemie proxy

✅ Retrieved 5 available models
```

---

## 💬 Usar en tu código

### Ejemplo 1: Llamar a un modelo

```typescript
import { CodemieProxyClient } from './dist/proxy/codemie-proxy-client';

async function main() {
  const client = new CodemieProxyClient();
  
  const response = await client.callLLM('claude-opus', [
    { role: 'user', content: '¿Hola, cómo estás?' }
  ]);
  
  console.log('Claude:', response);
}

main();
```

### Ejemplo 2: Streaming

```typescript
import { CodemieProxyClient } from './dist/proxy/codemie-proxy-client';

async function main() {
  const client = new CodemieProxyClient();
  
  console.log('Respuesta en tiempo real:\n');
  
  for await (const chunk of client.streamLLM('claude-opus', [
    { role: 'user', content: 'Escribe un poema' }
  ])) {
    process.stdout.write(chunk);
  }
  
  console.log('\n');
}

main();
```

---

## 📊 Comandos disponibles

```bash
# Autenticación
npm run auth:setup              # Configuración inicial
npm run auth:login              # Login SSO
npm run auth:logout             # Logout
npm run auth:status             # Ver estado
npm run auth:refresh            # Refrescar token
npm run auth:test               # Probar conexión

# Desarrollo
npm run build                   # Compilar TypeScript
npm run dev                     # Watch mode (recompila al guardar)
npm run start                   # Ejecutar app principal

# Testing
npm test                        # Ejecutar tests
npm run test:watch              # Watch mode para tests

# Calidad
npm run lint                    # Análisis estático
```

---

## 🔧 Configuración

### Archivo de config

Se crea automáticamente en:
- **Linux/Mac:** `~/.opencode/opencode-cli.config.json`
- **Windows:** `%USERPROFILE%\.opencode\opencode-cli.config.json`

**Contenido:**
```json
{
  "auth": {
    "type": "codemie-sso",
    "codemieProxyUrl": "http://localhost:8000",
    "keychain": {
      "service": "codemie",
      "account": "opencode-token"
    }
  }
}
```

### Cambiar URL del proxy

Si Codemie corre en otro puerto:

```bash
# Edita el archivo config
nano ~/.opencode/opencode-cli.config.json

# Cambia codemieProxyUrl a la URL correcta
```

---

## 🐛 Troubleshooting

### "Cannot find module"

```bash
# Solución: Compilar TypeScript
npm run build
```

### "No credentials found"

```bash
# Solución: Autenticarse primero
npm run auth:login
```

### "Cannot connect to proxy"

```bash
# Verificar que Codemie está corriendo
npm run auth:test

# Si dice "❌ Failed", Codemie no está activo
# Inicia Codemie en otra terminal
```

### "Token has expired"

```bash
# Refrescar token
npm run auth:refresh

# O login nuevamente
npm run auth:login
```

### "Keychain permission denied" (macOS)

```bash
# Dar permisos
security default-keychain -s ~/Library/Keychains/login.keychain

# O usar env var
export OPENCODE_ACCESS_TOKEN="tu_token"
```

---

## 📝 Estructura del proyecto

```
opencode-project/
├── src/
│   ├── index.ts                 ← Punto de entrada principal
│   ├── cli/
│   │   ├── index.ts            ← CLI principal
│   │   └── commands/
│   │       └── auth-command.ts ← Comandos de auth
│   ├── auth/
│   │   ├── auth-sso.ts         ← OAuth2 PKCE
│   │   ├── keychain-manager.ts ← Almacenamiento seguro
│   │   ├── credential-resolver.ts ← Gestor de credenciales
│   │   └── opencode-auth-cli.ts ← CLI de auth
│   └── proxy/
│       └── codemie-proxy-client.ts ← Cliente proxy
├── dist/                        ← Código compilado (generado)
├── package.json
├── tsconfig.json
└── README.md
```

---

## 🎓 Próximos pasos

1. ✅ Tienes OpenCode funcionando
2. 📚 Lee [INTEGRATION_GUIDE.md](../INTEGRATION_GUIDE.md) para detalles avanzados
3. 💻 Mira [EXAMPLE_USAGE.md](../EXAMPLE_USAGE.md) para más ejemplos
4. 🚀 Integralo en tu proyecto

---

## 💬 Ejemplos rápidos

### Ver qué modelos están disponibles

```bash
npm run auth:status
```

### Hacer una llamada simple

```typescript
const client = new CodemieProxyClient();
const response = await client.callLLM('claude-opus', [
  { role: 'user', content: 'Hola' }
]);
console.log(response);
```

### Obtener info del proxy

```typescript
const client = new CodemieProxyClient();
const info = await client.getProxyInfo();
console.log(info);
```

---

## ✅ Checklist

Antes de considerar todo listo:

- [ ] `npm install` completó sin errores
- [ ] `npm run build` generó carpeta `dist/`
- [ ] `npm run auth:setup` creó `~/.opencode/` config
- [ ] `npm run auth:login` abrió navegador y autenticó
- [ ] `npm run auth:status` muestra ✅ Authenticated
- [ ] `npm run auth:test` muestra ✅ Connected

Si todo tiene ✅, ¡estás listo para usarlo!

---

**¿Preguntas?** Revisa [INTEGRATION_GUIDE.md](../INTEGRATION_GUIDE.md) o crea un issue.
