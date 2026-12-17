#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Registro extensible de apps compatibles, perfiles multi-modelo y detección local."""

import os
import re
import sys
import json
import time
import shutil
import threading

from hub import BASE_DIR
from hub.win32_utils import (
    get_pe_file_version,
    parse_ver_tuple,
    pick_higher_version,
    semver_sort_key,
)

DEFAULT_MODELS_CATALOG = [
    {"id": "gpt-6-luna", "name": "GPT-6 Luna (Recomendado)", "family": "OpenAI / GPT", "type": "model"},
    {"id": "gpt-6-sol", "name": "GPT-6 Sol", "family": "OpenAI / GPT", "type": "model"},
    {"id": "gpt-6.1-sol", "name": "GPT-6.1 Sol", "family": "OpenAI / GPT", "type": "model"},
    {"id": "gpt-5.6-luna-2026-07-09", "name": "GPT-5.6 Luna", "family": "OpenAI / GPT", "type": "model"},
    {"id": "gpt-5.6-sol-2026-07-09", "name": "GPT-5.6 Sol", "family": "OpenAI / GPT", "type": "model"},
    {"id": "gpt-5.6-terra-2026-07-09", "name": "GPT-5.6 Terra", "family": "OpenAI / GPT", "type": "model"},
    {"id": "gpt-5.5-2026-04-24", "name": "GPT-5.5", "family": "OpenAI / GPT", "type": "model"},
    {"id": "gpt-5.4-2026-03-05", "name": "GPT-5.4", "family": "OpenAI / GPT", "type": "model"},
    {"id": "gpt-5-2025-08-07", "name": "GPT-5 (Flagship)", "family": "OpenAI / GPT", "type": "model"},
    {"id": "gpt-5-mini-2025-08-07", "name": "GPT-5 Mini", "family": "OpenAI / GPT", "type": "model"},
    {"id": "gpt-5-nano-2025-08-07", "name": "GPT-5 Nano", "family": "OpenAI / GPT", "type": "model"},
    {"id": "gpt-5-1-codex-2025-11-13", "name": "GPT-5.1 Codex", "family": "OpenAI / GPT", "type": "model"},
    {"id": "gpt-5-2-2025-12-11", "name": "GPT-5.2", "family": "OpenAI / GPT", "type": "model"},
    {"id": "gpt-4.1", "name": "GPT-4.1", "family": "OpenAI / GPT", "type": "model"},
    {"id": "gpt-4.1-mini", "name": "GPT-4.1 Mini", "family": "OpenAI / GPT", "type": "model"},
    {"id": "o1", "name": "OpenAI o1 Reasoning", "family": "OpenAI / GPT", "type": "model"},
    {"id": "o3-2025-04-16", "name": "OpenAI o3", "family": "OpenAI / GPT", "type": "model"},
    {"id": "o3-mini", "name": "OpenAI o3 Mini", "family": "OpenAI / GPT", "type": "model"},
    {"id": "o4-mini-2025-04-16", "name": "OpenAI o4 Mini", "family": "OpenAI / GPT", "type": "model"},
    {"id": "gpt-router-standard", "name": "GPT Router Standard", "family": "OpenAI / GPT", "type": "router"},

    {"id": "claude-sonnet-4-5-20250929", "name": "Bedrock Claude 4.5 Sonnet", "family": "Claude / Anthropic", "type": "model"},
    {"id": "claude-4-5-sonnet", "name": "Claude 4.5 Sonnet (Direct)", "family": "Claude / Anthropic", "type": "model"},
    {"id": "claude-4-5-sonnet-vertex", "name": "VertexAI Claude Sonnet 4.5", "family": "Claude / Anthropic", "type": "model"},
    {"id": "claude-sonnet-4-6", "name": "Bedrock Claude Sonnet 4.6", "family": "Claude / Anthropic", "type": "model"},
    {"id": "claude-sonnet-4-6-vertex", "name": "VertexAI Claude Sonnet 4.6", "family": "Claude / Anthropic", "type": "model"},
    {"id": "claude-sonnet-5", "name": "Bedrock Claude Sonnet 5", "family": "Claude / Anthropic", "type": "model"},
    {"id": "claude-sonnet-5-5", "name": "Bedrock Claude Sonnet 5.5", "family": "Claude / Anthropic", "type": "model"},
    {"id": "claude-opus-4-5-20251101", "name": "Bedrock Claude Opus 4.5", "family": "Claude / Anthropic", "type": "model"},
    {"id": "claude-opus-4-6-20260205", "name": "Bedrock Claude Opus 4.6", "family": "Claude / Anthropic", "type": "model"},
    {"id": "claude-opus-4-6-vertex", "name": "VertexAI Claude Opus 4.6", "family": "Claude / Anthropic", "type": "model"},
    {"id": "claude-opus-4-7", "name": "Bedrock Claude Opus 4.7", "family": "Claude / Anthropic", "type": "model"},
    {"id": "claude-opus-4-8", "name": "Bedrock Claude Opus 4.8", "family": "Claude / Anthropic", "type": "model"},
    {"id": "claude-opus-5", "name": "Bedrock Claude Opus 5", "family": "Claude / Anthropic", "type": "model"},
    {"id": "claude-opus-5-5", "name": "Bedrock Claude Opus 5.5", "family": "Claude / Anthropic", "type": "model"},
    {"id": "claude-haiku-4-5-20251001", "name": "Bedrock Claude Haiku 4.5", "family": "Claude / Anthropic", "type": "model"},
    {"id": "claude-haiku-5-5", "name": "Bedrock Claude Haiku 5.5", "family": "Claude / Anthropic", "type": "model"},
    {"id": "claude-router-premium", "name": "Claude Router Premium v1", "family": "Claude / Anthropic", "type": "router"},
    {"id": "claude-router-standard", "name": "Claude Router Standard v1", "family": "Claude / Anthropic", "type": "router"},

    {"id": "gemini-3.8-flash", "name": "Gemini 3.8 Flash", "family": "Google Gemini", "type": "model"},
    {"id": "gemini-3.7-flash", "name": "Gemini 3.7 Flash", "family": "Google Gemini", "type": "model"},
    {"id": "gemini-3.6-flash", "name": "Gemini 3.6 Flash", "family": "Google Gemini", "type": "model"},
    {"id": "gemini-3.5-flash", "name": "Gemini 3.5 Flash", "family": "Google Gemini", "type": "model"},
    {"id": "gemini-3-flash", "name": "Gemini 3 Flash", "family": "Google Gemini", "type": "model"},
    {"id": "gemini-3.1-pro", "name": "Gemini 3.1 Pro", "family": "Google Gemini", "type": "model"},
    {"id": "gemini-4-argon", "name": "Gemini 4 Argon", "family": "Google Gemini", "type": "model"},
    {"id": "gemini-3.1-flash-image", "name": "Gemini 3.1 Flash Image", "family": "Google Gemini", "type": "model"},

    {"id": "deepseek-v4-pro", "name": "DeepSeek V4 Pro", "family": "DeepSeek / Otros", "type": "model"},
    {"id": "grok-4.6", "name": "Grok 4.6", "family": "DeepSeek / Otros", "type": "model"},
    {"id": "moonshotai.kimi-k2.5", "name": "Bedrock MoonshotAI Kimi K2.5", "family": "DeepSeek / Otros", "type": "model"},
    {"id": "qwen.qwen3-coder-30b-a3b-v1", "name": "Bedrock Qwen3 Coder 30B", "family": "DeepSeek / Otros", "type": "model"},
    {"id": "qwen.qwen3-coder-480b-a35b-v1", "name": "Bedrock Qwen3 Coder 480B", "family": "DeepSeek / Otros", "type": "model"},
    {"id": "sy-signal-claude-v1", "name": "SY Signal Claude v1", "family": "DeepSeek / Otros", "type": "router"},
    {"id": "sy-signal-gpt-v1", "name": "SY Signal GPT v1", "family": "DeepSeek / Otros", "type": "router"},
]

