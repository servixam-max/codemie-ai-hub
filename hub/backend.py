#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Backend principal de CodeMie AI Hub v8.0.0 (pywebview API + pystray + MCP + Guardián 24/7 + i18n)."""

import os
import re
import sys
import json
import time
import hashlib
import shutil
import tempfile
import threading
import subprocess
import webbrowser
import urllib.error
import concurrent.futures
from pathlib import Path

import webview

try:
    import pystray
    from PIL import Image, ImageDraw
    HAS_TRAY = True
except Exception:
    HAS_TRAY = False

from hub import BASE_DIR, HUB_VERSION, HUB_RELEASES_URL
from hub.win32_utils import (
    cleanup_duplicate_startup_entries,
    download_file,
    ensure_single_instance,
    format_uptime,
    get_monitor_work_area,
    get_running_processes,
    get_window_rect_and_scale,
    GlobalHotkeyListener,
    http_get_json,
    http_get_text,
    NO_PROXY_OPENER,
    refresh_windows_path,
    set_dwm_backdrop,
    set_dwm_corner_preference,
    set_window_rect_phys,
    set_window_topmost,
    silent_subproc_kwargs,
    SingleInstanceWakeListener,
    test_model_live,
)
from hub.registry import (
    DEFAULT_MODELS_CATALOG,
    QUICK_MODELS,
    UserRegistry,
    detect_local_versions,
    is_app_installed,
    read_app_configured_model,
    resolve_app_config_dir,
    resolve_app_desktop_exe,
)
from hub.sync_engine import (
    inspect_app_files,
    list_backups,
    redact_secrets,
    restore_backup,
    restore_latest_app_backup,
    sync_app_now,
)
from hub.updaters import _extract_x64_exe_url, build_initial_update_items, check_all_updates, is_remote_newer
from hub.i18n_backend import SUPPORTED_LANGS, detect_os_lang, normalize_lang, tray_text
from hub.mcp_manager import MCP_TEMPLATES, McpManager
from hub.agents_sync import InstructionsManager, SkillsManager


THEMES = ("obsidian", "midnight", "aurora", "graphite", "light")
ACCENTS = ("mono", "indigo", "emerald", "amber", "rose")
# Colores DWM en formato COLORREF (0x00BBGGRR) y fondo CSS equivalente al tema
THEME_CHROME = {
    "obsidian": {"caption": 0x000B0909, "text": 0x00FAFAFA, "border": 0x002A2727, "bg_hex": "#09090b"},
    "midnight": {"caption": 0x00140E0A, "text": 0x00FAF6F2, "border": 0x0032241D, "bg_hex": "#070a12"},
    "aurora": {"caption": 0x00110A0E, "text": 0x00FAF6FC, "border": 0x00332436, "bg_hex": "#09070f"},
    "graphite": {"caption": 0x00161414, "text": 0x00FAFAFA, "border": 0x00332E2E, "bg_hex": "#141416"},
    "light": {"caption": 0x00FAFAFA, "text": 0x000B0909, "border": 0x00E7E4E4, "bg_hex": "#fafafa"},
}


