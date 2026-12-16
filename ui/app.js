/* CodeMie AI Hub v10.0 - Public GA Edition (Zero-to-Ready, Local Telemetry, SHA-256 Updater & Support Bundle). */
'use strict';

const $ = (id) => document.getElementById(id);
const ic = (n, s, sw) => Icons.ui(n, s, sw);
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const escJs = (s) => String(s ?? '').replace(/\\/g, '\\\\').replace(/'/g, "\\'");

let state = null;
let lastLogSeq = 0;
let currentView = 'apps';
let firstStateApplied = false;
let appsViewMode = 'grid';
try { const av = localStorage.getItem('cm.appsView'); if (['grid', 'list', 'flow'].includes(av)) appsViewMode = av; } catch (e) {}
const sigs = {};
const QUICK_MODELS = ['gpt-6-luna', 'claude-sonnet-4-5-20250929', 'claude-opus-5-5', 'gemini-3.8-flash', 'deepseek-v4-pro'];
const FAMILIES = ['all', 'Claude / Anthropic', 'OpenAI / GPT', 'Google Gemini', 'DeepSeek / Otros'];
const CAT_FILTERS = ['all', 'detected', 'active', 'Desktop', 'IDE', 'CLI'];
const THEMES = ['obsidian', 'midnight', 'aurora', 'graphite', 'light'];
const ACCENTS = [
  { id: 'mono', hex: '#cbd5e1' },
  { id: 'indigo', hex: '#818cf8' },
  { id: 'emerald', hex: '#34d399' },
  { id: 'amber', hex: '#f59e0b' },
  { id: 'rose', hex: '#fb7185' },
];
const LANGS = [{ c: 'es', n: 'Español' }, { c: 'en', n: 'English' }, { c: 'pt', n: 'Português' }, { c: 'de', n: 'Deutsch' }];
const HOTKEYS = ['ctrl+alt+m', 'ctrl+alt+h', 'ctrl+shift+m', 'ctrl+alt+c', 'off'];
const NO_SPLASH = document.documentElement.classList.contains('no-splash');
if (!NO_SPLASH) document.documentElement.classList.add('booting');

/* ----------------------------------------------------- frameless window */
function updateMaxUi(isMax) {
  document.documentElement.classList.toggle('win-max', !!isMax);
  const ico = $('win-max-ico');
  const btn = $('win-btn-max');
  if (ico) {
    ico.dataset.icon = isMax ? 'winRestore' : 'winMax';
    ico.innerHTML = ic(ico.dataset.icon, 12, 1.6);
  }
  if (btn) btn.title = t(isMax ? 'tb.restore' : 'tb.max');
}
function winMinimize() { window.pywebview?.api?.win_minimize(); }
async function winToggleMaximize() {
  const res = await window.pywebview?.api?.win_toggle_maximize();
  if (res) updateMaxUi(!!res.maximized);
}
function winClose() { window.pywebview?.api?.win_close(); }
let snapHideTimer = null;
function showSnapPopover() { clearTimeout(snapHideTimer); $('snap-popover')?.classList.add('open'); }
function hideSnapPopoverSoon() { clearTimeout(snapHideTimer); snapHideTimer = setTimeout(() => $('snap-popover')?.classList.remove('open'), 180); }
async function winSnap(side) {
  hideSnapPopoverSoon();
  $('snap-popover')?.classList.remove('open');
  const res = await window.pywebview?.api?.win_snap(side);
  if (res) updateMaxUi(!!res.maximized);
}

(function setupEdgeResize() {
  let active = null, rafPending = false, latestBounds = null;
  document.querySelectorAll('.win-resize').forEach((el) => {
    el.addEventListener('mousedown', async (ev) => {
      if (ev.button !== 0 || document.documentElement.classList.contains('win-max')) return;
      ev.preventDefault();
      const b = await window.pywebview?.api?.win_get_bounds();
      if (!b || b.maximized) return;
      active = { edge: el.dataset.edge, sx: ev.screenX, sy: ev.screenY, b };
    });
  });
  window.addEventListener('mousemove', (ev) => {
    if (!active) return;
    const sc = active.b.scale || 1;
    const dx = Math.round((ev.screenX - active.sx) * sc);
    const dy = Math.round((ev.screenY - active.sy) * sc);
    const minW = Math.round(1060 * sc), minH = Math.round(720 * sc);
    let { x, y, w, h } = active.b;
    const e = active.edge;
    if (e.includes('e')) w = Math.max(minW, w + dx);
    if (e.includes('s')) h = Math.max(minH, h + dy);
    if (e.includes('w')) { const nw = Math.max(minW, w - dx); x += (w - nw); w = nw; }
    if (e.includes('n')) { const nh = Math.max(minH, h - dy); y += (h - nh); h = nh; }
    latestBounds = [x, y, w, h];
    if (!rafPending) {
      rafPending = true;
      requestAnimationFrame(() => {
        rafPending = false;
        if (active && latestBounds) window.pywebview?.api?.win_set_bounds(...latestBounds);
      });
    }
  });
  window.addEventListener('mouseup', () => { active = null; latestBounds = null; });
})();

/* ------------------------------------------- cursor spotlight tracking */
document.addEventListener('pointermove', (e) => {
  const card = e.target.closest?.('.spotlight');
  if (!card) return;
  const r = card.getBoundingClientRect();
  card.style.setProperty('--mx', (e.clientX - r.left).toFixed(1) + 'px');
  card.style.setProperty('--my', (e.clientY - r.top).toFixed(1) + 'px');
});

/* ---------------------------------------------------------------- toast */
let toastTimer = null;
function showToast(x) {
  let msg = x;
  if (x && typeof x === 'object') msg = t(x.k, x.p);
  else if (typeof x === 'string' && I18N.has(x)) msg = t(x);
  const el = $('toast');
  el.textContent = msg;
  el.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.remove('show'), 2800);
}

/* ------------------------------------------------------------------ i18n */
function hydrateIcons(root) {
  (root || document).querySelectorAll('[data-icon]').forEach((el) => {
    if (el.dataset.hydrated === el.dataset.icon) return;
    el.innerHTML = ic(el.dataset.icon, Number(el.dataset.size) || 15, el.dataset.sw ? Number(el.dataset.sw) : undefined);
    el.dataset.hydrated = el.dataset.icon;
    el.style.display = el.style.display || 'inline-flex';
  });
}
function applyI18n() {
  document.documentElement.lang = I18N.lang;
  document.querySelectorAll('[data-i18n]').forEach((el) => { el.textContent = t(el.dataset.i18n); });
  document.querySelectorAll('[data-i18n-title]').forEach((el) => { el.title = t(el.dataset.i18nTitle); });
  document.querySelectorAll('[data-i18n-ph]').forEach((el) => { el.placeholder = t(el.dataset.i18nPh); });
  $('lang-code').textContent = I18N.lang.toUpperCase();
  document.title = 'CodeMie AI Hub';
  Object.keys(sigs).forEach((k) => delete sigs[k]);
  if (state) renderAll();
  applyConsoleFilter();
  if ($('tour-overlay')?.classList.contains('open')) renderTourStep();
  updateMaxUi(document.documentElement.classList.contains('win-max'));
  renderLangMenu();
  placeNavIndicator();
}
function setLang(code, persist = true) {
  if (!['es', 'en', 'pt', 'de'].includes(code)) return;
  I18N.lang = code;
  try { localStorage.setItem('cm.lang', code); } catch (e) {}
  applyI18n();
  if (persist && window.pywebview?.api) window.pywebview.api.set_language(code);
  closeLangMenu();
  if ($('settings-modal').classList.contains('open')) renderSettings();
}
function toggleLangMenu(ev) {
  ev.stopPropagation();
  const m = $('lang-menu');
  if (m.classList.contains('open')) return closeLangMenu();
  renderLangMenu();
  const r = $('btn-lang').getBoundingClientRect();
  m.style.top = r.bottom + 6 + 'px';
  m.style.right = Math.max(8, window.innerWidth - r.right) + 'px';
  m.classList.add('open');
}
function closeLangMenu() { $('lang-menu').classList.remove('open'); }
function renderLangMenu() {
  $('lang-menu').innerHTML = LANGS.map((l) =>
    `<button class="pop-item ${l.c === I18N.lang ? 'active' : ''}" onclick="setLang('${l.c}')"><span>${l.n}</span><span class="pop-code">${l.c.toUpperCase()}${l.c === I18N.lang ? ' ' + ic('check', 11, 2.2) : ''}</span></button>`).join('');
}

/* ------------------------------------------------------- tema y densidad */
function applyTheme(th) {
  if (!THEMES.includes(th)) th = 'obsidian';
  document.documentElement.setAttribute('data-theme', th);
  try { localStorage.setItem('cm.theme', th); } catch (e) {}
  const icoName = th === 'light' ? 'sun' : (th === 'graphite' ? 'contrast' : (th === 'midnight' ? 'layers' : (th === 'aurora' ? 'bolt' : 'moon')));
  $('btn-theme').innerHTML = ic(icoName, 14, 1.7);
}
function applyAccent(ac) {
  const valid = ACCENTS.some((x) => x.id === ac) ? ac : 'mono';
  document.documentElement.setAttribute('data-accent', valid);
  try { localStorage.setItem('cm.accent', valid); } catch (e) {}
}
async function setAccentTo(ac) {
  applyAccent(ac);
  if (window.pywebview?.api) await window.pywebview.api.set_accent(ac);
  if ($('settings-modal').classList.contains('open')) renderSettings();
  if (isOpen('onboarding-modal')) renderOnboardingModal();
}
function applyRail(on) {
  document.documentElement.classList.toggle('rail-mode', !!on);
  try { localStorage.setItem('cm.rail', on ? '1' : '0'); } catch (e) {}
  setTimeout(() => { placeNavIndicator(); if (appsViewMode === 'flow') drawTopologyWires(); }, 230);
}
function toggleRail() { applyRail(!document.documentElement.classList.contains('rail-mode')); }
function applyDensity(d) {
  d = d === 'compact' ? 'compact' : 'comfortable';
  document.documentElement.setAttribute('data-density', d);
  try { localStorage.setItem('cm.density', d); } catch (e) {}
  setTimeout(placeNavIndicator, 30);
}
async function setThemeTo(th) {
  applyTheme(th);
  if (window.pywebview?.api) await window.pywebview.api.set_theme(th);
  if ($('settings-modal').classList.contains('open')) renderSettings();
  if (isOpen('onboarding-modal')) renderOnboardingModal();
}
function cycleTheme() {
  const cur = document.documentElement.getAttribute('data-theme');
  setThemeTo(THEMES[(THEMES.indexOf(cur) + 1) % THEMES.length]);
}
async function setDensityTo(d) {
  applyDensity(d);
  if (window.pywebview?.api) await window.pywebview.api.set_density(d);
  if ($('settings-modal').classList.contains('open')) renderSettings();
}

/* ---------------------------------------------------------------- vistas */
function placeNavIndicator() {
  const ind = $('nav-indicator');
  const act = document.querySelector('.nav-item.active');
  if (!ind || !act) return;
  ind.style.height = act.offsetHeight + 'px';
  ind.style.transform = `translateY(${act.offsetTop}px)`;
  ind.style.opacity = '1';
}
function switchView(view) {
  if (document.documentElement.classList.contains('quickbar-mode')) exitQuickbarMode();
  currentView = view;
  document.querySelectorAll('.nav-item').forEach((b) => b.classList.toggle('active', b.dataset.view === view));
  document.querySelectorAll('.view').forEach((v) => v.classList.toggle('active', v.id === 'view-' + view));
  placeNavIndicator();
  const api = window.pywebview?.api;
  if (view === 'diag' && api && (!state?.diag_checks || !state.diag_checks.length)) api.run_diagnostics();
  if (view === 'updates' && api && (!state?.update_items || !state.update_items.length)) api.check_updates(false);
  if (view === 'catalog') renderCatalog();
  if (view === 'mcp') renderMcp(true);
  if (view === 'apps' && appsViewMode === 'flow') requestAnimationFrame(drawTopologyWires);
}
async function apiCall(method, toast, ...args) {
  if (!window.pywebview?.api) return;
  if (toast) showToast(toast);
  try {
    const res = await window.pywebview.api[method](...args);
    setTimeout(() => pollState(true), 220);
    return res;
  } catch (e) { showToast({ k: 'toast.error', p: { e: String(e) } }); }
}

/* --------------------------------------------------------------- modales */
function openModal(id) {
  if (document.documentElement.classList.contains('quickbar-mode')) exitQuickbarMode();
  const m = $(id);
  m.classList.add('open');
  requestAnimationFrame(() => requestAnimationFrame(() => m.classList.add('shown')));
}
function closeModal(id) {
  const m = $(id);
  if (!m.classList.contains('open')) return;
  m.classList.remove('shown');
  setTimeout(() => { if (!m.classList.contains('shown')) m.classList.remove('open'); }, 240);
}
const isOpen = (id) => $(id).classList.contains('open');

/* ----------------------------------------------------------- utilidades */
function trLatest(v) {
  const map = { 'Comprobando...': 'upd.checking', 'Bajo demanda': 'upd.on_demand', 'Al día': 'upd.up_to_date' };
  return map[v] ? t(map[v]) : v;
}
function tOr(key, fallback, p) { return I18N.has(key) ? t(key, p) : fallback; }
function famLabel(f) { return f === 'all' ? t('fam.all') : (f === 'DeepSeek / Otros' ? 'DeepSeek / ' + t('fam.others') : f); }
function modelCaps(m) {
  const id = String(m?.id || '').toLowerCase();
  const caps = [];
  if (/(^o\d|opus|sonnet-4-6|sonnet-5|gpt-5|gpt-6|pro\b|argon|thinking|reason|deepseek|k2)/.test(id)) caps.push('reasoning');
  if (/(codex|coder|code)/.test(id)) caps.push('code');
  if (/(mini|nano|flash|haiku|luna)/.test(id)) caps.push('fast');
  return caps.slice(0, 3);
}
function formatTokensBadge(m) {
  const mode = (m.mode || m.type || '').toLowerCase();
  if (mode === 'embedding') return 'embed';
  if (mode === 'router') return 'router';
  const k = (n) => (n >= 1000000 ? `${Math.round(n / 100000) / 10}M` : `${Math.round(n / 1000)}K`);
  return m.max_input_tokens ? k(m.max_input_tokens) : '';
}
function formatModelLabel(id) {
  const item = (state?.models_catalog || []).find((m) => m.id === id);
  if (item && item.name && item.name !== id) return item.name.replace(/\s*\([^)]*\)/g, '').replace(/^(Bedrock|VertexAI)\s+/i, '').slice(0, 18);
  return id.replace(/-\d{8}$/, '').slice(0, 18);
}
function modelFamily(id) {
  const item = (state?.models_catalog || []).find((m) => m.id === id);
  if (item?.family) return item.family;
  const ml = String(id || '').toLowerCase();
  if (ml.includes('claude')) return 'Claude / Anthropic';
  if (ml.includes('gemini')) return 'Google Gemini';
  if (ml.includes('gpt') || /^o[134]/.test(ml)) return 'OpenAI / GPT';
  return 'DeepSeek / Otros';
}
function familySlug(id) {
  const f = modelFamily(id);
  if (f.includes('OpenAI')) return 'openai';
  if (f.includes('Claude')) return 'claude';
  if (f.includes('Gemini')) return 'gemini';
  if (f.includes('DeepSeek')) return 'deepseek';
  return 'other';
}
const numTweens = new WeakMap();
function animateNumber(el, target, suffix = '') {
  if (!el) return;
  const end = Math.max(0, Math.round(Number(target) || 0));
  const prev = Number(el.dataset.val);
  if (!Number.isFinite(prev)) { el.dataset.val = String(end); el.textContent = `${end}${suffix}`; return; }
  if (prev === end) return;
  if (numTweens.has(el)) cancelAnimationFrame(numTweens.get(el));
  const t0 = performance.now(), dur = 260;
  const step = (now) => {
    const p = Math.min(1, (now - t0) / dur);
    const e = 1 - Math.pow(1 - p, 3);
    el.textContent = `${Math.round(prev + (end - prev) * e)}${suffix}`;
    if (p < 1) numTweens.set(el, requestAnimationFrame(step));
    else { el.dataset.val = String(end); numTweens.delete(el); }
  };
  numTweens.set(el, requestAnimationFrame(step));
}

