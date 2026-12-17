#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Verificación integral portable para CI / GitHub Actions y pre-release de CodeMie AI Hub."""

import json
import os
import py_compile
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def check_python_compile():
    py_files = (
        list((ROOT / "hub").glob("*.py"))
        + list((ROOT / "scripts").glob("*.py"))
        + [ROOT / "launcher_gui.py", ROOT / "installer_gui.py", ROOT / "install_to_system.py"]
    )
    for pf in py_files:
        py_compile.compile(str(pf), doraise=True)
    print(f"[OK] py_compile: {len(py_files)} Python files clean.")


def check_js_syntax():
    js_files = (
        [ROOT / "ui" / "icons.js", ROOT / "ui" / "i18n.js", ROOT / "ui" / "app.js"]
        + list(ROOT.glob("sync_*.mjs"))
        + list(ROOT.glob("patch_*.mjs"))
    )
    for jf in js_files:
        res = subprocess.run(["node", "--check", str(jf)], capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"node --check failed on {jf}: {res.stderr}")
    print(f"[OK] node --check: {len(js_files)} JS/MJS files clean.")


def check_i18n():
    node_script = r"""
    const fs = require('fs');
    const vm = require('vm');
    const ctx = { window: {} };
    vm.runInNewContext(fs.readFileSync('ui/i18n.js', 'utf8'), ctx);
    const dict = ctx.window.I18N.dict;
    const langs = Object.keys(dict);
    if (langs.sort().join(',') !== 'de,en,es,pt') throw new Error('Langs mismatch: ' + langs);
    const base = new Set(Object.keys(dict.es));
    for (const l of langs) {
      const cur = new Set(Object.keys(dict[l]));
      const missing = [...base].filter(k => !cur.has(k));
      const extra = [...cur].filter(k => !base.has(k));
      const empty = [...cur].filter(k => !String(dict[l][k]).trim());
      if (missing.length || extra.length || empty.length) {
        throw new Error(`Lang ${l}: missing=${missing} extra=${extra} empty=${empty}`);
      }
    }
    console.log(JSON.stringify({ count: base.size, keys: [...base] }));
    """
    res = subprocess.run(["node", "-e", node_script], cwd=str(ROOT), capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"i18n parity failed: {res.stderr}")
    data = json.loads(res.stdout.strip())
    all_keys = set(data["keys"])

    html = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")
    js = (ROOT / "ui" / "app.js").read_text(encoding="utf-8")

    needed = set()
    needed.update(re.findall(r'data-i18n(?:|-title|-ph)="([^"]+)"', html))
    for k in re.findall(r"(?<![\w.])t\(\s*['\"]([a-z0-9_.-]+)['\"]", js):
        if not k.endswith((".", "_")) and "." in k:
            needed.add(k)
    needed.update(re.findall(r"['\"](toast\.[a-z0-9_.-]+)['\"]", html))
    needed.update(re.findall(r"['\"](toast\.[a-z0-9_.-]+)['\"]", js))
    needed.update(re.findall(r"k:\s*['\"](toast\.[a-z0-9_.-]+)['\"]", js))
    needed.update(re.findall(r"btn\([^,]+,[^,]+,\s*['\"]([a-z0-9_.-]+)['\"]\)", js))
    needed.update(["app.get_official", "app.install", "app.open_btn", "app.sync", "app.ready", "app.missing", "app.open_state", "app.synced", "app.own_model", "app.no_config", "app.not_configured"])
    needed.update(["tb.max", "tb.restore", "tb.min", "tb.close", "tb.search_ph", "hero.eyebrow", "hero.latency", "hero.live", "hero.offline", "hero.test_live"])
    needed.update(["cat.f_all", "cat.f_detected", "cat.f_active", "cat.disable", "cat.enable", "cat.visible", "cat.disabled"])
    needed.update(["cap.reasoning", "cap.code", "cap.fast", "theme.obsidian", "theme.aurora", "theme.midnight", "theme.graphite", "theme.light"])
    needed.update(["acc.mono", "acc.indigo", "acc.emerald", "acc.amber", "acc.rose"])
    needed.update(["prof.b.coding-fast", "prof.b.deep-agents", "rulepreset.es-clean.name", "rulepreset.es-clean.text", "rulepreset.safe-api.name", "rulepreset.safe-api.text"])
    needed.update(["onb.node.action_winget", "onb.node.action_web"])
    for a in ("opencode", "hermes", "deepseek_harness", "claude", "vscode", "claudecode", "codex", "aider"):
        needed.add(f"appdesc.{a}")
        needed.add(f"updnote.{a}")
    for m in ("filesystem", "fetch", "memory", "sequential-thinking", "github", "playwright"):
        needed.add(f"mcpdesc.{m}")
    for i in range(1, 8):
        needed.add(f"tour.s{i}.title")
        needed.add(f"tour.s{i}.body")
    for s in ("node", "codemie_cli", "sso", "proxy_patches", "apps_sync"):
        needed.update([f"onb.{s}.title", f"onb.{s}.ok", f"onb.{s}.pending"])
        if s != "node":
            needed.add(f"onb.{s}.action")
    for k in (
        "node.ok", "node.missing", "cli.ok", "cli.missing", "proxy.ok", "proxy.daemon", "proxy.down", "sso.ok", "sso.required",
        "patch_ka.ok", "patch_ka.missing", "patch_claude.ok", "patch_claude.missing", "patch_resilience.ok", "patch_resilience.missing",
        "hermes_pool.ok", "hermes_pool.bad", "hermes_pool.missing", "hermes_pool.error", "dsh.ok", "dsh.missing", "dsh.bad",
        "startup.ok", "startup.legacy", "startup.dup", "startup.blocked",
    ):
        needed.add(f"diag.c.{k}")

    missing_keys = sorted(needed - all_keys)
    if missing_keys:
        raise RuntimeError(f"Missing keys in ui/i18n.js: {missing_keys}")
    print(f"[OK] i18n parity & coverage: 4 languages x {data['count']} keys, 0 missing.")


