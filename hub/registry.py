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
from hub.win32_utils import get_pe_file_version, parse_ver_tuple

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
        "desktop_exe": os.path.expandvars(r"%LOCALAPPDATA%\Programs\@opencode-aidesktop\OpenCode.exe"),
        "shortcut": os.path.expandvars(r"%APPDATA%\Microsoft\Windows\Start Menu\Programs\OpenCode.lnk"),
        "process_names": ["opencode.exe"],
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
                r"C:\Program Files\Microsoft VS Code\Code.exe",
                os.path.expandvars(r"%LOCALAPPDATA%\Programs\Microsoft VS Code\Code.exe"),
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


def is_app_installed(app):
    aid = app.get("id", "")
    exe = app.get("desktop_exe")
    if exe and os.path.exists(os.path.expandvars(exe)):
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
    """Detecta versiones instaladas de las apps y CLIs de forma instantánea (< 15ms, 0 subprocesos)."""
    home = os.path.expanduser("~")
    local_app = os.environ.get("LOCALAPPDATA", os.path.join(home, "AppData", "Local"))
    roaming = os.environ.get("APPDATA", os.path.join(home, "AppData", "Roaming"))
    versions = {}

    npm_pkgs = [
        ("codemie_cli", os.path.join(roaming, "npm", "node_modules", "@codemieai", "code", "package.json")),
        ("opencode_cli", os.path.join(roaming, "npm", "node_modules", "opencode-ai", "package.json")),
        ("codex", os.path.join(roaming, "npm", "node_modules", "@openai", "codex", "package.json")),
        ("claudecode", os.path.join(roaming, "npm", "node_modules", "@anthropic-ai", "claude-code", "package.json")),
    ]
    for key, pkg in npm_pkgs:
        try:
            if os.path.exists(pkg):
                with open(pkg, "r", encoding="utf-8") as f:
                    v = str(json.load(f).get("version", "")).strip()
                if v:
                    versions[key] = v
        except Exception:
            pass

    if "claudecode" not in versions:
        v = get_pe_file_version(os.path.join(home, ".local", "bin", "claude.exe"))
        if v:
            versions["claudecode"] = v

    for key, exe_path in [
        ("deepseek_harness", os.path.join(local_app, "Programs", "DeepSeek Harness", "DeepSeek Harness.exe")),
    ]:
        v = get_pe_file_version(exe_path)
        if v:
            versions[key] = v

    # OpenCode Desktop: comparar @opencode-aidesktop vs OpenCode y usar la versión mayor
    best_oc = ""
    for oc_exe in (
        os.path.join(local_app, "Programs", "@opencode-aidesktop", "OpenCode.exe"),
        os.path.join(local_app, "Programs", "OpenCode", "OpenCode.exe"),
    ):
        v = get_pe_file_version(oc_exe)
        if v and (not best_oc or parse_ver_tuple(v) > parse_ver_tuple(best_oc)):
            best_oc = v
    if best_oc:
        versions["opencode"] = best_oc

    # Aider CLI: METADATA de uv / pipx (0 subprocesos), fallback PE binary
    aider_ver = ""
    for sp_dir in (
        os.path.join(roaming, "uv", "tools", "aider-chat", "Lib", "site-packages"),
        os.path.join(local_app, "uv", "tools", "aider-chat", "Lib", "site-packages"),
        os.path.join(home, ".local", "pipx", "venvs", "aider-chat", "Lib", "site-packages"),
    ):
        if os.path.isdir(sp_dir):
            try:
                for entry in os.listdir(sp_dir):
                    if entry.lower().startswith("aider_chat-") and entry.lower().endswith(".dist-info"):
                        meta = os.path.join(sp_dir, entry, "METADATA")
                        if os.path.isfile(meta):
                            with open(meta, "r", encoding="utf-8", errors="replace") as mf:
                                vm = re.search(r"^Version:\s*([^\r\n]+)", mf.read(2048), re.MULTILINE)
                            if vm:
                                aider_ver = vm.group(1).strip()
                                break
            except Exception:
                pass
        if aider_ver:
            break
    if not aider_ver:
        aider_ver = get_pe_file_version(os.path.join(home, ".local", "bin", "aider.exe"))
    if aider_ver:
        versions["aider"] = aider_ver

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
                h_ver = str(json.load(f).get("version", "")).strip()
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

    # Claude Desktop vía Registro HKCU AppModel
    if sys.platform == "win32":
        try:
            import winreg
            reg_path = r"Software\Classes\Local Settings\Software\Microsoft\Windows\CurrentVersion\AppModel\Repository\Packages"
            best_claude = ""
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, reg_path, 0, winreg.KEY_READ) as k:
                idx = 0
                while True:
                    try:
                        sub = winreg.EnumKey(k, idx)
                        idx += 1
                        m = re.match(r"^Claude_(\d+\.\d+\.\d+(?:\.\d+)?)", sub)
                        if m:
                            cand = m.group(1)
                            if not best_claude or parse_ver_tuple(cand) > parse_ver_tuple(best_claude):
                                best_claude = cand
                    except OSError:
                        break
            if best_claude:
                versions["claude"] = best_claude
        except Exception:
            pass

    for base_vsc in [
        os.path.join(local_app, "Programs", "Microsoft VS Code"),
        r"C:\Program Files\Microsoft VS Code",
    ]:
        pkg = os.path.join(base_vsc, "resources", "app", "package.json")
        if os.path.exists(pkg):
            try:
                with open(pkg, "r", encoding="utf-8") as f:
                    versions["vscode"] = str(json.load(f).get("version", "")).strip()
                break
            except Exception:
                pass
        v = get_pe_file_version(os.path.join(base_vsc, "Code.exe"))
        if v:
            versions["vscode"] = v
            break

    return versions