/* ============================================================ ACCIONES */
function syncAll() {
  const n = (state?.apps || []).length || 5;
  apiCall('sync_all', { k: 'toast.syncing_n', p: { n } });
}
function toggleSwitch(which) {
  if (!state || !window.pywebview?.api) return;
  if (which === 'guardian') {
    const nx = !state.auto_reconnect;
    apiCall('set_guardian', nx ? 'toast.guardian_on' : 'toast.guardian_off', nx);
  } else if (which === 'autostart') {
    const nx = !state.is_autostart_on;
    apiCall('set_autostart', nx ? 'toast.autostart_on' : 'toast.autostart_off', nx);
  } else if (which === 'tray') {
    apiCall('set_close_to_tray', null, !state.close_to_tray);
  }
}
function copyProxyInfo(btn) {
  const m = state?.current_model || 'gpt-6-luna';
  navigator.clipboard?.writeText(`OpenAI Base URL: http://127.0.0.1:4001/v1\nAnthropic Base URL: http://127.0.0.1:4001\nAPI Key: codemie-proxy\nModel: ${m}`);
  showToast('toast.proxy_copied');
  flashCopied(btn);
}
function flashCopied(btn) {
  if (!btn) return;
  btn.classList.add('copied');
  setTimeout(() => btn.classList.remove('copied'), 900);
}
function testCurrentModel() {
  const m = state?.current_model || 'gpt-6-luna';
  apiCall('test_model', { k: 'toast.testing', p: { m } }, m);
}
function appAct(action, id) {
  const app = (state?.apps || []).concat(state?.catalog || []).find((a) => a.id === id);
  const name = app?.name || id;
  if (action === 'open') apiCall('open_app', { k: 'toast.opening', p: { name } }, id);
  else if (action === 'sync') apiCall('sync_app', { k: 'toast.syncing_app', p: { name } }, id, null);
  else if (action === 'folder') apiCall('open_app_config', { k: 'toast.opening_cfg', p: { name } }, id);
  else if (action === 'restart') apiCall('restart_app', { k: 'toast.restarting', p: { name } }, id);
  else if (action === 'hide') apiCall('toggle_catalog_app', { k: 'toast.hidden', p: { name } }, id, false);
  else if (action === 'inspect') openInspector(id);
  else if (action === 'install') installApp(id);
}
async function installApp(id) {
  const app = (state?.catalog || []).find((a) => a.id === id);
  const res = await apiCall('install_catalog_app', { k: app?.install_kind === 'web' ? 'toast.opening_official' : 'toast.installing', p: { name: app?.name || id } }, id);
  if (res === false) showToast('toast.install_unavailable');
}

/* ============================================================= RENDER */
function renderAll() {
  renderHero(); renderQuickPills(); renderApps(); renderCatalog(); renderUpdates(); renderDiagnostics();
  if (currentView === 'mcp') { renderMcp(true); renderRules(true); renderSkills(true); }
  if (isOpen('onboarding-modal')) renderOnboardingModal();
  if (isOpen('settings-modal')) renderSettings();
  if (isOpen('model-modal')) refreshModelModalLabels();
  if (isOpen('profiles-modal')) openProfilesModal(true);
  if (isOpen('cmdk-modal')) renderCmdPalette();
  if (state) renderChrome(state);
}
function sigChanged(name, val) {
  const s = JSON.stringify(val);
  if (sigs[name] === s) return false;
  sigs[name] = s;
  return true;
}

/* ---- Gateway Hero + Sparkline suavizado e interactivo ---- */
function smoothSparkPath(coords) {
  if (coords.length < 2) return '';
  let d = `M${coords[0][0].toFixed(1)},${coords[0][1].toFixed(1)}`;
  for (let i = 0; i < coords.length - 1; i++) {
    const p0 = coords[i], p1 = coords[i + 1];
    const cx = ((p0[0] + p1[0]) / 2).toFixed(1);
    d += ` C${cx},${p0[1].toFixed(1)} ${cx},${p1[1].toFixed(1)} ${p1[0].toFixed(1)},${p1[1].toFixed(1)}`;
  }
  return d;
}
function renderSparkline(values, ok) {
  const svg = $('hero-sparkline');
  if (!svg) return;
  const W = 240, H = 42, padY = 6;
  const pts = (values && values.length >= 2) ? values.slice(-24) : (ok ? [18, 16, 19, 15, 17, 14] : [0, 0, 0, 0]);
  const max = Math.max(40, ...pts), min = Math.max(0, Math.min(...pts) - 4);
  const span = Math.max(1, max - min);
  const coords = pts.map((v, i) => [
    (i / Math.max(1, pts.length - 1)) * (W - 8) + 4,
    H - padY - ((v - min) / span) * (H - padY * 2),
  ]);
  const line = smoothSparkPath(coords);
  const area = `${line} L${coords[coords.length - 1][0].toFixed(1)},${H} L${coords[0][0].toFixed(1)},${H} Z`;
  const stroke = ok ? '#22c55e' : '#ef4444';
  const last = coords[coords.length - 1];
  svg.innerHTML = `
    <defs>
      <linearGradient id="spGrad" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stop-color="${stroke}" stop-opacity="0.30"/><stop offset="100%" stop-color="${stroke}" stop-opacity="0.0"/>
      </linearGradient>
      <filter id="spGlow" x="-10%" y="-30%" width="120%" height="160%"><feGaussianBlur stdDeviation="2" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
    </defs>
    <path d="${area}" fill="url(#spGrad)" />
    <path d="${line}" fill="none" stroke="${stroke}" stroke-width="1.9" stroke-linecap="round" filter="url(#spGlow)" />
    <line id="sp-guide" x1="0" y1="2" x2="0" y2="${H}" stroke="${stroke}" stroke-opacity="0.35" stroke-dasharray="2 2" style="display:none;" />
    <circle cx="${last[0].toFixed(1)}" cy="${last[1].toFixed(1)}" r="6" fill="${stroke}" fill-opacity="0.20" />
    <circle id="sp-dot" cx="${last[0].toFixed(1)}" cy="${last[1].toFixed(1)}" r="3.1" fill="${stroke}" />`;
  svg.onmousemove = (ev) => {
    if (!ok || !pts.length) return;
    const r = svg.getBoundingClientRect();
    const ratio = Math.min(1, Math.max(0, (ev.clientX - r.left) / Math.max(1, r.width)));
    const idx = Math.round(ratio * (pts.length - 1));
    const [gx, gy] = coords[idx];
    const g = svg.querySelector('#sp-guide'), d = svg.querySelector('#sp-dot');
    if (g) { g.setAttribute('x1', gx.toFixed(1)); g.setAttribute('x2', gx.toFixed(1)); g.style.display = ''; }
    if (d) { d.setAttribute('cx', gx.toFixed(1)); d.setAttribute('cy', gy.toFixed(1)); }
    $('hero-spark-ms').textContent = `${Math.round(pts[idx])} ms`;
  };
  svg.onmouseleave = () => {
    const g = svg.querySelector('#sp-guide'), d = svg.querySelector('#sp-dot');
    if (g) g.style.display = 'none';
    if (d) { d.setAttribute('cx', last[0].toFixed(1)); d.setAttribute('cy', last[1].toFixed(1)); }
    if (state) {
      const latest = state.proxy_latency_ms || pts[pts.length - 1] || 0;
      $('hero-spark-ms').textContent = ok ? `${latest} ms` : '-- ms';
    }
  };
}

function renderHero() {
  if (!state) return;
  const cur = state.current_model || 'gpt-6-luna';
  document.documentElement.setAttribute('data-family', familySlug(cur));
  const busyNow = !!(state.busy || state.benchmark_running || state.model_test_result?.testing);
  $('gw-hero')?.classList.toggle('is-busy', busyNow);
  const pxOk = !!state.proxy_running;
  const ssoDot = state.auth_status === 'ok' ? 'ok' : (state.auth_status === 'required' ? 'err' : 'warn');
  const hist = state.latency_history || [];
  if (!sigChanged('hero', [cur, pxOk, state.proxy_model_count, state.proxy_uptime, state.proxy_latency_ms, state.auth_status, state.auth_info, hist, I18N.lang])) return;

  const meta = pxOk
    ? `${t('hero.eyebrow')} · ${state.proxy_model_count} ${t('hero.live')}${state.proxy_uptime ? ' · ' + state.proxy_uptime : ''}`
    : `${t('hero.eyebrow')} · ${t('hero.offline')}`;
  $('hero-eyebrow').innerHTML = `<span class="dot ${pxOk ? 'ok live' : 'err'}"></span><span>${esc(meta)}</span>`;
  $('hero-sso-chip').innerHTML = `<span class="dot ${ssoDot}"></span><span>${esc(ssoText())}</span>`;

  const fam = modelFamily(cur);
  $('hero-prov-ico').innerHTML = Icons.provider(fam, 15);
  $('hub-model-label').textContent = cur;
  const item = (state.models_catalog || []).find((m) => m.id === cur) || { id: cur };
  const caps = modelCaps(item).map((c) => `<span class="cap-badge">${t('cap.' + c)}</span>`);
  const ctx = formatTokensBadge(item);
  if (ctx) caps.push(`<span class="ctx-badge">${esc(ctx)}</span>`);
  $('hero-model-caps').innerHTML = caps.join('') + ic('chevron', 13, 1.8);

  const msVal = state.proxy_latency_ms || hist[hist.length - 1] || 0;
  if (pxOk) animateNumber($('hero-spark-ms'), msVal, ' ms');
  else { $('hero-spark-ms').dataset.val = ''; $('hero-spark-ms').textContent = '-- ms'; }
  renderSparkline(hist, pxOk);
}

/* ---- chips de modelos rápidos ---- */
function renderQuickPills() {
  const cur = state?.current_model || 'gpt-6-luna';
  const pins = ((state?.pinned_models && state.pinned_models.length) ? state.pinned_models : QUICK_MODELS).slice(0, 5);
  const bm = state?.model_benchmarks || {};
  const lat = state?.model_latencies || {};
  if (!sigChanged('quick', [cur, pins, state?.models_catalog?.length, bm, lat])) return;
  $('quick-pills').innerHTML = pins.map((id) => {
    const ms = bm[id]?.ok ? bm[id].latency_ms : lat[id];
    const msTag = ms ? `<span class="pill-ms">${ms}ms</span>` : '';
    return `<button class="q-pill ${cur === id ? 'active' : ''}" title="${esc(id)}" onclick="apiCall('set_global_model',{k:'toast.hub_model',p:{m:'${escJs(id)}'}},'${escJs(id)}')"><span>${esc(formatModelLabel(id))}</span>${msTag}</button>`;
  }).join('');
}

/* ---- métricas ---- */
function renderMetricsStrip() {
  const strip = $('metrics-strip');
  if (!state || !strip) return;
  const apps = state.apps || [];
  const curHub = state.current_model || 'gpt-6-luna';
  const open = apps.filter((a) => a.running).length;
  const synced = apps.filter((a) => a.real_model && a.real_model === curHub).length;
  const cliVer = state.local_versions?.codemie_cli || '?';
  const avail = (state.update_items || []).filter((x) => x.status === 'update').length;
  const ssoDot = state.auth_status === 'ok' ? 'ok' : (state.auth_status === 'required' ? 'err' : 'warn');
  const updDot = avail > 0 ? 'warn' : (state.updates_checking ? 'pulse' : 'ok');
  const updSub = avail > 0 ? t('metric.upd_n', { n: avail }) : (state.updates_checking ? t('metric.upd_checking') : t('metric.hub_ok', { v: state.hub_version }));
  const kaSub = state.auto_reconnect ? (state.last_keepalive_str ? t('metric.keepalive', { t: state.last_keepalive_str }) : t('metric.guardian_idle')) : t('metric.guardian_paused');
  strip.innerHTML = `
    <button class="metric-tile spotlight" onclick="apiCall('refresh_status','toast.sso_checking')">
      <div class="metric-k"><span>${t('metric.sso')}</span><span>Auth</span></div>
      <div class="metric-v"><span class="dot ${ssoDot}"></span><span>${esc(ssoText())}</span></div>
      <div class="metric-sub">${esc(kaSub)}</div></button>
    <button class="metric-tile spotlight" onclick="switchView('catalog')">
      <div class="metric-k"><span>${t('metric.apps')}</span><span>${t('metric.apps_active', { n: apps.length })}</span></div>
      <div class="metric-v"><span>${t('metric.apps_open', { a: open, b: apps.length })}</span></div>
      <div class="metric-sub">${t('metric.apps_synced', { n: synced, b: apps.length, m: curHub })}</div></button>
    <button class="metric-tile spotlight" onclick="switchView('updates')">
      <div class="metric-k"><span>CodeMie CLI</span><span>${t('metric.updates')}</span></div>
      <div class="metric-v"><span class="dot ${updDot}"></span><span>CLI v${esc(cliVer)}</span></div>
      <div class="metric-sub">${esc(updSub)}</div></button>`;
}
function ssoText() {
  const s = state;
  if (!s) return t('sso.checking');
  if (s.auth_status === 'ok') {
    const m = /\(([^)]+)\)/.exec(s.auth_info || '');
    let txt = t('sso.active') + (m ? ` (${m[1]})` : '');
    if (!m && typeof s.sso_expires_in_min === 'number') {
      const h = Math.floor(s.sso_expires_in_min / 60), mn = s.sso_expires_in_min % 60;
      txt += h > 0 ? ` (${h}h ${mn}m)` : ` (${mn}m)`;
    }
    return txt;
  }
  if (s.auth_status === 'required') return t('sso.required');
  if (s.auth_status === 'error') return t('sso.error');
  return t('sso.checking');
}

