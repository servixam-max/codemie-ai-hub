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
        "id": "cursor",
        "name": "Grok Build (ex-Cursor)",
        "badge": "IDE",
        "category": "IDE",
        "protocol": "openai",
        "desc": "Grok Build CLI conecta directo a :4001 (.grok/config.toml). En Cursor Desktop usa Continue.dev o Cline (su chat nativo pasa por nube).",
        "sync_mode": "script",
        "sync_script": "sync_cursor_configs.mjs",
        "desktop_exe": next(
            (p for p in [
                os.path.expandvars(r"%LOCALAPPDATA%\Programs\Grok Build\Grok Build.exe"),
                os.path.expandvars(r"%LOCALAPPDATA%\Programs\grok-build\Grok Build.exe"),
                os.path.expandvars(r"%LOCALAPPDATA%\Programs\cursor\Cursor.exe"),
            ] if os.path.exists(p)),
            os.path.expandvars(r"%LOCALAPPDATA%\Programs\cursor\Cursor.exe"),
        ),
        "cli_cmd": "grok" if shutil.which("grok") else "cursor",
        "process_names": ["grok build.exe", "grok-build.exe", "grok.exe", "cursor.exe"],
        "can_restart": True,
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
        "cli_cmd": "aider",
        "process_names": ["aider.exe"],
        "can_restart": False,
    },
    {
        "id": "continue_dev",
        "name": "Continue.dev",
        "badge": "IDE",
        "category": "IDE",
        "protocol": "openai",
        "desc": "Extensión open-source para VS Code / JetBrains vía ~/.continue/config.yaml.",
        "sync_mode": "continue_yaml",
        "config_path": os.path.join(os.path.expanduser("~"), ".continue", "config.yaml"),
        "process_names": [],
        "can_restart": False,
    },
    {
        "id": "windsurf",
        "name": "Windsurf IDE",
        "badge": "IDE",
        "category": "IDE",
        "protocol": "openai",
        "desc": "IDE agéntico conectado al proxy local mediante settings.json y .env.",
        "sync_mode": "windsurf_json",
        "desktop_exe": os.path.expandvars(r"%LOCALAPPDATA%\Programs\Windsurf\Windsurf.exe"),
        "cli_cmd": "windsurf",
        "process_names": ["windsurf.exe"],
        "can_restart": True,
    },
    {
        "id": "cline_roo",
        "name": "Cline / Roo Code",
        "badge": "IDE",
        "category": "IDE",
        "protocol": "openai",
        "desc": "Extensiones autónomas de VS Code con guía rápida y referencia de proxy.",
        "sync_mode": "manual_copy",
        "process_names": [],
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
    """Gestiona qué apps del catálogo están activas, apps personalizadas y perfiles."""

    def __init__(self, base_dir=BASE_DIR):
        self._lock = threading.Lock()
        self._file = os.path.join(base_dir, "user_apps.json")
        self._active_ids = list(DEFAULT_ACTIVE_APP_IDS)
        self._custom_apps = []
        self._custom_profiles = []
        self._load()

    def _load(self):
        if not os.path.exists(self._file):
            return
        try:
            with open(self._file, "r", encoding="utf-8") as f:
                data = json.load(f)
            act = data.get("active_ids")
            if isinstance(act, list) and act:
                self._active_ids = [str(x).strip() for x in act if str(x).strip()]
            cust = data.get("custom_apps")
            if isinstance(cust, list):
                self._custom_apps = [c for c in cust if isinstance(c, dict) and c.get("id")]
            profs = data.get("profiles")
            if isinstance(profs, list):
                self._custom_profiles = [p for p in profs if isinstance(p, dict) and p.get("id")]
        except Exception:
            pass

    def _save(self):
        with self._lock:
            payload = {
                "active_ids": self._active_ids,
                "custom_apps": self._custom_apps,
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
            builtins = [dict(a, is_custom=False) for a in BUILTIN_APP_CATALOG]
            customs = [dict(a, is_custom=True) for a in self._custom_apps]
            return builtins + customs

    def get_active_ids(self):
        with self._lock:
            return list(self._active_ids)

    def get_active_apps(self):
        all_map = {a["id"]: a for a in self.get_all_apps()}
        with self._lock:
            out = []
            for aid in self._active_ids:
                if aid in all_map:
                    out.append(all_map[aid])
            return out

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

    def upsert_custom_app(self, raw):
        name = str(raw.get("name", "")).strip()
        if not name:
            raise ValueError("El nombre de la aplicación es obligatorio.")
        raw_id = str(raw.get("id", "")).strip() or name
        slug = re.sub(r"[^a-z0-9_-]+", "-", raw_id.lower()).strip("-") or f"custom-{int(time.time())}"
        if any(b["id"] == slug for b in BUILTIN_APP_CATALOG):
            slug = f"{slug}-custom"

        badge = str(raw.get("badge", "Desktop")).strip()
        if badge not in ("Desktop", "IDE", "CLI"):
            badge = "Desktop"
        protocol = "anthropic" if str(raw.get("protocol", "")).lower() == "anthropic" else "openai"
        fmt = str(raw.get("config_format", "launch_env")).strip().lower()
        if fmt not in ("launch_env", "env", "json", "yaml", "toml"):
            fmt = "launch_env"

        launch_cmd = str(raw.get("launch_cmd", "")).strip()
        proc_names = []
        if launch_cmd.lower().endswith(".exe"):
            proc_names.append(os.path.basename(launch_cmd).lower())

        app_obj = {
            "id": slug,
            "name": name,
            "badge": badge,
            "category": badge,
            "protocol": protocol,
            "desc": str(raw.get("desc", "")).strip() or f"Integración personalizada ({protocol.upper()}) vía proxy local 4001.",
            "sync_mode": "declarative",
            "launch_cmd": launch_cmd,
            "config_format": fmt,
            "config_path": str(raw.get("config_path", "")).strip(),
            "base_url_key": str(raw.get("base_url_key", "")).strip() or ("ANTHROPIC_BASE_URL" if protocol == "anthropic" else "OPENAI_BASE_URL"),
            "api_key_key": str(raw.get("api_key_key", "")).strip() or ("ANTHROPIC_API_KEY" if protocol == "anthropic" else "OPENAI_API_KEY"),
            "model_key": str(raw.get("model_key", "")).strip() or "model",
            "saved_model": str(raw.get("saved_model", "")).strip(),
            "process_names": proc_names,
            "can_restart": bool(proc_names),
            "is_custom": True,
        }

        with self._lock:
            self._custom_apps = [c for c in self._custom_apps if c.get("id") != slug]
            self._custom_apps.append(app_obj)
            if slug not in self._active_ids:
                self._active_ids.append(slug)
        self._save()
        return app_obj

    def update_custom_saved_model(self, app_id, model_id):
        changed = False
        with self._lock:
            for c in self._custom_apps:
                if c.get("id") == app_id:
                    c["saved_model"] = model_id
                    changed = True
                    break
        if changed:
            self._save()
        return changed

    def delete_custom_app(self, app_id):
        with self._lock:
            before = len(self._custom_apps)
            self._custom_apps = [c for c in self._custom_apps if c.get("id") != app_id]
            if app_id in self._active_ids:
                self._active_ids.remove(app_id)
            deleted = len(self._custom_apps) < before
        if deleted:
            self._save()
        return deleted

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
                "custom_apps": [dict(c) for c in self._custom_apps],
                "custom_profiles": [dict(p) for p in self._custom_profiles],
            }

    def import_state(self, data):
        if not isinstance(data, dict):
            return
        with self._lock:
            act = data.get("active_ids")
            if isinstance(act, list) and act:
                self._active_ids = [str(x).strip() for x in act if str(x).strip()]
            cust = data.get("custom_apps")
            if isinstance(cust, list):
                self._custom_apps = [dict(c, is_custom=True) for c in cust if isinstance(c, dict) and c.get("id") and c.get("name")]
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
    launch_cmd = app.get("launch_cmd")
    if launch_cmd:
        exp = os.path.expandvars(launch_cmd)
        if os.path.exists(exp) or shutil.which(launch_cmd.split()[0]):
            return True
    home = os.path.expanduser("~")
    if aid == "claude":
        if os.path.exists(os.path.expandvars(r"%LOCALAPPDATA%\Claude-3p")) or os.path.exists(os.path.expandvars(r"%APPDATA%\Claude")):
            return True
    if "desktop_uri" in app:
        return True
    if aid == "cursor":
        for p in (
            os.path.join(home, ".grok", "bin", "grok.exe"),
            os.path.join(home, ".grok", "config.toml"),
            os.path.expandvars(r"%LOCALAPPDATA%\Programs\Grok Build\Grok Build.exe"),
            os.path.expandvars(r"%LOCALAPPDATA%\Programs\grok-build\Grok Build.exe"),
            os.path.expandvars(r"%LOCALAPPDATA%\Programs\cursor\Cursor.exe"),
        ):
            if os.path.exists(p):
                return True
        if shutil.which("grok") or shutil.which("cursor"):
            return True
    if aid == "continue_dev" and os.path.exists(os.path.join(home, ".continue")):
        return True
    if aid == "cline_roo":
        ext_dir = os.path.join(home, ".vscode", "extensions")
        if os.path.isdir(ext_dir):
            try:
                for d in os.listdir(ext_dir):
                    if "cline" in d.lower() or "roo" in d.lower():
                        return True
            except Exception:
                pass
    return bool(app.get("is_custom"))


def resolve_app_config_dir(app):
    home = os.path.expanduser("~")
    local_app = os.environ.get("LOCALAPPDATA", os.path.join(home, "AppData", "Local"))
    roaming = os.environ.get("APPDATA", os.path.join(home, "AppData", "Roaming"))
    aid = app.get("id", "")

    if app.get("config_path"):
        p = os.path.dirname(os.path.expandvars(os.path.expanduser(app["config_path"])))
        if p:
            return p

    candidates = {
        "opencode": [os.path.join(home, ".config", "opencode"), os.path.join(home, ".opencode")],
        "hermes": [os.path.join(local_app, "hermes"), os.path.join(home, ".hermes")],
        "deepseek_harness": [os.path.join(home, ".dsh", "profiles", "desktop"), os.path.join(home, ".dsh")],
        "claude": [os.path.join(home, ".claude")],
        "vscode": [os.path.join(home, ".codemie")],
        "cursor": [
            os.path.join(roaming, "Cursor", "User"),
            os.path.join(home, ".grok"),
            os.path.join(home, ".cursor"),
        ],
        "claudecode": [os.path.join(home, ".claude")],
        "codex": [os.path.join(home, ".codex")],
        "aider": [os.path.join(home, ".aider"), home],
        "continue_dev": [os.path.join(home, ".continue")],
        "windsurf": [os.path.join(roaming, "Windsurf", "User"), os.path.join(home, ".windsurf")],
        "cline_roo": [os.path.join(home, ".codemie")],
    }.get(aid, [os.path.join(home, ".codemie")])
    return next((p for p in candidates if os.path.exists(p)), candidates[0])


def read_app_configured_model(app_or_id, base_dir=""):
    """Lee desde disco el modelo configurado en cualquier app del catálogo o personalizada."""
    home = os.path.expanduser("~")
    local_app = os.environ.get("LOCALAPPDATA", os.path.join(home, "AppData", "Local"))
    roaming = os.environ.get("APPDATA", os.path.join(home, "AppData", "Roaming"))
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

        elif aid == "cursor":
            grok_toml = os.path.join(home, ".grok", "config.toml")
            if os.path.exists(grok_toml):
                with open(grok_toml, "r", encoding="utf-8") as f:
                    raw_toml = f.read()
                sec_m = re.search(r"(?ims)^\[model\.codemie\]\s*(.*?)(?=^\[|\Z)", raw_toml)
                search_src = sec_m.group(1) if sec_m else raw_toml
                gm = re.search(r'^model\s*=\s*["\']([^"\']+)["\']', search_src, re.MULTILINE)
                if gm:
                    return gm.group(1).strip()
            p = os.path.join(roaming, "Cursor", "User", "settings.json")
            if os.path.exists(p):
                with open(p, "r", encoding="utf-8") as f:
                    m_cur = str(json.load(f).get("cursor.chat.defaultModel", "")).strip()
                if m_cur:
                    return m_cur
            return None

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

        elif aid == "continue_dev":
            p = os.path.join(home, ".continue", "config.yaml")
            if os.path.exists(p):
                with open(p, "r", encoding="utf-8") as f:
                    raw = f.read()
                m = re.search(r"name:\s*CodeMie[^\n]*\n(?:[ \t]+.*\n)*?[ \t]+model:\s*['\"]?([^\s'\"#]+)", raw)
                if m:
                    return m.group(1).strip()

        elif aid == "windsurf":
            p = os.path.join(roaming, "Windsurf", "User", "settings.json")
            if os.path.exists(p):
                with open(p, "r", encoding="utf-8") as f:
                    d = json.load(f)
                return str(d.get("windsurf.model") or d.get("codemie.model") or "").strip() or None

        elif aid == "cline_roo":
            p = os.path.join(home, ".codemie", "cline-roo-proxy.json")
            if os.path.exists(p):
                with open(p, "r", encoding="utf-8") as f:
                    return str(json.load(f).get("model", "")).strip() or None

        elif app.get("is_custom") or app.get("sync_mode") == "declarative":
            if app.get("saved_model"):
                return app["saved_model"]
            cfg_path = os.path.expandvars(os.path.expanduser(app.get("config_path", "")))
            fmt = app.get("config_format", "launch_env")
            mkey = app.get("model_key", "model")
            if cfg_path and os.path.exists(cfg_path):
                with open(cfg_path, "r", encoding="utf-8", errors="replace") as f:
                    raw = f.read()
                if fmt == "json":
                    cur = json.loads(raw)
                    for part in mkey.split("."):
                        if isinstance(cur, dict):
                            cur = cur.get(part)
                        else:
                            cur = None
                    return str(cur).strip() if cur else None
                if fmt == "env":
                    m = re.search(rf"^{re.escape(mkey)}\s*=\s*(.+)$", raw, re.MULTILINE)
                    if m:
                        return m.group(1).strip().strip("'\"")
                if fmt in ("yaml", "toml"):
                    sep = ":" if fmt == "yaml" else "="
                    m = re.search(rf"^{re.escape(mkey.split('.')[-1])}\s*{sep}\s*['\"]?([^\s'\"#]+)", raw, re.MULTILINE)
                    if m:
                        return m.group(1).strip()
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
        ("opencode", os.path.join(local_app, "Programs", "@opencode-aidesktop", "OpenCode.exe")),
        ("deepseek_harness", os.path.join(local_app, "Programs", "DeepSeek Harness", "DeepSeek Harness.exe")),
        ("aider", os.path.join(home, ".local", "bin", "aider.exe")),
        ("windsurf", os.path.join(local_app, "Programs", "Windsurf", "Windsurf.exe")),
    ]:
        v = get_pe_file_version(exe_path)
        if v:
            versions[key] = v

    # Grok Build (ex-Cursor)
    for pkg_p in [
        os.path.join(local_app, "Programs", "Grok Build", "resources", "app", "package.json"),
        os.path.join(local_app, "Programs", "grok-build", "resources", "app", "package.json"),
        os.path.join(local_app, "Programs", "cursor", "resources", "app", "package.json"),
    ]:
        if os.path.exists(pkg_p):
            try:
                with open(pkg_p, "r", encoding="utf-8") as f:
                    versions["cursor"] = str(json.load(f).get("version", "")).strip()
                break
            except Exception:
                pass
    if "cursor" not in versions:
        for exe_p in [
            os.path.join(local_app, "Programs", "Grok Build", "Grok Build.exe"),
            os.path.join(local_app, "Programs", "grok-build", "Grok Build.exe"),
            os.path.join(local_app, "Programs", "cursor", "Cursor.exe"),
        ]:
            v = get_pe_file_version(exe_p)
            if v:
                versions["cursor"] = v
                break

    # Hermes Agent & Desktop
    try:
        h_repo = os.path.join(local_app, "hermes", "hermes-agent")
        h_pkg = os.path.join(h_repo, "package.json")
        h_init = os.path.join(h_repo, "hermes_cli", "__init__.py")
        h_ver = ""
        h_rel = ""
        if os.path.exists(h_pkg):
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
