/**
 * OpenCode & CodeMie Web Dashboard - Client Logic
 */

document.addEventListener('DOMContentLoaded', () => {
  // Elements
  const statusBadge = document.getElementById('statusBadge');
  const btnRefreshStatus = document.getElementById('btnRefreshStatus');
  const summaryAccount = document.getElementById('summaryAccount');
  const summarySource = document.getElementById('summarySource');
  const summaryExpiry = document.getElementById('summaryExpiry');
  const summaryExpirySub = document.getElementById('summaryExpirySub');
  const summaryTarget = document.getElementById('summaryTarget');
  const summaryBridge = document.getElementById('summaryBridge');

  // SSO elements
  const inputInstanceUrl = document.getElementById('inputInstanceUrl');
  const inputClientId = document.getElementById('inputClientId');
  const inputCallbackPort = document.getElementById('inputCallbackPort');
  const inputCustomAuthUrl = document.getElementById('inputCustomAuthUrl');
  const inputCustomTokenUrl = document.getElementById('inputCustomTokenUrl');
  const btnStartSSO = document.getElementById('btnStartSSO');
  const btnCancelSSO = document.getElementById('btnCancelSSO');
  const ssoTracker = document.getElementById('ssoTracker');
  const ssoTrackerTitle = document.getElementById('ssoTrackerTitle');
  const ssoTrackerMsg = document.getElementById('ssoTrackerMsg');

  // Manual token & proxy
  const inputManualToken = document.getElementById('inputManualToken');
  const btnSaveToken = document.getElementById('btnSaveToken');
  const inputProxyUrl = document.getElementById('inputProxyUrl');
  const btnSaveProxy = document.getElementById('btnSaveProxy');
  const btnTestProxy = document.getElementById('btnTestProxy');

  // Models & chat
  const btnFetchModels = document.getElementById('btnFetchModels');
  const modelsList = document.getElementById('modelsList');
  const selectedModelBadge = document.getElementById('selectedModelBadge');
  const chatHistory = document.getElementById('chatHistory');
  const chatInput = document.getElementById('chatInput');
  const btnSendChat = document.getElementById('btnSendChat');

  // OpenCode configure
  const btnAutoConfigureOpenCode = document.getElementById('btnAutoConfigureOpenCode');
  const codeSnippetJson = document.getElementById('codeSnippetJson');
  const codeSnippetPowershell = document.getElementById('codeSnippetPowershell');
  const codeSnippetBash = document.getElementById('codeSnippetBash');

  // Diagnostic
  const diagUser = document.getElementById('diagUser');
  const diagEmail = document.getElementById('diagEmail');
  const diagSource = document.getElementById('diagSource');
  const diagMaskedToken = document.getElementById('diagMaskedToken');
  const diagExpires = document.getElementById('diagExpires');
  const diagInstance = document.getElementById('diagInstance');
  const btnLogout = document.getElementById('btnLogout');
  const terminalLog = document.getElementById('terminalLog');
  const btnClearLogs = document.getElementById('btnClearLogs');
  const toastContainer = document.getElementById('toastContainer');

  // State
  let currentSelectedModel = 'claude-3-5-sonnet';
  let ssoPollInterval = null;
  let expiryCountdown = null;
  let remainingSeconds = 0;

  // ==========================================
  // LOGGING & TOASTS
  // ==========================================

  function log(msg, type = 'info') {
    const now = new Date();
    const timeStr = now.toTimeString().split(' ')[0];
    const line = document.createElement('div');
    line.className = 'terminal-line';

    let colorClass = 'term-info';
    if (type === 'success') colorClass = 'term-success';
    if (type === 'warn') colorClass = 'term-warn';
    if (type === 'error') colorClass = 'term-error';

    line.innerHTML = `<span class="term-time">[${timeStr}]</span> <span class="${colorClass}">${escapeHtml(msg)}</span>`;
    terminalLog.appendChild(line);
    terminalLog.scrollTop = terminalLog.scrollHeight;
  }

  function showToast(message, type = 'info') {
    const toast = document.createElement('div');
    toast.className = `toast toast-${type}`;

    let icon = 'ℹ️';
    if (type === 'success') icon = '✅';
    if (type === 'error') icon = '❌';

    toast.innerHTML = `<span>${icon}</span> <span>${escapeHtml(message)}</span>`;
    toastContainer.appendChild(toast);

    setTimeout(() => {
      toast.style.opacity = '0';
      toast.style.transform = 'translateY(10px)';
      toast.style.transition = 'all 0.3s ease';
      setTimeout(() => toast.remove(), 300);
    }, 4000);
  }

  function escapeHtml(str) {
    if (!str) return '';
    return str
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  // ==========================================
  // TAB NAVIGATION
  // ==========================================

  document.querySelectorAll('.nav-tab').forEach((tabBtn) => {
    tabBtn.addEventListener('click', () => {
      document.querySelectorAll('.nav-tab').forEach((b) => b.classList.remove('active'));
      document.querySelectorAll('.tab-pane').forEach((p) => p.classList.remove('active'));

      tabBtn.classList.add('active');
      const targetPane = document.getElementById(tabBtn.dataset.tab);
      if (targetPane) targetPane.classList.add('active');

      if (tabBtn.dataset.tab === 'tab-models') {
        fetchModels();
      }
    });
  });

  // Subtabs for Code Snippets
  document.querySelectorAll('.config-subtab').forEach((subtabBtn) => {
    subtabBtn.addEventListener('click', () => {
      document.querySelectorAll('.config-subtab').forEach((b) => b.classList.remove('active'));
      document.querySelectorAll('.config-subtab-pane').forEach((p) => p.classList.remove('active'));

      subtabBtn.classList.add('active');
      const targetPane = document.getElementById(subtabBtn.dataset.subtab);
      if (targetPane) targetPane.classList.add('active');
    });
  });

  // Copy Buttons
  document.querySelectorAll('.btn-copy').forEach((copyBtn) => {
    copyBtn.addEventListener('click', () => {
      const targetId = copyBtn.dataset.target;
      const targetEl = document.getElementById(targetId);
      if (targetEl) {
        navigator.clipboard.writeText(targetEl.innerText).then(() => {
          const originalText = copyBtn.innerText;
          copyBtn.innerText = '¡Copiado!';
          setTimeout(() => (copyBtn.innerText = originalText), 2000);
          showToast('Copiado al portapapeles', 'success');
        });
      }
    });
  });

  // ==========================================
  // STATUS & COUNTDOWN
  // ==========================================

  async function refreshStatus() {
    try {
      const res = await fetch('/api/status');
      const data = await res.json();

      updateUIWithStatus(data);
    } catch (err) {
      log(`Error al consultar estado: ${err.message}`, 'error');
    }
  }

  function updateUIWithStatus(data) {
    const { authenticated, isExpired, expiresInSec, credentials, config, targetUrl, serverPort, codeMieConnect } = data;

    // Handle CodeMie Connect Auto-Detection Banner
    const codemieConnectBanner = document.getElementById('codemieConnectBanner');
    const connectUserEmail = document.getElementById('connectUserEmail');
    const connectUrl = document.getElementById('connectUrl');
    const connectPortPill = document.getElementById('connectPortPill');

    if (codeMieConnect && codeMieConnect.detected) {
      if (codemieConnectBanner) codemieConnectBanner.classList.remove('hidden');
      if (connectUserEmail && codeMieConnect.userEmail) {
        connectUserEmail.innerText = codeMieConnect.userEmail;
      }
      if (connectUrl && (codeMieConnect.syncCodeMieUrl || codeMieConnect.targetUrl)) {
        connectUrl.innerText = codeMieConnect.syncCodeMieUrl || codeMieConnect.targetUrl;
      }
      if (connectPortPill && codeMieConnect.port) {
        connectPortPill.innerText = `Puerto ${codeMieConnect.port} • Activo`;
      }
    } else if (codemieConnectBanner) {
      codemieConnectBanner.classList.add('hidden');
    }

    summaryBridge.innerText = `http://localhost:${serverPort}/v1`;

    if (config.instanceUrl && !inputInstanceUrl.value) {
      inputInstanceUrl.value = config.instanceUrl;
    }
    if (config.proxyUrl) {
      inputProxyUrl.value = config.proxyUrl;
    }
    if (config.clientId) {
      inputClientId.value = config.clientId;
    }

    summaryTarget.innerText = targetUrl || config.instanceUrl || 'http://localhost:8000';
    diagInstance.innerText = config.instanceUrl || config.proxyUrl || 'No configurada';

    if (authenticated && !isExpired) {
      statusBadge.className = 'status-badge connected';
      statusBadge.innerHTML = `<span class="status-dot"></span><span class="status-text">Conectado</span>`;

      const userDisplayName = credentials.userName || credentials.userEmail || 'Usuario CodeMie';
      summaryAccount.innerText = userDisplayName;
      summarySource.innerText = `Vía ${credentials.source}`;

      diagUser.innerText = credentials.userName || 'No especificado';
      diagEmail.innerText = credentials.userEmail || 'No especificado';
      diagSource.innerText = credentials.source;
      diagMaskedToken.innerText = credentials.maskedToken || '***';

      // Start countdown
      remainingSeconds = expiresInSec;
      startExpiryTimer();
      log(`Estado: Autenticado como ${userDisplayName}`, 'success');
    } else if (authenticated && isExpired) {
      statusBadge.className = 'status-badge warning';
      statusBadge.innerHTML = `<span class="status-dot"></span><span class="status-text">Token Expirado</span>`;
      summaryAccount.innerText = credentials.userName || 'Token Expirado';
      summarySource.innerText = 'Requiere renovar sesión';
      summaryExpiry.innerText = 'Expirado';
      summaryExpirySub.innerText = 'Inicia sesión de nuevo';
      stopExpiryTimer();
      log('Estado: El token ha expirado. Por favor inicia sesión.', 'warn');
    } else {
      statusBadge.className = 'status-badge disconnected';
      statusBadge.innerHTML = `<span class="status-dot"></span><span class="status-text">Desconectado</span>`;
      summaryAccount.innerText = 'No autenticado';
      summarySource.innerText = 'Sin credenciales';
      summaryExpiry.innerText = '--:--:--';
      summaryExpirySub.innerText = 'Inicia sesión para activar';
      stopExpiryTimer();

      diagUser.innerText = '--';
      diagEmail.innerText = '--';
      diagSource.innerText = '--';
      diagMaskedToken.innerText = '--';
      diagExpires.innerText = '--';
    }
  }

  function startExpiryTimer() {
    stopExpiryTimer();
    updateExpiryDisplay();
    expiryCountdown = setInterval(() => {
      remainingSeconds--;
      if (remainingSeconds <= 0) {
        stopExpiryTimer();
        refreshStatus();
      } else {
        updateExpiryDisplay();
      }
    }, 1000);
  }

  function stopExpiryTimer() {
    if (expiryCountdown) {
      clearInterval(expiryCountdown);
      expiryCountdown = null;
    }
  }

  function updateExpiryDisplay() {
    const hours = Math.floor(remainingSeconds / 3600);
    const minutes = Math.floor((remainingSeconds % 3600) / 60);
    const seconds = remainingSeconds % 60;

    const formatted = `${String(hours).padStart(2, '0')}:${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}`;
    summaryExpiry.innerText = formatted;
    summaryExpirySub.innerText = 'Tiempo restante';
    diagExpires.innerText = `${formatted} (${Math.round(remainingSeconds / 60)} min)`;
  }

  // ==========================================
  // SSO FLOW
  // ==========================================

  btnStartSSO.addEventListener('click', async () => {
    const instanceUrl = inputInstanceUrl.value.trim();
    if (!instanceUrl) {
      showToast('Por favor escribe la URL de CodeMie de tu empresa', 'error');
      inputInstanceUrl.focus();
      return;
    }

    const payload = {
      instanceUrl,
      clientId: inputClientId.value.trim() || 'opencode-client',
      port: inputCallbackPort.value.trim() || 8080,
      authUrl: inputCustomAuthUrl.value.trim() || undefined,
      tokenUrl: inputCustomTokenUrl.value.trim() || undefined,
    };

    try {
      btnStartSSO.disabled = true;
      ssoTracker.classList.remove('hidden');
      ssoTrackerTitle.innerText = 'Abriendo navegador para iniciar sesión...';
      ssoTrackerMsg.innerText = 'Completa el inicio de sesión en la ventana que se abrió en tu navegador.';
      log(`Iniciando flujo SSO con: ${instanceUrl}...`, 'info');

      const res = await fetch('/api/auth/sso/start', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });

      const data = await res.json();
      if (!data.ok) {
        throw new Error(data.error || 'No se pudo iniciar el flujo SSO');
      }

      showToast('Navegador abierto. Inicia sesión en CodeMie.', 'info');
      startPollingSSOStatus();
    } catch (err) {
      btnStartSSO.disabled = false;
      ssoTracker.classList.add('hidden');
      showToast(err.message, 'error');
      log(`Error SSO: ${err.message}`, 'error');
    }
  });

  function startPollingSSOStatus() {
    if (ssoPollInterval) clearInterval(ssoPollInterval);

    ssoPollInterval = setInterval(async () => {
      try {
        const res = await fetch('/api/auth/sso/status');
        const state = await res.json();

        if (state.status === 'code_received') {
          ssoTrackerTitle.innerText = 'Código recibido';
          ssoTrackerMsg.innerText = 'Intercambiando código con CodeMie...';
          log('Código de autorización recibido. Obteniendo token...', 'info');
        } else if (state.status === 'success') {
          clearInterval(ssoPollInterval);
          ssoPollInterval = null;
          btnStartSSO.disabled = false;
          ssoTracker.classList.add('hidden');

          showToast('¡Autenticación con CodeMie completada con éxito!', 'success');
          log('¡Autenticación SSO exitosa! Credenciales guardadas.', 'success');

          await refreshStatus();

          if (pendingPostAuthAction) {
            const nextAction = pendingPostAuthAction;
            pendingPostAuthAction = null;
            setTimeout(() => {
              document.getElementById('tabBtnOpenCode').click();
              nextAction();
            }, 800);
          } else {
            // Auto-switch to OpenCode tab to guide the user
            setTimeout(() => {
              document.getElementById('tabBtnOpenCode').click();
              autoConfigureOpenCode();
            }, 1200);
          }
        } else if (state.status === 'error') {
          clearInterval(ssoPollInterval);
          ssoPollInterval = null;
          btnStartSSO.disabled = false;
          ssoTracker.classList.add('hidden');

          showToast(state.message || 'Error durante la autenticación', 'error');
          log(`Fallo en autenticación: ${state.message}`, 'error');
        }
      } catch (err) {
        log(`Error al consultar estado SSO: ${err.message}`, 'warn');
      }
    }, 1000);
  }

  btnCancelSSO.addEventListener('click', async () => {
    if (ssoPollInterval) {
      clearInterval(ssoPollInterval);
      ssoPollInterval = null;
    }
    await fetch('/api/auth/sso/cancel', { method: 'POST' });
    ssoTracker.classList.add('hidden');
    btnStartSSO.disabled = false;
    showToast('Autenticación cancelada', 'info');
    log('Flujo SSO cancelado por el usuario', 'info');
  });

  // ==========================================
  // LOCAL CODEMIE CONNECT LINKING
  // ==========================================

  const btnConnectLocal = document.getElementById('btnConnectLocal');
  if (btnConnectLocal) {
    btnConnectLocal.addEventListener('click', async () => {
      try {
        btnConnectLocal.disabled = true;
        log('Vinculando automáticamente con CodeMie Connect de tu equipo...', 'info');

        const res = await fetch('/api/auth/codemie-connect/connect', { method: 'POST' });
        const data = await res.json();
        if (!data.ok) throw new Error(data.error);

        showToast('¡Vinculado con CodeMie Connect con éxito!', 'success');
        log(`Conectado al proxy local ${data.proxyUrl} (${data.userEmail})`, 'success');

        await refreshStatus();

        // Switch to models tab to show available models
        setTimeout(() => {
          const tabModels = document.getElementById('tabBtnModels');
          if (tabModels) tabModels.click();
        }, 1200);
      } catch (err) {
        showToast(err.message, 'error');
        log(`Error al vincular con CodeMie Connect: ${err.message}`, 'error');
      } finally {
        btnConnectLocal.disabled = false;
      }
    });
  }

  // ==========================================
  // MANUAL TOKEN & PROXY
  // ==========================================

  btnSaveToken.addEventListener('click', async () => {
    const token = inputManualToken.value.trim();
    if (!token) {
      showToast('Por favor introduce un token', 'error');
      return;
    }

    try {
      const res = await fetch('/api/auth/token', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          token,
          instanceUrl: inputInstanceUrl.value.trim() || undefined,
        }),
      });

      const data = await res.json();
      if (!data.ok) throw new Error(data.error);

      showToast('Token guardado y activado correctamente', 'success');
      log('Token de acceso guardado manualmente con éxito.', 'success');
      inputManualToken.value = '';
      refreshStatus();
    } catch (err) {
      showToast(err.message, 'error');
      log(`Error guardando token: ${err.message}`, 'error');
    }
  });

  btnSaveProxy.addEventListener('click', async () => {
    const proxyUrl = inputProxyUrl.value.trim();
    try {
      const res = await fetch('/api/config', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ proxyUrl }),
      });
      const data = await res.json();
      if (!data.ok) throw new Error(data.error);
      showToast('URL de proxy actualizada', 'success');
      log(`Proxy URL configurado a: ${proxyUrl}`, 'info');
      refreshStatus();
    } catch (err) {
      showToast(err.message, 'error');
    }
  });

  btnTestProxy.addEventListener('click', async () => {
    log('Probando conectividad con CodeMie / Proxy...', 'info');
    try {
      const res = await fetch('/api/test/connection');
      const data = await res.json();

      if (data.ok) {
        showToast(data.message, 'success');
        log(`Prueba de conexión exitosa: ${data.message} (${data.targetUrl})`, 'success');
      } else {
        showToast(data.message, 'error');
        log(`Prueba de conexión falló: ${data.message} (${data.targetUrl})`, 'warn');
      }
    } catch (err) {
      showToast(`Error al probar: ${err.message}`, 'error');
    }
  });

  // ==========================================
  // MODELS & LIVE CHAT
  // ==========================================

  async function fetchModels() {
    modelsList.innerHTML = `
      <div class="loading-state">
        <div class="sso-spinner"></div>
        <p>Consultando modelos en CodeMie...</p>
      </div>
    `;

    try {
      const res = await fetch('/api/models');
      const data = await res.json();

      if (!data.models || data.models.length === 0) {
        modelsList.innerHTML = `<p class="form-hint">No se detectaron modelos. Asegúrate de estar autenticado.</p>`;
        return;
      }

      modelsList.innerHTML = '';
      data.models.forEach((m) => {
        const isSelected = m === currentSelectedModel;
        const chip = document.createElement('div');
        chip.className = `model-chip ${isSelected ? 'selected' : ''}`;
        chip.innerHTML = `
          <div class="model-chip-info">
            <span class="model-name">${escapeHtml(m)}</span>
            <span class="model-tag">CodeMie Engine</span>
          </div>
          <div class="model-select-indicator">${isSelected ? '✓' : ''}</div>
        `;

        chip.addEventListener('click', () => {
          document.querySelectorAll('.model-chip').forEach((c) => {
            c.classList.remove('selected');
            const ind = c.querySelector('.model-select-indicator');
            if (ind) ind.innerText = '';
          });

          chip.classList.add('selected');
          chip.querySelector('.model-select-indicator').innerText = '✓';
          currentSelectedModel = m;
          selectedModelBadge.innerText = m;
          log(`Modelo seleccionado: ${m}`, 'info');
        });

        modelsList.appendChild(chip);
      });

      log(`Lista de modelos cargada (${data.models.length} disponibles)`, 'info');
      // Populate OpenCode model selector dropdown with categorized optgroups
      const selectOpenCodeModel = document.getElementById('selectOpenCodeModel');
      const modelsCountBadge = document.getElementById('modelsCountBadge');

      if (modelsCountBadge && data.models) {
        modelsCountBadge.innerText = `${data.models.length} disponibles`;
      }

      if (selectOpenCodeModel && data.models && data.models.length > 0) {
        const previousVal = selectOpenCodeModel.value || 'claude-sonnet-4-5-20250929';
        selectOpenCodeModel.innerHTML = '';

        const groups = {
          '👑 Anthropic Claude': [],
          '🧠 OpenAI GPT & Codex': [],
          '🔬 OpenAI Razonamiento (O-Series)': [],
          '⚡ Google Gemini': [],
          '🚀 DeepSeek, Qwen & Otros': [],
        };

        data.models.forEach((m) => {
          const lower = m.toLowerCase();
          if (lower.startsWith('claude')) {
            groups['👑 Anthropic Claude'].push(m);
          } else if (lower.startsWith('gpt')) {
            groups['🧠 OpenAI GPT & Codex'].push(m);
          } else if (lower.startsWith('o1') || lower.startsWith('o3') || lower.startsWith('o4')) {
            groups['🔬 OpenAI Razonamiento (O-Series)'].push(m);
          } else if (lower.startsWith('gemini')) {
            groups['⚡ Google Gemini'].push(m);
          } else {
            groups['🚀 DeepSeek, Qwen & Otros'].push(m);
          }
        });

        for (const [groupName, modelList] of Object.entries(groups)) {
          if (modelList.length === 0) continue;
          const optgroup = document.createElement('optgroup');
          optgroup.label = `${groupName} (${modelList.length})`;

          modelList.forEach((m) => {
            const opt = document.createElement('option');
            opt.value = m;
            opt.innerText = m + (m === 'claude-sonnet-4-5-20250929' ? ' (Recomendado para Código)' : '');
            if (m === previousVal) {
              opt.selected = true;
            }
            optgroup.appendChild(opt);
          });

          selectOpenCodeModel.appendChild(optgroup);
        }
      }
    } catch (err) {
      modelsList.innerHTML = `<p class="form-hint">Error al cargar modelos: ${escapeHtml(err.message)}</p>`;
      log(`Error cargando modelos: ${err.message}`, 'error');
    }
  }

  btnFetchModels.addEventListener('click', fetchModels);

  btnSendChat.addEventListener('click', sendTestChat);
  chatInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      sendTestChat();
    }
  });

  async function sendTestChat() {
    const text = chatInput.value.trim();
    if (!text) return;

    appendChatMessage('user', text);
    chatInput.value = '';
    btnSendChat.disabled = true;

    const assistantMsgEl = appendChatMessage('assistant', 'Pensando respuesta de CodeMie...');
    const bubble = assistantMsgEl.querySelector('.msg-bubble');

    log(`Enviando prompt a CodeMie [${currentSelectedModel}]...`, 'info');

    try {
      const res = await fetch('/api/test/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          model: currentSelectedModel,
          message: text,
        }),
      });

      const data = await res.json();
      if (!data.ok) throw new Error(data.error);

      bubble.innerText = data.reply;
      log(`Respuesta recibida correctamente del modelo ${data.model}`, 'success');
    } catch (err) {
      bubble.innerText = `❌ Error: ${err.message}`;
      log(`Fallo en chat con el modelo: ${err.message}`, 'error');
    } finally {
      btnSendChat.disabled = false;
    }
  }

  function appendChatMessage(role, text) {
    const msg = document.createElement('div');
    msg.className = `chat-msg chat-${role}`;

    const avatar = role === 'assistant' ? '🤖' : '👤';
    msg.innerHTML = `
      <div class="msg-avatar">${avatar}</div>
      <div class="msg-bubble">${escapeHtml(text)}</div>
    `;

    chatHistory.appendChild(msg);
    chatHistory.scrollTop = chatHistory.scrollHeight;
    return msg;
  }

  // Post-auth action queue
  let pendingPostAuthAction = null;

  async function triggerAutoSSOFlow(action) {
    pendingPostAuthAction = action;
    log('🔐 No hay sesión activa. Iniciando flujo de autenticación SSO...', 'info');
    showToast('Abriendo navegador para autenticación SSO corporativa...', 'info');

    // If local CodeMie Connect is detected, try linking with 1 click first
    if (btnConnectLocal && !btnConnectLocal.closest('.codemie-connect-banner').classList.contains('hidden')) {
      try {
        log('Vinculando automáticamente con CodeMie Connect detectado en tu PC...', 'info');
        const res = await fetch('/api/auth/codemie-connect/connect', { method: 'POST' });
        const data = await res.json();
        if (data.ok) {
          showToast('¡Vinculado con CodeMie Connect con éxito!', 'success');
          await refreshStatus();
          if (pendingPostAuthAction) {
            const next = pendingPostAuthAction;
            pendingPostAuthAction = null;
            setTimeout(() => next(), 500);
            return;
          }
        }
      } catch {}
    }

    // Switch to auth tab and trigger SSO
    const tabBtnAuth = document.getElementById('tabBtnAuth');
    if (tabBtnAuth) tabBtnAuth.click();
    btnStartSSO.click();
  }

  // ==========================================
  // CONFIGURE OPENCODE
  // ==========================================

  async function autoConfigureOpenCode(modelToSet) {
    const selectEl = document.getElementById('selectOpenCodeModel');
    const chosenModel = modelToSet || (selectEl ? selectEl.value : 'claude-sonnet-4-5-20250929');

    log(`Configurando OpenCode con modelo predeterminado: ${chosenModel}...`, 'info');
    try {
      const res = await fetch('/api/opencode/configure', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ defaultModel: chosenModel }),
      });
      const data = await res.json();

      if (res.status === 401 || (data.error && data.error.includes('autentic'))) {
        triggerAutoSSOFlow(() => autoConfigureOpenCode(chosenModel));
        return;
      }

      if (!data.ok) throw new Error(data.error);

      showToast(`¡OpenCode configurado con ${data.defaultModel}!`, 'success');
      log(`opencode.json actualizado con éxito. Modelo: ${data.defaultModel}`, 'success');

      if (data.configSnippet) {
        codeSnippetJson.innerText = JSON.stringify(data.configSnippet, null, 2);
      }

      codeSnippetPowershell.innerText = data.commands.powershell;
      codeSnippetBash.innerText = data.commands.bash;
      refreshStatus();
    } catch (err) {
      showToast(err.message, 'error');
      log(`Error configurando OpenCode: ${err.message}`, 'error');
    }
  }

  const btnApplyModel = document.getElementById('btnApplyModel');
  if (btnApplyModel) {
    btnApplyModel.addEventListener('click', () => {
      const selectEl = document.getElementById('selectOpenCodeModel');
      autoConfigureOpenCode(selectEl ? selectEl.value : null);
    });
  }

  // Live filter for OpenCode models dropdown
  const inputFilterOpenCodeModels = document.getElementById('inputFilterOpenCodeModels');
  if (inputFilterOpenCodeModels) {
    inputFilterOpenCodeModels.addEventListener('input', (e) => {
      const q = e.target.value.toLowerCase().trim();
      const select = document.getElementById('selectOpenCodeModel');
      if (!select) return;

      const optgroups = select.querySelectorAll('optgroup');
      optgroups.forEach((group) => {
        let hasVisibleChild = false;
        const options = group.querySelectorAll('option');
        options.forEach((opt) => {
          const match = opt.value.toLowerCase().includes(q) || opt.innerText.toLowerCase().includes(q);
          opt.style.display = match ? '' : 'none';
          if (match) hasVisibleChild = true;
        });
        group.style.display = hasVisibleChild ? '' : 'none';
      });
    });
  }

  btnAutoConfigureOpenCode.addEventListener('click', () => autoConfigureOpenCode());

  const btnAutoConfigureHermes = document.getElementById('btnAutoConfigureHermes');
  if (btnAutoConfigureHermes) {
    btnAutoConfigureHermes.addEventListener('click', async () => {
      const selectEl = document.getElementById('selectOpenCodeModel');
      const model = selectEl ? selectEl.value : null;
      btnAutoConfigureHermes.disabled = true;
      btnAutoConfigureHermes.innerHTML = `<span class="spinner" style="width:14px;height:14px;"></span> Sincronizando Hermes...`;

      try {
        const res = await fetch('/api/hermes/configure', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ defaultModel: model })
        });
        const data = await res.json();

        if (res.status === 401 || (data.error && data.error.includes('autentic'))) {
          triggerAutoSSOFlow(() => btnAutoConfigureHermes.click());
          return;
        }

        if (!data.ok) throw new Error(data.error || 'Error al sincronizar Hermes');

        showToast(data.message, 'success');
        log(`Hermes configurado con éxito. Modelo: ${data.defaultModel} (${data.modelsCount} modelos)`, 'success');
        refreshStatus();
      } catch (err) {
        showToast(err.message, 'error');
        log(`Error configurando Hermes: ${err.message}`, 'error');
      } finally {
        btnAutoConfigureHermes.disabled = false;
        btnAutoConfigureHermes.innerHTML = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" style="width:16px;height:16px;"><path stroke-linecap="round" stroke-linejoin="round" d="M12 6V4m0 2a2 2 0 100 4m0-4a2 2 0 110 4m-6 8a2 2 0 100-4m0 4a2 2 0 110-4m0 4v2m0-6V4m6 6v10m6-2a2 2 0 100-4m0 4a2 2 0 110-4m0 4v2m0-6V4" /></svg> Configurar Hermes`;
      }
    });
  }

  const btnSyncAll = document.getElementById('btnSyncAll');
  if (btnSyncAll) {
    btnSyncAll.addEventListener('click', async () => {
      const selectEl = document.getElementById('selectOpenCodeModel');
      const model = selectEl ? selectEl.value : null;
      btnSyncAll.disabled = true;
      btnSyncAll.innerHTML = `<span class="spinner" style="width:14px;height:14px;"></span> Sincronizando Ambos...`;

      try {
        const res = await fetch('/api/sync-all', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ defaultModel: model })
        });
        const data = await res.json();

        if (res.status === 401 || (data.error && data.error.includes('autentic'))) {
          triggerAutoSSOFlow(() => btnSyncAll.click());
          return;
        }

        if (!data.ok) throw new Error(data.error || 'Error al sincronizar todo');

        showToast(data.message, 'success');
        log('¡OpenCode y Hermes Desktop sincronizados simultáneamente!', 'success');
        if (data.opencode && data.opencode.configSnippet) {
          codeSnippetJson.innerText = JSON.stringify(data.opencode.configSnippet, null, 2);
        }
        refreshStatus();
      } catch (err) {
        showToast(err.message, 'error');
        log(`Error en sincronización total: ${err.message}`, 'error');
      } finally {
        btnSyncAll.disabled = false;
        btnSyncAll.innerHTML = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" style="width:16px;height:16px;"><path stroke-linecap="round" stroke-linejoin="round" d="M5 13l4 4L19 7" /></svg> Sincronizar Todo`;
      }
    });
  }

  // ==========================================
  // LOGOUT & CLEANUP
  // ==========================================

  btnLogout.addEventListener('click', async () => {
    if (!confirm('¿Seguro que deseas cerrar la sesión actual de CodeMie?')) return;

    try {
      await fetch('/api/auth/logout', { method: 'POST' });
      showToast('Sesión cerrada correctamente', 'info');
      log('Sesión cerrada. Credenciales eliminadas.', 'info');
      refreshStatus();
    } catch (err) {
      showToast(err.message, 'error');
    }
  });

  btnClearLogs.addEventListener('click', () => {
    terminalLog.innerHTML = `<div class="terminal-line"><span class="term-time">[Consola]</span> <span class="term-info">Registros limpiados</span></div>`;
  });

  btnRefreshStatus.addEventListener('click', () => {
    showToast('Actualizando estado...', 'info');
    refreshStatus();
  });

  // Initial load
  refreshStatus();
  fetchModels();
});
