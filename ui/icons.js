/* CodeMie AI Hub v8 - Sistema de iconos vectoriales (sin emojis). Todo hereda currentColor. */
(function () {
  'use strict';

  const S = (inner, size, sw) =>
    `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="${sw || 1.6}" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${inner}</svg>`;

  /* ---------- Iconos de interfaz ---------- */
  const UI = {
    apps: '<rect x="3" y="3" width="7" height="7" rx="1.6"/><rect x="14" y="3" width="7" height="7" rx="1.6"/><rect x="14" y="14" width="7" height="7" rx="1.6"/><rect x="3" y="14" width="7" height="7" rx="1.6"/>',
    catalog: '<circle cx="12" cy="12" r="9"/><path d="M12 8v8M8 12h8"/>',
    mcp: '<rect x="2.5" y="3" width="19" height="7" rx="2"/><rect x="2.5" y="14" width="19" height="7" rx="2"/><path d="M6.5 6.5h.01M6.5 17.5h.01"/>',
    updates: '<path d="M12 19V5"/><path d="m5 12 7-7 7 7"/>',
    diag: '<path d="M22 12h-4l-3 9L9 3l-3 9H2"/>',
    console: '<path d="m4 17 6-6-6-6"/><path d="M12 19h8"/>',
    search: '<circle cx="11" cy="11" r="7.5"/><path d="m21 21-4.35-4.35"/>',
    refresh: '<path d="M21 12a9 9 0 0 1-15.5 6.2L3 16"/><path d="M3 12a9 9 0 0 1 15.5-6.2L21 8"/><path d="M21 3v5h-5"/><path d="M3 21v-5h5"/>',
    copy: '<rect x="9" y="9" width="12" height="12" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>',
    close: '<path d="M18 6 6 18M6 6l12 12"/>',
    folder: '<path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/>',
    filecode: '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5"/><path d="m10 13-2 2 2 2M14 13l2 2-2 2"/>',
    restart: '<path d="M3 12a9 9 0 1 0 3-6.7L3 8"/><path d="M3 3v5h5"/>',
    settings: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/>',
    globe: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18"/><path d="M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18"/>',
    help: '<circle cx="12" cy="12" r="9"/><path d="M9.5 9.2a2.6 2.6 0 0 1 5 1c0 1.7-2.5 2.2-2.5 3.8"/><path d="M12 17.2h.01"/>',
    play: '<path d="m7 4 13 8-13 8z"/>',
    pulse: '<path d="M3 12h4l2-6 4 12 2-6h6"/>',
    download: '<path d="M12 3v12"/><path d="m7 11 5 5 5-5"/><path d="M4 21h16"/>',
    external: '<path d="M14 3h7v7"/><path d="M10 14 21 3"/><path d="M19 14v5a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2h5"/>',
    star: '<path d="m12 2 3.1 6.3 6.9 1-5 4.9 1.2 6.8L12 17.8 5.8 21l1.2-6.8-5-4.9 6.9-1z"/>',
    chevron: '<path d="m6 9 6 6 6-6"/>',
    check: '<path d="m5 12 5 5 9-10"/>',
    sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
    moon: '<path d="M21 12.8A9 9 0 1 1 11.2 3 7 7 0 0 0 21 12.8z"/>',
    contrast: '<circle cx="12" cy="12" r="9"/><path d="M12 3v18"/><path d="M12 3a9 9 0 0 1 0 18z" fill="currentColor" stroke="none"/>',
    upload: '<path d="M12 21V9"/><path d="m7 13 5-5 5 5"/><path d="M4 3h16"/>',
    shield: '<path d="M12 3 4 6v6c0 5 3.4 8 8 9 4.6-1 8-4 8-9V6z"/><path d="m9 12 2 2 4-4"/>',
    bolt: '<path d="M13 2 4 14h7l-1 8 9-12h-7z"/>',
    tray: '<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M3 12h5l1.5 2.5h5L16 12h5"/><path d="M8 20h8"/>',
    layers: '<path d="m12 2 10 5-10 5L2 7z"/><path d="m2 12 10 5 10-5"/><path d="m2 17 10 5 10-5"/>',
    lock: '<rect x="4" y="11" width="16" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    trash: '<path d="M3 6h18"/><path d="M8 6V4h8v2"/><path d="m6 6 1 14h10l1-14"/>',
    drop: '<path d="M12 3v12"/><path d="m7 10 5 5 5-5"/><path d="M5 21h14"/>',
    winMin: '<line x1="6" y1="12" x2="18" y2="12"/>',
    winMax: '<rect x="5.5" y="5.5" width="13" height="13" rx="1.5"/>',
    winRestore: '<rect x="5" y="8" width="11" height="11" rx="1.4"/><path d="M8 8V6.5A1.5 1.5 0 0 1 9.5 5H18a1 1 0 0 1 1 1v8.5a1.5 1.5 0 0 1-1.5 1.5H16"/>',
    winClose: '<path d="M6 6 18 18M18 6 6 18"/>',
    panelLeft: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M9 4v16"/>',
    list: '<path d="M8 6h13M8 12h13M8 18h13"/><path d="M3 6h.01M3 12h.01M3 18h.01"/>',
    flow: '<circle cx="5" cy="12" r="2.5"/><circle cx="19" cy="6" r="2.5"/><circle cx="19" cy="18" r="2.5"/><path d="M7.5 12H12l4.5-6M12 12l4.5 6"/>'
  };

  /* ---------- Emblemas propios de las 8 apps nativas ---------- */
  const APP = {
    opencode: '<rect x="3" y="4" width="18" height="16" rx="3.5"/><path d="m9.5 9.5-3 2.5 3 2.5M14.5 9.5l3 2.5-3 2.5"/>',
    hermes: '<path d="M3 13c4.5-.6 7.5-3.2 9-8 1.5 4.8 4.5 7.4 9 8"/><path d="M6 17c2.6-.4 4.5-1.8 6-4.6 1.5 2.8 3.4 4.2 6 4.6"/><path d="M12 20.5v-4"/>',
    deepseek_harness: '<path d="M3 12.5c3.2-5 9-6.5 14-3.3l3.5-1.7-1.3 4c.4 1 .5 2.1 0 3.2-2.6 4.6-9.7 5.7-14.2 1.8z"/><circle cx="16" cy="11" r="1" fill="currentColor"/>',
    claude: '<path d="M12 3v18M3 12h18M5.6 5.6l12.8 12.8M18.4 5.6 5.6 18.4"/>',
    vscode: '<path d="M16.5 3.2 21 5.6v12.8l-4.5 2.4-8.8-7.3L3.8 16V8l3.9 2.9z"/><path d="m7.7 10.9 8.8-7.7v17.6l-8.8-7.3"/>',
    claudecode: '<rect x="3" y="4" width="18" height="16" rx="3.5"/><path d="m7.5 9.5 3 2.5-3 2.5M12.5 15h4"/><path d="M17.5 7v2M16.5 8h2"/>',
    codex: '<path d="M8.5 3.5c-2.2 0-3 1.2-3 3v2.6c0 1.2-.8 2.4-2.2 2.9 1.4.5 2.2 1.700 2.2 2.900v2.600c0 1.800.8 3 3 3"/><path d="M15.5 3.5c2.200 0 3 1.200 3 3v2.600c0 1.200.8 2.400 2.200 2.900-1.400.5-2.200 1.700-2.200 2.900v2.600c0 1.800-.8 3-3 3"/><path d="M10 12h.01M14 12h.01"/>',
    aider: '<path d="M3.5 6.5a2.500 2.500 0 0 1 2.500-2.500h7a2.500 2.500 0 0 1 2.500 2.500v4a2.500 2.500 0 0 1-2.500 2.500H9l-3.500 3v-3A2.500 2.500 0 0 1 3.500 10.500z"/><path d="M18.500 9.500h.5A2 2 0 0 1 21 11.500v4a2 2 0 0 1-2 2v2.500l-3-2.500h-4.500a2 2 0 0 1-2-1.500"/>',
    default: '<rect x="3" y="4" width="18" height="16" rx="3"/><path d="m7 10 3 2.500-3 2.500M12 16h5"/>'
  };

  /* ---------- Familias de modelos ---------- */
  const PROVIDER = {
    openai: '<path d="M12 3 19.500 7.500v9L12 21l-7.500-4.500v-9z"/><path d="M12 3v18M4.500 7.500l15 9M19.500 7.500l-15 9" opacity=".55"/>',
    anthropic: '<path d="M6.500 20 12 4l5.500 16"/><path d="M8.800 14.500h6.400"/>',
    gemini: '<path d="M12 2.500c.5 5.500 4 9 9.500 9.500-5.500.5-9 4-9.500 9.500-.5-5.500-4-9-9.500-9.500C8 11.500 11.500 8 12 2.500z"/>',
    other: '<path d="M3 12.500c3-5 10-5 14-1l4-2.500-1 4c.3 1 .2 2-.5 3-3.500 4.500-11 4.500-16.500.500z"/><circle cx="16" cy="11.800" r=".9" fill="currentColor"/>'
  };

  function famKey(f) {
    const s = String(f || '').toLowerCase();
    if (s.includes('openai') || s.includes('gpt')) return 'openai';
    if (s.includes('claude') || s.includes('anthropic')) return 'anthropic';
    if (s.includes('gemini') || s.includes('google')) return 'gemini';
    return 'other';
  }

  /* ---------- Marca CodeMie AI Hub (hexagono con 3 nodos) ---------- */
  function brandMark(size, animated) {
    const cls = animated ? ' class="brand-draw"' : '';
    return `<svg width="${size}" height="${size}" viewBox="0 0 64 64" fill="none" stroke="currentColor" stroke-width="4.200" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
      <path${cls} pathLength="1" d="M32 8 52.800 20v24L32 56 11.200 44V20z"/>
      <path${cls} pathLength="1" d="M32 8v16M52.800 44 38.500 36M11.200 44 25.500 36"/>
      <circle${cls} pathLength="1" cx="32" cy="32" r="7"/>
      <circle cx="32" cy="8" r="3.600" fill="currentColor" stroke="none"/>
      <circle cx="52.800" cy="44" r="3.600" fill="currentColor" stroke="none"/>
      <circle cx="11.200" cy="44" r="3.600" fill="currentColor" stroke="none"/>
    </svg>`;
  }

  window.Icons = {
    ui(name, size, sw) { return S(UI[name] || UI.apps, size || 15, sw); },
    app(id, size) { return S(APP[id] || APP.default, size || 18, 1.6); },
    provider(fam, size) { return S(PROVIDER[famKey(fam)], size || 14, 1.6); },
    famKey,
    brandMark
  };
})();