def check_ui_hygiene():
    emoji_re = re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]")
    for fn in ("index.html", "styles.css", "icons.js", "i18n.js", "app.js"):
        txt = (ROOT / "ui" / fn).read_text(encoding="utf-8")
        hits = emoji_re.findall(txt)
        if hits:
            raise RuntimeError(f"Emojis found in ui/{fn}: {hits}")

    from PIL import Image
    ico = Image.open(ROOT / "app_icon.ico")
    sizes = ico.info.get("sizes", set())
    if (256, 256) not in sizes and ico.size != (256, 256):
        raise RuntimeError(f"app_icon.ico sizes missing 256x256: {sizes}")
    print(f"[OK] UI hygiene (0 emojis) & app_icon.ico multi-res ({sorted(sizes)}).")


def check_privacy():
    targets = ["hub/", "ui/", "installer_gui.py", "install_to_system.py", "launcher_gui.py"]
    res = subprocess.run(
        ["git", "grep", "-inE", r"C:\\Users\\[A-Za-z0-9._-]+|OneDrive\s*-\s*[A-Za-z]", "--", *targets],
        cwd=str(ROOT), capture_output=True, text=True,
    )
    if res.returncode == 0 and res.stdout.strip():
        raise RuntimeError(f"Personal / corporate path leak in source:\n{res.stdout}")
    print("[OK] Privacy scan clean (0 personal user paths & 0 corporate OneDrive paths).")


def check_installer_and_api_parity():
    from hub import HUB_VERSION
    from hub.backend import HubBackend
    import installer_gui

    inst_src = (ROOT / "installer_gui.py").read_text(encoding="utf-8")
    float_fonts = re.findall(r"font\s*=\s*\([^)]*\b\d+\.\d+\b", inst_src)
    if float_fonts:
        raise RuntimeError(f"Float font sizes found in installer_gui.py (breaks Tk): {float_fonts}")

    backend_src = (ROOT / "hub" / "backend.py").read_text(encoding="utf-8")
    if re.search(r"as_uri\(\)\s*\+\s*\([^)]*[\"']\?", backend_src):
        raise RuntimeError("Found '?' query string appended to file:// as_uri() in hub/backend.py (breaks WebView2 ERR_FILE_NOT_FOUND)")

    assert installer_gui.APP_VERSION == HUB_VERSION, f"Version mismatch: {installer_gui.APP_VERSION} != {HUB_VERSION}"
    langs = set(installer_gui.INST_I18N.keys())
    assert langs == {"es", "en", "pt", "de"}, f"Installer langs mismatch: {langs}"
    base = set(installer_gui.INST_I18N["es"].keys())
    for l in langs:
        cur = set(installer_gui.INST_I18N[l].keys())
        assert cur == base, f"Installer i18n mismatch for {l}: {cur ^ base}"
    print(f"[OK] installer_gui.py v{installer_gui.APP_VERSION} 4-language parity ({len(base)} keys ES/EN/PT/DE).")

    html = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")
    js = (ROOT / "ui" / "app.js").read_text(encoding="utf-8")
    api_calls = set()
    for txt in (html, js):
        api_calls.update(re.findall(r"apiCall\(\s*['\"]([a-zA-Z0-9_]+)['\"]", txt))
        api_calls.update(re.findall(r"pywebview\??\.api\??\.([a-zA-Z0-9_]+)", txt))
    backend_methods = {m for m in dir(HubBackend) if not m.startswith("_") and callable(getattr(HubBackend, m))}
    missing = sorted(api_calls - backend_methods)
    if missing:
        raise RuntimeError(f"Missing HubBackend API methods: {missing}")
    print(f"[OK] HubBackend API parity: {len(api_calls)} JS calls matched cleanly.")


def check_version_logic():
    from hub.registry import BUILTIN_APP_CATALOG
    from hub.updaters import is_remote_newer
    from hub.win32_utils import pick_higher_version

    assert is_remote_newer("2.6.0", "1.18.2") is True
    assert is_remote_newer("2.6.0", "2.6.0") is False
    assert is_remote_newer("0.3.0", "0.3.0-rc.3") is True
    assert is_remote_newer("0.3.0-rc.3", "0.3.0") is False
    assert is_remote_newer("0.3.0-rc.4", "0.3.0-rc.3") is True
    assert is_remote_newer("0.3.0-rc.1", "0.3.0-beta.1") is True
    assert is_remote_newer("1.0.6", "1.0.4 (2026.9.24)") is True
    assert is_remote_newer("1.0.4", "1.0.4 (2026.9.24)") is False
    assert pick_higher_version("0.0.0", "1.1.1", "1.18.2", "2.6.0") == "2.6.0"

    oc = next(a for a in BUILTIN_APP_CATALOG if a["id"] == "opencode")
    assert "opencode-desktop.exe" in oc.get("process_names", []), "OpenCode process_names missing opencode-desktop.exe"
    print("[OK] Version comparison, pick_higher_version & OpenCode catalog checks passed.")


def main():
    check_python_compile()
    check_js_syntax()
    check_i18n()
    check_ui_hygiene()
    check_privacy()
    check_installer_and_api_parity()
    check_version_logic()
    print("\nVERIFY_RELEASE_PASSED")


if __name__ == "__main__":
    main()