/* ---- tarjetas de apps + modos Tarjetas / Lista / Topología ---- */
function setAppsViewMode(mode) {
  appsViewMode = ['grid', 'list', 'flow'].includes(mode) ? mode : 'grid';
  try { localStorage.setItem('cm.appsView', appsViewMode); } catch (e) {}
  delete sigs.apps;
  renderApps();
}
function applyAppsViewUi() {
  $('av-grid')?.classList.toggle('active', appsViewMode === 'grid');
  $('av-list')?.classList.toggle('active', appsViewMode === 'list');
  $('av-flow')?.classList.toggle('active', appsViewMode === 'flow');
  const grid = $('apps-grid'), topo = $('topo-stage');
  if (grid) {
    grid.style.display = appsViewMode === 'flow' ? 'none' : 'grid';
    grid.classList.toggle('view-list', appsViewMode === 'list');
  }
  if (topo) topo.style.display = appsViewMode === 'flow' ? 'flex' : 'none';
}
function renderTopology() {
  const host = $('topo-stage');
  if (!host || !state) return;
  const apps = state.apps || [];
  const pxOk = !!state.proxy_running;
  const ssoOk = state.auth_status === 'ok';
  const resCfg = state.resilience || {};
  const fbTxt = resCfg.failover_enabled !== false
    ? `${t('topo.failover_on')}: ${(resCfg.fallback_chain || []).slice(0, 2).join(' -> ')}`
    : t('topo.failover_off');
  host.innerHTML = `
    <div class="topo-head">
      <div><div class="panel-title">${t('topo.title')}</div><div class="upd-note">${t('topo.sub')}</div></div>
      <span class="upd-tag">${esc(fbTxt)}</span>
    </div>
    <div class="topo-canvas" id="topo-canvas">
      <svg class="topo-svg" id="topo-svg"></svg>
      <div class="topo-col">
        <button class="topo-node ${ssoOk ? 'ok' : 'err'}" id="topo-sso" onclick="apiCall('run_reauth','toast.sso_started')" title="${esc(t('topo.click_sso'))}">
          <div class="topo-node-top"><span>${t('topo.sso')}</span><span class="dot ${ssoOk ? 'ok live' : 'err'}"></span></div>
          <div class="topo-node-sub">${esc(ssoText())}</div>
        </button>
      </div>
      <div class="topo-col">
        <button class="topo-node center ${pxOk ? 'ok' : 'err'}" id="topo-proxy" onclick="apiCall('toggle_proxy','toast.proxy_working')" title="${esc(t('topo.click_proxy'))}">
          <div class="topo-node-top"><span>${t('topo.proxy')}</span><span class="dot ${pxOk ? 'ok live' : 'err'}"></span></div>
          <div class="topo-node-sub">${pxOk ? `${state.proxy_model_count} ${t('hero.live')} · ${state.proxy_latency_ms}ms` : t('hero.offline')}</div>
          <div class="topo-node-sub" style="color:var(--text-3);">${esc(state.current_model || 'gpt-6-luna')}</div>
        </button>
      </div>
      <div class="topo-apps-col">
        ${apps.map((a) => `
          <button class="topo-app-node ${a.running ? 'is-running' : ''}" data-app="${esc(a.id)}" id="topo-app-${esc(a.id)}" onclick="appAct('open','${escJs(a.id)}')" title="${esc(t('topo.click_app', { name: a.name }))}">
            <div class="app-tile" style="width:32px;height:32px;">${Icons.app(a.id, 16)}</div>
            <div style="min-width:0;flex:1;">
              <div class="topo-node-top"><span class="trunc" style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${esc(a.name)}</span><span class="dot ${a.running ? 'ok live' : (a.installed ? 'muted' : 'warn')}"></span></div>
              <div class="topo-node-sub">${esc(a.real_model || t('app.not_configured'))}</div>
            </div>
          </button>`).join('')}
      </div>
    </div>`;
  requestAnimationFrame(drawTopologyWires);
}
function drawTopologyWires() {
  const canvas = $('topo-canvas'), svg = $('topo-svg');
  const nSso = $('topo-sso'), nPx = $('topo-proxy');
  if (!canvas || !svg || !nSso || !nPx || appsViewMode !== 'flow') return;
  const cr = canvas.getBoundingClientRect();
  if (!cr.width || !cr.height) return;
  const pt = (el, side) => {
    const r = el.getBoundingClientRect();
    return { x: (side === 'r' ? r.right : r.left) - cr.left, y: r.top + r.height / 2 - cr.top };
  };
  const curve = (a, b, cls) => {
    const dx = Math.max(28, Math.abs(b.x - a.x) * 0.5);
    return `<path class="topo-wire ${cls}" d="M ${a.x.toFixed(1)} ${a.y.toFixed(1)} C ${(a.x + dx).toFixed(1)} ${a.y.toFixed(1)}, ${(b.x - dx).toFixed(1)} ${b.y.toFixed(1)}, ${b.x.toFixed(1)} ${b.y.toFixed(1)}" />`;
  };
  const pxOk = !!state?.proxy_running, ssoOk = state?.auth_status === 'ok';
  let paths = curve(pt(nSso, 'r'), pt(nPx, 'l'), (ssoOk && pxOk) ? 'live' : 'err');
  const pxOut = pt(nPx, 'r');
  for (const a of (state?.apps || [])) {
    const el = $(`topo-app-${a.id}`);
    if (!el) continue;
    const cls = !pxOk ? 'err' : (a.running ? 'active-app' : (a.installed ? 'live' : 'idle'));
    paths += curve(pxOut, pt(el, 'l'), cls);
  }
  svg.setAttribute('viewBox', `0 0 ${cr.width} ${cr.height}`);
  svg.innerHTML = paths;
}

function appDesc(a) { return tOr('appdesc.' + a.id, a.desc); }
function renderApps() {
  const apps = state?.apps || [];
  const cur = state?.current_model || 'gpt-6-luna';
  const sigVal = [appsViewMode, cur, apps, state?.proxy_running, state?.proxy_model_count, state?.proxy_latency_ms, state?.proxy_uptime, state?.auth_status, state?.auth_info, state?.resilience, state?.last_keepalive_str, state?.auto_reconnect, state?.updates_checking, state?.local_versions?.codemie_cli, state?.update_items?.length, I18N.lang];
  if (!sigChanged('apps', sigVal)) return;
  renderMetricsStrip();
  applyAppsViewUi();
  $('apps-toolbar-title').textContent = t('apps.active_n', { n: apps.length });
  if (appsViewMode === 'flow') { renderTopology(); return; }
  $('apps-grid').innerHTML = apps.map((a, i) => {
    const cls = (a.running ? 'app-card spotlight reveal-block is-running' : (!a.installed ? 'app-card spotlight reveal-block is-missing' : 'app-card spotlight reveal-block'));
    const runDot = a.running ? 'ok live' : (a.installed ? 'muted' : 'warn');
    const runTxt = a.running ? t('app.open_state') : (a.installed ? t('app.ready') : t('app.missing'));
    const synced = a.real_model && a.real_model === cur;
    const syncDot = !a.real_model ? 'warn' : (synced ? 'ok' : 'warn');
    const syncTxt = !a.real_model ? t('app.no_config') : (synced ? t('app.synced') : t('app.own_model'));
    const ver = a.version ? `v${String(a.version).replace(/\s*\([^)]*\)/g, '')}` : '';
    const proto = String(a.protocol || 'openai').toUpperCase();
    const metaHtml = ver
      ? `<span>${esc(ver)}</span><span>·</span><span>${esc(proto)}</span>`
      : `<span>${esc(a.badge)}</span><span>·</span><span>${esc(proto)}</span>`;
    const upd = a.update_available ? `<button class="upd-pill-mini" title="${esc(t('app.update_avail'))}" onclick="switchView('updates')">${ic('updates', 10, 2.2)} ${t('app.update')}</button>` : '';
    const needInstall = !a.installed && a.installable;
    const openLbl = a.running ? t('app.focus_btn') : t('app.open_btn');
    const primary = needInstall
      ? `<button class="btn-primary btn-sm" onclick="appAct('install','${escJs(a.id)}')">${ic('download', 13, 2)} ${t(a.install_kind === 'web' ? 'app.get_official' : 'app.install')}</button>`
      : `<button class="btn-primary btn-sm" onclick="appAct('open','${escJs(a.id)}')">${openLbl}</button>
         <button class="btn-secondary btn-sm" onclick="appAct('sync','${escJs(a.id)}')">${t('app.sync')}</button>`;
    const btn = (act, icon, tip) => `<button class="icon-btn" title="${esc(t(tip))}" onclick="appAct('${act}','${escJs(a.id)}')">${ic(icon, 13, 1.7)}</button>`;
    const provIco = a.real_model ? Icons.provider(modelFamily(a.real_model), 12) : '';
    return `
      <div class="${cls}" data-app="${esc(a.id)}" style="--i:${i + 2}">
        <div>
          <div class="card-top">
            <div class="card-id"><div class="app-tile">${Icons.app(a.id, 19)}</div>
              <div><div class="app-name">${esc(a.name)}</div>
              <div class="app-meta">${metaHtml}</div></div></div>
            <div class="card-top-chips"><span class="state-chip"><span class="dot ${runDot}"></span>${runTxt}</span>${upd}</div>
          </div>
          <div class="card-mid" style="margin-top:11px;">
            <div class="app-model-row">
              <button class="app-model-btn" title="${esc(t('app.model_tip', { name: a.name }))}" onclick="openModelModal('${escJs(a.id)}')">${provIco}<span class="m-txt">${esc(a.real_model || t('app.not_configured'))}</span>${ic('chevron', 11, 2)}</button>
              <span class="sync-tag"><span class="dot ${syncDot}"></span>${syncTxt}</span>
            </div>
            <div class="app-desc">${esc(appDesc(a))}</div>
          </div>
        </div>
        <div class="card-actions">
          <div class="card-actions-left">${primary}</div>
          <div class="card-actions-right">
            ${a.installed ? btn('inspect', 'filecode', 'app.inspect_tip') : ''}${btn('folder', 'folder', 'app.folder_tip')}${a.can_restart && a.installed ? btn('restart', 'restart', 'app.restart_tip') : ''}${(!a.core || apps.length > 1) ? btn('hide', 'close', 'app.hide_tip') : ''}
          </div>
        </div>
      </div>`;
  }).join('');
}

/* ---- catálogo ---- */
let catFilter = 'all';
function setCatFilter(f) { catFilter = f; delete sigs.catalog; renderCatalog(); }
function renderCatalog() {
  $('cat-filters').innerHTML = CAT_FILTERS.map((f) => {
    const lbl = ['Desktop', 'IDE', 'CLI'].includes(f) ? f : t('cat.f_' + f);
    return `<button class="fam-tab ${f === catFilter ? 'active' : ''}" onclick="setCatFilter('${f}')">${esc(lbl)}</button>`;
  }).join('');
  const cat = state?.catalog || [];
  const q = ($('cat-search')?.value || '').toLowerCase().trim();
  const list = cat.filter((a) => {
    if (catFilter === 'detected' && !a.installed) return false;
    if (catFilter === 'active' && !a.active) return false;
    if (['Desktop', 'IDE', 'CLI'].includes(catFilter) && a.category !== catFilter && a.badge !== catFilter) return false;
    if (q && !a.name.toLowerCase().includes(q) && !appDesc(a).toLowerCase().includes(q) && !a.id.includes(q)) return false;
    return true;
  }).sort((a, b) => Number(b.installed) - Number(a.installed) || Number(a.active) - Number(b.active));
  if (!sigChanged('catalog', [catFilter, q, list, I18N.lang])) return;
  $('cat-grid').innerHTML = list.map((a, i) => {
    const chip = a.installed
      ? `<span class="state-chip"><span class="dot ok"></span>${t('cat.installed')}</span>`
      : `<span class="state-chip"><span class="dot muted"></span>${t('cat.not_detected')}</span>`;
    const inst = (!a.installed && a.installable)
      ? `<button class="btn-primary btn-sm" onclick="appAct('install','${escJs(a.id)}')">${ic('download', 13, 2)} ${t(a.install_kind === 'web' ? 'app.get_official' : 'app.install')}</button>` : '';
    const src = (!a.installed && a.installable && a.install_source) ? `<span class="upd-note" style="margin:0">${t('cat.source', { s: a.install_source })}</span>` : '';
    return `
      <div class="cat-card spotlight" data-app="${esc(a.id)}" style="--i:${i}">
        <div>
          <div class="card-top">
            <div class="card-id"><div class="app-tile">${Icons.app(a.id, 19)}</div>
              <div><div class="app-name">${esc(a.name)}</div>
              <div class="app-meta"><span>${esc(a.badge)}</span><span>·</span><span>${esc((a.protocol || 'openai').toUpperCase())}</span>${a.version ? `<span>· v${esc(a.version)}</span>` : ''}</div></div></div>
            ${chip}
          </div>
          <div class="app-desc" style="margin-top:9px;">${esc(appDesc(a))}</div>
        </div>
        <div class="card-actions">
          <div class="card-actions-left">${inst}${inst ? src : `<span style="font-size:11.5px;color:var(--text-2);">${a.active ? t('cat.visible') : t('cat.disabled')}</span>`}</div>
          <button class="switch ${a.active ? 'on' : ''}" title="${esc(a.active ? t('cat.disable') : t('cat.enable'))}" onclick="apiCall('toggle_catalog_app',{k:'${a.active ? 'toast.app_disabled' : 'toast.app_enabled'}',p:{name:'${escJs(a.name)}'}},'${escJs(a.id)}',${!a.active})"></button>
        </div>
      </div>`;
  }).join('') || `<div class="upd-note">${t('cat.empty')}</div>`;
}