QUICK_MODELS = [
    {"id": "gpt-6-luna", "label": "GPT-6 Luna"},
    {"id": "claude-sonnet-4-5-20250929", "label": "Claude 4.5"},
    {"id": "claude-opus-5-5", "label": "Opus 5.5"},
    {"id": "gemini-3.8-flash", "label": "Gemini 3.8"},
    {"id": "deepseek-v4-pro", "label": "DeepSeek V4"},
]

DEFAULT_ACTIVE_APP_IDS = ["opencode", "hermes", "deepseek_harness", "claude", "vscode"]

BUILTIN_APP_CATALOG = [
    {
        "id": "opencode",
        "name": "OpenCode Desktop",
        "badge": "Desktop",
        "category": "Desktop",
        "protocol": "openai",
        "desc": "Editor de código inteligente con app Electron y CLI sincronizados.",
        "sync_mode": "script",
        "sync_script": "sync_opencode_configs.mjs",
        "install": {"kind": "feed_exe", "feed": "https://opencode.ai/update/api/latest/desktop/opencode/latest.yml", "base": "https://opencode.ai/update/api/latest/desktop/opencode/", "source": "opencode.ai"},
        "sync_bat": "Sincronizar-OpenCode.bat",
        "open_bat": "Abrir-OpenCode.bat",
        "desktop_exe": os.path.expandvars(r"%LOCALAPPDATA%\Programs\@opencode-aidesktop\opencode-desktop.exe"),
        "shortcut": os.path.expandvars(r"%APPDATA%\Microsoft\Windows\Start Menu\Programs\OpenCode.lnk"),
        "process_names": ["opencode-desktop.exe", "opencode.exe"],
        "can_restart": True,
        "core": True,
    },
    {
        "id": "hermes",
        "name": "Hermes Desktop",
        "badge": "Desktop",
        "category": "Desktop",
        "protocol": "openai",
        "desc": "Agente autónomo multi-paso con Keep-Alive 120s y pool saneado.",
        "sync_mode": "script",
        "sync_script": "sync_hermes_configs.mjs",
        "install": {"kind": "web", "url": "https://github.com/NousResearch/hermes-agent/releases/latest", "source": "GitHub (NousResearch)"},
        "sync_bat": "Sincronizar-Hermes.bat",
        "open_bat": "Abrir-Hermes.bat",
        "desktop_exe": os.path.expandvars(r"%LOCALAPPDATA%\hermes\hermes-agent\apps\desktop\release\win-unpacked\Hermes.exe"),
        "shortcut": os.path.expandvars(r"%APPDATA%\Microsoft\Windows\Start Menu\Programs\Hermes.lnk"),
        "process_names": ["hermes.exe"],
        "can_restart": True,
        "core": True,
    },
    {
        "id": "deepseek_harness",
        "name": "DeepSeek Harness",
        "badge": "Desktop",
        "category": "Desktop",
        "protocol": "openai",
        "desc": "Agente autónomo DeepSeek Harness conectado al gateway local.",
        "sync_mode": "script",
        "sync_script": "sync_deepseek_harness_configs.mjs",
        "install": {"kind": "feed_exe", "feed": "https://download.deepseek.com/dsh-desk/feeds/win-x64/stable.yml", "base": "https://download.deepseek.com/dsh-desk/feeds/win-x64/", "source": "download.deepseek.com"},
        "sync_bat": "Sincronizar-DeepSeekHarness.bat",
        "open_bat": "Abrir-DeepSeekHarness.bat",
        "desktop_exe": os.path.expandvars(r"%LOCALAPPDATA%\Programs\DeepSeek Harness\DeepSeek Harness.exe"),
        "shortcut": os.path.expandvars(r"%APPDATA%\Microsoft\Windows\Start Menu\Programs\DeepSeek Harness.lnk"),
        "process_names": ["deepseek harness.exe"],
        "can_restart": True,
        "core": True,
    },
    {
        "id": "claude",
        "name": "Claude Desktop",
        "badge": "Desktop",
        "category": "Desktop",
        "protocol": "anthropic",
        "desc": "App oficial de Windows enrutada al proxy CodeMie en 127.0.0.1:4001.",
        "sync_mode": "script",
        "sync_script": "sync_claude_configs.mjs",
        "install": {"kind": "winget", "id": "Anthropic.Claude", "fallback_url": "https://claude.ai/download", "source": "winget"},
        "sync_bat": "Sincronizar-ClaudeDesktop.bat",
        "open_bat": "Abrir-ClaudeDesktop.bat",
        "desktop_uri": "shell:AppsFolder\\Claude_pzs8sxrjxfjjc!Claude",
        "shortcut": os.path.expandvars(r"%APPDATA%\Microsoft\Windows\Start Menu\Programs\Claude.lnk"),
        "process_names": ["claude.exe"],
        "can_restart": True,
        "core": True,
    },
    {
        "id": "vscode",
        "name": "Visual Studio Code",
        "badge": "IDE",
        "category": "IDE",
        "protocol": "openai",
        "desc": "Integración Copilot Chat & BYOK con modelos corporativos CodeMie.",
        "sync_mode": "script",
        "sync_script": "sync_vscode_configs.mjs",
        "install": {"kind": "vscode", "api": "https://update.code.visualstudio.com/api/update/win32-x64-user/stable/latest", "source": "code.visualstudio.com"},
        "sync_bat": "Sincronizar-VSCode.bat",
        "open_bat": "Abrir-VSCode.bat",
        "desktop_exe": next(
            (p for p in [
                os.path.expandvars(r"%LOCALAPPDATA%\Programs\Microsoft VS Code\Code.exe"),
                r"C:\Program Files\Microsoft VS Code\Code.exe",
            ] if os.path.exists(p)),
            os.path.expandvars(r"%LOCALAPPDATA%\Programs\Microsoft VS Code\Code.exe"),
        ),
        "shortcut": os.path.expandvars(r"%APPDATA%\Microsoft\Windows\Start Menu\Programs\Visual Studio Code\Visual Studio Code.lnk"),
        "process_names": ["code.exe"],
        "can_restart": False,
        "core": True,
    },
    {
        "id": "claudecode",
        "name": "Claude Code CLI",
        "badge": "CLI",
        "category": "CLI",
        "protocol": "anthropic",
        "desc": "Agente oficial Claude Code en terminal conectado vía ~/.claude/.env.",
        "sync_mode": "script",
        "sync_script": "sync_claudecode_configs.mjs",
        "install": {"kind": "npm", "pkg": "@anthropic-ai/claude-code", "source": "npm"},
        "cli_cmd": "claude",
        "process_names": [],
        "can_restart": False,
    },
    {
        "id": "codex",
        "name": "OpenAI Codex CLI",
        "badge": "CLI",
        "category": "CLI",
        "protocol": "openai",
        "desc": "CLI de OpenAI Codex configurado mediante ~/.codex/config.toml.",
        "sync_mode": "script",
        "sync_script": "sync_codex_configs.mjs",
        "install": {"kind": "npm", "pkg": "@openai/codex", "source": "npm"},
        "cli_cmd": "codex",
        "process_names": [],
        "can_restart": False,
    },
    {
        "id": "aider",
        "name": "Aider CLI",
        "badge": "CLI",
        "category": "CLI",
        "protocol": "openai",
        "desc": "Programación en pareja en terminal mediante ~/.aider.conf.yml.",
        "sync_mode": "script",
        "sync_script": "sync_aider_configs.mjs",
        "install": {"kind": "python_tool", "pkg": "aider-chat", "source": "PyPI"},
        "cli_cmd": "aider",
        "process_names": ["aider.exe"],
        "can_restart": False,
    },
]