class HubBackend:
    def __init__(self):
        self._lock = threading.Lock()
        self._logs = []
        self._log_seq = 0
        self._busy = False
        self._busy_label = ""

        prefs = self._load_prefs()
        self._theme = prefs["theme"]
        self._accent = prefs["accent"]
        self._pinned_models = prefs["pinned_models"]
        self._tour_completed = prefs["tour_completed"]
        self._global_hotkey = prefs["global_hotkey"]
        self._hotkey_mode = prefs["hotkey_mode"]
        self._dismissed_hub_version = prefs["dismissed_hub_version"]
        self._lang = prefs["lang"]
        self._density = prefs["density"]
        self._close_to_tray = prefs["close_to_tray"]
        self._model_latencies = {}
        self._model_benchmarks = {}
        self._benchmark_running = False
        self._latency_history = []
        self._resilience_cfg = self._load_resilience_config()
        self._started_hidden = False
        self._is_maximized = False
        self._quickbar_mode = False
        self._restore_bounds = None
        self._normal_bounds = None
        self._qb_lock = threading.Lock()

        self._registry = UserRegistry(BASE_DIR)
        self._current_model = self._load_saved_model()
        self._models_catalog = [dict(m) for m in DEFAULT_MODELS_CATALOG]
        self._local_versions = detect_local_versions()
        self._last_ver_reconcile_ts = time.time()

        self._update_items = []
        self._updates_checking = False
        self._last_updates_check_str = ""
        self._hub_release_url = HUB_RELEASES_URL
        self._hub_installer_url = HUB_RELEASES_URL
        self._update_notified = False

        self._diag_checks = []
        self._backups_cache = list_backups()
        self._model_test_result = None

        self._mcp = McpManager(BASE_DIR)
        self._instructions = InstructionsManager(BASE_DIR)
        self._skills = SkillsManager()
        self._skills_cache = self._skills.scan_skills()
        self._onboarding_steps = []
        self._onboarding_needs_attention = False
        self._onboarding_force_open = ("--onboarding" in sys.argv)
        self._hotkey_listener = None
        self._hotkey_active = False
        self._hotkey_started = False

        self._sso_expires_at = 0.0
        self._sso_warned_exp_at = 0.0
        self._sso_expired_notified = False
        self._hub_update_notified_ver = ""
        self._last_updates_check_ts = 0.0
        self._last_sso_keepalive_ts = 0.0
        self._last_keepalive_str = ""
        self._proxy_analytics_creds = ""

        self._auth_status = "checking"
        self._auth_info = "Comprobando SSO..."
        self._proxy_running = False
        self._proxy_latency_ms = 0
        self._proxy_model_count = 0
        self._proxy_models_http_status = 0
        self._proxy_pid = 0
        self._proxy_started_at = ""
        self._proxy_uptime = ""
        self._proxy_health_ok = False
        self._auto_reconnect = True
        self._is_autostart_on = self._check_startup_status()
        self._last_check_str = "--:--:--"
        self._app_states = []
        self._catalog_states = []
        self._proxy_fail_streak = 0
        self._last_auto_recover_ts = 0.0

        self._window = None
        self._tray_icon = None
        self._wake_listener = None
        self._in_tray = False
        self._tray_notified = False
        self._force_quit = False
        self._monitors_started = False
        self._app_started = False

        self._append_log(f"CodeMie AI Hub v{HUB_VERSION} iniciado · Ruta: {BASE_DIR}", "success")
        self._append_log(f"Modelo Hub: {self._current_model} · 0 subprocesos en reposo.", "muted")
        self._rebuild_update_items()
        self._check_proxy_sync()
        self._check_auth_sync(allow_cli=False)
        self._refresh_app_states_sync()
        self._compute_onboarding_sync()

    # --------------------------------------------------------------------------
    # PREFERENCIAS Y ESTADO PERSISTENTE
    # --------------------------------------------------------------------------
    def _prefs_file(self):
        return os.path.join(BASE_DIR, "ui_prefs.json")

    def _load_prefs(self):
        default_pins = [m["id"] for m in QUICK_MODELS]
        prefs = {
            "theme": "obsidian",
            "accent": "mono",
            "lang": detect_os_lang("en"),
            "density": "comfortable",
            "close_to_tray": True,
            "pinned_models": list(default_pins),
            "tour_completed": False,
            "global_hotkey": "ctrl+alt+m",
            "hotkey_mode": "quickbar",
            "dismissed_hub_version": "",
        }
        try:
            p = self._prefs_file()
            if os.path.exists(p):
                with open(p, "r", encoding="utf-8") as f:
                    raw = json.load(f)
                th = {"dark": "obsidian"}.get(raw.get("theme"), raw.get("theme"))
                if th in THEMES:
                    prefs["theme"] = th
                if raw.get("accent") in ACCENTS:
                    prefs["accent"] = raw["accent"]
                if raw.get("lang") in SUPPORTED_LANGS:
                    prefs["lang"] = raw["lang"]
                if raw.get("density") in ("comfortable", "compact"):
                    prefs["density"] = raw["density"]
                if "close_to_tray" in raw:
                    prefs["close_to_tray"] = bool(raw["close_to_tray"])
                pins = raw.get("pinned_models")
                if isinstance(pins, list):
                    cleaned = [str(x).strip() for x in pins if str(x).strip()][:7]
                    if cleaned:
                        prefs["pinned_models"] = cleaned
                if "tour_completed" in raw:
                    prefs["tour_completed"] = bool(raw["tour_completed"])
                if "global_hotkey" in raw:
                    prefs["global_hotkey"] = str(raw.get("global_hotkey") or "off").strip().lower()
                if raw.get("hotkey_mode") in ("quickbar", "window"):
                    prefs["hotkey_mode"] = raw["hotkey_mode"]
                if "dismissed_hub_version" in raw:
                    prefs["dismissed_hub_version"] = str(raw.get("dismissed_hub_version") or "").strip()
        except Exception:
            pass
        return prefs

    def _save_prefs(self):
        try:
            with open(self._prefs_file(), "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "theme": self._theme,
                        "accent": self._accent,
                        "lang": self._lang,
                        "density": self._density,
                        "close_to_tray": bool(self._close_to_tray),
                        "pinned_models": self._pinned_models,
                        "tour_completed": bool(self._tour_completed),
                        "global_hotkey": self._global_hotkey,
                        "hotkey_mode": self._hotkey_mode,
                        "dismissed_hub_version": self._dismissed_hub_version,
                    },
                    f,
                    indent=2,
                )
        except Exception:
            pass

    def _resilience_path(self):
        return os.path.join(os.path.expanduser("~"), ".codemie", "hub-resilience.json")

    def _default_resilience_config(self):
        return {
            "sanitize_reasoning_on_error": True,
            "failover_enabled": True,
            "fallback_chain": ["claude-sonnet-5-5", "gemini-3.8-flash", "gpt-6-luna"],
        }

    def _load_resilience_config(self):
        cfg = self._default_resilience_config()
        p = self._resilience_path()
        try:
            if os.path.exists(p):
                with open(p, "r", encoding="utf-8") as f:
                    raw = json.load(f)
                if isinstance(raw, dict):
                    cfg["sanitize_reasoning_on_error"] = bool(raw.get("sanitize_reasoning_on_error", True))
                    cfg["failover_enabled"] = bool(raw.get("failover_enabled", True))
                    chain = []
                    for item in raw.get("fallback_chain") or []:
                        m = str(item or "").strip()
                        if m and m not in chain:
                            chain.append(m)
                    if chain:
                        cfg["fallback_chain"] = chain[:4]
            else:
                self._save_resilience_config(cfg)
        except Exception:
            pass
        return cfg

    def _save_resilience_config(self, cfg):
        p = self._resilience_path()
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2, ensure_ascii=False)

    def _is_resilience_patch_installed(self):
        roaming = os.environ.get("APPDATA", os.path.expanduser(r"~\AppData\Roaming"))
        p = os.path.join(
            roaming, "npm", "node_modules", "@codemieai", "code", "dist",
            "providers", "plugins", "sso", "proxy", "plugins", "request-sanitizer.plugin.js",
        )
        if not os.path.exists(p):
            return False
        try:
            with open(p, "r", encoding="utf-8", errors="replace") as f:
                txt = f.read()
            return "CodeMie Hub Resilience Patch v2" in txt or "CodeMie Hub Resilience Patch" in txt
        except Exception:
            return False

    def _telemetry_path(self):
        return os.path.join(os.path.expanduser("~"), ".codemie", "hub-telemetry.json")

    def _is_telemetry_v2_installed(self):
        roaming = os.environ.get("APPDATA", os.path.expanduser(r"~\AppData\Roaming"))
        p = os.path.join(
            roaming, "npm", "node_modules", "@codemieai", "code", "dist",
            "providers", "plugins", "sso", "proxy", "plugins", "request-sanitizer.plugin.js",
        )
        try:
            if os.path.exists(p):
                with open(p, "r", encoding="utf-8", errors="replace") as f:
                    return "CodeMie Hub Resilience Patch v2" in f.read()
        except Exception:
            pass
        return False

    def get_proxy_telemetry(self):
        data = {
            "session_started": "",
            "last_event_at": "",
            "requests_total": 0,
            "sanitized_count": 0,
            "failovers_count": 0,
            "errors_total": 0,
            "by_model": {},
            "top_model": "",
            "patch_v2": self._is_telemetry_v2_installed(),
        }
        p = self._telemetry_path()
        try:
            if os.path.exists(p):
                with open(p, "r", encoding="utf-8", errors="replace") as f:
                    raw = json.load(f)
                if isinstance(raw, dict):
                    data["session_started"] = str(raw.get("session_started") or "")
                    data["last_event_at"] = str(raw.get("last_event_at") or "")
                    data["requests_total"] = int(raw.get("requests_total") or 0)
                    data["sanitized_count"] = int(raw.get("sanitized_count") or 0)
                    data["failovers_count"] = int(raw.get("failovers_count") or 0)
                    data["errors_total"] = int(raw.get("errors_total") or 0)
                    bm = raw.get("by_model")
                    if isinstance(bm, dict):
                        clean_bm = {str(k): int(v or 0) for k, v in bm.items() if str(k).strip()}
                        data["by_model"] = clean_bm
                        if clean_bm:
                            data["top_model"] = max(clean_bm.items(), key=lambda kv: kv[1])[0]
        except Exception:
            pass
        return data

    def reset_proxy_telemetry(self):
        p = self._telemetry_path()
        fresh = {
            "session_started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "last_event_at": "",
            "requests_total": 0,
            "sanitized_count": 0,
            "failovers_count": 0,
            "errors_total": 0,
            "by_model": {},
        }
        try:
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w", encoding="utf-8") as f:
                json.dump(fresh, f, indent=2)
        except Exception as e:
            return {"ok": False, "error": str(e)}
        return {"ok": True, "telemetry": self.get_proxy_telemetry()}

    def _scrub_sensitive_text(self, value):
        if isinstance(value, dict):
            return {k: self._scrub_sensitive_text(v) for k, v in value.items()}
        if isinstance(value, list):
            return [self._scrub_sensitive_text(v) for v in value]
        if not isinstance(value, str):
            return value
        s = value
        home = os.path.expanduser("~")
        if home:
            s = s.replace(home, "<HOME>").replace(home.replace("\\", "/"), "<HOME>")
        uname = os.environ.get("USERNAME") or os.environ.get("USER") or ""
        if uname and len(uname) >= 3:
            s = re.sub(re.escape(uname), "<USER>", s, flags=re.IGNORECASE)
        s = re.sub(r"OneDrive\s*-\s*[^\\\/\"\s]+", "<ONEDRIVE>", s, flags=re.IGNORECASE)
        s = re.sub(r"Bearer\s+[A-Za-z0-9._\-]{12,}", "Bearer <REDACTED>", s, flags=re.IGNORECASE)
        s = re.sub(r"\beyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{6,}", "<JWT_REDACTED>", s)
        s = re.sub(r"\bsk-[A-Za-z0-9_\-]{12,}", "sk-<REDACTED>", s)
        return s

    def export_support_bundle(self, save_file=True):
        """Genera un reporte de diagnóstico 100% sanitizado (sin tokens ni datos personales)."""
        with self._lock:
            logs_tail = [f"[{x.get('ts', '')}] {x.get('msg', '')}" for x in self._logs[-60:]]
            apps_snap = [
                {
                    "id": a.get("id"),
                    "installed": bool(a.get("installed")),
                    "version": a.get("version"),
                    "model": a.get("model"),
                    "synced": bool(a.get("synced")),
                    "running": bool(a.get("running")),
                }
                for a in self._app_states
            ]
            diag_snap = list(self._diag_checks)

        raw_bundle = {
            "hub_version": HUB_VERSION,
            "platform": sys.platform,
            "python_version": sys.version.split()[0],
            "local_versions": dict(self._local_versions),
            "proxy": {
                "running": bool(self._proxy_running),
                "model_count": int(self._proxy_model_count or 0),
                "latency_ms": int(self._proxy_latency_ms or 0),
            },
            "auth_status": self._auth_status,
            "resilience": self.get_resilience_config(),
            "telemetry": self.get_proxy_telemetry(),
            "diag_checks": diag_snap,
            "active_apps": apps_snap,
            "recent_logs": logs_tail,
        }
        scrubbed = self._scrub_sensitive_text(raw_bundle)
        report_txt = json.dumps(scrubbed, indent=2, ensure_ascii=False)
        out_path = ""
        if save_file:
            dl_dir = os.path.join(os.path.expanduser("~"), "Downloads")
            if not os.path.isdir(dl_dir):
                dl_dir = tempfile.gettempdir()
            out_path = os.path.join(dl_dir, f"codemie-support-report-v{HUB_VERSION.split('.')[0]}.json")
            try:
                with open(out_path, "w", encoding="utf-8") as f:
                    f.write(report_txt)
                self._append_log(f"✓ Paquete de soporte anónimo guardado en: {out_path}", "success")
            except Exception as e:
                return {"ok": False, "error": str(e)}
        return {"ok": True, "path": out_path, "text": report_txt}

    def _load_saved_model(self):
        state_file = os.path.join(BASE_DIR, "selected_model.json")
        if os.path.exists(state_file):
            try:
                with open(state_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if data.get("model"):
                        return data["model"]
            except Exception:
                pass
        config_path = os.path.expanduser("~/.codemie/codemie-cli.config.json")
        if os.path.exists(config_path):
            try:
                with open(config_path, "r", encoding="utf-8") as f:
                    cfg = json.load(f)
                    active_prof = cfg.get("activeProfile", "airun-assistant-vscode")
                    m = cfg.get("profiles", {}).get(active_prof, {}).get("model")
                    if m:
                        return m
            except Exception:
                pass
        return "gpt-6-luna"

    def _persist_model(self, model_id):
        self._current_model = model_id
        os.environ["CODEMIE_MODEL"] = model_id
        state_file = os.path.join(BASE_DIR, "selected_model.json")
        try:
            with open(state_file, "w", encoding="utf-8") as f:
                json.dump({"model": model_id, "updatedAt": time.strftime("%Y-%m-%d %H:%M:%S")}, f, indent=2)
        except Exception:
            pass
        config_path = os.path.expanduser("~/.codemie/codemie-cli.config.json")
        if os.path.exists(config_path):
            try:
                with open(config_path, "r", encoding="utf-8") as f:
                    cfg = json.load(f)
                active_prof = cfg.get("activeProfile", "airun-assistant-vscode")
                if "profiles" in cfg and active_prof in cfg["profiles"]:
                    cfg["profiles"][active_prof]["model"] = model_id
                    with open(config_path, "w", encoding="utf-8") as f:
                        json.dump(cfg, f, indent=2)
            except Exception:
                pass

    def _append_log(self, text, tag="info"):
        with self._lock:
            self._log_seq += 1
            self._logs.append({"seq": self._log_seq, "text": str(text), "tag": tag})
            if len(self._logs) > 800:
                self._logs = self._logs[-650:]

    def _rebuild_update_items(self):
        new_items = build_initial_update_items(self._registry.get_active_apps(), self._local_versions)
        with self._lock:
            old_map = {x["id"]: x for x in self._update_items}
            merged = []
            for it in new_items:
                prev = old_map.get(it["id"])
                if prev and prev.get("status") not in ("checking", "idle"):
                    it["latest_ver"] = prev.get("latest_ver", it["latest_ver"])
                    it["status"] = prev.get("status", it["status"])
                    if prev.get("download_url"):
                        it["download_url"] = prev["download_url"]
                    if prev.get("release_url"):
                        it["release_url"] = prev["release_url"]
                merged.append(it)
            self._update_items = merged

    def _reconcile_local_versions_sync(self, force=False):
        now = time.time()
        if not force and (now - self._last_ver_reconcile_ts) < 20.0:
            return
        self._last_ver_reconcile_ts = now
        try:
            new_vers = detect_local_versions()
        except Exception:
            return
        with self._lock:
            self._local_versions = new_vers
            for it in self._update_items:
                iid = it.get("id", "")
                st = it.get("status", "")
                lat = str(it.get("latest_ver") or "").strip()
                if st == "checking" or iid == "codemie_hub":
                    continue
                if iid == "opencode" and it.get("update_kind") == "dual":
                    desk_loc = new_vers.get("opencode", it.get("desk_local", "?"))
                    cli_loc = new_vers.get("opencode_cli", it.get("cli_local", ""))
                    it["desk_local"] = desk_loc
                    it["cli_local"] = cli_loc
                    it["local_ver"] = f"{desk_loc}" + (f" / CLI {cli_loc}" if cli_loc else "")
                    desk_lat = str(it.get("desk_latest") or "").strip()
                    cli_lat = str(it.get("cli_latest") or "").strip()
                    if desk_lat or cli_lat:
                        need_desk = is_remote_newer(desk_lat, desk_loc)
                        need_cli = is_remote_newer(cli_lat, cli_loc)
                        it["need_desk"] = need_desk
                        it["need_cli"] = need_cli
                        it["status"] = "update" if (need_cli or need_desk) else "ok"
                elif iid == "claude":
                    if new_vers.get("claude"):
                        it["local_ver"] = new_vers["claude"]
                elif iid in new_vers:
                    new_loc = new_vers[iid]
                    it["local_ver"] = new_loc
                    if lat and lat not in ("—", "Comprobando...", "Bajo demanda", "Microsoft Store", "Auto-update", "Al día"):
                        it["status"] = "update" if is_remote_newer(lat, new_loc) else "ok"

    def _refresh_app_states_sync(self):
        self._reconcile_local_versions_sync(force=False)
        procs = get_running_processes()
        active_apps = self._registry.get_active_apps()
        active_ids = {a["id"] for a in active_apps}
        all_apps = self._registry.get_all_apps()

        with self._lock:
            upd_map = {x["id"]: (x.get("status") == "update") for x in self._update_items}

        states = []
        for app in active_apps:
            aid = app["id"]
            states.append({
                "id": aid,
                "name": app["name"],
                "badge": app["badge"],
                "category": app.get("category", app["badge"]),
                "protocol": app.get("protocol", "openai"),
                "sync_mode": app.get("sync_mode", "script"),
                "desc": app["desc"],
                "can_restart": bool(app.get("can_restart", False)),
                "core": bool(app.get("core", False)),
                "is_custom": bool(app.get("is_custom", False)),
                "installed": is_app_installed(app),
                "installable": bool(app.get("install")),
                "install_source": (app.get("install") or {}).get("source", ""),
                "install_kind": (app.get("install") or {}).get("kind", ""),
                "running": any(p.lower() in procs for p in app.get("process_names", [])),
                "real_model": read_app_configured_model(app, BASE_DIR),
                "version": self._local_versions.get(aid, ""),
                "update_available": bool(upd_map.get(aid, False)),
            })

        cat_states = []
        for app in all_apps:
            aid = app["id"]
            cat_states.append({
                "id": aid,
                "name": app["name"],
                "badge": app["badge"],
                "category": app.get("category", app["badge"]),
                "protocol": app.get("protocol", "openai"),
                "sync_mode": app.get("sync_mode", "script"),
                "desc": app["desc"],
                "core": bool(app.get("core", False)),
                "is_custom": bool(app.get("is_custom", False)),
                "active": aid in active_ids,
                "installed": is_app_installed(app),
                "installable": bool(app.get("install")),
                "install_source": (app.get("install") or {}).get("source", ""),
                "install_kind": (app.get("install") or {}).get("kind", ""),
                "version": self._local_versions.get(aid, ""),
            })

        with self._lock:
            self._app_states = states
            self._catalog_states = cat_states
            self._last_check_str = time.strftime("%H:%M:%S")

    # --------------------------------------------------------------------------
    # API PÚBLICA PARA LA UI WEBVIEW
    # --------------------------------------------------------------------------
    def get_state(self, since_log_seq=0):
        since = int(since_log_seq or 0)
        now = time.time()
        sso_mins = int((self._sso_expires_at - now) / 60) if self._sso_expires_at > now else None
        with self._lock:
            new_logs = [l for l in self._logs if l["seq"] > since]
            return {
                "hub_version": HUB_VERSION,
                "hub_release_url": self._hub_release_url,
                "hub_installer_url": self._hub_installer_url,
                "bg_subproc_mode": "0 subprocesos en reposo",
                "theme": self._theme,
                "accent": self._accent,
                "lang": self._lang,
                "density": self._density,
                "close_to_tray": bool(self._close_to_tray),
                "started_hidden": bool(self._started_hidden),
                "window_maximized": bool(self._is_maximized),
                "quickbar_mode": bool(self._quickbar_mode),
                "hotkey_mode": self._hotkey_mode,
                "latency_history": list(self._latency_history),
                "model_latencies": dict(self._model_latencies),
                "model_benchmarks": dict(self._model_benchmarks),
                "benchmark_running": bool(self._benchmark_running),
                "resilience": {
                    **self._resilience_cfg,
                    "patch_installed": self._is_resilience_patch_installed(),
                },
                "tour_completed": bool(self._tour_completed),
                "global_hotkey": self._global_hotkey,
                "hotkey_active": bool(self._hotkey_active),
                "pinned_models": list(self._pinned_models),
                "current_model": self._current_model,
                "models_catalog": list(self._models_catalog),
                "local_versions": dict(self._local_versions),
                "apps": list(self._app_states),
                "catalog": list(self._catalog_states),
                "profiles": self._registry.get_profiles(),
                "backups": list(self._backups_cache),
                "model_test_result": self._model_test_result,
                "mcp_servers": self._mcp.get_servers(),
                "mcp_templates": list(MCP_TEMPLATES),
                "mcp_targets": self._mcp.get_targets_status(),
                "instructions_state": self._instructions.get_state(),
                "skills_state": dict(self._skills_cache),
                "onboarding_steps": list(self._onboarding_steps),
                "onboarding_needs_attention": bool(self._onboarding_needs_attention),
                "onboarding_force_open": bool(self._onboarding_force_open),
                "sso_expires_in_min": sso_mins,
                "last_keepalive_str": self._last_keepalive_str,
                "auth_status": self._auth_status,
                "auth_info": self._auth_info,
                "proxy_running": self._proxy_running,
                "proxy_latency_ms": self._proxy_latency_ms,
                "proxy_model_count": self._proxy_model_count,
                "proxy_pid": self._proxy_pid,
                "proxy_uptime": self._proxy_uptime,
                "auto_reconnect": self._auto_reconnect,
                "is_autostart_on": self._is_autostart_on,
                "busy": self._busy,
                "busy_label": self._busy_label,
                "update_items": list(self._update_items),
                "updates_checking": self._updates_checking,
                "last_updates_check_str": self._last_updates_check_str,
                "dismissed_hub_version": self._dismissed_hub_version,
                "diag_checks": list(self._diag_checks),
                "last_check_str": self._last_check_str,
                "telemetry": self.get_proxy_telemetry(),
                "logs": new_logs,
            }

    def set_theme(self, theme):
        t = {"dark": "obsidian"}.get(theme, theme)
        self._theme = t if t in THEMES else "obsidian"
        self._save_prefs()
        self._apply_native_window_chrome()
        return True

    def set_accent(self, accent):
        a = str(accent or "mono").strip().lower()
        self._accent = a if a in ACCENTS else "mono"
        self._save_prefs()
        return self._accent

    # ---------------- CONTROLES DE VENTANA FRAMELESS ----------------
    def win_minimize(self):
        return self.minimize_window()

    def win_close(self):
        if self._close_to_tray and HAS_TRAY and self._tray_icon is not None:
            self._hide_to_tray()
        else:
            threading.Timer(0.05, self._quit_completely).start()
        return True

    def win_get_bounds(self):
        hwnd = self._find_window_hwnd()
        bounds = get_window_rect_and_scale(hwnd)
        bounds["maximized"] = bool(self._is_maximized)
        return bounds

    def win_set_bounds(self, x, y, w, h):
        if self._is_maximized:
            return False
        hwnd = self._find_window_hwnd()
        if not hwnd:
            return False
        cur = get_window_rect_and_scale(hwnd)
        scale = float(cur.get("scale") or 1.0)
        nw = max(int(1060 * scale), int(w))
        nh = max(int(720 * scale), int(h))
        return set_window_rect_phys(hwnd, int(x), int(y), nw, nh)

    def win_toggle_maximize(self):
        hwnd = self._find_window_hwnd()
        if not hwnd:
            return {"maximized": False}
        if not self._is_maximized:
            cur = get_window_rect_and_scale(hwnd)
            if cur["w"] > 200 and cur["h"] > 200:
                self._restore_bounds = cur
            wx, wy, ww, wh = get_monitor_work_area(hwnd)
            set_window_rect_phys(hwnd, wx, wy, ww, wh)
            self._is_maximized = True
            set_dwm_corner_preference(hwnd, rounded=False)
        else:
            b = self._restore_bounds or {"x": 120, "y": 80, "w": 1300, "h": 860}
            set_window_rect_phys(hwnd, b["x"], b["y"], b["w"], b["h"])
            self._is_maximized = False
            set_dwm_corner_preference(hwnd, rounded=True)
        return {"maximized": self._is_maximized}

    def win_unmaximize_for_drag(self):
        if not self._is_maximized:
            return False
        hwnd = self._find_window_hwnd()
        if not hwnd:
            return False
        b = self._restore_bounds or {"x": 120, "y": 80, "w": 1300, "h": 860}
        set_window_rect_phys(hwnd, b["x"], b["y"], b["w"], b["h"])
        self._is_maximized = False
        set_dwm_corner_preference(hwnd, rounded=True)
        return True

    def win_snap(self, side):
        """Acopla la ventana en el área útil del monitor sin tapar la barra de tareas."""
        hwnd = self._find_window_hwnd()
        if not hwnd:
            return {"ok": False, "maximized": self._is_maximized}
        s = str(side or "").strip().lower()
        if s == "max":
            if not self._is_maximized:
                return self.win_toggle_maximize()
            return {"ok": True, "maximized": True}
        if s == "restore":
            if self._is_maximized:
                return self.win_toggle_maximize()
            return {"ok": True, "maximized": False}

        if not self._is_maximized:
            cur = get_window_rect_and_scale(hwnd)
            if cur["w"] > 200 and cur["h"] > 200:
                self._restore_bounds = cur

        wx, wy, ww, wh = get_monitor_work_area(hwnd)
        cur = get_window_rect_and_scale(hwnd)
        scale = float(cur.get("scale") or 1.0)
        if s == "left":
            nx, ny, nw, nh = wx, wy, max(540, ww // 2), wh
        elif s == "right":
            half = ww // 2
            nx, ny, nw, nh = wx + half, wy, max(540, ww - half), wh
        elif s == "top":
            nx, ny, nw, nh = wx, wy, ww, max(420, wh // 2)
        elif s == "bottom":
            half_h = wh // 2
            nx, ny, nw, nh = wx, wy + half_h, ww, max(420, wh - half_h)
        elif s == "center":
            cw = min(ww, int(1300 * scale))
            ch = min(wh, int(860 * scale))
            nx, ny, nw, nh = wx + (ww - cw) // 2, wy + (wh - ch) // 2, cw, ch
        else:
            return {"ok": False, "maximized": self._is_maximized}

        set_window_rect_phys(hwnd, nx, ny, nw, nh)
        self._is_maximized = False
        set_dwm_corner_preference(hwnd, rounded=True)
        return {"ok": True, "maximized": False}

    def _invoke_ui(self, fn):
        """Ejecuta una acción WinForms en el hilo STA de interfaz sin bloquear el hilo llamador."""
        win = self._window
        native = getattr(win, "native", None) if win else None
        if native is not None and sys.platform == "win32":
            try:
                import System
                if getattr(native, "InvokeRequired", False):
                    native.BeginInvoke(System.Action(fn))
                    return True
            except Exception:
                pass
        try:
            fn()
            return True
        except Exception:
            return False

    def _push_quickbar_js(self, enabled):
        """Sincroniza el modo Quick Bar hacia WebView2 inmediatamente sin esperar al ciclo de polling."""
        win = self._window
        if not win:
            return
        flag = "true" if enabled else "false"

        def _push():
            try:
                win.evaluate_js(f"window._onNativeQuickbar && window._onNativeQuickbar({flag})")
            except Exception:
                pass

        threading.Thread(target=_push, daemon=True).start()

    def win_set_quickbar_mode(self, enabled):
        """Alterna entre la barra flotante compacta estilo Raycast y la ventana completa sin bloquear WinForms."""
        with self._qb_lock:
            hwnd = self._find_window_hwnd()
            want = bool(enabled)
            if want:
                if hwnd and not self._quickbar_mode:
                    cur = get_window_rect_and_scale(hwnd)
                    if cur["w"] > 760 and cur["h"] > 500 and not self._is_maximized:
                        self._normal_bounds = cur
                wx, wy, ww, wh = get_monitor_work_area(hwnd)
                scale = float((get_window_rect_and_scale(hwnd) or {}).get("scale") or 1.0)
                qw = min(ww - 32, int(680 * scale))
                qh = min(wh - 32, int(450 * scale))
                qx = wx + (ww - qw) // 2
                qy = wy + max(24, int(wh * 0.14))
                self._quickbar_mode = True
                self._is_maximized = False
                self._in_tray = False
                self._push_quickbar_js(True)

                def _enter_qb():
                    try:
                        win = self._window
                        native = getattr(win, "native", None) if win else None
                        if native is not None:
                            import System.Drawing
                            import System.Windows.Forms as WinForms
                            native.MinimumSize = System.Drawing.Size(540, 320)
                            if native.WindowState != WinForms.FormWindowState.Normal:
                                native.WindowState = WinForms.FormWindowState.Normal
                            native.TopMost = True
                            native.Bounds = System.Drawing.Rectangle(int(qx), int(qy), int(qw), int(qh))
                            if not native.Visible:
                                native.Show()
                            native.Activate()
                            native.BringToFront()
                        elif win:
                            win.show()
                        h = self._find_window_hwnd() or hwnd
                        if h and sys.platform == "win32":
                            import ctypes
                            user32 = ctypes.windll.user32
                            if user32.IsIconic(h):
                                user32.ShowWindow(h, 9)
                            set_window_rect_phys(h, qx, qy, qw, qh)
                            set_window_topmost(h, True)
                            set_dwm_corner_preference(h, rounded=True)
                            self._apply_native_window_chrome()
                            user32.SetForegroundWindow(h)
                    except Exception:
                        pass

                self._invoke_ui(_enter_qb)
            else:
                self._quickbar_mode = False
                self._in_tray = False
                self._push_quickbar_js(False)
                wx, wy, ww, wh = get_monitor_work_area(hwnd)
                scale = float((get_window_rect_and_scale(hwnd) or {}).get("scale") or 1.0)
                b = self._normal_bounds or {
                    "x": wx + max(0, (ww - int(1300 * scale)) // 2),
                    "y": wy + max(0, (wh - int(860 * scale)) // 2),
                    "w": min(ww, int(1300 * scale)),
                    "h": min(wh, int(860 * scale)),
                }

                def _exit_qb():
                    try:
                        win = self._window
                        native = getattr(win, "native", None) if win else None
                        if native is not None:
                            import System.Drawing
                            import System.Windows.Forms as WinForms
                            native.TopMost = False
                            native.MinimumSize = System.Drawing.Size(1060, 720)
                            if native.WindowState != WinForms.FormWindowState.Normal:
                                native.WindowState = WinForms.FormWindowState.Normal
                            native.Bounds = System.Drawing.Rectangle(int(b["x"]), int(b["y"]), int(b["w"]), int(b["h"]))
                            if not native.Visible:
                                native.Show()
                            native.Activate()
                        elif win:
                            win.show()
                        h = self._find_window_hwnd() or hwnd
                        if h and sys.platform == "win32":
                            set_window_topmost(h, False)
                            set_window_rect_phys(h, b["x"], b["y"], b["w"], b["h"])
                            set_dwm_corner_preference(h, rounded=True)
                            self._apply_native_window_chrome()
                    except Exception:
                        pass

                self._invoke_ui(_exit_qb)
            return {"quickbar_mode": bool(self._quickbar_mode), "maximized": bool(self._is_maximized)}

    def win_hide_quickbar(self):
        """Oculta la Quick Bar a la bandeja (o restaura si la bandeja no está disponible)."""
        if self._quickbar_mode and self._close_to_tray and HAS_TRAY and self._tray_icon is not None:
            self._quickbar_mode = False
            self._push_quickbar_js(False)

            def _drop_topmost():
                try:
                    native = getattr(self._window, "native", None) if self._window else None
                    if native is not None:
                        native.TopMost = False
                except Exception:
                    pass

            self._invoke_ui(_drop_topmost)
            self._hide_to_tray(silent=True)
            return True
        return self.win_set_quickbar_mode(False)

    def set_hotkey_mode(self, mode):
        self._hotkey_mode = "quickbar" if mode == "quickbar" else "window"
        self._save_prefs()
        return self._hotkey_mode

    def set_language(self, lang):
        self._lang = normalize_lang(lang, self._lang)
        self._save_prefs()
        self._refresh_tray_menu()
        self._update_tray_title()
        return self._lang

    def set_density(self, density):
        self._density = "compact" if density == "compact" else "comfortable"
        self._save_prefs()
        return self._density

    def set_close_to_tray(self, enabled):
        self._close_to_tray = bool(enabled)
        self._save_prefs()
        return self._close_to_tray

    def minimize_window(self):
        """Minimiza respetando el ajuste de bandeja."""
        if self._window is None:
            return False
        if self._close_to_tray and HAS_TRAY and self._tray_icon is not None:
            self._hide_to_tray()
        else:
            try:
                self._window.minimize()
            except Exception:
                pass
        return True

    def toggle_pin_model(self, model_id):
        mid = str(model_id or "").strip()
        if not mid:
            return False
        with self._lock:
            if mid in self._pinned_models:
                if len(self._pinned_models) > 1:
                    self._pinned_models.remove(mid)
            else:
                if len(self._pinned_models) >= 7:
                    self._pinned_models.pop(0)
                self._pinned_models.append(mid)
        self._save_prefs()
        self._refresh_tray_menu()
        return True

    def set_global_model(self, model_id):
        if model_id:
            self._persist_model(str(model_id))
            self._append_log(f"Modelo Hub cambiado a [{model_id}].", "cmd")
            self._update_tray_title()
            self._refresh_tray_menu()
        return True

    # ---------------- CATÁLOGO DE APPS NATIVAS ----------------
    def toggle_catalog_app(self, app_id, enabled):
        ok = self._registry.set_app_active(app_id, bool(enabled))
        if ok:
            app = self._registry.get_app(app_id)
            name = app["name"] if app else app_id
            self._append_log(
                f"{'Activada' if enabled else 'Ocultada'} en el Hub: {name}.",
                "success" if enabled else "muted",
            )
            self._rebuild_update_items()
            self._refresh_app_states_sync()
        return ok

    def set_tour_completed(self, done=True):
        self._tour_completed = bool(done)
        self._save_prefs()
        return True

    def test_model(self, model_id=None):
        target = str(model_id or self._current_model or "gpt-6-luna").strip()
        with self._lock:
            self._model_test_result = {"testing": True, "model": target}

        def _worker():
            res = test_model_live(target)
            with self._lock:
                self._model_test_result = {"testing": False, **res}
                if res.get("ok"):
                    self._model_latencies[target] = int(res.get("latency_ms") or 0)
            if res["ok"]:
                self._append_log(f"✓ Test [{target}]: OK en {res['latency_ms']}ms ({res['preview']})", "success")
            else:
                self._append_log(f"✗ Test [{target}] falló: {res['error']}", "error")

        threading.Thread(target=_worker, daemon=True).start()
        return True

    def benchmark_models(self, model_ids=None):
        """Mide latencia y disponibilidad real en paralelo de los modelos favoritos."""
        targets = []
        if isinstance(model_ids, (list, tuple)) and model_ids:
            raw_list = model_ids
        else:
            raw_list = [self._current_model] + list(self._pinned_models)
        for mid in raw_list:
            m = str(mid or "").strip()
            if m and m not in targets:
                targets.append(m)
        targets = targets[:6]
        if not targets:
            return False

        with self._lock:
            if self._benchmark_running:
                return False
            self._benchmark_running = True
            for m in targets:
                self._model_benchmarks[m] = {"model": m, "status": "testing", "latency_ms": 0, "ok": False, "error": ""}

        def _worker():
            ts = time.strftime("%H:%M:%S")
            self._append_log(f"▶ Midiendo velocidad real de {len(targets)} modelos favoritos...", "cmd")
            try:
                def _run_one(mid):
                    res = test_model_live(mid)
                    ms = int(res.get("latency_ms") or 0)
                    if res.get("ok"):
                        st = "fast" if ms <= 1500 else ("ok" if ms <= 4000 else "slow")
                        entry = {"model": mid, "ok": True, "status": st, "latency_ms": ms, "error": "", "checked_at": ts}
                    else:
                        entry = {"model": mid, "ok": False, "status": "error", "latency_ms": 0, "error": str(res.get("error") or "Error")[:120], "checked_at": ts}
                    with self._lock:
                        self._model_benchmarks[mid] = entry
                        if res.get("ok"):
                            self._model_latencies[mid] = ms
                    return entry

                with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
                    results = list(pool.map(_run_one, targets))
                ok_cnt = sum(1 for r in results if r.get("ok"))
                self._append_log(f"✓ Benchmark completado ({ok_cnt}/{len(results)} OK).", "success" if ok_cnt else "error")
            finally:
                with self._lock:
                    self._benchmark_running = False
                self._refresh_tray_menu()

        threading.Thread(target=_worker, daemon=True).start()
        return True

    def get_resilience_config(self):
        return {**self._resilience_cfg, "patch_installed": self._is_resilience_patch_installed()}

    def set_resilience_config(self, cfg):
        if not isinstance(cfg, dict):
            return {"ok": False, "error": "Invalid config"}
        chain = []
        for item in cfg.get("fallback_chain") or []:
            m = str(item or "").strip()
            if m and m not in chain:
                chain.append(m)
        if not chain:
            chain = list(self._default_resilience_config()["fallback_chain"])
        updated = {
            "sanitize_reasoning_on_error": bool(cfg.get("sanitize_reasoning_on_error", True)),
            "failover_enabled": bool(cfg.get("failover_enabled", True)),
            "fallback_chain": chain[:4],
        }
        try:
            self._save_resilience_config(updated)
            self._resilience_cfg = updated
            self._append_log(
                f"✓ Resiliencia Proxy guardada (Sanitizar={updated['sanitize_reasoning_on_error']}, Failover={updated['failover_enabled']} -> {', '.join(updated['fallback_chain'])})",
                "success",
            )
            return {"ok": True, "resilience": {**updated, "patch_installed": self._is_resilience_patch_installed()}}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    # ---------------- INSPECTOR DE CONFIGURACIÓN EN VIVO ----------------
    def inspect_app_config(self, app_id):
        app = self._registry.get_app(app_id)
        if not app:
            return {"ok": False, "error": "app_not_found"}
        try:
            files = inspect_app_files(app, BASE_DIR)
            return {"ok": True, "app_id": app_id, "app_name": app["name"], "files": files}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def restore_app_backup_latest(self, app_id):
        app = self._registry.get_app(app_id)
        if not app:
            return {"ok": False, "error": "app_not_found"}
        restored, errors = restore_latest_app_backup(app, BASE_DIR)
        if restored:
            self._append_log(f"✓ {app['name']}: restaurado {', '.join(restored)} desde la última copia.", "success")
        for err in errors:
            self._append_log(f"✗ Error restaurando {app['name']}: {err}", "error")
        self._refresh_app_states_sync()
        return {"ok": bool(restored) and not errors, "restored": restored, "errors": errors, "none": not restored and not errors}

    # ---------------- INSTALACIÓN OFICIAL 1 CLIC DESDE EL CATÁLOGO ----------------
    def install_catalog_app(self, app_id):
        app = self._registry.get_app(app_id)
        spec = (app or {}).get("install")
        if not app or not spec or is_app_installed(app):
            return False
        if spec.get("kind") == "web":
            webbrowser.open(spec["url"])
            self._append_log(f"Abriendo la página oficial de {app['name']}: {spec['url']}", "info")
            return True

        def _job():
            ok = self._install_app_sync(app, spec)
            if ok:
                refresh_windows_path(force=True)
                self._local_versions = detect_local_versions()
                self._registry.set_app_active(app_id, True)
                self._rebuild_update_items()
                self._refresh_app_states_sync()
                if is_app_installed(app):
                    self._append_log(f"→ Configurando {app['name']} con {self._current_model}...", "cmd")
                    sync_app_now(app, self._current_model, BASE_DIR, self._registry, self._append_log)
            return ok

        self._run_fn_bg(
            f"Instalando {app['name']}",
            _job,
            on_done=lambda ok: (self._refresh_backups_sync(), self._refresh_app_states_sync(), self.check_updates(full=False)),
        )
        return True

    def _install_app_sync(self, app, spec):
        kind = spec.get("kind")
        name = app["name"]
        refresh_windows_path(force=True)
        if kind == "npm":
            if not shutil.which("npm"):
                self._append_log("✗ Se necesita Node.js/npm. Instálalo desde el Asistente inicial.", "error")
                return False
            return self._run_shell_cmd_sync(f"npm install -g {spec['pkg']}@latest")
        if kind == "winget":
            if shutil.which("winget"):
                return self._run_shell_cmd_sync(
                    f"winget install -e --id {spec['id']} --accept-source-agreements --accept-package-agreements --disable-interactivity"
                )
            if spec.get("fallback_url"):
                webbrowser.open(spec["fallback_url"])
                self._append_log(f"winget no disponible: abriendo descarga oficial de {name}.", "info")
            return False
        if kind == "python_tool":
            pkg = spec["pkg"]
            if shutil.which("uv"):
                return self._run_shell_cmd_sync(f"uv tool install {pkg}")
            if shutil.which("pipx"):
                return self._run_shell_cmd_sync(f"pipx install {pkg}")
            if shutil.which("pip"):
                return self._run_shell_cmd_sync(f"pip install -U {pkg}")
            self._append_log("✗ Se necesita uv, pipx o pip (Python) para instalar esta herramienta.", "error")
            return False
        if kind in ("feed_exe", "vscode"):
            if kind == "feed_exe":
                _, yml, _ = http_get_text(spec["feed"], timeout=8.0, bypass_proxy=False)
                url = _extract_x64_exe_url(yml, base_url=spec.get("base", ""))
            else:
                _, data, _ = http_get_json(spec["api"], timeout=8.0, bypass_proxy=False)
                url = str(data.get("url", "")).strip()
            if not url.lower().startswith("https://"):
                self._append_log(f"✗ No se obtuvo una URL de instalador oficial válida para {name}.", "error")
                return False
            return self._install_downloaded_exe_sync({"id": app["id"], "name": name}, url)
        return False

    # ---------------- AJUSTES ----------------
    def update_settings(self, raw):
        d = raw or {}
        if d.get("lang") in SUPPORTED_LANGS:
            self.set_language(d["lang"])
        if "theme" in d:
            self.set_theme(d["theme"])
        if "accent" in d:
            self.set_accent(d["accent"])
        if d.get("density") in ("comfortable", "compact"):
            self.set_density(d["density"])
        if "close_to_tray" in d:
            self.set_close_to_tray(d["close_to_tray"])
        if d.get("hotkey_mode") in ("quickbar", "window"):
            self.set_hotkey_mode(d["hotkey_mode"])
        return {
            "lang": self._lang,
            "theme": self._theme,
            "accent": self._accent,
            "density": self._density,
            "close_to_tray": self._close_to_tray,
            "hotkey_mode": self._hotkey_mode,
        }

    # ---------------- PERFILES MULTI-MODELO Y BACKUPS ----------------
    def apply_profile(self, profile_id):
        prof = self._registry.get_profile(profile_id)
        if not prof:
            return False
        default_m = prof.get("default_model") or self._current_model
        self._persist_model(default_m)
        per_app = prof.get("models") or {}

        def _job():
            apps = self._registry.get_active_apps()
            ok_all = True
            for app in apps:
                m = per_app.get(app["id"], default_m)
                self._append_log(f"→ Perfil '{prof['name']}' · {app['name']} -> {m}", "cmd")
                if not sync_app_now(app, m, BASE_DIR, self._registry, self._append_log):
                    ok_all = False
            return ok_all

        self._run_fn_bg(
            f"Aplicando perfil '{prof['name']}'",
            _job,
            on_done=lambda ok: (
                self._check_proxy_sync(),
                self._check_auth_sync(allow_cli=False),
                self._refresh_backups_sync(),
                self._refresh_app_states_sync(),
            ),
        )
        return True

    def save_current_profile(self, name):
        try:
            models_map = {}
            for st in self._app_states:
                if st.get("real_model"):
                    models_map[st["id"]] = st["real_model"]
            prof = self._registry.save_profile(name, self._current_model, models_map)
            self._append_log(f"Perfil '{prof['name']}' guardado.", "success")
            self._refresh_tray_menu()
            return {"ok": True, "profile": prof}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def delete_profile(self, profile_id):
        ok = self._registry.delete_profile(profile_id)
        if ok:
            self._refresh_tray_menu()
        return ok

    def _refresh_backups_sync(self):
        bks = list_backups()
        with self._lock:
            self._backups_cache = bks

    def restore_backup(self, backup_path):
        ok, msg = restore_backup(backup_path)
        self._append_log(msg if ok else f"Error restaurando backup: {msg}", "success" if ok else "error")
        self._refresh_app_states_sync()
        return {"ok": ok, "message": msg}

    # ---------------- GESTOR UNIFICADO DE SERVIDORES MCP ----------------
    def save_mcp_server(self, raw):
        res = self._mcp.save_server(raw or {})
        if res.get("ok"):
            self._append_log(f"Servidor MCP guardado: {res['server']['name']} ({res['server']['id']}).", "success")
        else:
            self._append_log(f"Error en servidor MCP: {res.get('error')}", "error")
        return res

    def delete_mcp_server(self, server_id):
        ok = self._mcp.delete_server(server_id)
        if ok:
            self._append_log(f"Servidor MCP eliminado del Hub: {server_id}.", "muted")
        return ok

    def toggle_mcp_server(self, server_id, enabled):
        return self._mcp.toggle_server(server_id, bool(enabled))

    def import_mcps_from_pc(self):
        res = self._mcp.import_from_apps()
        cnt = res.get("count", 0)
        self._append_log(
            f"✓ Importados {cnt} servidor(es) MCP desde configuraciones locales." if cnt else "No se encontraron servidores MCP nuevos en las apps locales.",
            "success" if cnt else "muted",
        )
        return res

    def sync_mcps(self, target_ids=None):
        def _job():
            res = self._mcp.sync_to_apps(target_ids=target_ids)
            upd = ", ".join(res.get("updated", []))
            if upd:
                self._append_log(f"✓ MCPs sincronizados en: {upd}", "success")
            for err in res.get("errors", []):
                self._append_log(f"✗ Error MCP {err}", "error")
            return res.get("ok", False)

        self._run_fn_bg(
            "Sincronizando servidores MCP",
            _job,
            on_done=lambda ok: self._refresh_backups_sync(),
        )
        return True

    # ---------------- ONBOARDING 1-CLIC PARA NUEVOS USUARIOS ----------------
    def _compute_onboarding_sync(self):
        roaming = os.environ.get("APPDATA", os.path.expanduser(r"~\AppData\Roaming"))
        home = os.path.expanduser("~")
        node_exe = shutil.which("node")

        cli_pkg = os.path.join(roaming, "npm", "node_modules", "@codemieai", "code", "package.json")
        cli_exe = shutil.which("codemie")
        cli_ok = bool(cli_exe or os.path.exists(cli_pkg))
        cli_v = self._local_versions.get("codemie_cli", "")
        if not cli_v and os.path.exists(cli_pkg):
            try:
                with open(cli_pkg, "r", encoding="utf-8") as f:
                    cli_v = str(json.load(f).get("version", "")).strip()
            except Exception:
                pass

        cred_dir = os.path.join(home, ".codemie", "credentials")
        has_sso_files = False
        if os.path.isdir(cred_dir):
            try:
                has_sso_files = any(fn.startswith("sso-") and fn.endswith(".enc") for fn in os.listdir(cred_dir))
            except Exception:
                pass
        sso_ok = (self._auth_status == "ok") or (self._proxy_running and has_sso_files)

        proxy_dir = os.path.join(roaming, "npm", "node_modules", "@codemieai", "code", "dist", "providers", "plugins", "sso", "proxy")
        sso_proxy_js = os.path.join(proxy_dir, "sso.proxy.js")
        norm_js = os.path.join(proxy_dir, "plugins", "claude-request-normalizer.plugin.js")
        ok_ka = False
        ok_cl = False
        if os.path.exists(sso_proxy_js):
            try:
                with open(sso_proxy_js, "r", encoding="utf-8", errors="replace") as f:
                    ok_ka = "CodeMie Hub Keep-Alive Stability Patch" in f.read()
            except Exception:
                pass
        if os.path.exists(norm_js):
            try:
                with open(norm_js, "r", encoding="utf-8", errors="replace") as f:
                    ok_cl = "CodeMie Hub Dynamic Mapping" in f.read()
            except Exception:
                pass
        patches_and_proxy_ok = bool(self._proxy_running and ok_ka and ok_cl)

        all_apps = self._registry.get_all_apps()
        detected = [a for a in all_apps if is_app_installed(a)]
        active_apps = self._registry.get_active_apps()
        synced_cnt = sum(1 for a in active_apps if read_app_configured_model(a, BASE_DIR))
        apps_ok = len(active_apps) > 0 and synced_cnt == len(active_apps)

        steps = [
            {
                "id": "node",
                "title": "1. Instalar Node.js LTS",
                "ok": bool(node_exe),
                "detail": node_exe or "Necesario para ejecutar el proxy CodeMie y scripts de configuración.",
                "action_label": "Instalar Node.js" if shutil.which("winget") else "Descargar Node.js",
                "action": "onboarding_install_node",
            },
            {
                "id": "codemie_cli",
                "title": "2. Instalar CodeMie CLI (@codemieai/code)",
                "ok": cli_ok,
                "detail": f"Instalado (v{cli_v or '?'})" if cli_ok else "Instala el cliente y servidor proxy local de CodeMie vía npm.",
                "action_label": "Instalar CLI",
                "action": "onboarding_install_cli",
            },
            {
                "id": "sso",
                "title": "3. Iniciar sesión corporativa (SSO)",
                "ok": sso_ok,
                "detail": self._auth_info if sso_ok else "Autentícate una vez con tu cuenta CodeMie ('codemie setup').",
                "action_label": "Iniciar sesión SSO",
                "action": "run_reauth",
            },
            {
                "id": "proxy_patches",
                "title": "4. Parches e inicio del Proxy :4001",
                "ok": patches_and_proxy_ok,
                "detail": f"Activo y parcheado ({self._proxy_model_count} modelos)" if patches_and_proxy_ok else "Aplica Keep-Alive 120s, mapeo Claude y arranca el proxy.",
                "action_label": "Aplicar parches y Proxy",
                "action": "onboarding_apply_patches_and_proxy",
            },
            {
                "id": "apps_sync",
                "title": "5. Detectar y sincronizar tus aplicaciones",
                "ok": apps_ok,
                "detail": f"{len(detected)} apps detectadas en el PC · {synced_cnt}/{len(active_apps)} sincronizadas.",
                "action_label": "Activar y Sincronizar",
                "action": "onboarding_activate_detected_and_sync",
            },
        ]
        needs_attn = any(not s["ok"] for s in steps[:4])
        params = {
            "node": {"path": node_exe or "", "winget": bool(shutil.which("winget"))},
            "codemie_cli": {"ver": cli_v or "?"},
            "sso": {"info": self._auth_info},
            "proxy_patches": {"cnt": self._proxy_model_count},
            "apps_sync": {"detected": len(detected), "synced": synced_cnt, "total": len(active_apps)},
        }
        for s in steps:
            s["p"] = params.get(s["id"], {})
        with self._lock:
            self._onboarding_steps = steps
            self._onboarding_needs_attention = needs_attn
        return steps

    def refresh_onboarding(self):
        refresh_windows_path(force=True)
        self._local_versions = detect_local_versions()
        self._check_proxy_sync()
        self._check_auth_sync(allow_cli=False)
        self._refresh_app_states_sync()
        return self._compute_onboarding_sync()

    def dismiss_onboarding(self):
        self._onboarding_force_open = False
        return True

    def onboarding_install_node(self):
        if shutil.which("winget"):
            self._run_bg(
                "winget install -e --id OpenJS.NodeJS.LTS --accept-source-agreements --accept-package-agreements",
                "Instalando Node.js LTS (winget)",
                on_done=lambda ok: self.refresh_onboarding(),
            )
            return True
        webbrowser.open("https://nodejs.org/en/download")
        self._append_log("Abriendo descarga oficial de Node.js LTS...", "info")
        return True

    def onboarding_install_cli(self):
        self._run_bg(
            "npm install -g @codemieai/code@latest",
            "Instalando @codemieai/code",
            on_done=lambda ok: (self.refresh_onboarding(), self._rebuild_update_items()),
        )
        return True

    def onboarding_apply_patches_and_proxy(self):
        def _job():
            p_ok = self._apply_all_cli_patches_sync()
            r_ok = self._restart_proxy_safe()
            return bool(p_ok and r_ok)

        self._run_fn_bg(
            "Aplicando parches e iniciando Proxy 4001",
            _job,
            on_done=lambda ok: (self.refresh_onboarding(), self.run_diagnostics()),
        )
        return True

    def onboarding_activate_detected_and_sync(self):
        all_apps = self._registry.get_all_apps()
        activated = 0
        for app in all_apps:
            if is_app_installed(app) and app["id"] not in self._registry.get_active_ids():
                if self._registry.set_app_active(app["id"], True):
                    activated += 1
        if activated:
            self._append_log(f"✓ Activadas {activated} aplicaciones detectadas en tu equipo.", "success")
            self._rebuild_update_items()
        self.sync_all()
        threading.Timer(2.0, self.refresh_onboarding).start()
        return True

    # ---------------- INSTRUCCIONES GLOBALES, SKILLS Y EXPORTACIÓN ----------------
    def save_global_instructions(self, text):
        try:
            self._instructions.save_text(text)
            self._append_log("Instrucciones globales guardadas en global_instructions.md.", "success")
            return {"ok": True, "instructions_state": self._instructions.get_state()}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def import_global_instructions(self, target_id):
        res = self._instructions.import_from_target(target_id)
        if res.get("ok"):
            self._append_log(f"✓ Instrucciones importadas desde {res.get('source')}.", "success")
        else:
            self._append_log(f"No se pudieron importar instrucciones: {res.get('error')}", "error")
        res["instructions_state"] = self._instructions.get_state()
        return res

    def sync_global_instructions(self, target_ids=None, text=None):
        res = self._instructions.sync_to_targets(target_ids=target_ids, text=text)
        upd = ", ".join(res.get("updated", []))
        if upd:
            self._append_log(f"✓ Instrucciones globales sincronizadas en: {upd}", "success")
        for err in res.get("errors", []):
            self._append_log(f"✗ Error en reglas {err}", "error")
        self._refresh_backups_sync()
        res["instructions_state"] = self._instructions.get_state()
        return res

    def refresh_skills(self):
        data = self._skills.scan_skills()
        with self._lock:
            self._skills_cache = data
        return data

    def sync_skill(self, skill_id, target_ids):
        res = self._skills.sync_skill(skill_id, target_ids)
        if res.get("copied"):
            self._append_log(f"✓ Skill '{skill_id}' copiada a: {', '.join(res['copied'])}", "success")
        for err in res.get("errors", []):
            self._append_log(f"✗ Error copiando skill: {err}", "error")
        self.refresh_skills()
        res["skills_state"] = dict(self._skills_cache)
        return res

    def sync_all_skills(self, target_ids):
        res = self._skills.sync_all_skills(target_ids)
        self._append_log(f"✓ Sincronización masiva de skills completada ({res.get('count', 0)} copias).", "success")
        self.refresh_skills()
        res["skills_state"] = dict(self._skills_cache)
        return res

    def create_quick_skill(self, raw):
        d = raw or {}
        res = self._skills.create_quick_skill(
            d.get("skill_id", ""),
            d.get("name", ""),
            d.get("description", ""),
            d.get("instructions", ""),
            d.get("targets", []),
        )
        if res.get("ok"):
            self._append_log(f"✓ Skill '{res['skill_id']}' creada en: {', '.join(res.get('created', []))}", "success")
        else:
            self._append_log("✗ Error creando skill.", "error")
        self.refresh_skills()
        res["skills_state"] = dict(self._skills_cache)
        return res

    def set_global_hotkey(self, hotkey_str):
        val = str(hotkey_str or "off").strip().lower()
        if val not in ("ctrl+alt+m", "ctrl+alt+h", "ctrl+shift+m", "ctrl+alt+c", "off", ""):
            val = "off"
        self._global_hotkey = val or "off"
        self._save_prefs()
        self._stop_global_hotkey()
        ok = self._setup_global_hotkey()
        if self._global_hotkey == "off":
            self._append_log("Atajo global de Windows desactivado.", "muted")
        elif ok:
            self._append_log(f"✓ Atajo global registrado: {self._global_hotkey.upper()}", "success")
        else:
            self._append_log(f"⚠ No se pudo registrar {self._global_hotkey.upper()} (quizá lo usa otra app).", "error")
        return {"ok": True, "global_hotkey": self._global_hotkey, "hotkey_active": self._hotkey_active}

    # ---------------- PORTABILIDAD: TEAM BLUEPRINTS (EXPORTAR / IMPORTAR) ----------------
    def _sanitize_blueprint_str(self, val):
        if not isinstance(val, str):
            return val
        home = os.path.expanduser("~")
        if home and val:
            val = val.replace(home, "%USERPROFILE%").replace(home.replace("\\", "/"), "%USERPROFILE%")
        return redact_secrets(val)

    def _collect_shared_skills_for_blueprint(self):
        out = []
        shared_root = os.path.join(os.path.expanduser("~"), ".agents", "skills")
        if not os.path.isdir(shared_root):
            return out
        try:
            for entry in sorted(os.listdir(shared_root))[:20]:
                sdir = os.path.join(shared_root, entry)
                sfile = os.path.join(sdir, "SKILL.md")
                if os.path.isdir(sdir) and os.path.isfile(sfile):
                    try:
                        with open(sfile, "r", encoding="utf-8", errors="replace") as f:
                            raw = f.read(32768)
                        out.append({
                            "id": entry,
                            "name": entry,
                            "content": self._sanitize_blueprint_str(raw),
                        })
                    except Exception:
                        pass
        except Exception:
            pass
        return out

    def build_export_payload(self, include_mcp_env=False, blueprint_name=""):
        reg_data = self._registry.export_state()
        mcp_list = self._mcp.get_servers()
        if not include_mcp_env:
            for s in mcp_list:
                s["env"] = {k: "" for k in (s.get("env") or {}).keys()}
                s["headers"] = {k: "" for k in (s.get("headers") or {}).keys()}
                if s.get("command"):
                    s["command"] = self._sanitize_blueprint_str(s["command"])
                if isinstance(s.get("args"), list):
                    s["args"] = [self._sanitize_blueprint_str(a) for a in s["args"]]
        return {
            "schema": "codemie-ai-hub-config",
            "version": HUB_VERSION,
            "blueprint_name": str(blueprint_name or f"CodeMie Team Blueprint v{HUB_VERSION}").strip(),
            "exported_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "prefs": {
                "theme": self._theme,
                "accent": self._accent,
                "lang": self._lang,
                "density": self._density,
                "pinned_models": list(self._pinned_models),
                "current_model": self._current_model,
            },
            "resilience": dict(self._resilience_cfg),
            "global_instructions": self._sanitize_blueprint_str(self._instructions.get_text()),
            "shared_skills": self._collect_shared_skills_for_blueprint(),
            "registry": reg_data,
            "mcp_servers": mcp_list,
        }

    def export_hub_config(self, include_mcp_env=False, blueprint_name=""):
        try:
            payload = self.build_export_payload(include_mcp_env=bool(include_mcp_env), blueprint_name=blueprint_name)
            json_text = json.dumps(payload, indent=2, ensure_ascii=False)
            saved_path = ""
            if self._window is not None:
                save_dlg = getattr(getattr(webview, "FileDialog", None), "SAVE", getattr(webview, "SAVE_DIALOG", 30))
                res = self._window.create_file_dialog(
                    save_dlg,
                    save_filename=f"codemie-team-blueprint-v{HUB_VERSION}.json",
                    file_types=("JSON (*.json)", "Todos (*.*)"),
                )
                if res:
                    saved_path = res[0] if isinstance(res, (list, tuple)) else str(res)
                else:
                    return {"ok": False, "cancelled": True}
            if saved_path:
                with open(saved_path, "w", encoding="utf-8") as f:
                    f.write(json_text)
                self._append_log(f"✓ Team Blueprint exportado a: {saved_path}", "success")
            return {"ok": True, "path": saved_path, "json_text": json_text}
        except Exception as e:
            self._append_log(f"Error exportando Team Blueprint: {e}", "error")
            return {"ok": False, "error": str(e)}

    def preview_hub_config(self, raw_json=None):
        """Valida un Team Blueprint (.json) y devuelve su resumen antes de importarlo."""
        try:
            text = str(raw_json or "").strip()
            src_name = ""
            if not text:
                if self._window is None:
                    return {"ok": False, "error": "No se proporcionó JSON."}
                open_dlg = getattr(getattr(webview, "FileDialog", None), "OPEN", getattr(webview, "OPEN_DIALOG", 10))
                res = self._window.create_file_dialog(
                    open_dlg,
                    allow_multiple=False,
                    file_types=("JSON (*.json)", "Todos (*.*)"),
                )
                if not res:
                    return {"ok": False, "cancelled": True}
                src_path = res[0] if isinstance(res, (list, tuple)) else str(res)
                src_name = os.path.basename(src_path)
                with open(src_path, "r", encoding="utf-8") as f:
                    text = f.read()

            data = json.loads(text)
            if not isinstance(data, dict) or data.get("schema") != "codemie-ai-hub-config":
                return {"ok": False, "error": "Archivo no reconocido (falta schema 'codemie-ai-hub-config')."}

            prefs = data.get("prefs") or {}
            reg = data.get("registry") or {}
            mcps = data.get("mcp_servers") or []
            skills = data.get("shared_skills") or []
            rules_txt = str(data.get("global_instructions") or "").strip()
            res_cfg = data.get("resilience") if isinstance(data.get("resilience"), dict) else None
            return {
                "ok": True,
                "raw_json": text,
                "filename": src_name,
                "version": str(data.get("version") or "?"),
                "blueprint_name": str(data.get("blueprint_name") or src_name or "Team Blueprint"),
                "current_model": str(prefs.get("current_model") or ""),
                "apps_count": len(reg.get("active_apps") or []),
                "profiles_count": len(reg.get("profiles") or []),
                "mcp_count": len(mcps) if isinstance(mcps, list) else 0,
                "has_rules": bool(rules_txt),
                "skills_count": len(skills) if isinstance(skills, list) else 0,
                "has_resilience": bool(res_cfg),
            }
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def import_hub_config(self, raw_json=None, options=None):
        try:
            text = str(raw_json or "").strip()
            src_path = ""
            if not text:
                if self._window is None:
                    return {"ok": False, "error": "No se proporcionó JSON."}
                open_dlg = getattr(getattr(webview, "FileDialog", None), "OPEN", getattr(webview, "OPEN_DIALOG", 10))
                res = self._window.create_file_dialog(
                    open_dlg,
                    allow_multiple=False,
                    file_types=("JSON (*.json)", "Todos (*.*)"),
                )
                if not res:
                    return {"ok": False, "cancelled": True}
                src_path = res[0] if isinstance(res, (list, tuple)) else str(res)
                with open(src_path, "r", encoding="utf-8") as f:
                    text = f.read()

            data = json.loads(text)
            if not isinstance(data, dict) or data.get("schema") != "codemie-ai-hub-config":
                return {"ok": False, "error": "Archivo no reconocido (falta schema 'codemie-ai-hub-config')."}

            opts = options if isinstance(options, dict) else {}
            apply_models = opts.get("apply_models", True)
            apply_mcps = opts.get("apply_mcps", True)
            apply_rules = opts.get("apply_rules", True)
            apply_skills = opts.get("apply_skills", True)
            apply_res = opts.get("apply_resilience", True)

            prefs = data.get("prefs") or {}
            th = {"dark": "obsidian"}.get(prefs.get("theme"), prefs.get("theme"))
            if th in THEMES:
                self._theme = th
            if prefs.get("lang") in SUPPORTED_LANGS:
                self._lang = prefs["lang"]
            if prefs.get("density") in ("comfortable", "compact"):
                self._density = prefs["density"]
            if apply_models and isinstance(prefs.get("pinned_models"), list) and prefs["pinned_models"]:
                self._pinned_models = [str(m).strip() for m in prefs["pinned_models"] if str(m).strip()][:8]
            self._save_prefs()
            if apply_models and prefs.get("current_model"):
                self._persist_model(str(prefs["current_model"]).strip())

            if apply_models and isinstance(data.get("registry"), dict):
                self._registry.import_state(data["registry"])
            if apply_mcps and isinstance(data.get("mcp_servers"), list):
                self._mcp.replace_all_servers(data["mcp_servers"])
            if apply_res and isinstance(data.get("resilience"), dict):
                self.set_resilience_config(data["resilience"])
            if apply_rules and isinstance(data.get("global_instructions"), str) and data["global_instructions"].strip():
                self._instructions.save_text(data["global_instructions"])
            if apply_skills and isinstance(data.get("shared_skills"), list):
                shared_root = os.path.join(os.path.expanduser("~"), ".agents", "skills")
                os.makedirs(shared_root, exist_ok=True)
                for sk in data["shared_skills"][:20]:
                    if not isinstance(sk, dict):
                        continue
                    slug = re.sub(r"[^a-zA-Z0-9._-]+", "-", str(sk.get("id") or sk.get("name") or "").strip()).strip("-.")
                    body = str(sk.get("content") or "").strip()
                    if not slug or not body:
                        continue
                    sdir = os.path.join(shared_root, slug)
                    os.makedirs(sdir, exist_ok=True)
                    with open(os.path.join(sdir, "SKILL.md"), "w", encoding="utf-8") as sf:
                        sf.write(body + "\n")
                self._skills_cache = self._skills.scan_skills()

            self._rebuild_update_items()
            self._refresh_app_states_sync()
            self._apply_native_window_chrome()
            self._update_tray_title()
            self._refresh_tray_menu()
            if opts.get("sync_after"):
                self.sync_all()
            msg = f"Blueprint importado ({len(self._registry.get_active_apps())} apps, {len(self._mcp.get_servers())} MCPs)."
            self._append_log(f"✓ {msg}", "success")
            return {"ok": True, "path": src_path, "summary": msg}
        except Exception as e:
            self._append_log(f"Error importando configuración: {e}", "error")
            return {"ok": False, "error": str(e)}

    # ---------------- SINCRONIZACIÓN Y LANZAMIENTO DE APPS ----------------
    def sync_all(self):
        model = self._current_model
        apps = self._registry.get_active_apps()

        def _job():
            ok_all = True
            for app in apps:
                self._append_log(f"→ Sincronizando {app['name']} ({model})...", "cmd")
                if not sync_app_now(app, model, BASE_DIR, self._registry, self._append_log):
                    ok_all = False
            return ok_all

        self._run_fn_bg(
            f"Sincronizando {len(apps)} apps ({model})",
            _job,
            on_done=lambda ok: (
                self._check_proxy_sync(),
                self._check_auth_sync(allow_cli=False),
                self._refresh_backups_sync(),
                self._refresh_app_states_sync(),
            ),
        )
        return True

    def sync_app(self, app_id, model_override=None):
        app = self._registry.get_app(app_id)
        if not app:
            return False
        model = model_override or self._current_model
        self._run_fn_bg(
            f"Sincronizar {app['name']} ({model})",
            lambda: sync_app_now(app, model, BASE_DIR, self._registry, self._append_log),
            on_done=lambda ok: (self._refresh_backups_sync(), self._refresh_app_states_sync()),
        )
        return True

    def open_app(self, app_id):
        app = self._registry.get_app(app_id)
        if not app:
            return False
        threading.Thread(target=lambda: self._open_app_sync(app), daemon=True).start()
        return True

    def _build_launch_env(self, app):
        env = os.environ.copy()
        if getattr(sys, "frozen", False):
            bad_dirs = {
                os.path.normcase(os.path.normpath(d))
                for d in (getattr(sys, "_MEIPASS", ""), os.path.join(BASE_DIR, "_internal"))
                if d
            }
            if bad_dirs and "PATH" in env:
                kept = [
                    p for p in env["PATH"].split(os.pathsep)
                    if p and os.path.normcase(os.path.normpath(p)) not in bad_dirs
                ]
                env["PATH"] = os.pathsep.join(kept)
            env.pop("_MEIPASS2", None)
            env.pop("PYTHONHOME", None)
        model = read_app_configured_model(app, BASE_DIR) or self._current_model
        env["CODEMIE_MODEL"] = model
        env["OPENAI_BASE_URL"] = "http://127.0.0.1:4001/v1"
        env["OPENAI_API_BASE"] = "http://127.0.0.1:4001/v1"
        env["OPENAI_API_KEY"] = "codemie-proxy"
        env["ANTHROPIC_BASE_URL"] = "http://127.0.0.1:4001"
        env["ANTHROPIC_API_KEY"] = "codemie-proxy"
        return env

    def _open_app_sync(self, app):
        try:
            env = self._build_launch_env(app)
            exe_p = resolve_app_desktop_exe(app)
            if "desktop_uri" in app:
                self._append_log(f"Abriendo {app['name']}...", "success")
                os.startfile(app["desktop_uri"])
            elif exe_p:
                self._append_log(f"Abriendo {app['name']}...", "success")
                subprocess.Popen([exe_p], cwd=os.path.dirname(exe_p) or BASE_DIR, env=env)
            elif app.get("shortcut") and os.path.exists(os.path.expandvars(app["shortcut"])):
                self._append_log(f"Abriendo {app['name']}...", "success")
                os.startfile(os.path.expandvars(app["shortcut"]))
            elif app.get("launch_cmd"):
                lcmd = os.path.expandvars(app["launch_cmd"])
                self._append_log(f"Abriendo {app['name']} ({lcmd})...", "success")
                if os.path.exists(lcmd):
                    subprocess.Popen([lcmd], env=env)
                else:
                    subprocess.Popen(
                        ["cmd.exe", "/k", lcmd],
                        env=env,
                        creationflags=subprocess.CREATE_NEW_CONSOLE if sys.platform == "win32" else 0,
                    )
            elif app.get("cli_cmd"):
                cli = app["cli_cmd"]
                resolved = shutil.which(cli)
                if not resolved:
                    self._append_log(f"No se encontró el comando '{cli}' en PATH.", "error")
                    return
                self._append_log(f"Abriendo terminal para {app['name']} ({cli})...", "success")
                subprocess.Popen(
                    ["cmd.exe", "/k", cli],
                    env=env,
                    creationflags=subprocess.CREATE_NEW_CONSOLE if sys.platform == "win32" else 0,
                )
            elif app.get("open_bat") and os.path.exists(os.path.join(BASE_DIR, app["open_bat"])):
                self._append_log(f"Abriendo {app['name']} ({app['open_bat']})...", "success")
                subprocess.Popen(f'call "{app["open_bat"]}"', shell=True, cwd=BASE_DIR, env=env, **silent_subproc_kwargs())
            else:
                self._append_log(f"No se encontró lanzador para {app['name']}.", "error")
                return
            time.sleep(1.2)
            self._refresh_app_states_sync()
        except Exception as e:
            self._append_log(f"Error al abrir {app['name']}: {e}", "error")

    def open_app_config(self, app_id):
        app = self._registry.get_app(app_id)
        if not app:
            return False
        target = resolve_app_config_dir(app)
        if target:
            os.makedirs(target, exist_ok=True)
            try:
                os.startfile(target)
                self._append_log(f"Carpeta abierta: {target}", "muted")
                return True
            except Exception as e:
                self._append_log(f"No se pudo abrir {target}: {e}", "error")
        return False

    def restart_app(self, app_id):
        app = self._registry.get_app(app_id)
        if not app:
            return False

        def _worker():
            self._append_log(f"Reiniciando {app['name']}...", "cmd")
            for p in app.get("process_names", []):
                try:
                    subprocess.run(["taskkill", "/F", "/IM", p], capture_output=True, timeout=6, **silent_subproc_kwargs())
                except Exception:
                    pass
            time.sleep(1.0)
            self._open_app_sync(app)

        threading.Thread(target=_worker, daemon=True).start()
        return True

    def toggle_proxy(self):
        label = "Reiniciando Proxy 4001" if self._proxy_running else "Iniciando Proxy 4001"
        self._run_fn_bg(
            label,
            self._restart_proxy_safe,
            on_done=lambda ok: (self._check_proxy_sync(), self._check_auth_sync(allow_cli=False), self._refresh_app_states_sync()),
        )
        return True

    def _has_existing_codemie_profile(self):
        cfg_path = os.path.join(os.path.expanduser("~"), ".codemie", "codemie-cli.config.json")
        if not os.path.exists(cfg_path):
            return False
        try:
            with open(cfg_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            profs = data.get("profiles") or {}
            return isinstance(profs, dict) and len(profs) > 0
        except Exception:
            return False

    def run_reauth(self):
        refresh_windows_path(force=True)
        has_profile = self._has_existing_codemie_profile()
        has_cli = bool(shutil.which("codemie"))
        reauth_bat = os.path.join(BASE_DIR, "Reautenticar-SSO.bat")

        if has_profile and has_cli:
            def _fast_login():
                self._append_log("Iniciando renovación rápida de SSO ('codemie profile login')...", "cmd")
                ok = self._run_shell_cmd_sync("codemie profile login")
                if ok:
                    time.sleep(1.0)
                    self._check_proxy_sync(lightweight=False)
                    if not self._proxy_running:
                        self._restart_proxy_safe()
                        self._check_proxy_sync(lightweight=False)
                    self._check_auth_sync(allow_cli=True)
                    if self._auth_status == "ok":
                        self._append_log("✓ Sesión SSO renovada sin reiniciar tus aplicaciones.", "success")
                        return True
                if os.path.exists(reauth_bat):
                    self._append_log("Abriendo asistente interactivo 'codemie setup' como respaldo...", "cmd")
                    subprocess.run(f'cmd.exe /c start /wait "" "{reauth_bat}"', shell=True, cwd=BASE_DIR)
                    self._show_window()
                    self._check_proxy_sync(lightweight=False)
                    self._check_auth_sync(allow_cli=True)
                    return self._auth_status == "ok"
                return False

            self._run_fn_bg(
                "Renovando sesión SSO",
                _fast_login,
                on_done=lambda ok: (self._refresh_app_states_sync(), self._compute_onboarding_sync()),
            )
            return True

        if not os.path.exists(reauth_bat):
            self._append_log(f"No se encontró {reauth_bat}", "error")
            return False

        def _worker():
            self._append_log("Iniciando asistente 'codemie setup'...", "cmd")
            subprocess.run(f'cmd.exe /c start /wait "" "{reauth_bat}"', shell=True, cwd=BASE_DIR)
            self._show_window()
            self._check_proxy_sync(lightweight=False)
            self._check_auth_sync(allow_cli=True)
            self._append_log("SSO completado. Sincronizando aplicaciones...", "success")
            self.sync_all()

        threading.Thread(target=_worker, daemon=True).start()
        return True

    def refresh_status(self):
        def _worker():
            refresh_windows_path(force=True)
            self._check_proxy_sync()
            self._check_auth_sync(allow_cli=True)
            self._refresh_backups_sync()
            self._refresh_app_states_sync()

        threading.Thread(target=_worker, daemon=True).start()
        return True

    def set_guardian(self, enabled):
        self._auto_reconnect = bool(enabled)
        self._append_log(
            "Guardián 24/7 ACTIVADO." if self._auto_reconnect else "Guardián 24/7 PAUSADO.",
            "success" if self._auto_reconnect else "muted",
        )
        return True

    def set_autostart(self, enabled):
        want_on = bool(enabled)
        self._configure_windows_startup(want_on)
        self._is_autostart_on = want_on
        self._append_log(
            "Inicio automático con Windows activado." if want_on else "Inicio automático con Windows desactivado.",
            "success" if want_on else "muted",
        )
        return True

    # ---------------- ACTUALIZACIONES ----------------
    def _set_update_item(self, item_id, **fields):
        with self._lock:
            for item in self._update_items:
                if item["id"] == item_id:
                    item.update(fields)
                    break

    def check_updates(self, full=False):
        if self._updates_checking:
            return True
        self._updates_checking = True
        run_full = bool(full)

        def _worker():
            try:
                refresh_windows_path()
                self._local_versions = detect_local_versions()
                self._last_ver_reconcile_ts = time.time()
                self._rebuild_update_items()

                active_apps = self._registry.get_active_apps()
                check_all_updates(active_apps, self._local_versions, full=run_full, on_update=self._set_update_item)

                hub_item = next((x for x in self._update_items if x["id"] == "codemie_hub"), None)
                if hub_item:
                    self._hub_release_url = hub_item.get("release_url") or HUB_RELEASES_URL
                    self._hub_installer_url = hub_item.get("download_url") or self._hub_release_url
                    if hub_item.get("status") == "update":
                        new_v = str(hub_item.get("latest_ver") or "").strip()
                        if new_v and new_v != self._hub_update_notified_ver:
                            self._hub_update_notified_ver = new_v
                            self._notify_user(
                                tray_text(self._lang, "hub_update_title"),
                                tray_text(self._lang, "hub_update_msg", v=new_v),
                            )

                self._last_updates_check_ts = time.time()
                self._last_updates_check_str = time.strftime("%H:%M:%S")
                self._refresh_app_states_sync()

                with self._lock:
                    avail = sum(1 for x in self._update_items if x.get("status") == "update")
                if avail > 0 and not self._update_notified and self._in_tray:
                    self._update_notified = True
                    self._notify_user(
                        tray_text(self._lang, "update_title"),
                        tray_text(self._lang, "update_msg", n=avail),
                    )
            finally:
                self._updates_checking = False

        threading.Thread(target=_worker, daemon=True).start()
        return True

    def dismiss_hub_update_banner(self, version=""):
        self._dismissed_hub_version = str(version or "").strip()
        self._save_prefs()
        return self._dismissed_hub_version

    def open_hub_release(self):
        webbrowser.open(self._hub_installer_url or self._hub_release_url or HUB_RELEASES_URL)
        return True

    def _run_shell_cmd_sync(self, cmd):
        """Ejecuta un comando shell de forma síncrona sin consola ni stdin bloqueante, volcando salida al log."""
        refresh_windows_path(force=True)
        env = os.environ.copy()
        env["CODEMIE_MODEL"] = self._current_model
        proc = subprocess.Popen(
            cmd,
            shell=True,
            cwd=BASE_DIR,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            **silent_subproc_kwargs(),
        )
        for line in proc.stdout:
            clean = line.rstrip()
            if clean:
                self._append_log(clean, "info")
        proc.wait()
        return proc.returncode == 0

    def _restart_proxy_safe(self):
        """Detiene el proxy 4001 de forma segura, espera liberación del puerto y lo arranca verificando /health."""
        refresh_windows_path(force=True)
        self._append_log("→ Deteniendo Proxy 4001 de forma segura...", "cmd")
        try:
            subprocess.run(
                "codemie proxy stop",
                shell=True,
                cwd=BASE_DIR,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=15,
                **silent_subproc_kwargs(),
            )
        except Exception as e:
            self._append_log(f"Aviso al detener proxy: {e}", "muted")

        deadline_stop = time.time() + 4.5
        while time.time() < deadline_stop:
            try:
                http_get_json("http://127.0.0.1:4001/health", timeout=0.6, bypass_proxy=True)
                time.sleep(0.35)
            except Exception:
                break

        self._append_log("→ Iniciando Proxy 4001...", "cmd")
        try:
            res = subprocess.run(
                "codemie proxy start --port 4001",
                shell=True,
                cwd=BASE_DIR,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=22,
                **silent_subproc_kwargs(),
            )
            out = (res.stdout or "") + "\n" + (res.stderr or "")
            for line in out.splitlines():
                if line.strip():
                    self._append_log(line.strip(), "info")
        except Exception as e:
            self._append_log(f"✗ Error arrancando Proxy 4001: {e}", "error")
            return False

        deadline_up = time.time() + 8.5
        while time.time() < deadline_up:
            try:
                st_h, h_data, _ = http_get_json("http://127.0.0.1:4001/health", timeout=1.2, bypass_proxy=True)
                if st_h == 200 and h_data.get("status") == "ok":
                    self._append_log("✓ Proxy 4001 reiniciado y saludable.", "success")
                    return True
            except Exception:
                pass
            time.sleep(0.45)

        self._append_log("✗ Proxy 4001 no respondió /health tras reiniciar.", "error")
        return False

    def _apply_all_cli_patches_sync(self):
        """Reaplica en secuencia los parches locales esenciales sobre @codemieai/code."""
        refresh_windows_path(force=True)
        node_exe = shutil.which("node") or "node"
        all_ok = True
        for script_name in ("patch_proxy_stability.mjs", "patch_claude_proxy.mjs", "patch_proxy_resilience.mjs"):
            script_path = os.path.join(BASE_DIR, script_name)
            if not os.path.exists(script_path):
                self._append_log(f"⚠ Parche omitido (no existe): {script_name}", "muted")
                continue
            self._append_log(f"→ Aplicando {script_name}...", "cmd")
            try:
                res = subprocess.run(
                    [node_exe, script_path],
                    cwd=BASE_DIR,
                    stdin=subprocess.DEVNULL,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=20,
                    **silent_subproc_kwargs(),
                )
                combined = ((res.stdout or "") + "\n" + (res.stderr or "")).strip()
                for line in combined.splitlines():
                    if line.strip():
                        self._append_log(line.strip(), "info" if res.returncode == 0 else "error")
                if res.returncode != 0:
                    all_ok = False
                    self._append_log(f"✗ Falló {script_name} (código {res.returncode}).", "error")
            except Exception as e:
                all_ok = False
                self._append_log(f"✗ Error aplicando {script_name}: {e}", "error")
        return all_ok

    def _update_codemie_cli_sync(self):
        """Actualiza @codemieai/code, reaplica todos los parches, reinicia proxy y verifica versión."""
        refresh_windows_path(force=True)
        old_ver = detect_local_versions().get("codemie_cli", "?")
        self._append_log(f"→ Actualizando @codemieai/code (instalada: v{old_ver})...", "cmd")
        if not self._run_shell_cmd_sync("npm install -g @codemieai/code@latest"):
            self._append_log("✗ Error ejecutando npm install -g @codemieai/code@latest.", "error")
            return False
        patches_ok = self._apply_all_cli_patches_sync()
        proxy_ok = self._restart_proxy_safe()
        new_ver = detect_local_versions().get("codemie_cli", "?")
        self._local_versions["codemie_cli"] = new_ver
        if new_ver != "?" and new_ver != old_ver:
            self._append_log(f"✓ Verificación post-actualización: CodeMie CLI v{old_ver} → v{new_ver}", "success")
        else:
            self._append_log(f"✓ Verificación post-actualización: CodeMie CLI v{new_ver}", "success")
        return bool(patches_ok and proxy_ok)

    def _install_downloaded_exe_sync(self, item, url):
        """Descarga atómicamente a .part, valida cabecera MZ, instala y verifica versión final."""
        item_id = item["id"]
        dl_dir = os.path.join(tempfile.gettempdir(), "codemie-hub-updates")
        fname = os.path.basename(url.split("?")[0]) or f"{item_id}-setup.exe"
        if not fname.lower().endswith(".exe"):
            fname += ".exe"
        dest = os.path.join(dl_dir, fname)
        part_path = dest + ".part"

        def _prog(pct, done, total):
            with self._lock:
                self._busy_label = f"Descargando {item['name']} ({pct}%)"

        try:
            self._append_log(f"▶ Descargando instalador oficial: {url}", "cmd")
            download_file(url, part_path, progress_cb=_prog)
            with open(part_path, "rb") as f:
                if f.read(2) != b"MZ":
                    raise RuntimeError("El archivo descargado no es un ejecutable Windows válido.")
            sha_url = str(item.get("sha256_url") or "").strip()
            if sha_url:
                try:
                    _, sums_txt, _ = http_get_text(sha_url, timeout=8.0, bypass_proxy=False)
                except Exception as se:
                    raise RuntimeError(f"No se pudo verificar SHA256SUMS.txt: {se}")
                expected = ""
                for line in (sums_txt or "").splitlines():
                    parts = line.strip().split()
                    if len(parts) >= 2 and os.path.basename(parts[-1]).lower() == fname.lower():
                        expected = parts[0].strip().lower()
                        break
                if expected:
                    h = hashlib.sha256()
                    with open(part_path, "rb") as f:
                        for chunk in iter(lambda: f.read(1024 * 1024), b""):
                            h.update(chunk)
                    actual = h.hexdigest().lower()
                    if actual != expected:
                        raise RuntimeError(f"Error de integridad SHA-256 para {fname}")
                    self._append_log(f"✓ Integridad SHA-256 verificada ({actual[:12]}...)", "success")
            os.replace(part_path, dest)
        except Exception:
            if os.path.exists(part_path):
                try:
                    os.remove(part_path)
                except Exception:
                    pass
            raise

        self._append_log(f"✓ Descarga verificada ({dest}). Iniciando instalador...", "success")
        if item_id == "codemie_hub":
            subprocess.Popen([dest, "--upgrade"], cwd=dl_dir)
            time.sleep(0.8)
            self._quit_completely()
            return True

        old_ver = detect_local_versions().get(item_id, "?")
        with self._lock:
            self._busy_label = f"Instalando {item['name']}..."
        proc = subprocess.Popen([dest], cwd=dl_dir)
        rc = proc.wait(timeout=600)
        time.sleep(1.0)
        new_ver = detect_local_versions().get(item_id, "?")
        if rc != 0:
            self._append_log(f"✗ Instalador de {item['name']} terminó con código {rc}.", "error")
            return False
        if new_ver != "?" and new_ver != old_ver:
            self._append_log(f"✓ Verificación post-instalación ({item['name']}): {old_ver} → {new_ver}", "success")
        else:
            self._append_log(f"⚠ Instalador cerrado; versión detectada de {item['name']}: {new_ver}", "muted")
        return True

    def download_and_install_update(self, item_id):
        item = next((x for x in self._update_items if x["id"] == item_id), None)
        if not item:
            return False
        url = str(item.get("download_url") or item.get("release_url") or "").strip()
        if not url:
            return False
        lower = url.lower()
        if lower.startswith("ms-windows-store:"):
            try:
                os.startfile(url)
                self._append_log(f"Abriendo Microsoft Store para {item['name']}.", "info")
                return True
            except Exception as e:
                self._append_log(f"No se pudo abrir Microsoft Store: {e}", "error")
                return False

        looks_exe = lower.endswith(".exe") or "vscode.download" in lower
        if not looks_exe:
            webbrowser.open(url)
            self._append_log(f"Abriendo descarga oficial de {item['name']}: {url}", "info")
            return True

        def _worker():
            with self._lock:
                self._busy = True
                self._busy_label = f"Descargando {item['name']}..."
            try:
                self._install_downloaded_exe_sync(item, url)
            except Exception as e:
                self._append_log(f"✗ Error descargando/instalando actualización: {e}", "error")
            finally:
                with self._lock:
                    self._busy = False
                    self._busy_label = ""
                if item_id != "codemie_hub":
                    self.check_updates(full=False)
                    self._refresh_app_states_sync()

        threading.Thread(target=_worker, daemon=True).start()
        return True

    def run_update(self, item_id):
        item = next((x for x in self._update_items if x["id"] == item_id), None)
        cmd = item.get("update_cmd") if item else ""
        if not cmd or not item:
            return False

        if item_id == "codemie_cli" or cmd == "__managed__:codemie_cli":
            self._run_fn_bg(
                f"Actualizando {item['name']}",
                self._update_codemie_cli_sync,
                on_done=lambda ok: (self._check_proxy_sync(), self.check_updates(full=False), self._refresh_app_states_sync()),
            )
            return True

        ver_key = "opencode_cli" if item_id == "opencode" else item_id

        def _job():
            old_ver = detect_local_versions().get(ver_key, "?")
            ok = self._run_shell_cmd_sync(cmd)
            after_ver = detect_local_versions().get(ver_key, "?")
            if ok:
                if after_ver != "?" and after_ver != old_ver:
                    self._append_log(f"✓ Verificación post-actualización ({item['name']}): {old_ver} → {after_ver}", "success")
                else:
                    self._append_log(f"✓ Verificación post-actualización ({item['name']}): {after_ver}", "success")
            return ok

        self._run_fn_bg(
            f"Actualizando {item['name']}",
            _job,
            on_done=lambda ok: (self._check_proxy_sync(), self.check_updates(full=False), self._refresh_app_states_sync()),
        )
        return True

    def update_all(self):
        with self._lock:
            pending = [dict(x) for x in self._update_items if x.get("status") == "update" and x.get("id") != "codemie_hub"]
        if not pending:
            return False

        # Orden: primero codemie_cli, luego demás comandos CLI, luego instaladores .exe
        pending.sort(key=lambda x: (0 if x["id"] == "codemie_cli" else (1 if x.get("update_cmd") else 2)))

        tasks = []
        for it in pending:
            iid = it["id"]
            if iid == "codemie_cli":
                tasks.append((it, "managed_cli", ""))
                continue
            dl_url = str(it.get("download_url") or "").strip()
            dl_low = dl_url.lower()
            looks_exe = dl_low.endswith(".exe") or "vscode.download" in dl_low
            if iid == "opencode":
                if it.get("need_cli") and it.get("update_cmd"):
                    tasks.append((it, "cmd", it["update_cmd"]))
                if it.get("need_desk") and looks_exe:
                    tasks.append((it, "exe", dl_url))
            elif it.get("update_kind") == "installer_exe" and looks_exe:
                tasks.append((it, "exe", dl_url))
            elif it.get("update_cmd"):
                tasks.append((it, "cmd", it["update_cmd"]))
            elif looks_exe:
                tasks.append((it, "exe", dl_url))

        if not tasks:
            return False

        def _job():
            ok_count = 0
            warn_count = 0
            for it, kind, target in tasks:
                name = it["name"]
                try:
                    with self._lock:
                        self._busy_label = f"Actualizando {name}..."
                    if kind == "managed_cli":
                        step_ok = self._update_codemie_cli_sync()
                    elif kind == "exe":
                        step_ok = self._install_downloaded_exe_sync(it, target)
                    else:
                        self._append_log(f"→ Actualizando {name}...", "cmd")
                        ver_key = "opencode_cli" if it["id"] == "opencode" else it["id"]
                        old_v = detect_local_versions().get(ver_key, "?")
                        step_ok = self._run_shell_cmd_sync(target)
                        new_v = detect_local_versions().get(ver_key, "?")
                        if step_ok:
                            self._append_log(f"✓ {name}: {old_v} → {new_v}", "success")
                    if step_ok:
                        ok_count += 1
                    else:
                        warn_count += 1
                except Exception as e:
                    warn_count += 1
                    self._append_log(f"✗ Error actualizando {name}: {e}", "error")
            self._append_log(f"Resumen Actualizar Todo: {ok_count} actualizados, {warn_count} con avisos.", "success" if warn_count == 0 else "cmd")
            return warn_count == 0

        self._run_fn_bg(
            f"Actualizando {len(tasks)} componentes",
            _job,
            on_done=lambda ok: (self._check_proxy_sync(), self.check_updates(full=False), self._refresh_app_states_sync()),
        )
        return True

    def repatch_cli(self):
        def _job():
            p_ok = self._apply_all_cli_patches_sync()
            r_ok = self._restart_proxy_safe()
            return bool(p_ok and r_ok)

        self._run_fn_bg(
            "Reaplicando parches y reiniciando Proxy 4001",
            _job,
            on_done=lambda ok: (
                self._check_proxy_sync(),
                self.run_diagnostics(),
            ),
        )
        return True

    # ---------------- DIAGNÓSTICO ----------------
    def run_diagnostics(self):
        def _worker():
            checks = []
            refresh_windows_path(force=True)
            node_path = shutil.which("node")
            codemie_path = shutil.which("codemie")
            cli_v = self._local_versions.get("codemie_cli", "?")

            checks.append({"id": "node", "code": "ok" if node_path else "missing", "p": {"v": node_path or ""}, "ok": bool(node_path), "title": "Node.js", "detail": node_path or "No encontrado en PATH"})
            checks.append({"id": "cli", "code": "ok" if codemie_path else "missing", "p": {"v": codemie_path or "", "ver": cli_v}, "ok": bool(codemie_path), "title": f"CodeMie CLI (v{cli_v})", "detail": codemie_path or "No encontrado en PATH"})

            health_ok = False
            pid_info = ""
            try:
                try:
                    st_h, h_data, _ = http_get_json("http://127.0.0.1:4001/health", timeout=1.5, bypass_proxy=True)
                    if st_h == 200 and h_data.get("status") == "ok":
                        health_ok = True
                        pid_val = h_data.get("pid") or 0
                        up = format_uptime(h_data.get("startedAt", ""))
                        pid_info = f" · PID {pid_val}" + (f" · uptime {up}" if up else "")
                except Exception:
                    pass

                st_m, m_data, m_ms = http_get_json(
                    "http://127.0.0.1:4001/v1/models",
                    headers={"Authorization": "Bearer codemie-proxy"},
                    timeout=3.5,
                    bypass_proxy=True,
                )
                cnt = len(m_data.get("data", []))
                checks.append({
                    "id": "proxy", "code": "ok", "p": {"cnt": cnt, "ms": m_ms, "extra": pid_info},
                    "ok": st_m == 200 or health_ok,
                    "title": "Proxy 127.0.0.1:4001",
                    "detail": f"Activo · {cnt} modelos · {m_ms}ms{pid_info}",
                })
            except Exception as e:
                if health_ok:
                    checks.append({"id": "proxy", "code": "daemon", "p": {"extra": pid_info, "err": str(e)}, "ok": True, "title": "Proxy 127.0.0.1:4001", "detail": f"Daemon activo{pid_info} (catálogo: {e})"})
                else:
                    checks.append({"id": "proxy", "code": "down", "p": {"err": str(e)}, "ok": False, "title": "Proxy 127.0.0.1:4001", "detail": f"Sin respuesta: {e}"})

            checks.append({"id": "sso", "code": "ok" if self._auth_status == "ok" else "required", "p": {"v": self._auth_info}, "ok": self._auth_status == "ok", "title": "Sesión SSO", "detail": self._auth_info})

            roaming = os.environ.get("APPDATA", os.path.expanduser(r"~\AppData\Roaming"))
            proxy_dir = os.path.join(roaming, "npm", "node_modules", "@codemieai", "code", "dist", "providers", "plugins", "sso", "proxy")
            sso_proxy_js = os.path.join(proxy_dir, "sso.proxy.js")
            norm_js = os.path.join(proxy_dir, "plugins", "claude-request-normalizer.plugin.js")

            ok_ka = False
            if os.path.exists(sso_proxy_js):
                with open(sso_proxy_js, "r", encoding="utf-8", errors="replace") as f:
                    ok_ka = "CodeMie Hub Keep-Alive Stability Patch" in f.read()
            checks.append({"id": "patch_ka", "code": "ok" if ok_ka else "missing", "p": {}, "ok": ok_ka, "title": "Parche Keep-Alive 120s", "detail": "Aplicado en sso.proxy.js" if ok_ka else "Falta (pulsa Reparar)"})

            ok_cl = False
            if os.path.exists(norm_js):
                with open(norm_js, "r", encoding="utf-8", errors="replace") as f:
                    ok_cl = "CodeMie Hub Dynamic Mapping" in f.read()
            checks.append({"id": "patch_claude", "code": "ok" if ok_cl else "missing", "p": {}, "ok": ok_cl, "title": "Parche Claude Dinámico", "detail": "Aplicado en normalizer" if ok_cl else "Falta (pulsa Reparar)"})

            ok_res = self._is_resilience_patch_installed()
            checks.append({"id": "patch_resilience", "code": "ok" if ok_res else "missing", "p": {}, "ok": ok_res, "title": "Parche Resiliencia (Failover)", "detail": "Failover + sanitizado activos" if ok_res else "Falta (pulsa Reparar)"})

            local_app = os.environ.get("LOCALAPPDATA", os.path.expanduser(r"~\AppData\Local"))
            hermes_auth = os.path.join(local_app, "hermes", "auth.json")
            ok_pool, pool_msg = False, "No encontrado"
            if os.path.exists(hermes_auth):
                try:
                    with open(hermes_auth, "r", encoding="utf-8") as f:
                        ah = json.load(f)
                    pool = ah.get("credential_pool", {})
                    bad_key = "codemie" in pool
                    good_pool = pool.get("custom:codemie", [])
                    ok_pool = (not bad_key) and bool(good_pool) and good_pool[0].get("last_error_code") is None
                    pool_msg = "Pool custom:codemie sano" if ok_pool else "Requiere resincronizar Hermes"
                except Exception as e:
                    pool_msg = str(e)
            checks.append({"id": "hermes_pool", "code": "ok" if ok_pool else ("bad" if pool_msg in ("Requiere resincronizar Hermes",) else ("missing" if pool_msg == "No encontrado" else "error")), "p": {"err": pool_msg}, "ok": ok_pool, "title": "Hermes Auth Pool", "detail": pool_msg})

            dsh_patch = os.path.join(os.path.expanduser("~"), ".dsh", "profiles", "desktop", "cordis.patch.yml")
            ok_dsh, dsh_msg = False, "No encontrado"
            if os.path.exists(dsh_patch):
                with open(dsh_patch, "r", encoding="utf-8", errors="replace") as f:
                    raw = f.read()
                ok_dsh = "reasoningEfforts:" in raw and "provider: codemie" in raw
                dsh_msg = "reasoningEfforts + codemie OK" if ok_dsh else "Requiere sincronizar DeepSeek Harness"
            checks.append({"id": "dsh", "code": "ok" if ok_dsh else ("missing" if dsh_msg == "No encontrado" else "bad"), "p": {}, "ok": ok_dsh, "title": "DeepSeek Harness Config", "detail": dsh_msg})

            startup_dir = os.path.join(os.environ.get("APPDATA", ""), "Microsoft", "Windows", "Start Menu", "Programs", "Startup")
            dup_hub = os.path.exists(os.path.join(startup_dir, "CodeMie AI Hub.lnk"))
            legacy_proxy_lnk = os.path.exists(os.path.join(startup_dir, "Codemie Proxy (2).lnk"))
            approved_disabled = False
            if sys.platform == "win32":
                try:
                    import winreg
                    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run", 0, winreg.KEY_READ) as k:
                        val, _ = winreg.QueryValueEx(k, "CodeMie AI Hub")
                        if isinstance(val, (bytes, bytearray)) and len(val) > 0 and val[0] == 3:
                            approved_disabled = True
                except Exception:
                    pass
            if legacy_proxy_lnk:
                checks.append({
                    "id": "startup", "code": "legacy", "p": {}, "ok": False,
                    "title": "Arranque limpio (sin duplicados)",
                    "detail": "Detectado 'Codemie Proxy (2).lnk' heredado en Startup (abre PowerShell al iniciar Windows)",
                })
            elif dup_hub:
                checks.append({
                    "id": "startup", "code": "dup", "p": {}, "ok": False,
                    "title": "Arranque limpio (sin duplicados)",
                    "detail": "Acceso duplicado 'CodeMie AI Hub.lnk' en Startup (desactiva y reactiva Inicio con Windows)",
                })
            elif approved_disabled:
                checks.append({
                    "id": "startup", "code": "blocked", "p": {}, "ok": False,
                    "title": "Arranque limpio (sin duplicados)",
                    "detail": "Bloqueado en Administrador de tareas (StartupApproved). Reactiva 'Inicio con Windows' para desbloquearlo.",
                })
            else:
                ka_info = f" · Keep-Alive {self._last_keepalive_str}" if self._last_keepalive_str else ""
                checks.append({
                    "id": "startup", "code": "ok", "p": {"ka": ka_info}, "ok": True,
                    "title": "Arranque limpio (sin duplicados)",
                    "detail": f"Solo HKCU Run · Mutex + WakeEvent activos{ka_info}",
                })

            with self._lock:
                self._diag_checks = checks
            self._refresh_backups_sync()
            self._refresh_app_states_sync()

        threading.Thread(target=_worker, daemon=True).start()
        return True

    def repair_proxy(self):
        return self.repatch_cli()

    def clear_logs(self):
        with self._lock:
            self._logs = []
        self._append_log("Registro limpio.", "muted")
        return True

    # --------------------------------------------------------------------------
    # EJECUCIÓN EN SEGUNDO PLANO Y MONITORES SILENCIOSOS
    # --------------------------------------------------------------------------
    def _run_fn_bg(self, label, fn, on_done=None):
        def _target():
            with self._lock:
                self._busy = True
                self._busy_label = label
            self._append_log(f"\n▶ [{label}]", "cmd")
            ok = False
            try:
                ok = bool(fn())
                self._append_log(
                    f"✓ [{label}] completado." if ok else f"✗ [{label}] finalizó con avisos.",
                    "success" if ok else "error",
                )
            except Exception as e:
                self._append_log(f"[ERROR] {e}", "error")
            finally:
                with self._lock:
                    self._busy = False
                    self._busy_label = ""
                if on_done:
                    try:
                        on_done(ok)
                    except Exception:
                        pass

        threading.Thread(target=_target, daemon=True).start()

    def _run_bg(self, cmd, label, on_done=None):
        def _target():
            with self._lock:
                self._busy = True
                self._busy_label = label
            self._append_log(f"\n▶ [{label}]", "cmd")
            ok = False
            try:
                refresh_windows_path()
                env = os.environ.copy()
                env["CODEMIE_MODEL"] = self._current_model
                proc = subprocess.Popen(
                    cmd, shell=True, cwd=BASE_DIR, env=env,
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    text=True, encoding="utf-8", errors="replace",
                    **silent_subproc_kwargs(),
                )
                for line in proc.stdout:
                    self._append_log(line.rstrip(), "info")
                proc.wait()
                ok = proc.returncode == 0
                self._append_log(
                    f"✓ [{label}] completado." if ok else f"✗ [{label}] finalizó con código {proc.returncode}.",
                    "success" if ok else "error",
                )
            except Exception as e:
                self._append_log(f"[ERROR] {e}", "error")
            finally:
                with self._lock:
                    self._busy = False
                    self._busy_label = ""
                if on_done:
                    try:
                        on_done(ok)
                    except Exception:
                        pass

        threading.Thread(target=_target, daemon=True).start()

    def _start_monitors(self):
        if self._monitors_started:
            return
        self._monitors_started = True
        threading.Thread(target=self._monitor_loop, daemon=True).start()
        threading.Timer(1.5, lambda: self.check_updates(full=False)).start()

    def _on_app_start(self):
        with self._lock:
            if self._app_started:
                return
            self._app_started = True

        cleaned = cleanup_duplicate_startup_entries()
        if cleaned:
            self._append_log(f"✓ Entradas de arranque duplicadas eliminadas: {', '.join(cleaned)}", "success")

        self._apply_native_window_chrome()
        self._start_monitors()
        if not self._hotkey_started:
            self._hotkey_started = True
            self._setup_global_hotkey()
        if self._wake_listener is None:
            self._wake_listener = SingleInstanceWakeListener(self._show_window)
            self._wake_listener.start()

        if any(arg in sys.argv for arg in ["--auto-auth", "--reauth"]):
            threading.Timer(1.5, self.run_reauth).start()
        elif "--startup" in sys.argv:
            def _startup_verify():
                self._check_proxy_sync(lightweight=False)
                self._check_auth_sync(allow_cli=False)
                self._refresh_app_states_sync()
                self._compute_onboarding_sync()
                if self._auth_status == "ok" and self._proxy_running:
                    self._in_tray = True
                    self._append_log("Inicio silencioso en bandeja: SSO y Proxy 4001 saludables.", "muted")
                else:
                    self._show_window()
                    self._append_log("Sesión SSO expirada o proxy caído: pulsa 'SSO' para reautenticar.", "cmd")

            threading.Timer(1.2, _startup_verify).start()

    def _monitor_loop(self):
        self._check_proxy_sync()
        self._check_auth_sync(allow_cli=True)
        self._refresh_app_states_sync()

        KEEPALIVE_INTERVAL_SECS = 1080  # 18 min HTTP /v1/models keep-alive (0 subprocesos)
        AUTO_UPDATE_INTERVAL_SECS = 43200  # 12 h comprobación periódica en segundo plano
        WAKE_UPDATE_INTERVAL_SECS = 21600  # 6 h al reanudar tras suspensión
        while not self._force_quit:
            interval = 30 if self._in_tray else 15
            last_wall = time.time()
            time.sleep(interval)
            if self._force_quit:
                break
            now_wall = time.time()
            prev_auth = self._auth_status

            # Detección de despertar tras suspensión o hibernación
            if (now_wall - last_wall) > (interval + 45):
                self._append_log("Equipo reanudado tras suspensión: verificando red, Proxy 4001 y SSO...", "cmd")
                for _ in range(6):
                    if self._force_quit:
                        return
                    time.sleep(1.0)
                self._check_proxy_sync(lightweight=False)
                if not self._proxy_running and self._auto_reconnect:
                    self._restart_proxy_safe()
                    self._check_proxy_sync(lightweight=False)
                self._check_auth_sync(allow_cli=False)
                self._refresh_app_states_sync()
                self._check_proactive_alerts(prev_auth)
                if self._last_updates_check_ts > 0 and (now_wall - self._last_updates_check_ts) >= WAKE_UPDATE_INTERVAL_SECS:
                    self.check_updates(full=False)
                continue

            if self._in_tray:
                need_keepalive = (
                    self._auto_reconnect
                    and self._proxy_running
                    and (now_wall - self._last_sso_keepalive_ts) >= KEEPALIVE_INTERVAL_SECS
                )
                self._check_proxy_sync(lightweight=not need_keepalive)
                if need_keepalive or self._proxy_analytics_creds in ("invalid", "expired"):
                    self._check_auth_sync(allow_cli=False)
            else:
                self._check_proxy_sync(lightweight=False)
                self._check_auth_sync(allow_cli=False)
                self._refresh_app_states_sync()
                self._compute_onboarding_sync()
            if self._last_updates_check_ts > 0 and (now_wall - self._last_updates_check_ts) >= AUTO_UPDATE_INTERVAL_SECS:
                self.check_updates(full=False)
            self._check_proactive_alerts(prev_auth)

    def _notify_user(self, title, msg):
        if not HAS_TRAY or self._tray_icon is None:
            return
        try:
            self._tray_icon.notify(str(msg)[:220], str(title)[:64])
        except Exception:
            pass

    def _parse_sso_expiry_seconds(self, text):
        s = str(text or "").lower()
        total = 0.0
        for val, unit in re.findall(r"(\d+)\s*([dhm])", s):
            n = int(val)
            if unit == "d":
                total += n * 86400
            elif unit == "h":
                total += n * 3600
            elif unit == "m":
                total += n * 60
        return total

    def _check_proactive_alerts(self, prev_auth):
        if self._auth_status == "ok":
            self._sso_expired_notified = False
            if self._sso_expires_at > 0:
                mins_left = int((self._sso_expires_at - time.time()) / 60)
                if 0 < mins_left <= 45 and self._sso_warned_exp_at != self._sso_expires_at:
                    self._sso_warned_exp_at = self._sso_expires_at
                    self._append_log(f"⚠ Aviso proactivo: sesión SSO caduca en ~{mins_left} min.", "cmd")
                    self._notify_user(tray_text(self._lang, "sso_soon_title"), tray_text(self._lang, "sso_soon_msg", m=mins_left))
        elif prev_auth == "ok" and self._auth_status == "required" and not self._sso_expired_notified:
            self._sso_expired_notified = True
            self._append_log("⚠ Sesión SSO caducada detectada. Pulsa SSO para reautenticar.", "error")
            self._notify_user(tray_text(self._lang, "sso_exp_title"), tray_text(self._lang, "sso_exp_msg"))

    def _classify_model_family(self, model_id):
        ml = str(model_id or "").lower()
        if "claude" in ml:
            return "Claude / Anthropic"
        if "gpt" in ml or ml.startswith(("o1", "o3", "o4")):
            return "OpenAI / GPT"
        if "gemini" in ml:
            return "Google Gemini"
        if any(k in ml for k in ("deepseek", "qwen", "grok", "kimi", "amazon")):
            return "DeepSeek / Otros"
        return "Otros"

    def _sync_models_from_proxy_data(self, models_list):
        if not isinstance(models_list, list) or not models_list:
            return
        known_names = {m["id"]: (m["name"], m["family"], m["type"]) for m in DEFAULT_MODELS_CATALOG}
        parsed = []
        for item in models_list:
            if not isinstance(item, dict):
                continue
            m_id = str(item.get("id", "")).strip()
            if not m_id:
                continue
            known = known_names.get(m_id)
            mode = str(item.get("mode", "")).strip().lower()
            m_type = "router" if "router" in m_id.lower() else (mode or (known[2] if known else "chat"))
            m_name = known[0] if known else m_id
            fam = known[1] if known else self._classify_model_family(m_id)
            max_in = int(item.get("max_input_tokens") or 0)
            max_out = int(item.get("max_output_tokens") or 0)
            parsed.append({
                "id": m_id,
                "name": m_name,
                "family": fam,
                "type": m_type,
                "mode": mode or m_type,
                "max_input_tokens": max_in,
                "max_output_tokens": max_out,
            })
        if parsed:
            with self._lock:
                self._models_catalog = parsed

    def _check_auth_sync(self, allow_cli=False):
        try:
            daemon_file = os.path.join(os.path.expanduser("~"), ".codemie", "proxy-daemon.json")
            prof = ""
            daemon_healthy = False
            if os.path.exists(daemon_file):
                try:
                    with open(daemon_file, "r", encoding="utf-8") as f:
                        dj = json.load(f)
                    prof = str(dj.get("profile", "")).strip()
                    daemon_healthy = str(dj.get("health", "")).lower() == "ok"
                except Exception:
                    pass

            if not allow_cli:
                if self._proxy_models_http_status in (401, 403) or self._proxy_analytics_creds in ("invalid", "expired"):
                    self._auth_status = "required"
                    self._auth_info = "Requiere SSO"
                    return
                if self._proxy_models_http_status == 200:
                    self._auth_status = "ok"
                    self._auth_info = f"SSO Activo ({prof})" if prof else "SSO Activo"
                    return
                if self._proxy_models_http_status == 0 and self._proxy_running and daemon_healthy:
                    self._auth_status = "ok"
                    self._auth_info = f"SSO Activo ({prof})" if prof else "SSO Activo"
                    return

            if allow_cli:
                refresh_windows_path()
                codemie_exe = shutil.which("codemie") or "codemie"
                res = subprocess.run(
                    [codemie_exe, "profile", "status"] if codemie_exe.endswith((".cmd", ".exe")) else "codemie profile status",
                    stdin=subprocess.DEVNULL,
                    capture_output=True, text=True,
                    shell=not codemie_exe.endswith(".exe"),
                    cwd=BASE_DIR, timeout=10,
                    **silent_subproc_kwargs(),
                )
                out = (res.stdout + res.stderr).strip()
                auth_status_line = ""
                for line in out.splitlines():
                    if "Auth Status" in line:
                        auth_status_line = line
                is_auth = ("✓ Authenticated" in auth_status_line or "Authenticated (" in auth_status_line) or (
                    "✓ Authenticated" in out and "No SSO credentials" not in out and "Not Authenticated" not in out
                )
                if is_auth:
                    exp_m = re.search(r"expires in\s+([^)]+)", auth_status_line or out)
                    exp = f" ({exp_m.group(1)})" if exp_m else ""
                    if exp_m:
                        secs = self._parse_sso_expiry_seconds(exp_m.group(1))
                        if secs > 0:
                            self._sso_expires_at = time.time() + secs
                    self._auth_status = "ok"
                    self._auth_info = f"SSO Activo{exp}"
                else:
                    self._auth_status = "required"
                    self._auth_info = "Requiere SSO"
            elif self._auth_status == "checking":
                self._auth_status = "ok" if self._proxy_running else "required"
                self._auth_info = "SSO Activo" if self._proxy_running else "Requiere SSO"
        except Exception:
            self._auth_status = "error"
            self._auth_info = "Error SSO"

    def _check_proxy_sync(self, lightweight=False):
        try:
            is_running = False
            model_count = self._proxy_model_count
            latency_ms = 0
            health_ok = False
            health_ms = 0
            models_http = self._proxy_models_http_status
            pid = self._proxy_pid
            started_at = self._proxy_started_at
            uptime = self._proxy_uptime

            analytics_creds = self._proxy_analytics_creds
            try:
                st_h, h_data, h_ms = http_get_json("http://127.0.0.1:4001/health", timeout=1.5, bypass_proxy=True)
                if st_h == 200 and h_data.get("status") == "ok":
                    health_ok = True
                    health_ms = h_ms
                    pid = int(h_data.get("pid") or 0)
                    started_at = str(h_data.get("startedAt") or "")
                    uptime = format_uptime(started_at)
                    analytics_creds = str((h_data.get("analytics") or {}).get("credentials") or "").strip().lower()
            except Exception:
                pass

            self._proxy_analytics_creds = analytics_creds
            if analytics_creds in ("invalid", "expired"):
                models_http = 401

            if lightweight and health_ok:
                self._proxy_running = True
                self._proxy_health_ok = True
                self._proxy_latency_ms = health_ms
                self._proxy_pid = pid
                self._proxy_started_at = started_at
                self._proxy_uptime = uptime
                self._proxy_models_http_status = models_http
                self._proxy_fail_streak = 0
                return

            try:
                st_m, m_data, m_ms = http_get_json(
                    "http://127.0.0.1:4001/v1/models",
                    headers={"Authorization": "Bearer codemie-proxy"},
                    timeout=4.0,
                    bypass_proxy=True,
                )
                models_http = st_m
                if st_m == 200:
                    raw_models = m_data.get("data", [])
                    self._sync_models_from_proxy_data(raw_models)
                    model_count = len(raw_models)
                    latency_ms = m_ms
                    is_running = True
                    self._last_sso_keepalive_ts = time.time()
                    self._last_keepalive_str = time.strftime("%H:%M:%S")
            except urllib.error.HTTPError as he:
                models_http = int(getattr(he, "code", 0) or 0)
            except Exception:
                pass

            if not is_running and health_ok:
                is_running = True
                latency_ms = health_ms
                model_count = self._proxy_model_count or len(self._models_catalog)

            if is_running:
                self._proxy_fail_streak = 0
            else:
                self._proxy_fail_streak += 1
                now = time.time()
                if self._auto_reconnect and self._proxy_fail_streak >= 2 and (now - self._last_auto_recover_ts) >= 60:
                    self._last_auto_recover_ts = now
                    self._append_log("Guardián: Proxy 4001 caído, reiniciando automáticamente...", "cmd")
                    try:
                        refresh_windows_path(force=True)
                        subprocess.run(
                            "codemie proxy start --port 4001",
                            stdin=subprocess.DEVNULL,
                            shell=True, capture_output=True, text=True,
                            cwd=BASE_DIR, timeout=15, **silent_subproc_kwargs(),
                        )
                        time.sleep(1.2)
                        try:
                            st2, d2, ms2 = http_get_json(
                                "http://127.0.0.1:4001/v1/models",
                                headers={"Authorization": "Bearer codemie-proxy"},
                                timeout=3.0,
                                bypass_proxy=True,
                            )
                            models_http = st2
                            if st2 == 200:
                                raw2 = d2.get("data", [])
                                self._sync_models_from_proxy_data(raw2)
                                model_count = len(raw2)
                                latency_ms = ms2
                                is_running = True
                                self._proxy_fail_streak = 0
                                self._append_log(f"✓ Guardián: Proxy 4001 restaurado ({model_count} modelos).", "success")
                        except Exception:
                            st_h2, h2, h2_ms = http_get_json("http://127.0.0.1:4001/health", timeout=1.5, bypass_proxy=True)
                            if st_h2 == 200 and h2.get("status") == "ok":
                                is_running = True
                                health_ok = True
                                latency_ms = h2_ms
                                pid = int(h2.get("pid") or 0)
                                uptime = format_uptime(h2.get("startedAt", ""))
                                self._proxy_fail_streak = 0
                                self._append_log("✓ Guardián: Proxy 4001 restaurado (/health OK).", "success")
                    except Exception as e:
                        self._append_log(f"Guardián no pudo reiniciar el proxy: {e}", "error")

            self._proxy_models_http_status = models_http
            self._proxy_running = is_running
            self._proxy_health_ok = health_ok
            self._proxy_latency_ms = latency_ms
            self._proxy_model_count = model_count if is_running else 0
            self._proxy_pid = pid if is_running else 0
            self._proxy_started_at = started_at if is_running else ""
            self._proxy_uptime = uptime if is_running else ""
            if is_running and latency_ms > 0:
                with self._lock:
                    self._latency_history.append(int(latency_ms))
                    if len(self._latency_history) > 24:
                        self._latency_history = self._latency_history[-24:]
            models_lbl = tray_text(self._lang, "models")
            self._update_tray_title(f"{self._proxy_model_count} {models_lbl}" if is_running and self._proxy_model_count else "")
        except Exception:
            pass

    # --------------------------------------------------------------------------
    # STARTUP, DWM CHROME Y BANDEJA
    # --------------------------------------------------------------------------
    def _check_startup_status(self):
        has_run = False
        try:
            import winreg
            key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_READ) as key:
                val, _ = winreg.QueryValueEx(key, "CodeMie AI Hub")
                has_run = bool(str(val or "").strip())
            if has_run:
                try:
                    app_path = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"
                    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, app_path, 0, winreg.KEY_READ) as ak:
                        aval, _ = winreg.QueryValueEx(ak, "CodeMie AI Hub")
                        if isinstance(aval, (bytes, bytearray)) and len(aval) > 0 and aval[0] == 3:
                            return False
                except Exception:
                    pass
                return True
        except Exception:
            pass
        startup_dir = os.path.join(os.environ.get("APPDATA", ""), "Microsoft", "Windows", "Start Menu", "Programs", "Startup")
        return os.path.exists(os.path.join(startup_dir, "CodeMie AI Hub.lnk"))

    def _configure_windows_startup(self, enable=True):
        cleanup_duplicate_startup_entries()
        installed_exe = os.path.join(
            os.environ.get("LOCALAPPDATA", os.path.expanduser(r"~\AppData\Local")),
            "Programs", "CodeMie AI Hub", "CodeMie-AI-Hub.exe",
        )
        if os.path.exists(installed_exe):
            exe_target = installed_exe
        elif getattr(sys, "frozen", False):
            exe_target = sys.executable
        else:
            exe_target = os.path.join(BASE_DIR, "Launcher.vbs")

        try:
            import winreg
            key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_SET_VALUE) as key:
                if enable:
                    winreg.SetValueEx(key, "CodeMie AI Hub", 0, winreg.REG_SZ, f'"{exe_target}" --startup')
                else:
                    try:
                        winreg.DeleteValue(key, "CodeMie AI Hub")
                    except Exception:
                        pass
            if enable:
                try:
                    app_path = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"
                    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, app_path, 0, winreg.KEY_READ | winreg.KEY_SET_VALUE) as ak:
                        aval, _ = winreg.QueryValueEx(ak, "CodeMie AI Hub")
                        if isinstance(aval, (bytes, bytearray)) and len(aval) > 0 and aval[0] == 3:
                            winreg.DeleteValue(ak, "CodeMie AI Hub")
                except Exception:
                    pass
        except Exception:
            pass

    def _find_window_hwnd(self):
        if sys.platform != "win32" or self._window is None:
            return 0
        try:
            import ctypes
            from ctypes import wintypes

            user32 = ctypes.windll.user32
            my_pid = os.getpid()
            matched = [0]
            enum_proc_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

            def _enum_cb(hwnd, _lparam):
                pid = wintypes.DWORD(0)
                user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                if pid.value != my_pid:
                    return True
                length = user32.GetWindowTextLengthW(hwnd)
                if length <= 0:
                    return True
                buf = ctypes.create_unicode_buffer(length + 1)
                user32.GetWindowTextW(hwnd, buf, length + 1)
                if buf.value == "CodeMie AI Hub":
                    matched[0] = int(hwnd)
                    return False
                return True

            user32.EnumWindows(enum_proc_type(_enum_cb), 0)
            return matched[0]
        except Exception:
            return 0

    def _apply_native_window_chrome(self):
        if sys.platform != "win32":
            return
        try:
            import ctypes
            from ctypes import wintypes

            hwnd = self._find_window_hwnd()
            if not hwnd:
                return
            is_dark = 1 if self._theme != "light" else 0
            dark_val = ctypes.c_int(is_dark)
            dwm = ctypes.windll.dwmapi
            dwm.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(dark_val), ctypes.sizeof(dark_val))
            pal = THEME_CHROME.get(self._theme, THEME_CHROME["obsidian"])
            for attr, color in ((35, pal["caption"]), (36, pal["text"]), (34, pal["border"])):
                v = ctypes.c_uint(color)
                dwm.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(v), ctypes.sizeof(v))
            set_dwm_backdrop(hwnd, "mica")
            set_dwm_corner_preference(hwnd, rounded=not self._is_maximized)

            if getattr(self, "_icon_hwnd", 0) != hwnd:
                icon_path = os.path.join(BASE_DIR, "app_icon.ico")
                if os.path.exists(icon_path):
                    user32 = ctypes.windll.user32
                    hicon_sm = user32.LoadImageW(None, icon_path, 1, 16, 16, 0x0010)
                    hicon_lg = user32.LoadImageW(None, icon_path, 1, 32, 32, 0x0010 | 0x0040)
                    res = wintypes.DWORD(0)
                    if hicon_sm:
                        user32.SendMessageTimeoutW(hwnd, 0x0080, 0, hicon_sm, 0x0002, 500, ctypes.byref(res))
                    if hicon_lg:
                        user32.SendMessageTimeoutW(hwnd, 0x0080, 1, hicon_lg, 0x0002, 500, ctypes.byref(res))
                self._icon_hwnd = hwnd
        except Exception:
            pass

    def _load_tray_image(self):
        icon_path = os.path.join(BASE_DIR, "app_icon.ico")
        if os.path.exists(icon_path):
            try:
                return Image.open(icon_path).convert("RGBA").resize((64, 64))
            except Exception:
                pass
        img = Image.new("RGBA", (64, 64), (9, 9, 11, 0))
        draw = ImageDraw.Draw(img)
        draw.ellipse((4, 4, 60, 60), fill=(18, 18, 21, 255), outline=(250, 250, 250, 255), width=4)
        draw.ellipse((22, 22, 42, 42), fill=(250, 250, 250, 255))
        return img

    def _build_tray_menu(self):
        def _pick_model_fn(mid):
            def _action(icon, item):
                self.set_global_model(mid)
                self.sync_all()
            return _action

        def _is_model_checked(mid):
            return lambda item: self._current_model == mid

        def _apply_prof_fn(pid):
            return lambda icon, item: self.apply_profile(pid)

        def _model_items():
            seen = []
            for mid in [self._current_model] + list(self._pinned_models):
                if mid and mid not in seen:
                    seen.append(mid)
            items = []
            for m in seen[:8] or [self._current_model]:
                ms = self._model_latencies.get(m)
                lbl = f"{m} ({ms}ms)" if ms else m
                items.append(pystray.MenuItem(lbl, _pick_model_fn(m), checked=_is_model_checked(m)))
            return items

        def _profile_items():
            profs = self._registry.get_profiles()
            return [
                pystray.MenuItem(p["name"], _apply_prof_fn(p["id"]))
                for p in profs
            ]

        L = self._lang
        px_lbl = tray_text(L, "proxy_ok") if self._proxy_running else tray_text(L, "proxy_down")
        sso_lbl = tray_text(L, "sso_ok") if self._auth_status == "ok" else tray_text(L, "sso_req")
        status_line = f"{px_lbl} · {self._proxy_model_count} {tray_text(L, 'models')} · {sso_lbl}"
        return pystray.Menu(
            pystray.MenuItem(status_line, None, enabled=False),
            pystray.MenuItem(tray_text(L, "open"), lambda icon, item: self._show_window(), default=True),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(tray_text(L, "quick_model"), pystray.Menu(_model_items)),
            pystray.MenuItem(tray_text(L, "profiles"), pystray.Menu(_profile_items)),
            pystray.MenuItem(tray_text(L, "sync"), lambda icon, item: self.sync_all()),
            pystray.MenuItem(tray_text(L, "benchmark"), lambda icon, item: self.benchmark_models()),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(tray_text(L, "restart_proxy"), lambda icon, item: self.toggle_proxy()),
            pystray.MenuItem(tray_text(L, "renew_sso"), lambda icon, item: self.run_reauth()),
            pystray.MenuItem(
                tray_text(L, "guardian"),
                lambda icon, item: self.set_guardian(not self._auto_reconnect),
                checked=lambda item: self._auto_reconnect,
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(tray_text(L, "quit"), lambda icon, item: self._quit_completely()),
        )

    def _refresh_tray_menu(self):
        if not HAS_TRAY or self._tray_icon is None:
            return
        try:
            self._tray_icon.menu = self._build_tray_menu()
            self._tray_icon.update_menu()
        except Exception:
            pass

    def _setup_tray(self):
        if not HAS_TRAY:
            return
        try:
            self._tray_icon = pystray.Icon(
                "CodeMieAIHub",
                self._load_tray_image(),
                f"CodeMie AI Hub · {self._current_model}",
                self._build_tray_menu(),
            )
            self._tray_icon.run_detached()
        except Exception:
            self._tray_icon = None

    def _update_tray_title(self, extra=""):
        if not HAS_TRAY or self._tray_icon is None:
            return
        try:
            L = self._lang
            state = tray_text(L, "proxy_ok") if self._proxy_running else tray_text(L, "proxy_down")
            base = f"CodeMie AI Hub · {self._current_model} · {state}"
            if extra:
                base = f"{base} ({extra})"
            self._tray_icon.title = base[:120]
        except Exception:
            pass

    def _hide_to_tray(self, silent=False):
        if not self._window:
            return
        self._in_tray = True

        def _do_hide():
            try:
                native = getattr(self._window, "native", None)
                if native is not None:
                    native.Hide()
                else:
                    self._window.hide()
            except Exception:
                pass

        self._invoke_ui(_do_hide)
        self._append_log("Ventana oculta en la bandeja del sistema (Guardián activo).", "muted")
        if not silent and not self._tray_notified and HAS_TRAY and self._tray_icon:
            self._tray_notified = True
            try:
                self._tray_icon.notify(
                    tray_text(self._lang, "tray_msg"),
                    tray_text(self._lang, "tray_title"),
                )
            except Exception:
                pass

    def _on_global_hotkey(self):
        if self._hotkey_mode == "quickbar":
            vis = False
            hwnd = self._find_window_hwnd()
            if hwnd and sys.platform == "win32":
                try:
                    import ctypes
                    u32 = ctypes.windll.user32
                    vis = bool(u32.IsWindowVisible(hwnd)) and not bool(u32.IsIconic(hwnd))
                except Exception:
                    vis = not self._in_tray
            if vis and not self._in_tray and self._quickbar_mode:
                self.win_hide_quickbar()
            else:
                self.win_set_quickbar_mode(True)
        else:
            self._show_window()

    def _setup_global_hotkey(self):
        if self._global_hotkey in ("", "off", "none"):
            self._hotkey_active = False
            return False
        listener = GlobalHotkeyListener(self._global_hotkey, self._on_global_hotkey)
        ok = listener.start()
        self._hotkey_listener = listener if ok else None
        self._hotkey_active = bool(ok)
        return ok

    def _stop_global_hotkey(self):
        if self._hotkey_listener is not None:
            try:
                self._hotkey_listener.stop()
            except Exception:
                pass
            self._hotkey_listener = None
        self._hotkey_active = False

    def _show_window_raw(self):
        if not self._window:
            return
        self._in_tray = False

        def _do_show():
            try:
                native = getattr(self._window, "native", None)
                if native is not None:
                    import System.Windows.Forms as WinForms
                    if not self._is_maximized and not self._quickbar_mode and native.WindowState != WinForms.FormWindowState.Normal:
                        native.WindowState = WinForms.FormWindowState.Normal
                    native.Show()
                    native.Activate()
                else:
                    self._window.show()
                    if not self._is_maximized and not self._quickbar_mode:
                        self._window.restore()
                self._apply_native_window_chrome()
                hwnd = self._find_window_hwnd()
                if hwnd and sys.platform == "win32":
                    import ctypes
                    u32 = ctypes.windll.user32
                    if u32.IsIconic(hwnd):
                        u32.ShowWindow(hwnd, 9)
                    u32.SetForegroundWindow(hwnd)
            except Exception:
                pass

        self._invoke_ui(_do_show)

    def _show_window(self):
        if not self._window:
            return
        if self._quickbar_mode:
            self.win_set_quickbar_mode(False)
        self._show_window_raw()
        threading.Thread(
            target=lambda: (self._reconcile_local_versions_sync(force=True), self._refresh_app_states_sync()),
            daemon=True,
        ).start()

    def _quit_completely(self):
        self._force_quit = True
        self._stop_global_hotkey()
        if self._wake_listener is not None:
            try:
                self._wake_listener.stop()
            except Exception:
                pass
            self._wake_listener = None
        if self._tray_icon is not None:
            try:
                self._tray_icon.stop()
            except Exception:
                pass
        if self._window is not None:
            try:
                self._window.destroy()
            except Exception:
                pass

    def _attach_window(self, window):
        self._window = window

        def on_closing():
            if not self._force_quit and self._close_to_tray and HAS_TRAY and self._tray_icon is not None:
                self._hide_to_tray()
                return False
            return True

        def on_minimized():
            if HAS_TRAY and self._tray_icon is not None and not self._force_quit and self._close_to_tray:
                self._hide_to_tray()

        def on_shown():
            self._apply_native_window_chrome()

        window.events.closing += on_closing
        window.events.minimized += on_minimized
        window.events.shown += on_shown
        self._setup_tray()


def main():
    startup_flag = "--startup" in sys.argv
    if not ensure_single_instance("CodeMie AI Hub", startup_mode=startup_flag):
        return
    api = HubBackend()
    ui_path = Path(BASE_DIR) / "ui" / "index.html"
    bg = THEME_CHROME.get(api._theme, THEME_CHROME["obsidian"])["bg_hex"]
    start_hidden = startup_flag and not any(a in sys.argv for a in ("--auto-auth", "--reauth"))
    api._in_tray = bool(start_hidden)
    api._started_hidden = bool(start_hidden)
    url = ui_path.as_uri() + ("#startup=1" if start_hidden else "")

    window = webview.create_window(
        "CodeMie AI Hub",
        url=url,
        js_api=api,
        width=1300,
        height=860,
        min_size=(1060, 720),
        background_color=bg,
        frameless=True,
        easy_drag=False,
        shadow=True,
        hidden=start_hidden,
    )
    api._attach_window(window)
    webview.start(func=api._on_app_start, gui="edgechromium", debug=False)