/* ---- actualizaciones ---- */
const isExeUrl = (u) => { const s = String(u || '').toLowerCase(); return s.endsWith('.exe') || s.includes('vscode.download'); };
function statusInfo(it) {
  if (it.status === 'checking') return { dot: 'pulse', label: t('upd.st_checking') };
  if (it.status === 'update') return { dot: 'warn', label: t('upd.st_update') };
  if (it.status === 'ok') return { dot: 'ok', label: it.update_kind === 'store' ? t('upd.st_store') : t('upd.st_ok') };
  if (it.status === 'idle') return { dot: 'muted', label: t('upd.st_idle') };
  return { dot: 'muted', label: t('upd.st_local') };
}
function renderUpdates() {
  const items = state?.update_items || [];
  const checking = !!state?.updates_checking;
  const last = state?.last_updates_check_str || '';
  if (!sigChanged('updates', [checking, last, state?.proxy_running, state?.proxy_pid, state?.proxy_uptime, items, I18N.lang])) return;
  const avail = items.filter((x) => {
    if (x.status !== 'update' || x.id === 'codemie_hub' || x.update_kind === 'store') return false;
    if (x.update_kind === 'dual') return (!!x.need_cli && !!x.update_cmd) || (!!x.need_desk && isExeUrl(x.download_url));
    if (x.update_kind === 'installer_exe') return isExeUrl(x.download_url) || !!x.update_cmd;
    return !!x.update_cmd || isExeUrl(x.download_url);
  }).length;
  const all = $('btn-upd-all');
  all.style.display = avail > 0 ? 'inline-flex' : 'none';
  all.textContent = t('upd.update_all', { n: avail });
  $('upd-check-ico').classList.toggle('spin', checking);
  $('btn-check-upd-txt').textContent = checking ? t('upd.checking') : t('upd.check_now');
  $('upd-sub').textContent = checking ? t('upd.sub_checking') : (last ? t('upd.sub_last', { t: last }) : t('upd.sub'));

  const cli = items.find((x) => x.id === 'codemie_cli');
  const hub = items.find((x) => x.id === 'codemie_hub');
  const apps = items.filter((x) => x.id !== 'codemie_cli' && x.id !== 'codemie_hub');
  const DESKTOP_UPD_APPS = new Set(['opencode', 'hermes', 'deepseek_harness', 'claude', 'vscode']);
  const totalUpd = items.filter((x) => x.status === 'update').length;
  let html = '';
  if (items.length && (!checking || items.some((x) => x.status !== 'checking'))) {
    html += `
      <div class="upd-summary-banner ${totalUpd > 0 ? 'warn' : 'ok'}">
        <div>
          <div class="diag-title"><span class="dot ${totalUpd > 0 ? 'warn' : 'ok live'}"></span><span>${totalUpd > 0 ? t('upd.banner_upd_t', { n: totalUpd }) : t('upd.banner_ok_t', { n: items.length })}</span></div>
          <div class="upd-note" style="margin-top:2px;">${totalUpd > 0 ? t('upd.banner_upd_s') : t('upd.banner_ok_s')}</div>
        </div>
      </div>`;
  }
  if (!items.length || (checking && !items.some((x) => x.status !== 'checking'))) {
    html += '<div class="shimmer"></div><div class="shimmer"></div><div class="shimmer"></div>';
  }
  let idx = 0;
  if (cli) {
    const st = statusInfo(cli);
    const px = state?.proxy_running
      ? `<span class="upd-tag">${t('upd.proxy_on', { pid: state.proxy_pid || '—' })}${state.proxy_uptime ? ' · ' + esc(state.proxy_uptime) : ''}</span>`
      : `<span class="upd-tag">${t('upd.proxy_off')}</span>`;
    html += `
      <div class="cli-hero spotlight"><div class="cli-hero-left"><div class="hero-tile">${ic('console', 18)}</div><div>
        <div class="upd-title-row"><span>${t('updname.codemie_cli')}</span><span class="upd-tag">${t('upd.engine')}</span><span class="upd-tag">${esc(cli.source)}</span>${px}</div>
        <div class="ver-strip"><span class="ver-dim">${t('upd.installed')}</span><strong>v${esc(cli.local_ver)}</strong><span class="ver-arrow">→</span><span class="ver-dim">${t('upd.latest')}</span><strong>${esc(trLatest(cli.latest_ver))}</strong></div>
        <div class="upd-note">${t('updnote.codemie_cli')}</div></div></div>
        <div class="upd-right"><span class="state-chip"><span class="dot ${st.dot}"></span>${st.label}</span>
          <button class="btn-secondary" onclick="repatchCli()">${t('upd.repatch')}</button>
          <button class="${cli.status === 'update' ? 'btn-primary' : 'btn-secondary'}" onclick="runUpdate('${escJs(cli.id)}','${escJs(t('updname.codemie_cli'))}')">${cli.status === 'update' ? t('upd.update_cli') : t('upd.reinstall_cli')}</button></div></div>`;
  }
  if (hub) {
    const st = statusInfo(hub);
    const btn = hub.status === 'update'
      ? `<button class="btn-primary" onclick="downloadInstallUpdate('codemie_hub','${escJs(t('updname.codemie_hub'))}')">${t('upd.auto_update', { v: esc(hub.latest_ver) })}</button>`
      : `<button class="btn-secondary" onclick="apiCall('open_hub_release','toast.opening_releases')">${t('upd.view_releases')}</button>`;
    html += `
      <div class="upd-card spotlight" style="--i:${idx++}"><div class="upd-card-left"><div class="app-tile">${Icons.brandMark(20)}</div><div>
        <div class="upd-title-row"><span>${t('updname.codemie_hub')}</span><span class="upd-tag">${esc(hub.source)}</span></div>
        <div class="upd-meta">${t('upd.installed')}: <strong>v${esc(hub.local_ver)}</strong> <span class="ver-arrow">→</span> ${t('upd.latest')}: <strong>${esc(trLatest(hub.latest_ver))}</strong></div>
        <div class="upd-note">${t('updnote.codemie_hub')}</div>${renderReleaseNotesBox(hub)}</div></div>
        <div class="upd-right"><span class="state-chip"><span class="dot ${st.dot}"></span>${st.label}</span>${btn}</div></div>`;
  }
  html += `<div class="upd-section-label">${t('upd.active_apps', { n: apps.length })}</div>`;
  html += apps.map((it) => {
    const st = statusInfo(it);
    let act = '';
    if (it.update_kind === 'dual') {
      const b = [];
      if (it.need_desk && it.download_url) b.push(`<button class="btn-primary" onclick="downloadInstallUpdate('${escJs(it.id)}','OpenCode Desktop')">${t('upd.install_desktop')}${it.desk_latest ? ' v' + esc(it.desk_latest) : ''}</button>`);
      if (it.need_cli && it.update_cmd) b.push(`<button class="btn-primary" onclick="runUpdate('${escJs(it.id)}','OpenCode CLI')">${t('upd.update_cli_short')}${it.cli_latest ? ' v' + esc(it.cli_latest) : ''}</button>`);
      if (!b.length && it.update_cmd) b.push(`<button class="btn-secondary" onclick="runUpdate('${escJs(it.id)}','OpenCode CLI')">${t('upd.reinstall_cli')}</button>`);
      act = b.join('');
    } else if (it.update_kind === 'store') {
      act = `<button class="btn-secondary" onclick="downloadInstallUpdate('${escJs(it.id)}','${escJs(it.name)}')">${t('upd.open_store')}</button>`;
    } else if (it.update_kind === 'installer_exe' && it.download_url) {
      act = it.status === 'update'
        ? `<button class="btn-primary" onclick="downloadInstallUpdate('${escJs(it.id)}','${escJs(it.name)}')">${t('upd.download_install')}</button>`
        : `<button class="btn-secondary" onclick="downloadInstallUpdate('${escJs(it.id)}','${escJs(it.name)}')">${t('upd.reinstall')}</button>`;
    } else if (it.update_cmd) {
      act = `<button class="${it.status === 'update' ? 'btn-primary' : 'btn-secondary'}" onclick="runUpdate('${escJs(it.id)}','${escJs(it.name)}')">${it.status === 'update' ? t('upd.update') : t('upd.reinstall')}</button>`;
    } else if (it.download_url && it.status === 'update') {
      act = `<button class="btn-primary" onclick="downloadInstallUpdate('${escJs(it.id)}','${escJs(it.name)}')">${t('upd.download')}</button>`;
    }
    const isDesk = DESKTOP_UPD_APPS.has(it.id);
    const inAppHint = isDesk ? `<div class="upd-inapp-hint">${ic('bolt', 11)} ${t('upd.inapp_hint')}</div>` : '';
    const openBtn = isDesk ? `<button class="btn-secondary" onclick="appAct('open','${escJs(it.id)}')">${ic('external', 12)} ${t('upd.open_app_btn')}</button>` : '';
    return `
      <div class="upd-card spotlight" data-app="${esc(it.id)}" style="--i:${idx++}"><div class="upd-card-left"><div class="app-tile">${Icons.app(it.id, 19)}</div><div>
        <div class="upd-title-row"><span>${esc(it.name)}</span><span class="upd-tag">${esc(it.source)}</span></div>
        <div class="upd-meta">${t('upd.installed')}: <strong>${esc(it.local_ver)}</strong> <span class="ver-arrow">→</span> ${t('upd.latest')}: <strong>${esc(trLatest(it.latest_ver))}</strong></div>
        <div class="upd-note">${esc(tOr('updnote.' + it.id, it.note))}</div>${inAppHint}${renderReleaseNotesBox(it)}</div></div>
        <div class="upd-right"><span class="state-chip"><span class="dot ${st.dot}"></span>${st.label}</span>${openBtn}${act}</div></div>`;
  }).join('');
  $('updates-list').innerHTML = html;
}
function runUpdate(id, name) { switchView('console'); apiCall('run_update', { k: 'toast.updating', p: { name } }, id); }
function formatReleaseNotes(md) {
  const lines = String(md || '').split(/\r?\n/).map((l) => l.trim()).filter(Boolean).slice(0, 18);
  return lines.map((l) => {
    if (/^#{1,3}\s+/.test(l)) return `<div class="rn-h">${esc(l.replace(/^#+\s+/, ''))}</div>`;
    if (/^[-*]\s+/.test(l)) return `<div class="rn-li">• ${esc(l.replace(/^[-*]\s+/, '').replace(/[*`]/g, ''))}</div>`;
    return `<div>${esc(l.replace(/[*`]/g, ''))}</div>`;
  }).join('');
}
function renderReleaseNotesBox(it) {
  if (!it?.release_notes) return '';
  return `<details class="upd-notes-box"><summary>${ic('chevron', 11, 2)} ${t('upd.release_notes')}</summary><div class="upd-notes-body">${formatReleaseNotes(it.release_notes)}</div></details>`;
}
function downloadInstallUpdate(id, name) { switchView('console'); apiCall('download_and_install_update', { k: 'toast.downloading', p: { name } }, id); }
function installHubUpdateFromBanner() { downloadInstallUpdate('codemie_hub', t('updname.codemie_hub')); }
function dismissHubUpdateBanner() {
  const hubItem = (state?.update_items || []).find((x) => x.id === 'codemie_hub');
  const ver = String(hubItem?.latest_ver || '').trim();
  if ($('hub-update-banner')) $('hub-update-banner').style.display = 'none';
  if (state) state.dismissed_hub_version = ver;
  window.pywebview?.api?.dismiss_hub_update_banner(ver);
}
function updateAll() { switchView('console'); apiCall('update_all', 'toast.updating_all'); }
function repatchCli() { switchView('console'); apiCall('repatch_cli', 'toast.repatching'); }

/* ---- diagnóstico ---- */
function diagText(c) {
  const tk = `diag.c.${c.id}.title`;
  const title = c.id && I18N.has(tk) ? t(tk, c.p || {}) : c.title;
  const dk = `diag.c.${c.id}.${c.code}`;
  const detail = c.id && I18N.has(dk) ? t(dk, c.p || {}) : c.detail;
  return { title, detail };
}
function renderDiagnostics() {
  const checks = state?.diag_checks || [];
  const backups = state?.backups || [];
  const bm = state?.model_benchmarks || {};
  const bmRun = !!state?.benchmark_running;
  const resCfg = state?.resilience || {};
  const tel = state?.telemetry || {};
  const pins = (state?.pinned_models && state.pinned_models.length) ? state.pinned_models : QUICK_MODELS;
  if (!sigChanged('diag', [checks, backups, bm, bmRun, resCfg, tel, pins, state?.current_model, I18N.lang])) return;
  $('diag-grid').innerHTML = !checks.length
    ? `<div class="diag-card"><div class="diag-detail">${t('diag.running')}</div></div>`
    : checks.map((c, i) => { const d = diagText(c); return `<div class="diag-card spotlight" style="--i:${i}"><div class="diag-title"><span class="dot ${c.ok ? 'ok' : 'err'}"></span><span>${esc(d.title)}</span></div><div class="diag-detail">${esc(d.detail)}</div></div>`; }).join('');
  renderResiliencePanel(resCfg);
  renderTelemetry(tel);
  renderBenchGrid(pins, bm, bmRun);
  $('backup-list').innerHTML = !backups.length
    ? `<div class="backup-row"><span class="upd-meta">${t('diag.no_backups')}</span></div>`
    : backups.slice(0, 12).map((b) => `
      <div class="backup-row"><div><div style="font-weight:600;font-size:12.5px;">${esc(b.app_name)} · <span style="font-family:var(--font-mono);font-weight:400;">${esc(b.filename)}</span></div>
      <div class="upd-meta">${esc(b.created_at)} · ${esc(b.original_path)}</div></div>
      <button class="mini-btn" onclick="restoreBackup('${escJs(b.backup_path)}')">${t('diag.restore')}</button></div>`).join('');
}
function renderTelemetry(tel) {
  const host = $('telemetry-panel');
  if (!host) return;
  const req = Number(tel?.requests_total || 0);
  const san = Number(tel?.sanitized_count || 0);
  const fo = Number(tel?.failovers_count || 0);
  const top = tel?.top_model ? formatModelLabel(tel.top_model) : t('tel.none');
  const topCnt = tel?.top_model && tel?.by_model ? Number(tel.by_model[tel.top_model] || 0) : 0;
  host.innerHTML = `
    <div class="v6-card-hdr">
      <div>
        <div class="panel-title">${t('tel.title')}</div>
        <div class="upd-note">${t('tel.sub')}</div>
      </div>
      <button class="mini-btn" onclick="resetTelemetry()">${t('tel.reset')}</button>
    </div>
    <div class="tel-grid">
      <div class="tel-tile"><div class="tel-k">${t('tel.requests')}</div><div class="tel-v">${req}</div></div>
      <div class="tel-tile"><div class="tel-k">${t('tel.sanitized')}</div><div class="tel-v">${san}</div></div>
      <div class="tel-tile"><div class="tel-k">${t('tel.failovers')}</div><div class="tel-v">${fo}</div></div>
      <div class="tel-tile"><div class="tel-k">${t('tel.top_model')}</div><div class="tel-v" title="${esc(tel?.top_model || '')}">${esc(top)}</div>${topCnt ? `<div class="tel-sub">${topCnt} reqs</div>` : ''}</div>
    </div>`;
}
async function resetTelemetry() {
  const res = await apiCall('reset_proxy_telemetry', 'toast.telemetry_reset');
  if (res?.telemetry && state) { state.telemetry = res.telemetry; renderTelemetry(res.telemetry); }
}
async function exportSupportBundle() {
  const res = await apiCall('export_support_bundle', null, true);
  if (res?.ok) {
    if (res.text) { try { await navigator.clipboard?.writeText(res.text); } catch (e) {} }
    showToast({ k: 'toast.support_saved', p: { path: res.path || 'clipboard' } });
  } else if (res?.error) {
    showToast({ k: 'toast.error', p: { e: res.error } });
  }
}
function renderResiliencePanel(cfg) {
  const host = $('resilience-panel');
  if (!host) return;
  const chain = cfg.fallback_chain || ['claude-sonnet-5-5', 'gemini-3.8-flash', 'gpt-6-luna'];
  const catalog = (state?.models_catalog || []).filter((m) => (m.mode || m.type) !== 'embedding');
  const allIds = [...new Set([...chain, ...QUICK_MODELS, ...catalog.map((m) => m.id)])];
  const optsHtml = (sel) => allIds.map((id) => `<option value="${esc(id)}" ${id === sel ? 'selected' : ''}>${esc(id)}</option>`).join('');
  const stDot = cfg.patch_installed ? 'ok' : 'warn';
  const stTxt = cfg.patch_installed ? t('res.patch_ok') : t('res.patch_missing');
  host.innerHTML = `
    <div class="v6-card-hdr">
      <div>
        <div class="panel-title">${t('res.title')}</div>
        <div class="upd-note">${t('res.sub')}</div>
      </div>
      <span class="state-chip"><span class="dot ${stDot}"></span>${stTxt}</span>
    </div>
    <div class="res-grid">
      <div class="switch-row"><div><div style="font-size:12.5px;font-weight:500;">${t('res.sanitize')}</div><div class="upd-note">${t('res.sanitize_sub')}</div></div>
        <button class="switch ${cfg.sanitize_reasoning_on_error !== false ? 'on' : ''}" onclick="toggleResilience('sanitize_reasoning_on_error')"></button></div>
      <div class="switch-row"><div><div style="font-size:12.5px;font-weight:500;">${t('res.failover')}</div><div class="upd-note">${t('res.failover_sub')}</div></div>
        <button class="switch ${cfg.failover_enabled !== false ? 'on' : ''}" onclick="toggleResilience('failover_enabled')"></button></div>
    </div>
    <div class="res-chain-row">
      <span style="font-size:12px;color:var(--text-2);">${t('res.chain')}</span>
      <div class="res-chain-selects">
        <select class="select-mono" id="res-fb-0">${optsHtml(chain[0] || 'claude-sonnet-5-5')}</select>
        <span class="ver-arrow">→</span>
        <select class="select-mono" id="res-fb-1">${optsHtml(chain[1] || 'gemini-3.8-flash')}</select>
        <button class="btn-secondary btn-sm" onclick="saveResilienceChain()">${t('common.save')}</button>
      </div>
    </div>`;
}
async function toggleResilience(key) {
  const cur = { ...(state?.resilience || {}) };
  cur[key] = cur[key] === false;
  const res = await apiCall('set_resilience_config', null, cur);
  if (res?.ok) showToast('toast.resilience_saved');
}
async function saveResilienceChain() {
  const fb0 = $('res-fb-0')?.value;
  const fb1 = $('res-fb-1')?.value;
  const cur = { ...(state?.resilience || {}) };
  cur.fallback_chain = [...new Set([fb0, fb1, 'gpt-6-luna'].filter(Boolean))];
  const res = await apiCall('set_resilience_config', null, cur);
  if (res?.ok) showToast('toast.resilience_saved');
}
function renderBenchGrid(pins, bm, running) {
  const ico = $('bench-ico'), txt = $('bench-btn-txt'), btn = $('btn-bench-run');
  if (btn) btn.disabled = running;
  if (txt) txt.textContent = running ? t('bench.running') : t('bench.run');
  if (ico) ico.classList.toggle('spin', running);
  const targets = [...new Set([state?.current_model || 'gpt-6-luna', ...pins])].slice(0, 6);
  const grid = $('bench-grid');
  if (!grid) return;
  grid.innerHTML = targets.map((id) => {
    const r = bm[id];
    const isCur = state?.current_model === id;
    let dot = 'muted', msTxt = '-- ms', stTxt = t('bench.idle');
    if (r) {
      if (r.status === 'testing') { dot = 'pulse'; msTxt = '…'; stTxt = t('bench.testing'); }
      else if (r.ok) { dot = r.status === 'slow' ? 'warn' : 'ok'; msTxt = `${r.latency_ms} ms`; stTxt = r.status === 'fast' ? t('bench.fast') : (r.status === 'slow' ? t('bench.slow') : t('bench.ok')); }
      else { dot = 'err'; msTxt = 'ERR'; stTxt = r.error || t('bench.err'); }
    }
    return `<button class="bench-card ${isCur ? 'active' : ''}" title="${esc(id)}" onclick="apiCall('set_global_model',{k:'toast.hub_model',p:{m:'${escJs(id)}'}},'${escJs(id)}')">
      <div class="bench-card-top"><span>${esc(formatModelLabel(id))}</span><span class="dot ${dot}"></span></div>
      <div class="bench-ms">${esc(msTxt)}</div>
      <div class="bench-sub">${esc(stTxt)}</div>
    </button>`;
  }).join('');
}
function runBenchmark() {
  apiCall('benchmark_models', 'toast.bench_started');
}
async function restoreBackup(path) {
  const res = await apiCall('restore_backup', 'toast.restoring', path);
  if (res?.message) showToast(res.message);
}
function copyDiagnostics() {
  const checks = state?.diag_checks || [];
  if (!checks.length) return showToast('toast.run_diag_first');
  navigator.clipboard?.writeText(checks.map((c) => { const d = diagText(c); return `[${c.ok ? 'OK' : 'WARN'}] ${d.title}: ${d.detail}`; }).join('\n'));
  showToast('toast.report_copied');
}

/* ---- consola ---- */
let consoleFilter = 'all';
function setConsoleFilter(f) {
  consoleFilter = f;
  document.querySelectorAll('.c-pill').forEach((b) => b.classList.toggle('active', b.dataset.filter === f));
  applyConsoleFilter();
}
function applyConsoleFilter() {
  const box = $('console-box');
  let vis = 0;
  for (const el of box.children) {
    const tag = el.dataset.tag || 'info';
    const show = consoleFilter === 'all' || (consoleFilter === 'cmd' && (tag === 'cmd' || tag === 'success')) || (consoleFilter === 'err' && tag === 'error');
    el.style.display = show ? '' : 'none';
    if (show) vis++;
  }
  $('console-count').textContent = t('con.lines', { n: vis });
}
function appendLogs(logs) {
  if (!logs || !logs.length) return;
  const box = $('console-box');
  const atBottom = (box.scrollHeight - box.scrollTop - box.clientHeight) < 40;
  const frag = document.createDocumentFragment();
  for (const l of logs) {
    const d = document.createElement('div');
    const tag = l.tag || 'info';
    d.className = 'log-line ' + tag; d.dataset.tag = tag; d.textContent = l.text;
    frag.appendChild(d);
    if (l.seq > lastLogSeq) lastLogSeq = l.seq;
  }
  box.appendChild(frag);
  while (box.childElementCount > 650) box.removeChild(box.firstElementChild);
  applyConsoleFilter();
  if (atBottom) box.scrollTop = box.scrollHeight;
}
async function clearLogs() { $('console-box').innerHTML = ''; applyConsoleFilter(); await apiCall('clear_logs', 'toast.console_cleared'); }
function copyLogs() { navigator.clipboard?.writeText($('console-box').innerText); showToast('toast.log_copied'); }

/* ---- MCP, reglas, skills ---- */
let mcpSub = 'list', mcpTargetChecks = null;
function switchMcpSub(sub) {
  mcpSub = sub;
  ['list', 'form', 'rules', 'skills'].forEach((k) => {
    $('msub-btn-' + k)?.classList.toggle('active', k === sub);
    const p = $('mcp-pane-' + k); if (p) p.style.display = k === sub ? 'flex' : 'none';
  });
  const hdr = sub === 'list' || sub === 'form';
  $('btn-mcp-import').style.display = hdr ? '' : 'none';
  $('btn-mcp-sync').style.display = hdr ? '' : 'none';
  $('mcp-targets-bar').style.display = hdr ? 'flex' : 'none';
  if (sub === 'rules') renderRules(true);
  if (sub === 'skills') renderSkills(true);
}
function renderMcp(force) {
  if (!state) return;
  const servers = state.mcp_servers || [], templates = state.mcp_templates || [], targets = state.mcp_targets || [];
  if (!mcpTargetChecks && targets.length) mcpTargetChecks = targets.map((x) => x.id);
  if (!force && !sigChanged('mcp', [servers, targets, mcpTargetChecks, I18N.lang])) return;
  sigs.mcp = JSON.stringify([servers, targets, mcpTargetChecks, I18N.lang]);
  $('mcp-count-tag').textContent = String(servers.length);
  $('mcp-targets-bar').innerHTML = targets.map((x) => `<div class="mcp-target-pill"><span class="dot ${x.exists ? 'ok' : 'muted'}"></span><strong>${esc(x.name)}</strong><span>(${x.server_count})</span></div>`).join('');
  $('mcp-templates-row').innerHTML = templates.map((tp, i) => `<button class="q-pill" onclick="applyMcpTemplate(${i})" title="${esc(tOr('mcpdesc.' + tp.id, tp.desc))}">+ ${esc(tp.id)}</button>`).join('');
  $('mcp-servers-list').innerHTML = !servers.length ? `<div class="upd-note">${t('mcp.empty')}</div>` : servers.map((s, i) => `
    <div class="backup-row" style="flex-direction:column;align-items:stretch;gap:7px;">
      <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;">
        <div><div style="font-weight:600;font-size:12.5px;">${esc(s.name)} <span class="upd-tag">${esc(s.id)}</span> <span class="upd-tag">${esc(s.transport)}</span></div>
        <div class="upd-meta">${esc(s.transport === 'http' ? s.url : [s.command, ...(s.args || [])].join(' '))}</div></div>
        <div class="row-gap" style="flex-wrap:nowrap;gap:6px;">
          <button class="mini-btn" onclick="editMcpServer(${i})">${t('common.edit')}</button>
          <button class="mini-btn" onclick="apiCall('delete_mcp_server','toast.mcp_deleted','${escJs(s.id)}')">${t('common.delete')}</button>
          <button class="switch ${s.enabled ? 'on' : ''}" onclick="apiCall('toggle_mcp_server','toast.mcp_updated','${escJs(s.id)}',${!s.enabled})"></button></div></div>
      <div class="chip-row">${(s.targets || []).map((x) => `<span class="upd-tag">${esc(x)}</span>`).join('')}</div></div>`).join('');
  const sel = new Set(mcpTargetChecks || []);
  $('mcp-form-targets').innerHTML = targets.map((x) => `<button class="chk-chip ${sel.has(x.id) ? 'active' : ''}" onclick="toggleMcpTarget('${escJs(x.id)}')">${esc(x.name)}</button>`).join('');
}
function toggleMcpTransportFields() {
  const tr = $('mcp-transport').value;
  $('mcp-cmd-wrap').style.display = tr === 'stdio' ? '' : 'none';
  $('mcp-args-wrap').style.display = tr === 'stdio' ? '' : 'none';
  $('mcp-url-wrap').style.display = tr === 'http' ? '' : 'none';
}
function toggleMcpTarget(id) {
  if (!mcpTargetChecks) mcpTargetChecks = [];
  const i = mcpTargetChecks.indexOf(id);
  if (i >= 0) mcpTargetChecks.splice(i, 1); else mcpTargetChecks.push(id);
  renderMcp(true);
}
function applyMcpTemplate(i) {
  const tp = (state?.mcp_templates || [])[i]; if (!tp) return;
  fillMcpForm({ ...tp, targets: (state?.mcp_targets || []).map((x) => x.id) });
  switchMcpSub('form');
  showToast({ k: 'toast.mcp_template', p: { id: tp.id } });
}
function editMcpServer(i) { const s = (state?.mcp_servers || [])[i]; if (!s) return; fillMcpForm(s); switchMcpSub('form'); }
function fillMcpForm(s) {
  $('mcp-id').value = s.id || ''; $('mcp-name').value = s.name || s.id || '';
  $('mcp-transport').value = s.transport === 'http' ? 'http' : 'stdio';
  toggleMcpTransportFields();
  $('mcp-cmd').value = s.command || '';
  $('mcp-args').value = Array.isArray(s.args) ? s.args.join(' ') : (s.args || '');
  $('mcp-url').value = s.url || '';
  const env = s.transport === 'http' ? (s.headers || {}) : (s.env || {});
  $('mcp-env').value = Object.keys(env).length ? JSON.stringify(env) : '';
  mcpTargetChecks = Array.isArray(s.targets) && s.targets.length ? [...s.targets] : (state?.mcp_targets || []).map((x) => x.id);
  renderMcp(true);
}
function resetMcpForm() {
  ['mcp-id', 'mcp-name', 'mcp-cmd', 'mcp-args', 'mcp-url', 'mcp-env'].forEach((i) => { $(i).value = ''; });
  $('mcp-transport').value = 'stdio'; toggleMcpTransportFields();
  mcpTargetChecks = (state?.mcp_targets || []).map((x) => x.id);
  renderMcp(true);
}
async function saveMcpServer() {
  const tr = $('mcp-transport').value;
  const envTxt = $('mcp-env').value.trim();
  let env = {};
  if (envTxt) { try { env = JSON.parse(envTxt); } catch { return showToast('toast.json_invalid'); } }
  const res = await apiCall('save_mcp_server', null, {
    id: $('mcp-id').value.trim(), name: $('mcp-name').value.trim(), transport: tr,
    command: $('mcp-cmd').value.trim(), args: $('mcp-args').value.trim(), url: $('mcp-url').value.trim(),
    env: tr === 'stdio' ? env : {}, headers: tr === 'http' ? env : {}, targets: mcpTargetChecks || [], enabled: true,
  });
  if (res?.ok) { showToast({ k: 'toast.mcp_saved', p: { name: res.server.name } }); resetMcpForm(); switchMcpSub('list'); }
  else if (res?.error) showToast(res.error);
}

let rulesSelected = null, rulesDirty = false;
function renderRules(force) {
  const rs = state?.instructions_state; if (!rs) return;
  const targets = rs.targets || [], presets = rs.presets || [];
  if (!rulesSelected && targets.length) rulesSelected = targets.map((x) => x.id);
  const ed = $('rules-editor');
  if (ed && !rulesDirty && ed.value !== (rs.text || '')) ed.value = rs.text || '';
  if (!force && !sigChanged('rules', [targets, presets, rulesSelected, I18N.lang])) return;
  $('rules-presets-row').innerHTML = presets.map((p, i) => `<button class="q-pill" onclick="applyRulePreset(${i})">+ ${t('rules.template')}: ${esc(tOr('rulepreset.' + p.id + '.name', p.name))}</button>`).join('');
  const sel = new Set(rulesSelected || []);
  $('rules-targets-row').innerHTML = targets.map((x) => `<button class="chk-chip ${sel.has(x.id) ? 'active' : ''}" onclick="toggleRuleTarget('${escJs(x.id)}')" title="${esc(x.path)}">${esc(x.name)}${x.has_hub_block ? ' · OK' : ''}</button>`).join('');
  $('rules-import-select').innerHTML = `<option value="">${t('rules.import_from')}</option>` + targets.filter((x) => x.exists).map((x) => `<option value="${esc(x.id)}">${esc(x.name)} (${x.size_kb} KB)</option>`).join('');
}
function toggleRuleTarget(id) { if (!rulesSelected) rulesSelected = []; const i = rulesSelected.indexOf(id); if (i >= 0) rulesSelected.splice(i, 1); else rulesSelected.push(id); renderRules(true); }
function applyRulePreset(i) {
  const p = (state?.instructions_state?.presets || [])[i]; if (!p) return;
  const txt = tOr('rulepreset.' + p.id + '.text', p.text);
  const ed = $('rules-editor');
  ed.value = ed.value.trim() ? `${ed.value.trim()}\n\n${txt}` : txt;
  rulesDirty = true;
  showToast({ k: 'toast.rule_added', p: { name: tOr('rulepreset.' + p.id + '.name', p.name) } });
}
async function importRulesFrom(id) {
  const res = await apiCall('import_global_instructions', 'toast.rules_importing', id);
  if (res?.ok) { $('rules-editor').value = res.text || ''; rulesDirty = false; showToast({ k: 'toast.rules_imported', p: { s: res.source } }); }
  else if (res?.error) showToast(res.error);
}
async function saveAndSyncRules() {
  const txt = $('rules-editor').value || '';
  if (!txt.trim()) return showToast('toast.rules_empty');
  const res = await apiCall('sync_global_instructions', 'toast.rules_syncing', rulesSelected || [], txt);
  if (res?.ok) { rulesDirty = false; showToast({ k: 'toast.rules_synced', p: { l: (res.updated || []).join(', ') } }); }
  else if (res?.errors?.length) showToast(res.errors[0]);
}

let skillsSelected = null;
function renderSkills(force) {
  const ss = state?.skills_state; if (!ss) return;
  const roots = ss.roots || [], skills = ss.skills || [];
  if (!skillsSelected && roots.length) skillsSelected = roots.map((r) => r.id);
  if (!force && !sigChanged('skills', [roots, skills, skillsSelected, I18N.lang])) return;
  const sel = new Set(skillsSelected || []);
  $('skills-roots-row').innerHTML = roots.map((r) => `<button class="chk-chip ${sel.has(r.id) ? 'active' : ''}" onclick="toggleSkillRoot('${escJs(r.id)}')" title="${esc(r.path)}">${esc(r.name)} (${r.count})</button>`).join('');
  $('skills-list').innerHTML = !skills.length ? `<div class="upd-note">${t('skills.empty')}</div>` : skills.map((sk) => `
    <div class="backup-row"><div style="min-width:0;"><div style="font-weight:600;font-size:12.5px;">${esc(sk.name)} <span class="upd-tag">${esc(sk.id)}</span></div>
    <div class="upd-meta">${esc(sk.description || sk.source_dir)}</div>
    <div class="chip-row" style="margin-top:5px;">${(sk.present_in || []).map((p) => `<span class="upd-tag">${esc(p)}</span>`).join('')}</div></div>
    <button class="mini-btn" onclick="syncSingleSkill('${escJs(sk.id)}')">${t('skills.sync')}</button></div>`).join('');
}
function toggleSkillRoot(id) { if (!skillsSelected) skillsSelected = []; const i = skillsSelected.indexOf(id); if (i >= 0) skillsSelected.splice(i, 1); else skillsSelected.push(id); renderSkills(true); }
async function syncSingleSkill(id) {
  const res = await apiCall('sync_skill', { k: 'toast.skill_copying', p: { id } }, id, skillsSelected || []);
  if (res?.ok) showToast((res.copied || []).length ? { k: 'toast.skill_copied', p: { l: res.copied.join(', ') } } : 'toast.skill_present');
}
async function syncAllSkills() {
  const res = await apiCall('sync_all_skills', 'toast.skills_syncing', skillsSelected || []);
  if (res?.ok) showToast({ k: 'toast.skills_done', p: { n: res.count || 0 } });
}
function toggleQuickSkillForm(force) {
  const b = $('quick-skill-box');
  const show = force !== undefined ? force : b.style.display === 'none';
  b.style.display = show ? 'flex' : 'none';
}
async function submitQuickSkill() {
  const id = $('qsk-id').value.trim(), name = $('qsk-name').value.trim();
  if (!id && !name) return showToast('toast.skill_need_id');
  const res = await apiCall('create_quick_skill', 'toast.skill_creating', {
    skill_id: id || name, name: name || id, description: $('qsk-desc').value.trim(),
    instructions: $('qsk-body').value.trim(), targets: skillsSelected || [],
  });
  if (res?.ok) { ['qsk-id', 'qsk-name', 'qsk-desc', 'qsk-body'].forEach((x) => { $(x).value = ''; }); toggleQuickSkillForm(false); showToast({ k: 'toast.skill_created', p: { id: res.skill_id } }); }
}

/* ---- asistente inicial ---- */
let onbAutoChecked = false;
function openOnboardingModal() { renderOnboardingModal(); openModal('onboarding-modal'); }
function closeOnboardingModal() { if (isOpen('onboarding-modal')) { closeModal('onboarding-modal'); window.pywebview?.api?.dismiss_onboarding(); } }
function finishOnboardingModal() {
  closeOnboardingModal();
  if (state && state.tour_completed === false) { tourAutoChecked = true; setTimeout(() => startTour(false), 380); }
}
function renderOnboardingModal() {
  const steps = state?.onboarding_steps || [];
  const ok = steps.filter((s) => s.ok).length;
  const pct = steps.length ? Math.round((ok / steps.length) * 100) : 0;
  const curTheme = document.documentElement.getAttribute('data-theme') || state?.theme || 'obsidian';
  const curAcc = document.documentElement.getAttribute('data-accent') || state?.accent || 'mono';
  $('onb-sub').textContent = t('onb.progress', { a: ok, b: steps.length });
  const pers = $('onb-personalize');
  if (pers) {
    pers.innerHTML = `
      <div class="onb-prog-bar"><div class="onb-prog-fill" style="width:${pct}%"></div></div>
      <div class="onb-pref-grid">
        <div class="onb-pref-row"><span class="onb-pref-lbl">${t('onb.pref_lang')}</span>
          <div class="onb-chip-row">${LANGS.map((l) => `<button class="onb-chip ${l.c === I18N.lang ? 'active' : ''}" onclick="setLang('${l.c}')">${l.c.toUpperCase()}</button>`).join('')}</div>
        </div>
        <div class="onb-pref-row"><span class="onb-pref-lbl">${t('onb.pref_theme')}</span>
          <div class="onb-chip-row">${THEMES.map((th) => `<button class="onb-chip ${th === curTheme ? 'active' : ''}" onclick="setThemeTo('${th}')">${t('theme.' + th)}</button>`).join('')}</div>
        </div>
        <div class="onb-pref-row"><span class="onb-pref-lbl">${t('onb.pref_accent')}</span>
          <div class="onb-chip-row">${ACCENTS.map((a) => `<button class="onb-acc-dot ${a.id === curAcc ? 'active' : ''}" title="${t('acc.' + a.id)}" onclick="setAccentTo('${a.id}')"><i style="background:${a.hex}"></i></button>`).join('')}</div>
        </div>
      </div>`;
  }
  $('onb-steps-list').innerHTML = steps.map((s, i) => {
    const p = s.p || {};
    const title = tOr(`onb.${s.id}.title`, s.title);
    const detail = s.ok ? tOr(`onb.${s.id}.ok`, s.detail, p) : tOr(`onb.${s.id}.pending`, s.detail, p);
    const lbl = s.id === 'node' ? t(p.winget ? 'onb.node.action_winget' : 'onb.node.action_web') : tOr(`onb.${s.id}.action`, s.action_label);
    return `<div class="onb-step"><div style="min-width:0;"><div style="display:flex;align-items:center;gap:8px;font-size:13px;font-weight:600;"><span class="dot ${s.ok ? 'ok' : 'warn'}"></span><span>${i + 1}. ${esc(title)}</span></div>
      <div class="upd-meta" style="margin-top:3px;">${esc(detail)}</div></div>
      <button class="${s.ok ? 'mini-btn' : 'btn-primary btn-sm'}" onclick="runOnbStepAction('${escJs(s.action)}')">${s.ok ? t('onb.reapply') : esc(lbl)}</button></div>`;
  }).join('');
}
function runOnbStepAction(m) { if (m) apiCall(m, 'toast.running_step'); }

/* ---- exportar / importar (Team Blueprints) ---- */
let pendingBlueprintRaw = null;
async function exportHubConfig() {
  const res = await apiCall('export_hub_config', null, false);
  if (res?.ok && res.path) showToast({ k: 'toast.exported', p: { path: res.path } });
  else if (res?.error) showToast({ k: 'toast.error', p: { e: res.error } });
}
async function importHubConfig(text) {
  const prev = await window.pywebview?.api?.preview_hub_config(text || null);
  if (!prev || prev.cancelled) return;
  if (!prev.ok) return showToast({ k: 'toast.error', p: { e: prev.error || 'Error' } });
  pendingBlueprintRaw = prev.raw_json;
  $('bp-sub').textContent = prev.blueprint_name || prev.filename || 'Team Blueprint';
  $('bp-foot-ver').textContent = `Hub v${prev.version}`;
  $('bp-summary-grid').innerHTML = `
    <div class="bp-stat"><div class="bp-stat-k">${t('bp.s_model')}</div><div class="bp-stat-v">${esc(prev.current_model || '—')}</div></div>
    <div class="bp-stat"><div class="bp-stat-k">${t('bp.s_apps')}</div><div class="bp-stat-v">${prev.apps_count}</div></div>
    <div class="bp-stat"><div class="bp-stat-k">MCP</div><div class="bp-stat-v">${prev.mcp_count}</div></div>
    <div class="bp-stat"><div class="bp-stat-k">${t('mcp.tab_rules')}</div><div class="bp-stat-v">${prev.has_rules ? 'OK' : '—'}</div></div>
    <div class="bp-stat"><div class="bp-stat-k">${t('mcp.tab_skills')}</div><div class="bp-stat-v">${prev.skills_count}</div></div>
    <div class="bp-stat"><div class="bp-stat-k">${t('bp.s_res')}</div><div class="bp-stat-v">${prev.has_resilience ? 'OK' : '—'}</div></div>`;
  openModal('blueprint-modal');
}
function closeBlueprintModal() { closeModal('blueprint-modal'); pendingBlueprintRaw = null; }
async function confirmBlueprintImport() {
  if (!pendingBlueprintRaw) return closeBlueprintModal();
  const opts = {
    apply_models: $('bp-opt-models').checked,
    apply_mcps: $('bp-opt-mcps').checked,
    apply_rules: $('bp-opt-rules').checked,
    apply_skills: $('bp-opt-skills').checked,
    apply_resilience: $('bp-opt-res').checked,
    sync_after: $('bp-opt-sync').checked,
  };
  const raw = pendingBlueprintRaw;
  closeBlueprintModal();
  const res = await apiCall('import_hub_config', null, raw, opts);
  if (res?.ok) {
    showToast({ k: 'toast.imported', p: { s: res.summary || '' } });
    setTimeout(async () => { await pollState(true); if (state) { applyTheme(state.theme); applyDensity(state.density); if (state.lang !== I18N.lang) setLang(state.lang, false); } }, 400);
  } else if (res?.error) showToast({ k: 'toast.error', p: { e: res.error } });
}

/* ---- paleta Ctrl+K ---- */
let cmdkItems = [], cmdkIdx = 0;
function openCmdPalette() {
  if (!state) return;
  $('cmdk-input').value = ''; cmdkIdx = 0; renderCmdPalette();
  openModal('cmdk-modal'); setTimeout(() => $('cmdk-input').focus(), 60);
}
function closeCmdPalette() { closeModal('cmdk-modal'); }
function buildCmdkEntries() {
  const K = { a: t('cmdk.k_action'), v: t('cmdk.k_view'), p: t('cmdk.k_app'), f: t('cmdk.k_profile'), m: t('cmdk.k_model') };
  const items = [
    { kind: K.a, label: t('cmdk.sync_all'), sub: state?.current_model || '', run: () => syncAll() },
    { kind: K.a, label: t('cmdk.pick_model'), sub: `${(state?.models_catalog || []).length}`, run: () => openModelModal(null) },
    { kind: K.a, label: t('cmdk.test_model'), sub: state?.current_model || '', run: () => testCurrentModel() },
    { kind: K.a, label: t('cmdk.benchmark'), sub: '', run: () => runBenchmark() },
    { kind: K.a, label: t('cmdk.quickbar'), sub: 'Raycast', run: () => enterQuickbarMode() },
    { kind: K.a, label: t('cmdk.topology'), sub: 'SSO -> Proxy', run: () => { switchView('apps'); setAppsViewMode('flow'); } },
    { kind: K.a, label: t('cmdk.rail'), sub: 'Ctrl B', run: () => toggleRail() },
    { kind: K.a, label: t('cmdk.export_bp'), sub: '.json', run: () => exportHubConfig() },
    { kind: K.a, label: t('cmdk.copy_proxy'), sub: '127.0.0.1:4001', run: () => copyProxyInfo() },
    { kind: K.a, label: t('cmdk.profiles'), sub: `${(state?.profiles || []).length}`, run: () => openProfilesModal() },
    { kind: K.a, label: t('cmdk.sync_mcp'), sub: `${(state?.mcp_servers || []).length} MCP`, run: () => apiCall('sync_mcps', 'toast.mcp_syncing') },
    { kind: K.a, label: t('cmdk.wizard'), sub: '', run: () => openOnboardingModal() },
    { kind: K.a, label: t('cmdk.settings'), sub: '', run: () => openSettings() },
    { kind: K.a, label: t('cmdk.tour'), sub: '', run: () => startTour(true) },
    { kind: K.v, label: t('cmdk.go_apps'), sub: '', run: () => switchView('apps') },
    { kind: K.v, label: t('cmdk.go_catalog'), sub: '', run: () => switchView('catalog') },
    { kind: K.v, label: t('cmdk.go_mcp'), sub: 'CLAUDE.md · SKILL.md', run: () => switchView('mcp') },
    { kind: K.v, label: t('cmdk.go_updates'), sub: '', run: () => switchView('updates') },
    { kind: K.v, label: t('cmdk.go_diag'), sub: '', run: () => switchView('diag') },
  ];
  for (const l of LANGS) items.push({ kind: K.a, label: t('cmdk.lang', { l: l.n }), sub: l.c.toUpperCase(), run: () => setLang(l.c) });
  for (const a of (state?.apps || [])) items.push({ kind: K.p, label: t('cmdk.open_app', { name: a.name }), sub: a.real_model || a.badge, run: () => appAct('open', a.id) });
  for (const p of (state?.profiles || [])) items.push({ kind: K.f, label: t('cmdk.apply_profile', { name: profName(p) }), sub: p.default_model, run: () => apiCall('apply_profile', { k: 'toast.profile_applying', p: { name: profName(p) } }, p.id) });
  for (const m of (state?.models_catalog || [])) { if ((m.mode || m.type) === 'embedding') continue; items.push({ kind: K.m, label: m.id, sub: m.family, run: () => apiCall('set_global_model', { k: 'toast.hub_model', p: { m: m.id } }, m.id) }); }
  return items;
}
function renderCmdPalette() {
  const q = ($('cmdk-input').value || '').toLowerCase().trim();
  cmdkItems = buildCmdkEntries().filter((it) => !q || it.label.toLowerCase().includes(q) || it.sub.toLowerCase().includes(q) || it.kind.toLowerCase().includes(q)).slice(0, 30);
  if (cmdkIdx >= cmdkItems.length) cmdkIdx = 0;
  $('cmdk-list').innerHTML = cmdkItems.map((it, i) => `<div class="cmdk-row ${i === cmdkIdx ? 'selected' : ''}" onclick="execCmdk(${i})"><div class="cmdk-left"><span class="cmdk-kind">${esc(it.kind)}</span><span style="font-size:12.5px;">${esc(it.label)}</span></div><span class="model-row-fam">${esc(it.sub)}</span></div>`).join('') || `<div class="upd-note" style="padding:12px;">${t('cmdk.none')}</div>`;
}
function execCmdk(i) { const it = cmdkItems[i]; closeCmdPalette(); if (it?.run) setTimeout(it.run, 60); }

/* ---- selector de modelos ---- */
let modalTargetApp = null, modalFamily = 'all', modalSelectedId = '', modalShowAll = false, filteredModels = [];
function openModelModal(appId) {
  if (!state) return;
  modalTargetApp = appId ? (state.apps || []).find((a) => a.id === appId) : null;
  modalSelectedId = (modalTargetApp && modalTargetApp.real_model) ? modalTargetApp.real_model : state.current_model;
  modalFamily = 'all'; modalShowAll = false;
  $('model-search').value = '';
  refreshModelModalLabels();
  renderModelList();
  openModal('model-modal');
  setTimeout(() => $('model-search').focus(), 70);
}
function refreshModelModalLabels() {
  if (!state) return;
  $('modal-title').textContent = modalTargetApp ? t('model.title_app', { name: modalTargetApp.name }) : t('model.title_hub', { n: (state.models_catalog || []).length });
  $('modal-sub').textContent = modalTargetApp ? t('model.sub_app', { m: modalTargetApp.real_model || t('app.not_configured') }) : t('model.sub_hub', { m: state.current_model });
  $('fam-tabs').innerHTML = FAMILIES.map((f) => `<button class="fam-tab ${f === modalFamily ? 'active' : ''}" onclick="setModalFamily('${escJs(f)}')">${f !== 'all' ? Icons.provider(f, 11) : ''}${esc(famLabel(f))}</button>`).join('')
    + `<button id="fam-mode-btn" class="fam-tab ${modalShowAll ? 'active' : ''}" onclick="toggleModalMode()">+ Embeddings</button>`;
  const n = (state.apps || []).length;
  $('modal-actions').innerHTML = modalTargetApp
    ? `<button class="btn-primary" onclick="confirmModelModal(true)">${t('model.apply_to', { name: esc(modalTargetApp.name) })}</button>`
    : `<button class="btn-secondary" onclick="confirmModelModal(false)">${t('model.save_only')}</button><button class="btn-primary" onclick="confirmModelModal(true)">${t('model.apply_sync', { n })}</button>`;
}
function closeModelModal() { closeModal('model-modal'); }
function setModalFamily(f) { modalFamily = f; refreshModelModalLabels(); renderModelList(); }
function toggleModalMode() { modalShowAll = !modalShowAll; refreshModelModalLabels(); renderModelList(); }
function renderModelList() {
  const q = $('model-search').value.toLowerCase().trim();
  const pins = new Set(state?.pinned_models || []);
  const lat = state?.model_latencies || {};
  const bm = state?.model_benchmarks || {};
  const bmBtn = $('btn-bench-modal'), bmTxt = $('bench-modal-txt'), bmIco = $('bench-modal-ico');
  if (bmBtn) bmBtn.disabled = !!state?.benchmark_running;
  if (bmTxt) bmTxt.textContent = state?.benchmark_running ? t('bench.running') : t('bench.run');
  if (bmIco) bmIco.classList.toggle('spin', !!state?.benchmark_running);
  filteredModels = (state?.models_catalog || []).filter((m) => {
    if (!modalShowAll && !q && (m.mode || m.type) === 'embedding') return false;
    if (modalFamily !== 'all' && m.family !== modalFamily) return false;
    if (q && !m.id.toLowerCase().includes(q) && !m.name.toLowerCase().includes(q) && !m.family.toLowerCase().includes(q)) return false;
    return true;
  });
  $('modal-selected-lbl').textContent = t('model.selected', { m: modalSelectedId });
  $('model-list').innerHTML = filteredModels.map((m) => {
    const ctx = formatTokensBadge(m), pinned = pins.has(m.id);
    const caps = modelCaps(m).map((c) => `<span class="cap-badge">${t('cap.' + c)}</span>`).join('');
    const b = bm[m.id];
    const msVal = b?.ok ? b.latency_ms : lat[m.id];
    const msCls = b ? (b.ok ? (b.status === 'slow' ? 'slow' : 'fast') : 'err') : '';
    const ms = b && !b.ok ? `<span class="lat-badge err">ERR</span>` : (msVal ? `<span class="lat-badge ${msCls}">${msVal}ms</span>` : '');
    return `<div class="model-row ${m.id === modalSelectedId ? 'selected' : ''}" data-model-id="${esc(m.id)}" onclick="selectModalModel('${escJs(m.id)}')" ondblclick="selectModalModel('${escJs(m.id)}'); confirmModelModal(true)">
      <div class="model-row-left"><div class="prov-tile">${Icons.provider(m.family, 14)}</div><div style="min-width:0;"><div class="model-row-id">${esc(m.id)}</div><div class="model-row-name">${esc(m.name)}</div></div></div>
      <div class="model-row-right">${caps}${ms}${ctx ? `<span class="ctx-badge">${esc(ctx)}</span>` : ''}
        <button class="pin-btn ${pinned ? 'pinned' : ''}" onclick="togglePinModel('${escJs(m.id)}', event)">${ic('star', 12, 1.8).replace('fill="none"', pinned ? 'fill="currentColor"' : 'fill="none"')}</button></div></div>`;
  }).join('');
}
function selectModalModel(id) { modalSelectedId = id; renderModelList(); document.querySelector(`.model-row[data-model-id="${CSS.escape(id)}"]`)?.scrollIntoView({ block: 'nearest' }); }
async function togglePinModel(id, ev) { if (ev) ev.stopPropagation(); await window.pywebview?.api?.toggle_pin_model(id); await pollState(true); renderModelList(); }
async function confirmModelModal(syncNow) {
  if (!modalSelectedId) return;
  const target = modalTargetApp, choice = modalSelectedId;
  closeModelModal();
  if (target) await apiCall('sync_app', { k: 'toast.syncing_with', p: { name: target.name, m: choice } }, target.id, choice);
  else {
    await apiCall('set_global_model', { k: 'toast.hub_model', p: { m: choice } }, choice);
    if (syncNow) await apiCall('sync_all', { k: 'toast.syncing_apps_with', p: { m: choice } });
  }
}

/* ---- perfiles ---- */
function profName(p) { return p.builtin ? tOr('prof.b.' + p.id, p.name) : p.name; }
function openProfilesModal(keepOpen) {
  if (!state) return;
  $('profiles-list').innerHTML = (state.profiles || []).map((p) => {
    const extra = Object.entries(p.models || {}).map(([k, v]) => `${k}:${v}`).join(' · ') || t('prof.all_default');
    return `<div class="backup-row"><div><div style="font-weight:600;font-size:12.5px;">${esc(profName(p))} <span class="upd-tag">${esc(p.default_model)}</span></div><div class="upd-meta">${esc(extra)}</div></div>
      <div class="row-gap" style="flex-wrap:nowrap;gap:6px;">${!p.builtin ? `<button class="mini-btn" onclick="deleteProfile('${escJs(p.id)}')">${t('common.delete')}</button>` : ''}<button class="btn-primary btn-sm" onclick="applyProfile('${escJs(p.id)}','${escJs(profName(p))}')">${t('prof.apply')}</button></div></div>`;
  }).join('');
  if (keepOpen !== true) openModal('profiles-modal');
}
function closeProfilesModal() { closeModal('profiles-modal'); }
async function applyProfile(id, name) { closeProfilesModal(); await apiCall('apply_profile', { k: 'toast.profile_applying', p: { name } }, id); }
async function saveCurrentProfile() {
  const inp = $('new-profile-name'), name = inp.value.trim();
  if (!name) return showToast('toast.profile_need_name');
  const res = await apiCall('save_current_profile', { k: 'toast.profile_saved', p: { name } }, name);
  if (res?.ok) { inp.value = ''; setTimeout(() => openProfilesModal(true), 300); }
}
async function deleteProfile(id) { await apiCall('delete_profile', 'toast.profile_deleted', id); setTimeout(() => openProfilesModal(true), 300); }

/* ---- inspector de configuración ---- */
let inspectorAppId = '';
async function openInspector(appId) {
  inspectorAppId = appId;
  const app = (state?.apps || []).find((a) => a.id === appId);
  $('insp-title').textContent = t('insp.title', { name: app?.name || appId });
  $('insp-body').innerHTML = `<div class="shimmer"></div><div class="shimmer"></div>`;
  $('insp-open-folder').onclick = () => appAct('folder', appId);
  $('insp-restore').onclick = restoreFromInspector;
  openModal('inspector-modal');
  const res = await window.pywebview?.api?.inspect_app_config(appId);
  if (!res?.ok) { $('insp-body').innerHTML = `<div class="insp-empty">${esc(res?.error || '')}</div>`; return; }
  $('insp-body').innerHTML = res.files.map((f) => {
    const meta = f.exists ? `${(f.size_bytes / 1024).toFixed(1)} KB · ${t('insp.modified')} ${esc(f.modified_at)}${f.latest_backup ? ' · ' + t('insp.backup') + ' ' + esc(f.latest_backup) : ''}` : t('insp.not_found');
    const body = !f.exists ? `<div class="insp-empty">${t('insp.not_found')}</div>`
      : (f.hidden ? `<div class="insp-empty">${ic('lock', 13)} ${t('insp.hidden')}</div>`
        : `<pre class="insp-pre">${esc(f.content)}${f.truncated ? '\n…' : ''}</pre>`);
    return `<div class="insp-file"><div class="insp-head"><div style="min-width:0;"><div class="insp-path">${esc(f.path)}</div><div class="insp-meta">${meta}</div></div>
      <button class="icon-btn" title="${esc(t('insp.copy_path'))}" onclick="navigator.clipboard?.writeText('${escJs(f.path)}'); flashCopied(this); showToast('toast.path_copied')">${ic('copy', 13)}</button></div>${body}</div>`;
  }).join('') || `<div class="insp-empty">${t('insp.none')}</div>`;
}
function closeInspector() { closeModal('inspector-modal'); }
async function restoreFromInspector() {
  const res = await window.pywebview?.api?.restore_app_backup_latest(inspectorAppId);
  if (res?.none) showToast('toast.no_backup');
  else if (res?.ok) { showToast({ k: 'toast.restored_n', p: { n: res.restored.length } }); openInspector(inspectorAppId); }
  else showToast({ k: 'toast.error', p: { e: (res?.errors || []).join(', ') } });
  pollState(true);
}

/* ---- ajustes ---- */
function openSettings() { renderSettings(); openModal('settings-modal'); }
function closeSettings() { closeModal('settings-modal'); }
const PS_ONELINER = 'irm https://raw.githubusercontent.com/servixam-max/codemie-ai-hub/main/scripts/install.ps1 | iex';
function copyPsOneliner(btn) {
  navigator.clipboard?.writeText(PS_ONELINER);
  flashCopied(btn);
  showToast('toast.ps_copied');
}
function renderSettings() {
  if (!state) return;
  const th = document.documentElement.getAttribute('data-theme');
  const ac = document.documentElement.getAttribute('data-accent') || 'mono';
  const dn = document.documentElement.getAttribute('data-density');
  const sw = (on, fn) => `<button class="switch ${on ? 'on' : ''}" onclick="${fn}"></button>`;
  const swatch = (bg, s2, fg) => `<div class="theme-swatch" style="background:${bg}"><i style="background:${s2}"></i><i style="background:${s2};flex:2"></i><i style="background:${fg};flex:.6"></i></div>`;
  const themeCard = (id, bg, s2, fg) => `<button class="theme-card ${th === id ? 'active' : ''}" onclick="setThemeTo('${id}')">${swatch(bg, s2, fg)}<div class="theme-name">${t('theme.' + id)}</div></button>`;
  $('settings-body').innerHTML = `
    <div class="set-group"><div class="set-title">${t('set.language')}</div>
      <div class="seg">${LANGS.map((l) => `<button class="${l.c === I18N.lang ? 'active' : ''}" onclick="setLang('${l.c}')">${l.n}</button>`).join('')}</div></div>
    <div class="set-group"><div class="set-title">${t('set.appearance')}</div>
      <div class="theme-cards">${themeCard('obsidian', '#070709', '#1b1b22', '#fafafa')}${themeCard('midnight', '#070a12', '#172136', '#f8fafc')}${themeCard('aurora', '#09070f', '#241a3c', '#f5f3ff')}${themeCard('graphite', '#121215', '#26262d', '#f4f4f5')}${themeCard('light', '#f5f5f7', '#e1e1e7', '#09090b')}</div>
      <div class="set-row"><div><div class="set-row-t">${t('set.accent')}</div><div class="set-row-s">${t('set.accent_sub')}</div></div>
        <div class="accent-row">${ACCENTS.map((a) => `<button class="accent-pill ${ac === a.id ? 'active' : ''}" onclick="setAccentTo('${a.id}')"><span class="accent-dot" style="background:${a.hex}"></span><span>${t('acc.' + a.id)}</span></button>`).join('')}</div></div>
      <div class="set-row"><div><div class="set-row-t">${t('set.density')}</div><div class="set-row-s">${t('set.density_sub')}</div></div>
        <div class="seg"><button class="${dn === 'comfortable' ? 'active' : ''}" onclick="setDensityTo('comfortable')">${t('set.comfortable')}</button><button class="${dn === 'compact' ? 'active' : ''}" onclick="setDensityTo('compact')">${t('set.compact')}</button></div></div></div>
    <div class="set-group"><div class="set-title">${t('set.behavior')}</div>
      <div class="set-row"><div><div class="set-row-t">${t('set.tray')}</div><div class="set-row-s">${t('set.tray_sub')}</div></div>${sw(state.close_to_tray, "toggleSwitch('tray')")}</div>
      <div class="set-row"><div><div class="set-row-t">${t('side.autostart')}</div><div class="set-row-s">${t('set.autostart_sub')}</div></div>${sw(state.is_autostart_on, "toggleSwitch('autostart')")}</div>
      <div class="set-row"><div><div class="set-row-t">${t('side.guardian')}</div><div class="set-row-s">${t('set.guardian_sub')}</div></div>${sw(state.auto_reconnect, "toggleSwitch('guardian')")}</div>
      <div class="set-row"><div><div class="set-row-t">${t('set.hotkey')}</div><div class="set-row-s">${t('set.hotkey_sub')} <span class="state-chip" style="margin-left:4px;"><span class="dot ${state.global_hotkey === 'off' ? 'muted' : (state.hotkey_active ? 'ok' : 'warn')}"></span>${state.global_hotkey === 'off' ? t('set.hk_off') : (state.hotkey_active ? t('set.hk_on') : t('set.hk_busy'))}</span></div></div>
        <select class="select-mono" onchange="onHotkeyChange(this.value)">${HOTKEYS.map((h) => `<option value="${h}" ${state.global_hotkey === h ? 'selected' : ''}>${h === 'off' ? t('set.hk_disabled') : h.split('+').map((x) => x[0].toUpperCase() + x.slice(1)).join(' + ')}</option>`).join('')}</select></div>
      <div class="set-row"><div><div class="set-row-t">${t('set.hotkey_mode')}</div><div class="set-row-s">${t('set.hotkey_mode_sub')}</div></div>
        <div class="seg"><button class="${state.hotkey_mode !== 'window' ? 'active' : ''}" onclick="onHotkeyModeChange('quickbar')">${t('set.hkm_quickbar')}</button><button class="${state.hotkey_mode === 'window' ? 'active' : ''}" onclick="onHotkeyModeChange('window')">${t('set.hkm_window')}</button></div></div></div>
    <div class="set-group"><div class="set-title">${t('set.data')}</div>
      <div class="set-row"><div><div class="set-row-t">${t('set.export_import')}</div><div class="set-row-s">${t('set.export_sub')}</div></div>
        <div class="row-gap"><button class="btn-secondary" onclick="importHubConfig()">${t('set.import')}</button><button class="btn-primary" onclick="exportHubConfig()">${t('set.export')}</button></div></div>
      <div class="set-row" style="flex-direction:column;align-items:stretch;gap:4px;"><div><div class="set-row-t">${t('set.share_pc')}</div><div class="set-row-s">${t('set.share_pc_sub')}</div></div>
        <div class="ps-oneliner-box"><code>${PS_ONELINER}</code><button class="mini-btn" onclick="copyPsOneliner(this)">${t('common.copy')}</button></div></div>
      <div class="set-row"><div><div class="set-row-t">${t('set.tour')}</div><div class="set-row-s">${t('set.tour_sub')}</div></div><button class="btn-secondary" onclick="closeSettings(); setTimeout(()=>startTour(true),260)">${t('set.tour_btn')}</button></div></div>
    <div class="set-group"><div class="set-title">${t('set.about')}</div>
      <div class="set-row"><div><div class="set-row-t">CodeMie AI Hub v${esc(state.hub_version)}</div><div class="set-row-s">${t('set.about_sub')}</div></div><button class="btn-secondary" onclick="apiCall('open_hub_release','toast.opening_releases')">${ic('external', 12)} ${t('upd.view_releases')}</button></div></div>`;
}
async function onHotkeyChange(val) {
  const res = await apiCall('set_global_hotkey', null, val);
  if (res?.global_hotkey === 'off') showToast('toast.hotkey_off');
  else if (res?.hotkey_active) showToast({ k: 'toast.hotkey_on', p: { k: res.global_hotkey.toUpperCase() } });
  else showToast('toast.hotkey_busy');
  setTimeout(() => isOpen('settings-modal') && renderSettings(), 350);
}
async function onHotkeyModeChange(mode) {
  await apiCall('set_hotkey_mode', null, mode);
  setTimeout(() => isOpen('settings-modal') && renderSettings(), 220);
}

/* ---- Modo Quick Bar Flotante (Raycast) ---- */
let qbItems = [], qbIdx = 0;
window._onNativeQuickbar = function (on) {
  const active = !!on;
  document.documentElement.classList.toggle('quickbar-mode', active);
  if (active) {
    document.documentElement.classList.remove('booting');
    const sp = $('splash');
    if (sp) sp.classList.add('leaving');
    $('tour-overlay')?.classList.remove('open');
    closeLangMenu(); closeOnboardingModal(); closeCmdPalette(); closeModelModal(); closeProfilesModal(); closeInspector(); closeSettings(); closeBlueprintModal();
    if ($('qb-input')) $('qb-input').value = '';
    qbIdx = 0;
    renderQuickbar();
    pollState(true);
    requestAnimationFrame(() => $('qb-input')?.focus());
    setTimeout(() => $('qb-input')?.focus(), 70);
  } else {
    setTimeout(() => { placeNavIndicator(); if (appsViewMode === 'flow') drawTopologyWires(); }, 180);
  }
};
async function enterQuickbarMode() {
  const res = await window.pywebview?.api?.win_set_quickbar_mode(true);
  if (res) window._onNativeQuickbar(true);
}
async function exitQuickbarMode() {
  const res = await window.pywebview?.api?.win_set_quickbar_mode(false);
  if (res) window._onNativeQuickbar(false);
}
function hideQuickbar() {
  document.documentElement.classList.remove('quickbar-mode');
  window.pywebview?.api?.win_hide_quickbar();
}
function syncAllQuickbar() {
  syncAll();
  $('qb-model-chip').textContent = t('qb.synced');
  setTimeout(() => { $('qb-model-chip').textContent = state?.current_model || 'gpt-6-luna'; }, 1400);
}
function renderQuickbar() {
  const inp = $('qb-input'), list = $('qb-list');
  if (!inp || !list || !state) return;
  $('qb-model-chip').textContent = state.current_model || 'gpt-6-luna';
  const q = (inp.value || '').toLowerCase().trim();
  qbItems = buildCmdkEntries().filter((it) => !q || it.label.toLowerCase().includes(q) || it.sub.toLowerCase().includes(q) || it.kind.toLowerCase().includes(q)).slice(0, 20);
  if (qbIdx >= qbItems.length) qbIdx = 0;
  list.innerHTML = qbItems.map((it, i) => `
    <div class="qb-row ${i === qbIdx ? 'selected' : ''}" onclick="execQuickbar(${i})">
      <div class="cmdk-left"><span class="cmdk-kind">${esc(it.kind)}</span><span style="font-size:13px;">${esc(it.label)}</span></div>
      <span class="model-row-fam">${esc(it.sub)}</span>
    </div>`).join('') || `<div class="upd-note" style="padding:14px;">${t('cmdk.none')}</div>`;
}
function execQuickbar(i) {
  const it = qbItems[i];
  if (it?.run) it.run();
}

/* ---- guía interactiva ---- */
let tourAutoChecked = false, tourIdx = 0;
const TOUR_STEPS = [
  { view: 'apps', sel: '.gw-hero', k: 's1' },
  { view: 'apps', sel: '#apps-grid', k: 's2' },
  { view: 'catalog', sel: '[data-view="catalog"]', k: 's3' },
  { view: 'mcp', sel: '[data-view="mcp"]', k: 's4' },
  { view: 'updates', sel: '[data-view="updates"]', k: 's5' },
  { view: 'diag', sel: '[data-view="diag"]', k: 's6' },
  { view: 'apps', sel: '#btn-lang', k: 's7' },
];
function startTour() { tourIdx = 0; $('tour-overlay').classList.add('open'); renderTourStep(); }
function renderTourStep() {
  const step = TOUR_STEPS[tourIdx]; if (!step) return endTour(true);
  if (step.view && currentView !== step.view) switchView(step.view);
  setTimeout(() => {
    const target = document.querySelector(step.sel), hl = $('tour-highlight'), bub = $('tour-bubble');
    if (!target) return;
    const r = target.getBoundingClientRect(), pad = 6;
    const left = Math.max(8, r.left - pad), top = Math.max(8, r.top - pad);
    Object.assign(hl.style, { left: left + 'px', top: top + 'px', width: Math.min(innerWidth - left - 8, r.width + pad * 2) + 'px', height: Math.min(innerHeight - top - 8, r.height + pad * 2) + 'px' });
    $('tour-step-tag').textContent = t('tour.step', { a: tourIdx + 1, b: TOUR_STEPS.length });
    $('tour-title').textContent = t(`tour.${step.k}.title`);
    $('tour-body').textContent = t(`tour.${step.k}.body`);
    $('tour-dots').innerHTML = TOUR_STEPS.map((_, i) => `<i class="${i === tourIdx ? 'on' : ''}"></i>`).join('');
    $('tour-prev-btn').disabled = tourIdx === 0;
    $('tour-next-btn').textContent = tourIdx === TOUR_STEPS.length - 1 ? t('tour.finish') : t('tour.next');
    const bw = 345, bh = 210;
    let bt = r.bottom + 14, bl = r.left;
    if (bt + bh > innerHeight - 16) bt = Math.max(16, r.top - bh - 14);
    if (bt < 16 || r.height > innerHeight * 0.55) {
      bt = Math.min(innerHeight - bh - 24, Math.max(76, r.top + 28)); bl = r.right + 16;
      if (bl + bw > innerWidth - 16) bl = Math.max(16, innerWidth - bw - 28);
    } else bl = Math.min(Math.max(16, bl), innerWidth - bw - 16);
    bub.style.top = Math.round(bt) + 'px'; bub.style.left = Math.round(bl) + 'px';
  }, 70);
}
function nextTourStep() { if (tourIdx >= TOUR_STEPS.length - 1) endTour(true); else { tourIdx++; renderTourStep(); } }
function prevTourStep() { if (tourIdx > 0) { tourIdx--; renderTourStep(); } }
function endTour(save) { $('tour-overlay').classList.remove('open'); if (save) window.pywebview?.api?.set_tour_completed(true); }
window.addEventListener('resize', () => { placeNavIndicator(); if (appsViewMode === 'flow') drawTopologyWires(); if ($('tour-overlay').classList.contains('open')) renderTourStep(); });

/* ========================================================= ESTADO / CHROME */
let wasBusy = false;
function triggerSyncWave() {
  const btn = $('btn-sync-all'), txt = $('btn-sync-all-txt');
  if (btn && txt) {
    btn.classList.add('sync-done');
    txt.textContent = t('qb.synced');
    setTimeout(() => { btn.classList.remove('sync-done'); if (state) txt.textContent = t('cmd.sync_n', { n: (state.apps || []).length }); }, 1500);
  }
  document.querySelectorAll('#apps-grid .app-card').forEach((card, i) => {
    setTimeout(() => { card.classList.add('sync-flash'); setTimeout(() => card.classList.remove('sync-flash'), 650); }, i * 75);
  });
}
function renderChrome(s) {
  const v = String(s.hub_version || '10.0.3').split('.').slice(0, 2).join('.');
  $('brand-ver').textContent = 'v' + v; $('splash-ver').textContent = 'v' + v;
  updateMaxUi(!!s.window_maximized);
  const wasQb = document.documentElement.classList.contains('quickbar-mode');
  if (!!s.quickbar_mode !== wasQb) {
    window._onNativeQuickbar(!!s.quickbar_mode);
  } else if (s.quickbar_mode && $('qb-model-chip')) {
    $('qb-model-chip').textContent = s.current_model || 'gpt-6-luna';
  }
  if (wasBusy && !s.busy) triggerSyncWave();
  wasBusy = !!s.busy;
  $('tb-proxy-dot').className = 'dot ' + (s.proxy_running ? 'ok live' : 'err');
  const ssoSoon = s.auth_status === 'ok' && typeof s.sso_expires_in_min === 'number' && s.sso_expires_in_min > 0 && s.sso_expires_in_min <= 45;
  const ssoBanner = $('sso-alert-banner');
  ssoBanner.style.display = (s.auth_status === 'required' || ssoSoon) ? 'flex' : 'none';
  ssoBanner.classList.toggle('warn', ssoSoon);
  $('sso-alert-dot').className = 'dot ' + (ssoSoon ? 'warn' : 'err');
  $('sso-alert-msg').textContent = ssoSoon ? t('apps.sso_soon', { m: s.sso_expires_in_min }) : t('apps.sso_banner');
  const hubItem = (s.update_items || []).find((x) => x.id === 'codemie_hub');
  const hubBanner = $('hub-update-banner');
  if (hubBanner) {
    const showHubUpd = !!(hubItem && hubItem.status === 'update' && hubItem.latest_ver && hubItem.latest_ver !== s.dismissed_hub_version);
    hubBanner.style.display = showHubUpd ? 'flex' : 'none';
    if (showHubUpd) {
      $('hub-upd-banner-msg').textContent = t('hubupd.banner_msg', { cur: s.hub_version || '10.0.3', lat: hubItem.latest_ver });
      $('hub-upd-banner-btn').textContent = t('hubupd.update_now', { v: hubItem.latest_ver });
    }
  }
  $('sso-dot').className = 'dot ' + (s.auth_status === 'ok' ? 'ok' : (s.auth_status === 'required' ? 'err' : 'warn'));
  $('sso-text').textContent = ssoText();
  const mcpOn = (s.mcp_servers || []).filter((x) => x.enabled).length;
  const mb = $('nav-mcp-badge'); mb.style.display = mcpOn > 0 ? 'inline-flex' : 'none'; mb.textContent = String(mcpOn);
  $('proxy-dot').className = 'dot ' + (s.proxy_running ? 'ok live' : 'err');
  $('proxy-text').textContent = s.proxy_running ? t('side.proxy_on', { n: s.proxy_model_count, ms: s.proxy_latency_ms }) : t('side.proxy_off');
  $('btn-proxy').textContent = s.proxy_running ? t('side.restart') : t('side.start');
  const nApps = (s.apps || []).length;
  $('nav-apps-count').textContent = String(nApps);
  const det = (s.catalog || []).filter((c) => c.installed && !c.active).length;
  const cb = $('nav-cat-badge'); cb.style.display = det > 0 ? 'inline-flex' : 'none'; cb.textContent = `+${det}`;
  const cliVer = s.local_versions?.codemie_cli || '?';
  const cliItem = (s.update_items || []).find((x) => x.id === 'codemie_cli');
  const cd = $('cli-dot');
  if (cliItem && cliItem.status === 'update') { $('cli-status-text').textContent = `CLI v${cliVer} → v${cliItem.latest_ver}`; cd.style.display = 'inline-block'; cd.className = 'dot warn'; }
  else { $('cli-status-text').textContent = `CodeMie CLI v${cliVer}`; cd.style.display = cliItem ? 'inline-block' : 'none'; cd.className = 'dot ' + (cliItem?.status === 'ok' ? 'ok' : (cliItem?.status === 'checking' ? 'pulse' : 'muted')); }
  const avail = (s.update_items || []).filter((x) => x.status === 'update').length;
  const ub = $('nav-upd-badge'); ub.style.display = avail > 0 ? 'inline-flex' : 'none'; ub.innerHTML = `<span class="dot warn"></span>${avail}`;
  $('nav-console-pulse').style.display = s.busy ? 'inline-block' : 'none';
  $('activity-strip').classList.toggle('open', !!s.busy);
  if (s.busy) $('activity-label').textContent = s.busy_label || t('act.running');
  $('btn-sync-all').disabled = !!s.busy;
  $('sync-all-ico').classList.toggle('spin', !!s.busy);
  $('btn-sync-all-txt').textContent = s.busy ? t('act.processing') : t('cmd.sync_n', { n: nApps });
  $('sw-guardian').classList.toggle('on', !!s.auto_reconnect);
  $('sw-autostart').classList.toggle('on', !!s.is_autostart_on);
  const open = (s.apps || []).filter((a) => a.running).length;
  $('foot-dot').className = 'dot ' + (s.proxy_running ? 'ok' : 'err');
  $('foot-left').textContent = s.proxy_running ? t('foot.proxy_on', { n: s.proxy_model_count, ms: s.proxy_latency_ms, v: cliVer }) : t('foot.proxy_off', { v: cliVer });
  $('foot-right').textContent = t('foot.right', { a: open, b: nApps, t: s.last_check_str });
  const mt = s.model_test_result;
  if (mt && sigChanged('modeltest', mt)) {
    if (mt.testing) showToast({ k: 'toast.testing', p: { m: mt.model } });
    else if (mt.ok) showToast({ k: 'toast.test_ok', p: { m: mt.model, ms: mt.latency_ms } });
    else showToast({ k: 'toast.test_fail', p: { m: mt.model, e: mt.error } });
  }
}
function applyState(s) {
  state = s;
  if (!firstStateApplied) {
    firstStateApplied = true;
    applyTheme(s.theme); applyAccent(s.accent); applyDensity(s.density);
    if (s.lang && s.lang !== I18N.lang) { I18N.lang = s.lang; try { localStorage.setItem('cm.lang', s.lang); } catch (e) {} applyI18n(); }
    runSplash(s);
  }
  renderChrome(s);
  renderHero(); renderQuickPills(); renderApps();
  if (currentView === 'catalog') renderCatalog();
  renderUpdates(); renderDiagnostics();
  if (currentView === 'mcp') { renderMcp(false); renderRules(false); renderSkills(false); }
  if (isOpen('onboarding-modal')) renderOnboardingModal();
  if (isOpen('settings-modal')) renderSettings();
  if (isOpen('model-modal')) renderModelList();
  appendLogs(s.logs);
  placeNavIndicator();
  if (!onbAutoChecked && !document.documentElement.classList.contains('booting')) maybeAutoOnboarding();
}
function maybeAutoOnboarding() {
  if (!state) return;
  onbAutoChecked = true;
  if (state.onboarding_force_open || state.onboarding_needs_attention) openOnboardingModal();
  else if (!tourAutoChecked && state.tour_completed === false) { tourAutoChecked = true; setTimeout(() => startTour(false), 520); }
}

/* ================================================================ SPLASH */
const splashT0 = performance.now();
let splashDone = false;
function finishSplash() {
  if (splashDone) return;
  splashDone = true;
  const sp = $('splash');
  const shell = $('app-shell');
  document.documentElement.classList.remove('booting');
  shell.classList.add('entering');
  sp.classList.add('leaving');
  setTimeout(() => { sp.style.display = 'none'; shell.classList.remove('entering'); placeNavIndicator(); maybeAutoOnboarding(); }, 650);
}
async function runSplash(s) {
  if (NO_SPLASH) { document.documentElement.classList.remove('booting'); setTimeout(maybeAutoOnboarding, 250); return; }
  const fill = $('splash-fill'), stage = $('splash-stage');
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const step = async (pct, pillId, txt) => {
    fill.style.width = pct + '%';
    if (pillId) $(pillId)?.classList.add('on');
    stage.textContent = txt;
    await sleep(320);
  };
  await sleep(Math.max(0, 620 - (performance.now() - splashT0)));
  const cli = s.local_versions?.codemie_cli;
  await step(34, 'sp-cli', `CodeMie CLI · ${cli ? 'v' + cli : t('splash.not_found')}`);
  await step(68, 'sp-px', s.proxy_running ? `Proxy :4001 · ${t('splash.models', { n: s.proxy_model_count })}` : `Proxy :4001 · ${t('splash.stopped')}`);
  await step(100, 'sp-cat', `${t('splash.catalog')} · ${t('splash.apps', { n: (s.catalog || []).length })}`);
  await sleep(Math.max(0, 1650 - (performance.now() - splashT0)));
  finishSplash();
}
setTimeout(() => { if (!splashDone && !NO_SPLASH) finishSplash(); }, 9000);

/* ===================================================== ARRASTRAR Y SOLTAR */
let dragDepth = 0;
const hasFiles = (e) => e.dataTransfer && Array.from(e.dataTransfer.types || []).includes('Files');
window.addEventListener('dragenter', (e) => { if (!hasFiles(e)) return; e.preventDefault(); dragDepth++; $('dropzone').classList.add('open'); });
window.addEventListener('dragover', (e) => { if (hasFiles(e)) e.preventDefault(); });
window.addEventListener('dragleave', (e) => { if (!hasFiles(e)) return; dragDepth = Math.max(0, dragDepth - 1); if (!dragDepth) $('dropzone').classList.remove('open'); });
window.addEventListener('drop', (e) => {
  if (!hasFiles(e)) return;
  e.preventDefault(); dragDepth = 0; $('dropzone').classList.remove('open');
  const f = e.dataTransfer.files[0];
  if (!f) return;
  if (!/\.json$/i.test(f.name)) return showToast('toast.drop_json_only');
  const rd = new FileReader();
  rd.onload = () => importHubConfig(String(rd.result || ''));
  rd.readAsText(f);
});

/* ============================================================== TECLADO */
document.addEventListener('keydown', (e) => {
  const qb = document.documentElement.classList.contains('quickbar-mode');
  if (qb) {
    if (e.key === 'Escape') { e.preventDefault(); hideQuickbar(); }
    else if ((e.key === 'ArrowDown' || e.key === 'ArrowUp') && qbItems.length) {
      e.preventDefault(); qbIdx = (qbIdx + (e.key === 'ArrowDown' ? 1 : -1) + qbItems.length) % qbItems.length; renderQuickbar();
      document.querySelector('#qb-list .qb-row.selected')?.scrollIntoView({ block: 'nearest' });
    } else if (e.key === 'Enter' && qbItems.length) { e.preventDefault(); execQuickbar(qbIdx); }
    return;
  }
  const cmdk = isOpen('cmdk-modal'), model = isOpen('model-modal'), tour = $('tour-overlay').classList.contains('open');
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); closeModelModal(); closeProfilesModal(); closeBlueprintModal(); openCmdPalette(); }
  else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'b') { e.preventDefault(); toggleRail(); }
  else if (e.key === 'Escape') {
    if (tour) endTour(true);
    closeLangMenu(); closeOnboardingModal(); closeCmdPalette(); closeModelModal(); closeProfilesModal(); closeInspector(); closeSettings(); closeBlueprintModal();
  } else if (e.altKey && !cmdk && !model && !['INPUT', 'TEXTAREA', 'SELECT'].includes(document.activeElement?.tagName)) {
    const snapMap = { ArrowLeft: 'left', ArrowRight: 'right', ArrowUp: 'max', ArrowDown: 'restore' };
    if (snapMap[e.key]) { e.preventDefault(); winSnap(snapMap[e.key]); }
  } else if (cmdk && (e.key === 'ArrowDown' || e.key === 'ArrowUp') && cmdkItems.length) {
    e.preventDefault(); cmdkIdx = (cmdkIdx + (e.key === 'ArrowDown' ? 1 : -1) + cmdkItems.length) % cmdkItems.length; renderCmdPalette();
    document.querySelector('#cmdk-list .cmdk-row.selected')?.scrollIntoView({ block: 'nearest' });
  } else if (cmdk && e.key === 'Enter' && cmdkItems.length) { e.preventDefault(); execCmdk(cmdkIdx); }
  else if (model && (e.key === 'ArrowDown' || e.key === 'ArrowUp') && filteredModels.length) {
    e.preventDefault();
    const i = filteredModels.findIndex((m) => m.id === modalSelectedId), d = e.key === 'ArrowDown' ? 1 : -1;
    selectModalModel(filteredModels[i < 0 ? 0 : (i + d + filteredModels.length) % filteredModels.length].id);
  } else if (model && e.key === 'Enter' && modalSelectedId) { e.preventDefault(); confirmModelModal(true); }
});
document.addEventListener('click', (e) => { if (!e.target.closest('#lang-menu') && !e.target.closest('#btn-lang')) closeLangMenu(); });

/* ================================================================== BOOT */
async function pollState(force = false) {
  if (!window.pywebview?.api) return;
  if (document.hidden && !force) return;
  try { const s = await window.pywebview.api.get_state(lastLogSeq); if (s) applyState(s); } catch (e) {}
}
document.addEventListener('visibilitychange', () => { if (!document.hidden) pollState(true); });

let booted = false;
function boot() {
  if (booted || !window.pywebview?.api) return;
  booted = true;
  pollState(true);
  setInterval(() => pollState(false), 1200);
}
(function init() {
  hydrateIcons();
  $('brand-mark').innerHTML = Icons.brandMark(15);
  try { if (localStorage.getItem('cm.rail') === '1') document.documentElement.classList.add('rail-mode'); } catch (e) {}
  applyTheme(document.documentElement.getAttribute('data-theme'));
  applyAccent(document.documentElement.getAttribute('data-accent'));
  I18N.lang = document.documentElement.lang || 'en';
  applyI18n();
  applyConsoleFilter();
  requestAnimationFrame(placeNavIndicator);
  window.addEventListener('pywebviewready', boot);
  boot();
  if (!booted) { const iv = setInterval(() => { boot(); if (booted) clearInterval(iv); }, 150); }
})();