DEFAULT_PROFILES = [
    {
        "id": "coding-fast",
        "name": "Coding Rápido",
        "builtin": True,
        "default_model": "gpt-6-luna",
        "models": {},
    },
    {
        "id": "deep-agents",
        "name": "Agentes Potentes",
        "builtin": True,
        "default_model": "gpt-6-luna",
        "models": {
            "hermes": "claude-opus-5-5",
            "deepseek_harness": "claude-opus-5-5",
            "claude": "claude-opus-5-5",
            "opencode": "gpt-6-luna",
            "vscode": "gemini-3.8-flash",
        },
    },
]


class UserRegistry:
    """Gestiona qué apps nativas del catálogo están activas y los perfiles multi-modelo."""

    def __init__(self, base_dir=BASE_DIR):
        self._lock = threading.Lock()
        self._file = os.path.join(base_dir, "user_apps.json")
        self._active_ids = list(DEFAULT_ACTIVE_APP_IDS)
        self._custom_apps = []
        self._custom_profiles = []
        self._load()

    def _valid_builtin_ids(self):
        return {a["id"] for a in BUILTIN_APP_CATALOG}

    def _load(self):
        if not os.path.exists(self._file):
            return
        try:
            with open(self._file, "r", encoding="utf-8") as f:
                data = json.load(f)
            valid = self._valid_builtin_ids()
            act = data.get("active_ids")
            if isinstance(act, list):
                filtered = [str(x).strip() for x in act if str(x).strip() in valid]
                self._active_ids = filtered if filtered else list(DEFAULT_ACTIVE_APP_IDS)
            self._custom_apps = []
            profs = data.get("profiles")
            if isinstance(profs, list):
                self._custom_profiles = [p for p in profs if isinstance(p, dict) and p.get("id")]
        except Exception:
            pass

    def _save(self):
        with self._lock:
            payload = {
                "active_ids": self._active_ids,
                "profiles": self._custom_profiles,
                "updatedAt": time.strftime("%Y-%m-%d %H:%M:%S"),
            }
        try:
            with open(self._file, "w", encoding="utf-8") as f:
                json.dump(payload, f, indent=2, ensure_ascii=False)
        except Exception:
            pass

    def get_all_apps(self):
        with self._lock:
            return [dict(a, is_custom=False) for a in BUILTIN_APP_CATALOG]

    def get_active_ids(self):
        with self._lock:
            return list(self._active_ids)

    def get_active_apps(self):
        all_map = {a["id"]: a for a in self.get_all_apps()}
        with self._lock:
            return [all_map[aid] for aid in self._active_ids if aid in all_map]

    def get_app(self, app_id):
        for a in self.get_all_apps():
            if a["id"] == app_id:
                return a
        return None

    def set_app_active(self, app_id, enabled):
        if not self.get_app(app_id):
            return False
        with self._lock:
            if enabled:
                if app_id not in self._active_ids:
                    self._active_ids.append(app_id)
            else:
                if len(self._active_ids) > 1 and app_id in self._active_ids:
                    self._active_ids.remove(app_id)
        self._save()
        return True

    def get_profiles(self):
        with self._lock:
            return [dict(p) for p in DEFAULT_PROFILES] + [dict(p, builtin=False) for p in self._custom_profiles]

    def get_profile(self, profile_id):
        for p in self.get_profiles():
            if p["id"] == profile_id:
                return p
        return None

    def save_profile(self, name, default_model, models_map):
        clean_name = str(name or "").strip()
        if not clean_name:
            raise ValueError("El nombre del perfil es obligatorio.")
        slug = re.sub(r"[^a-z0-9_-]+", "-", clean_name.lower()).strip("-") or f"prof-{int(time.time())}"
        if any(p["id"] == slug for p in DEFAULT_PROFILES):
            slug = f"{slug}-user"
        prof = {
            "id": slug,
            "name": clean_name,
            "builtin": False,
            "default_model": default_model,
            "models": {k: v for k, v in (models_map or {}).items() if v},
        }
        with self._lock:
            self._custom_profiles = [p for p in self._custom_profiles if p.get("id") != slug]
            self._custom_profiles.append(prof)
        self._save()
        return prof

    def delete_profile(self, profile_id):
        with self._lock:
            before = len(self._custom_profiles)
            self._custom_profiles = [p for p in self._custom_profiles if p.get("id") != profile_id]
            deleted = len(self._custom_profiles) < before
        if deleted:
            self._save()
        return deleted

    def export_state(self):
        with self._lock:
            return {
                "active_ids": list(self._active_ids),
                "custom_profiles": [dict(p) for p in self._custom_profiles],
            }

    def import_state(self, data):
        if not isinstance(data, dict):
            return
        valid = self._valid_builtin_ids()
        with self._lock:
            act = data.get("active_ids")
            if isinstance(act, list):
                filtered = [str(x).strip() for x in act if str(x).strip() in valid]
                self._active_ids = filtered if filtered else list(DEFAULT_ACTIVE_APP_IDS)
            self._custom_apps = []
            profs = data.get("custom_profiles")
            if isinstance(profs, list):
                self._custom_profiles = [dict(p, builtin=False) for p in profs if isinstance(p, dict) and p.get("id") and p.get("name")]
        self._save()


