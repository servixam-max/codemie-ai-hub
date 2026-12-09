// CodeMie AI Launcher - Client Logic (6 Applications)
document.addEventListener('DOMContentLoaded', () => {
  // Navigation & Header
  const authStatusPill = document.getElementById('authStatusPill');
  const authStatusText = document.getElementById('authStatusText');
  const btnQuickSSO = document.getElementById('btnQuickSSO');
  const btnQuickSSOLabel = document.getElementById('btnQuickSSOLabel');

  // APP 1: OpenCode
  const btnSyncOpenCode = document.getElementById('btnSyncOpenCode');
  const btnBatOpenCodeSync = document.getElementById('btnBatOpenCodeSync');
  const btnOpenOpenCode = document.getElementById('btnOpenOpenCode');

  // APP 2: Hermes
  const btnSyncHermes = document.getElementById('btnSyncHermes');
  const btnBatHermesSync = document.getElementById('btnBatHermesSync');
  const btnOpenHermes = document.getElementById('btnOpenHermes');

  // APP 3: Claude Code
  const btnSyncClaude = document.getElementById('btnSyncClaude');
  const btnBatClaudeSync = document.getElementById('btnBatClaudeSync');
  const btnOpenClaude = document.getElementById('btnOpenClaude');

  // APP 4: Visual Studio Code (BYOK)
  const btnSyncVSCode = document.getElementById('btnSyncVSCode');
  const btnBatVSCodeSync = document.getElementById('btnBatVSCodeSync');
  const btnOpenVSCode = document.getElementById('btnOpenVSCode');

  // APP 5: Claude Code CLI
  const btnSyncClaudeCode = document.getElementById('btnSyncClaudeCode');
  const btnBatClaudeCodeSync = document.getElementById('btnBatClaudeCodeSync');
  const btnOpenClaudeCode = document.getElementById('btnOpenClaudeCode');

  // APP 6: Codex Desktop
  const btnSyncCodex = document.getElementById('btnSyncCodex');
  const btnBatCodexSync = document.getElementById('btnBatCodexSync');
  const btnOpenCodex = document.getElementById('btnOpenCodex');

  // Global & Toasts
  const btnSyncAllGlobal = document.getElementById('btnSyncAllGlobal');
  const toastContainer = document.getElementById('toastContainer');

  let ssoPollingTimer = null;

  // ==========================================
  // TOAST NOTIFICATIONS (COMPACT & SLEEK)
  // ==========================================
  function showToast(message, type = 'info', duration = 3200) {
    if (!toastContainer) return;

    // Limit active toasts to at most 2 so they don't block the screen
    while (toastContainer.children.length >= 2) {
      toastContainer.removeChild(toastContainer.firstChild);
    }

    const toast = document.createElement('div');
    toast.className = `launcher-toast toast-${type}`;

    let iconSvg = '';
    if (type === 'success') {
      iconSvg = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path stroke-linecap="round" stroke-linejoin="round" d="M5 13l4 4L19 7"/></svg>`;
    } else if (type === 'error') {
      iconSvg = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg>`;
    } else if (type === 'warning') {
      iconSvg = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path stroke-linecap="round" stroke-linejoin="round" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z"/></svg>`;
    } else {
      iconSvg = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><line x1="12" y1="16" x2="12" y2="12"/><line x1="12" y1="8" x2="12.01" y2="8"/></svg>`;
    }

    toast.innerHTML = `
      <div class="toast-icon">${iconSvg}</div>
      <div class="toast-content">${message}</div>
      <button class="toast-close" title="Cerrar">&times;</button>
    `;

    const closeBtn = toast.querySelector('.toast-close');
    closeBtn.addEventListener('click', () => {
      toast.style.opacity = '0';
      toast.style.transform = 'translateY(8px)';
      setTimeout(() => toast.remove(), 200);
    });

    toastContainer.appendChild(toast);

    setTimeout(() => {
      if (toast.parentElement) {
        toast.style.opacity = '0';
        toast.style.transform = 'translateY(8px)';
        setTimeout(() => toast.remove(), 200);
      }
    }, duration);
  }

  // ==========================================
  // STATUS CHECK
  // ==========================================
  async function checkAuthStatus() {
    try {
      const res = await fetch('/api/status');
      if (!res.ok) throw new Error('Error al consultar estado');
      const data = await res.json();

      const isAuthed = data.authenticated && !data.isExpired;
      const email = data.credentials?.userEmail || data.codeMieConnect?.userEmail || '';

      let modelCount = 0;
      try {
        const mRes = await fetch('/api/models');
        if (mRes.ok) {
          const mData = await mRes.json();
          modelCount = mData.models?.length || 0;
        }
      } catch {}

      if (isAuthed || data.codeMieConnect?.detected) {
        authStatusPill.className = 'auth-pill connected';
        const displayEmail = email ? email.split('@')[0] : 'Conectado';
        const modelsLabel = modelCount > 0 ? ` (${modelCount} modelos)` : '';
        authStatusText.textContent = `Sesión activa: ${displayEmail}${modelsLabel}`;
        btnQuickSSOLabel.textContent = 'Reautenticar';
      } else {
        authStatusPill.className = 'auth-pill disconnected';
        authStatusText.textContent = 'No autenticado - Pulsa SSO';
        btnQuickSSOLabel.textContent = 'Iniciar SSO';
      }
    } catch (err) {
      authStatusPill.className = 'auth-pill disconnected';
      authStatusText.textContent = 'Servidor local desconectado';
    }
  }

  // ==========================================
  // SSO LOGIN FLOW
  // ==========================================
  async function triggerSSO() {
    btnQuickSSO.disabled = true;
    showToast('Iniciando ventana de autenticación SSO en tu navegador...', 'info');

    try {
      const res = await fetch('/api/auth/sso/start', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({}),
      });

      const data = await res.json();
      if (!res.ok || !data.ok) {
        throw new Error(data.error || 'Error al iniciar SSO');
      }

      showToast(data.message || 'Navegador abierto para iniciar sesión', 'info');

      if (ssoPollingTimer) clearInterval(ssoPollingTimer);
      ssoPollingTimer = setInterval(async () => {
        try {
          const sRes = await fetch('/api/auth/sso/status');
          const sData = await sRes.json();

          if (sData.status === 'success') {
            clearInterval(ssoPollingTimer);
            btnQuickSSO.disabled = false;
            showToast('¡Autenticación completada con éxito!', 'success', 5000);
            await checkAuthStatus();
          } else if (sData.status === 'error') {
            clearInterval(ssoPollingTimer);
            btnQuickSSO.disabled = false;
            showToast(`Error de autenticación: ${sData.error || sData.message}`, 'error', 6000);
          }
        } catch {}
      }, 1500);

      setTimeout(() => {
        if (ssoPollingTimer) {
          clearInterval(ssoPollingTimer);
          btnQuickSSO.disabled = false;
        }
      }, 120000);
    } catch (err) {
      btnQuickSSO.disabled = false;
      showToast(`Fallo al iniciar SSO: ${err.message}`, 'error');
    }
  }

  // ==========================================
  // RUN BATCH / LAUNCH APPLICATION HELPER
  // ==========================================
  async function runBatchTarget(target, label, buttonEl) {
    if (buttonEl) buttonEl.disabled = true;
    showToast(`Ejecutando ${label}...`, 'info');

    try {
      const res = await fetch('/api/launcher/run-bat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ target }),
      });

      const data = await res.json();
      if (!res.ok || !data.ok) {
        throw new Error(data.error || `No se pudo ejecutar ${label}`);
      }

      showToast(`¡Lanzado correctamente!: ${data.bat}`, 'success');
    } catch (err) {
      showToast(`Error al ejecutar: ${err.message}`, 'error', 5000);
    } finally {
      if (buttonEl) {
        setTimeout(() => {
          buttonEl.disabled = false;
        }, 1200);
      }
    }
  }

  // ==========================================
  // SYNC 1-CLIC HELPER
  // ==========================================
  async function syncAppEndpoint(endpoint, appName, buttonEl) {
    if (buttonEl) buttonEl.disabled = true;
    showToast(`Sincronizando ${appName}...`, 'info');

    try {
      const res = await fetch(endpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
      });
      const data = await res.json();

      if (!res.ok || !data.ok) {
        throw new Error(data.error || `Error al configurar ${appName}`);
      }

      showToast(`¡${appName} sincronizado con éxito!`, 'success', 5000);
      await checkAuthStatus();
    } catch (err) {
      showToast(`Error al sincronizar ${appName}: ${err.message}`, 'error', 6000);
    } finally {
      if (buttonEl) buttonEl.disabled = false;
    }
  }

  // ==========================================
  // GLOBAL SYNC (ALL 6 APPS)
  // ==========================================
  async function syncAllGlobal() {
    btnSyncAllGlobal.disabled = true;
    showToast('Sincronizando todas las 6 aplicaciones simultáneamente...', 'info');

    try {
      const res = await fetch('/api/sync-all', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
      });
      const data = await res.json();

      if (!res.ok || !data.ok) {
        throw new Error(data.error || 'Error en sincronización global');
      }

      showToast('¡Las 6 aplicaciones han sido sincronizadas con éxito!', 'success', 6000);
      await checkAuthStatus();
    } catch (err) {
      showToast(`Fallo en sincronización global: ${err.message}`, 'error', 6000);
    } finally {
      btnSyncAllGlobal.disabled = false;
    }
  }

  // ==========================================
  // EVENT LISTENERS: APP 1 (OpenCode)
  // ==========================================
  if (btnSyncOpenCode) {
    btnSyncOpenCode.addEventListener('click', () => {
      syncAppEndpoint('/api/opencode/configure', 'OpenCode', btnSyncOpenCode);
    });
  }
  if (btnBatOpenCodeSync) {
    btnBatOpenCodeSync.addEventListener('click', () => {
      runBatchTarget('opencode-sync', 'Sincronizar-OpenCode.bat', btnBatOpenCodeSync);
    });
  }
  if (btnOpenOpenCode) {
    btnOpenOpenCode.addEventListener('click', () => {
      runBatchTarget('opencode-open', 'Abrir-OpenCode.bat', btnOpenOpenCode);
    });
  }

  // ==========================================
  // EVENT LISTENERS: APP 2 (Hermes)
  // ==========================================
  if (btnSyncHermes) {
    btnSyncHermes.addEventListener('click', () => {
      syncAppEndpoint('/api/hermes/configure', 'Hermes Desktop', btnSyncHermes);
    });
  }
  if (btnBatHermesSync) {
    btnBatHermesSync.addEventListener('click', () => {
      runBatchTarget('hermes-sync', 'Sincronizar-Hermes.bat', btnBatHermesSync);
    });
  }
  if (btnOpenHermes) {
    btnOpenHermes.addEventListener('click', () => {
      runBatchTarget('hermes-open', 'Abrir-Hermes.bat', btnOpenHermes);
    });
  }

  // ==========================================
  // EVENT LISTENERS: APP 3 (Claude Desktop)
  // ==========================================
  if (btnSyncClaude) {
    btnSyncClaude.addEventListener('click', () => {
      syncAppEndpoint('/api/claude/configure', 'Claude Desktop', btnSyncClaude);
    });
  }
  if (btnBatClaudeSync) {
    btnBatClaudeSync.addEventListener('click', () => {
      runBatchTarget('claude-sync', 'Sincronizar-ClaudeDesktop.bat', btnBatClaudeSync);
    });
  }
  if (btnOpenClaude) {
    btnOpenClaude.addEventListener('click', () => {
      runBatchTarget('claude-open', 'Abrir-ClaudeDesktop.bat', btnOpenClaude);
    });
  }

  // ==========================================
  // EVENT LISTENERS: APP 4 (VS Code Copilot)
  // ==========================================
  if (btnSyncVSCode) {
    btnSyncVSCode.addEventListener('click', () => {
      syncAppEndpoint('/api/vscode/configure', 'VS Code (Copilot)', btnSyncVSCode);
    });
  }
  if (btnBatVSCodeSync) {
    btnBatVSCodeSync.addEventListener('click', () => {
      runBatchTarget('vscode-sync', 'Sincronizar-VSCode.bat', btnBatVSCodeSync);
    });
  }
  if (btnOpenVSCode) {
    btnOpenVSCode.addEventListener('click', () => {
      runBatchTarget('vscode-open', 'Abrir-VSCode.bat', btnOpenVSCode);
    });
  }

  // ==========================================
  // EVENT LISTENERS: APP 5 (Claude Code CLI)
  // ==========================================
  if (btnSyncClaudeCode) {
    btnSyncClaudeCode.addEventListener('click', () => {
      syncAppEndpoint('/api/claudecode/configure', 'Claude Code', btnSyncClaudeCode);
    });
  }
  if (btnBatClaudeCodeSync) {
    btnBatClaudeCodeSync.addEventListener('click', () => {
      runBatchTarget('claudecode-sync', 'Sincronizar-ClaudeCode.bat', btnBatClaudeCodeSync);
    });
  }
  if (btnOpenClaudeCode) {
    btnOpenClaudeCode.addEventListener('click', () => {
      runBatchTarget('claudecode-open', 'Abrir-ClaudeCode.bat', btnOpenClaudeCode);
    });
  }

  // ==========================================
  // EVENT LISTENERS: APP 6 (Codex Desktop)
  // ==========================================
  if (btnSyncCodex) {
    btnSyncCodex.addEventListener('click', () => {
      syncAppEndpoint('/api/codex/configure', 'Codex Desktop', btnSyncCodex);
    });
  }
  if (btnBatCodexSync) {
    btnBatCodexSync.addEventListener('click', () => {
      runBatchTarget('codex-sync', 'Sincronizar-Codex.bat', btnBatCodexSync);
    });
  }
  if (btnOpenCodex) {
    btnOpenCodex.addEventListener('click', () => {
      runBatchTarget('codex-open', 'Abrir-Codex.bat', btnOpenCodex);
    });
  }

  // ==========================================
  // MASTER LISTENERS & POLLING
  // ==========================================
  if (btnQuickSSO) {
    btnQuickSSO.addEventListener('click', triggerSSO);
  }
  if (btnSyncAllGlobal) {
    btnSyncAllGlobal.addEventListener('click', syncAllGlobal);
  }

  // Initialize
  checkAuthStatus();
  setInterval(checkAuthStatus, 15000);
});