def _scan_uninstall_registry():
    """Escanea entradas relevantes en el Registro Uninstall de Windows (0 subprocesos)."""
    entries = []
    if sys.platform != "win32":
        return entries
    needles = ("opencode", "hermes", "deepseek", "claude", "visual studio code", "codemie")
    try:
        import winreg
        hives = [
            (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Uninstall"),
            (winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\Uninstall"),
            (winreg.HKEY_LOCAL_MACHINE, r"Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
        ]
        for hive, path in hives:
            try:
                with winreg.OpenKey(hive, path, 0, winreg.KEY_READ) as k:
                    idx = 0
                    while True:
                        try:
                            sub = winreg.EnumKey(k, idx)
                            idx += 1
                            with winreg.OpenKey(k, sub, 0, winreg.KEY_READ) as sk:
                                try:
                                    dn = str(winreg.QueryValueEx(sk, "DisplayName")[0] or "").strip()
                                except OSError:
                                    dn = ""
                                hay = f"{sub} {dn}".lower()
                                if not any(nd in hay for nd in needles):
                                    continue

                                def _q(val_name):
                                    try:
                                        return str(winreg.QueryValueEx(sk, val_name)[0] or "").strip()
                                    except OSError:
                                        return ""

                                ver = _q("DisplayVersion")
                                loc = os.path.expandvars(_q("InstallLocation").strip('"').strip("'").rstrip("\\/"))
                                icon = re.sub(r",\s*-?\d+$", "", _q("DisplayIcon").strip('"').strip("'")).strip()
                                icon = os.path.expandvars(icon) if icon else ""
                                entries.append({
                                    "key": sub,
                                    "name": dn,
                                    "version": ver,
                                    "location": loc,
                                    "icon": icon,
                                })
                        except OSError:
                            break
            except OSError:
                pass
    except Exception:
        pass
    return entries


def _read_npm_pkg_version(pkg_rel_parts, cli_cmd=None):
    """Lee package.json de un paquete npm global, priorizando el prefijo activo de shutil.which."""
    home = os.path.expanduser("~")
    roaming = os.environ.get("APPDATA", os.path.join(home, "AppData", "Roaming"))
    roots = []
    if cli_cmd:
        resolved = shutil.which(cli_cmd)
        if resolved:
            cdir = os.path.dirname(os.path.abspath(resolved))
            roots.extend([cdir, os.path.dirname(cdir)])
    roots.extend([
        os.path.join(roaming, "npm"),
        r"C:\Program Files\nodejs",
    ])
    cands = []
    seen = set()
    for root in roots:
        if not root:
            continue
        norm = os.path.normcase(os.path.normpath(root))
        if norm in seen:
            continue
        seen.add(norm)
        pkg = os.path.join(root, "node_modules", *pkg_rel_parts, "package.json")
        if os.path.isfile(pkg):
            try:
                with open(pkg, "r", encoding="utf-8") as f:
                    v = str(json.load(f).get("version", "")).strip()
                if v:
                    if len(cands) == 0 and cli_cmd and shutil.which(cli_cmd):
                        # Si coincide con el prefijo exacto de which(cli_cmd), devolver de inmediato
                        wdir = os.path.normcase(os.path.dirname(os.path.abspath(shutil.which(cli_cmd))))
                        if norm in (wdir, os.path.normcase(os.path.dirname(wdir))):
                            return v
                    cands.append(v)
            except Exception:
                pass
    return pick_higher_version(*cands)


def resolve_app_desktop_exe(app):
    """Resuelve dinámicamente el ejecutable más reciente de una app Desktop/IDE instalada."""
    if not isinstance(app, dict):
        return ""
    aid = app.get("id", "")
    local_app = os.environ.get("LOCALAPPDATA", os.path.join(os.path.expanduser("~"), "AppData", "Local"))

    if aid == "opencode":
        cands = []
        for ent in _scan_uninstall_registry():
            if ent["key"].lower() == "ai.opencode.desktop" or ent["name"].lower() == "opencode":
                if ent["icon"].lower().endswith(".exe"):
                    cands.append(ent["icon"])
                if ent["location"]:
                    cands.append(os.path.join(ent["location"], "opencode-desktop.exe"))
                    cands.append(os.path.join(ent["location"], "OpenCode.exe"))
        cands.extend([
            os.path.join(local_app, "Programs", "@opencode-aidesktop", "opencode-desktop.exe"),
            os.path.join(local_app, "Programs", "@opencode-aidesktop", "OpenCode.exe"),
            os.path.join(local_app, "Programs", "OpenCode", "OpenCode.exe"),
        ])
        for p in cands:
            if p and os.path.isfile(p):
                return p
        return ""

    if aid == "vscode":
        base_dirs = [
            os.path.join(local_app, "Programs", "Microsoft VS Code"),
            r"C:\Program Files\Microsoft VS Code",
        ]
        for ent in _scan_uninstall_registry():
            if "visual studio code" in ent["name"].lower() and ent["location"]:
                base_dirs.append(ent["location"])
        best_exe = ""
        best_key = None
        seen = set()
        for bdir in base_dirs:
            norm = os.path.normcase(os.path.normpath(bdir))
            if not bdir or norm in seen:
                continue
            seen.add(norm)
            exe_p = os.path.join(bdir, "Code.exe")
            if not os.path.isfile(exe_p):
                continue
            ver = ""
            pkg = os.path.join(bdir, "resources", "app", "package.json")
            if os.path.isfile(pkg):
                try:
                    with open(pkg, "r", encoding="utf-8") as f:
                        ver = str(json.load(f).get("version", "")).strip()
                except Exception:
                    pass
            if not ver:
                ver = get_pe_file_version(exe_p)
            key = semver_sort_key(ver)
            if best_key is None or key > best_key:
                best_key = key
                best_exe = exe_p
        return best_exe

    if aid == "deepseek_harness":
        cands = [os.path.join(local_app, "Programs", "DeepSeek Harness", "DeepSeek Harness.exe")]
        for ent in _scan_uninstall_registry():
            if "deepseek" in ent["name"].lower():
                if ent["icon"].lower().endswith(".exe"):
                    cands.append(ent["icon"])
                if ent["location"]:
                    cands.append(os.path.join(ent["location"], "DeepSeek Harness.exe"))
        for p in cands:
            if p and os.path.isfile(p):
                return p
        return ""

    exe = app.get("desktop_exe")
    if exe:
        exp = os.path.expandvars(exe)
        if os.path.exists(exp):
            return exp
    return ""


def is_app_installed(app):
    aid = app.get("id", "")
    if resolve_app_desktop_exe(app):
        return True
    shortcut = app.get("shortcut")
    if shortcut and os.path.exists(os.path.expandvars(shortcut)):
        return True
    cli_cmd = app.get("cli_cmd")
    if cli_cmd and shutil.which(cli_cmd):
        return True
    if aid == "claude":
        if os.path.exists(os.path.expandvars(r"%LOCALAPPDATA%\Claude-3p")) or os.path.exists(os.path.expandvars(r"%APPDATA%\Claude")):
            return True
    if "desktop_uri" in app:
        return _msix_package_installed("Claude_") if aid == "claude" else True
    return False


def _msix_package_installed(prefix):
    """Comprueba en el Registro de Windows si existe un paquete MSIX/Store con ese prefijo."""
    if sys.platform != "win32":
        return False
    try:
        import winreg
        reg_path = r"Software\Classes\Local Settings\Software\Microsoft\Windows\CurrentVersion\AppModel\Repository\Packages"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, reg_path, 0, winreg.KEY_READ) as k:
            idx = 0
            while True:
                try:
                    if winreg.EnumKey(k, idx).startswith(prefix):
                        return True
                    idx += 1
                except OSError:
                    break
    except Exception:
        pass
    return False


def resolve_app_config_dir(app):
    home = os.path.expanduser("~")
    local_app = os.environ.get("LOCALAPPDATA", os.path.join(home, "AppData", "Local"))
    aid = app.get("id", "")

    candidates = {
        "opencode": [os.path.join(home, ".config", "opencode"), os.path.join(home, ".opencode")],
        "hermes": [os.path.join(local_app, "hermes"), os.path.join(home, ".hermes")],
        "deepseek_harness": [os.path.join(home, ".dsh", "profiles", "desktop"), os.path.join(home, ".dsh")],
        "claude": [os.path.join(home, ".claude")],
        "vscode": [os.path.join(home, ".codemie")],
        "claudecode": [os.path.join(home, ".claude")],
        "codex": [os.path.join(home, ".codex")],
        "aider": [os.path.join(home, ".aider"), home],
    }.get(aid, [os.path.join(home, ".codemie")])
    return next((p for p in candidates if os.path.exists(p)), candidates[0])


def read_app_configured_model(app_or_id, base_dir=""):
    """Lee desde disco el modelo configurado en cualquier app nativa del catálogo."""
    home = os.path.expanduser("~")
    local_app = os.environ.get("LOCALAPPDATA", os.path.join(home, "AppData", "Local"))
    app = app_or_id if isinstance(app_or_id, dict) else {"id": str(app_or_id)}
    aid = app.get("id", "")

    try:
        if aid == "opencode":
            for p in [
                os.path.join(home, ".config", "opencode", "opencode.json"),
                os.path.join(home, ".opencode", "opencode.json"),
            ]:
                if os.path.exists(p):
                    with open(p, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    m = str(data.get("model", "")).strip()
                    return m[len("codemie/"):] if m.startswith("codemie/") else (m or None)

        elif aid == "hermes":
            for p in [
                os.path.join(local_app, "hermes", "config.yaml"),
                os.path.join(home, ".hermes", "config.yaml"),
            ]:
                if os.path.exists(p):
                    with open(p, "r", encoding="utf-8") as f:
                        raw = f.read()
                    blk = re.search(r"^model:\s*\r?\n((?:[ \t]+.*\r?\n?)*)", raw, re.MULTILINE)
                    if blk:
                        m = re.search(r"^\s+default:\s*['\"]?([^\s'\"#]+)", blk.group(1), re.MULTILINE)
                        if m:
                            return m.group(1)

        elif aid == "deepseek_harness":
            p = os.path.join(home, ".dsh", "profiles", "desktop", "cordis.patch.yml")
            if os.path.exists(p):
                with open(p, "r", encoding="utf-8") as f:
                    raw = f.read()
                blk = re.search(r"id:\s*agent-default-model\b(.*?)(?=^\s*-\s*id:|\Z)", raw, re.DOTALL | re.MULTILINE)
                if blk:
                    prov_m = re.search(r"^\s+provider:\s*['\"]?([^\s'\"#]+)", blk.group(1), re.MULTILINE)
                    mod_m = re.search(r"^\s+model:\s*['\"]?([^\s'\"#]+)", blk.group(1), re.MULTILINE)
                    if mod_m:
                        prov = prov_m.group(1) if prov_m else ""
                        mod = mod_m.group(1)
                        return mod if (not prov or prov == "codemie") else f"{prov}:{mod}"

        elif aid == "claude":
            p = os.path.join(home, ".claude", "hub-model.json")
            if os.path.exists(p):
                with open(p, "r", encoding="utf-8") as f:
                    return str(json.load(f).get("targetModel", "")).strip() or None

        elif aid == "vscode":
            if base_dir:
                p = os.path.join(base_dir, ".vscode", "settings.json")
                if os.path.exists(p):
                    with open(p, "r", encoding="utf-8") as f:
                        m = str(json.load(f).get("codemie.model", "")).strip()
                    if m:
                        return m
            cfg_p = os.path.join(home, ".codemie", "codemie-cli.config.json")
            if os.path.exists(cfg_p):
                with open(cfg_p, "r", encoding="utf-8") as f:
                    cfg = json.load(f)
                prof = cfg.get("activeProfile", "airun-assistant-vscode")
                return str(cfg.get("profiles", {}).get(prof, {}).get("model", "")).strip() or None

        elif aid == "claudecode":
            p = os.path.join(home, ".claude", ".env")
            if os.path.exists(p):
                with open(p, "r", encoding="utf-8") as f:
                    m = re.search(r"^CLAUDE_MODEL\s*=\s*(.+)$", f.read(), re.MULTILINE)
                    if m:
                        return m.group(1).strip().strip("'\"")

        elif aid == "codex":
            p = os.path.join(home, ".codex", "config.toml")
            if os.path.exists(p):
                with open(p, "r", encoding="utf-8") as f:
                    m = re.search(r'^model\s*=\s*["\']([^"\']+)["\']', f.read(), re.MULTILINE)
                    if m:
                        return m.group(1).strip()

        elif aid == "aider":
            p = os.path.join(home, ".aider.conf.yml")
            if os.path.exists(p):
                with open(p, "r", encoding="utf-8") as f:
                    m = re.search(r"^model:\s*['\"]?([^\s'\"#]+)", f.read(), re.MULTILINE)
                    if m:
                        val = m.group(1).strip()
                        return val[len("openai/"):] if val.startswith("openai/") else val
    except Exception:
        pass
    return None


def detect_local_versions():
    """Detecta versiones instaladas de las apps y CLIs de forma instantánea (< 20ms, 0 subprocesos)."""
    home = os.path.expanduser("~")
    local_app = os.environ.get("LOCALAPPDATA", os.path.join(home, "AppData", "Local"))
    roaming = os.environ.get("APPDATA", os.path.join(home, "AppData", "Roaming"))
    uninst = _scan_uninstall_registry()
    versions = {}

    for key, pkg_parts, cli_cmd in (
        ("codemie_cli", ("@codemieai", "code"), "codemie"),
        ("opencode_cli", ("opencode-ai",), "opencode"),
        ("codex", ("@openai", "codex"), "codex"),
    ):
        v = _read_npm_pkg_version(pkg_parts, cli_cmd=cli_cmd)
        if v:
            versions[key] = v

    # Claude Code CLI: priorizar binario nativo si shutil.which('claude') apunta a .exe, o elegir versión mayor
    cc_npm = _read_npm_pkg_version(("@anthropic-ai", "claude-code"))
    cc_native_paths = []
    which_cc = shutil.which("claude") or ""
    if which_cc.lower().endswith(".exe"):
        cc_native_paths.append(which_cc)
    cc_native_paths.append(os.path.join(home, ".local", "bin", "claude.exe"))
    cc_native = ""
    for cp in cc_native_paths:
        if cp and os.path.isfile(cp):
            cc_native = get_pe_file_version(cp)
            if cc_native:
                break
    if which_cc.lower().endswith(".exe") and cc_native:
        versions["claudecode"] = cc_native
    else:
        best_cc = pick_higher_version(cc_npm, cc_native)
        if best_cc:
            versions["claudecode"] = best_cc

    # DeepSeek Harness: PE binario + Registro Uninstall
    dsh_cands = [get_pe_file_version(os.path.join(local_app, "Programs", "DeepSeek Harness", "DeepSeek Harness.exe"))]
    for ent in uninst:
        if "deepseek" in ent["name"].lower():
            dsh_cands.append(ent["version"])
            if ent["location"]:
                dsh_cands.append(get_pe_file_version(os.path.join(ent["location"], "DeepSeek Harness.exe")))
    best_dsh = pick_higher_version(*dsh_cands)
    if best_dsh:
        versions["deepseek_harness"] = best_dsh

    # OpenCode Desktop: Registro Uninstall + opencode-desktop.dll + opencode-cli.version + fallback v1 OpenCode.exe
    # Nota: NO leer PE de opencode-desktop.exe (es un stub launcher 1.1.1 que no refleja la versión de OpenCode).
    oc_cands = []
    oc_dirs = [os.path.join(local_app, "Programs", "@opencode-aidesktop")]
    for ent in uninst:
        if ent["key"].lower() == "ai.opencode.desktop" or ent["name"].lower() == "opencode":
            oc_cands.append(ent["version"])
            if ent["location"]:
                oc_dirs.append(ent["location"])
    for odir in oc_dirs:
        if not odir or not os.path.isdir(odir):
            continue
        oc_cands.append(get_pe_file_version(os.path.join(odir, "opencode-desktop.dll")))
        vfile = os.path.join(odir, "opencode-cli.version")
        if os.path.isfile(vfile):
            try:
                with open(vfile, "r", encoding="utf-8", errors="replace") as vf:
                    oc_cands.append(vf.readline().strip())
            except Exception:
                pass
        oc_cands.append(get_pe_file_version(os.path.join(odir, "OpenCode.exe")))
    oc_cands.append(get_pe_file_version(os.path.join(local_app, "Programs", "OpenCode", "OpenCode.exe")))
    best_oc = pick_higher_version(*oc_cands)
    if best_oc:
        versions["opencode"] = best_oc

    # Aider CLI: METADATA de uv / pipx / venv activo (0 subprocesos), fallback PE binary
    sp_dirs = [
        os.path.join(roaming, "uv", "tools", "aider-chat", "Lib", "site-packages"),
        os.path.join(local_app, "uv", "tools", "aider-chat", "Lib", "site-packages"),
        os.path.join(home, ".local", "pipx", "venvs", "aider-chat", "Lib", "site-packages"),
    ]
    which_aider = shutil.which("aider")
    if which_aider:
        adir = os.path.dirname(os.path.abspath(which_aider))
        sp_dirs.extend([
            os.path.join(os.path.dirname(adir), "Lib", "site-packages"),
            os.path.join(adir, "Lib", "site-packages"),
        ])
    aider_cands = []
    for sp_dir in sp_dirs:
        if os.path.isdir(sp_dir):
            try:
                for entry in os.listdir(sp_dir):
                    if entry.lower().startswith("aider_chat-") and entry.lower().endswith(".dist-info"):
                        meta = os.path.join(sp_dir, entry, "METADATA")
                        if os.path.isfile(meta):
                            with open(meta, "r", encoding="utf-8", errors="replace") as mf:
                                vm = re.search(r"^Version:\s*([^\r\n]+)", mf.read(2048), re.MULTILINE)
                            if vm:
                                aider_cands.append(vm.group(1).strip())
            except Exception:
                pass
    aider_cands.append(get_pe_file_version(os.path.join(home, ".local", "bin", "aider.exe")))
    best_aider = pick_higher_version(*aider_cands)
    if best_aider:
        versions["aider"] = best_aider

    # Hermes Agent & Desktop: priorizar install-stamp.json real antes de pyproject.toml / package.json
    try:
        h_repo = os.path.join(local_app, "hermes", "hermes-agent")
        h_stamp = os.path.join(h_repo, "install-stamp.json")
        h_pyp = os.path.join(h_repo, "pyproject.toml")
        h_pkg = os.path.join(h_repo, "package.json")
        h_init = os.path.join(h_repo, "hermes_cli", "__init__.py")
        h_ver = ""
        h_rel = ""
        if os.path.exists(h_stamp):
            with open(h_stamp, "r", encoding="utf-8-sig") as f:
                st_data = json.load(f)
            h_ver = str(st_data.get("displayVersion") or st_data.get("baseVersion") or "").strip()
        if (not h_ver or h_ver == "0.0.0") and os.path.exists(h_pyp):
            with open(h_pyp, "r", encoding="utf-8", errors="replace") as f:
                pm = re.search(r'^version\s*=\s*["\']([^"\']+)["\']', f.read(2048), re.MULTILINE)
            if pm and pm.group(1).strip() != "0.0.0":
                h_ver = pm.group(1).strip()
        if (not h_ver or h_ver == "0.0.0") and os.path.exists(h_pkg):
            with open(h_pkg, "r", encoding="utf-8") as f:
                v_pkg = str(json.load(f).get("version", "")).strip()
                if v_pkg and v_pkg != "0.0.0":
                    h_ver = v_pkg
        if not h_ver or h_ver == "0.0.0":
            h_fallback = [
                get_pe_file_version(os.path.join(h_repo, "apps", "desktop", "release", "win-unpacked", "Hermes.exe")),
            ]
            for ent in uninst:
                if "hermes" in ent["name"].lower():
                    h_fallback.append(ent["version"])
            h_ver = pick_higher_version(*h_fallback)
        if os.path.exists(h_init):
            with open(h_init, "r", encoding="utf-8", errors="replace") as f:
                rel_m = re.search(r'__release_date__\s*=\s*["\']([^"\']+)["\']', f.read())
                if rel_m:
                    h_rel = rel_m.group(1).strip()
        if h_ver and h_rel:
            versions["hermes"] = f"{h_ver} ({h_rel})"
        elif h_ver:
            versions["hermes"] = h_ver
        elif h_rel:
            versions["hermes"] = h_rel
    except Exception:
        pass

    # Claude Desktop vía Registro HKCU AppModel + fallback Registro Uninstall / PE
    claude_cands = []
    if sys.platform == "win32":
        try:
            import winreg
            reg_path = r"Software\Classes\Local Settings\Software\Microsoft\Windows\CurrentVersion\AppModel\Repository\Packages"
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, reg_path, 0, winreg.KEY_READ) as k:
                idx = 0
                while True:
                    try:
                        sub = winreg.EnumKey(k, idx)
                        idx += 1
                        m = re.match(r"^Claude_(\d+\.\d+\.\d+(?:\.\d+)?)", sub)
                        if m:
                            claude_cands.append(m.group(1))
                    except OSError:
                        break
        except Exception:
            pass
    for ent in uninst:
        if ent["name"].lower() in ("claude", "claude desktop"):
            claude_cands.append(ent["version"])
    claude_cands.append(get_pe_file_version(os.path.join(local_app, "AnthropicClaude", "claude.exe")))
    best_claude = pick_higher_version(*claude_cands)
    if best_claude:
        versions["claude"] = best_claude

    # Visual Studio Code: comparar todas las instalaciones (User + System + Uninstall) y elegir la mayor
    vsc_dirs = [
        os.path.join(local_app, "Programs", "Microsoft VS Code"),
        r"C:\Program Files\Microsoft VS Code",
    ]
    vsc_cands = []
    for ent in uninst:
        if "visual studio code" in ent["name"].lower():
            vsc_cands.append(ent["version"])
            if ent["location"]:
                vsc_dirs.append(ent["location"])
    for base_vsc in vsc_dirs:
        if not base_vsc:
            continue
        pkg = os.path.join(base_vsc, "resources", "app", "package.json")
        if os.path.isfile(pkg):
            try:
                with open(pkg, "r", encoding="utf-8") as f:
                    vsc_cands.append(str(json.load(f).get("version", "")).strip())
            except Exception:
                pass
        vsc_cands.append(get_pe_file_version(os.path.join(base_vsc, "Code.exe")))
    best_vsc = pick_higher_version(*vsc_cands)
    if best_vsc:
        versions["vscode"] = best_vsc

    return versions
