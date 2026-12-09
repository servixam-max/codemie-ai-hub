#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CodeMie AI Hub v4.1 — Suite Desktop Launcher (WebView2 + Monochrome UI)
==============================================================================
Interfaz nativa moderna sobre Microsoft Edge WebView2 (pywebview) con estética
monocromática minimalista, bandeja del sistema (pystray) y Guardián 24/7.
==============================================================================
"""

import os
import sys
import subprocess
import threading
import concurrent.futures
import time
import re
import json
import shutil
import webbrowser
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import webview

try:
    import pystray
    from PIL import Image, ImageDraw
    HAS_TRAY = True
except Exception:
    HAS_TRAY = False

# ==============================================================================
# CONFIGURACIÓN DE WINDOWS: SUPRESIÓN DE CONSOLA CMD
# ==============================================================================
if sys.platform == "win32":
    try:
        import ctypes
        hwnd_console = ctypes.windll.kernel32.GetConsoleWindow()
        if hwnd_console:
            ctypes.windll.user32.ShowWindow(hwnd_console, 0)  # 0 = SW_HIDE
    except Exception:
        pass

CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0
_PATH_REFRESHED = False


def refresh_windows_path(force=False):
    """Refresca PATH desde el Registro de Windows (cacheado) y garantiza Node.js y npm global."""
    global _PATH_REFRESHED
    if sys.platform != "win32":
        return os.environ.get("PATH", "")
    if _PATH_REFRESHED and not force:
        return os.environ.get("PATH", "")

    parts = [
        r"C:\Program Files\nodejs",
        os.path.join(os.environ.get("APPDATA", ""), "npm"),
    ]
    try:
        import winreg
        for root_key, sub_key in [
            (winreg.HKEY_CURRENT_USER, r"Environment"),
            (winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"),
        ]:
            try:
                with winreg.OpenKey(root_key, sub_key, 0, winreg.KEY_READ) as k:
                    val, _ = winreg.QueryValueEx(k, "Path")
                    if val:
                        parts.extend(os.path.expandvars(val).split(";"))
            except Exception:
                pass
    except Exception:
        pass

    parts.extend(os.environ.get("PATH", "").split(";"))

    seen = set()
    cleaned = []
    for p in parts:
        p = p.strip()
        if not p:
            continue
        norm = p.rstrip("\\/").lower()
        if norm and norm not in seen:
            seen.add(norm)
            cleaned.append(p)

    new_path = ";".join(cleaned)
    os.environ["PATH"] = new_path
    _PATH_REFRESHED = True
    return new_path


refresh_windows_path()

# ==============================================================================
# UTILIDADES NATIVAS DE DIAGNÓSTICO, VERSIONES Y CONFIGURACIÓN REAL POR APP
# ==============================================================================
HUB_USER_AGENT = "CodeMie-AI-Hub/4.1"
_NO_PROXY_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _http_get_json(url, headers=None, timeout=3.0, bypass_proxy=True):
    """Realiza HTTP GET JSON con User-Agent explícito y bypass opcional de proxy del sistema."""
    hdrs = {
        "User-Agent": HUB_USER_AGENT,
        "Accept": "application/json",
    }
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, headers=hdrs)
    opener = _NO_PROXY_OPENER if bypass_proxy else urllib.request.build_opener()
    t0 = time.perf_counter()
    with opener.open(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8", errors="replace")
        ms = int((time.perf_counter() - t0) * 1000)
        data = json.loads(raw) if raw.strip() else {}
        return resp.status, data, ms


def _format_uptime(iso_started_at):
    """Formatea un timestamp ISO UTC de inicio a duración compacta legible."""
    if not iso_started_at:
        return ""
    try:
        s = str(iso_started_at).strip()
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        secs = max(0, int((datetime.now(timezone.utc) - dt).total_seconds()))
        days, rem = divmod(secs, 86400)
        hours, rem = divmod(rem, 3600)
        mins, _ = divmod(rem, 60)
        if days > 0:
            return f"{days}d {hours}h"
        if hours > 0:
            return f"{hours}h {mins}m"
        return f"{max(1, mins)}m"
    except Exception:
        return ""


def get_pe_file_version(exe_path):
    """Lee ProductVersion/FileVersion de un ejecutable Windows vía Win32 API."""
    if sys.platform != "win32" or not exe_path or not os.path.exists(exe_path):
        return ""
    try:
        import ctypes
        from ctypes import wintypes
        ver = ctypes.windll.version
        size = ver.GetFileVersionInfoSizeW(exe_path, None)
        if not size:
            return ""
        buf = ctypes.create_string_buffer(size)
        if not ver.GetFileVersionInfoW(exe_path, 0, size, buf):
            return ""
        p_val = ctypes.c_void_p()
        l_val = wintypes.UINT()
        if not ver.VerQueryValueW(buf, "\\", ctypes.byref(p_val), ctypes.byref(l_val)):
            return ""

        class VS_FIXEDFILEINFO(ctypes.Structure):
            _fields_ = [
                ("dwSignature", wintypes.DWORD),
                ("dwStrucVersion", wintypes.DWORD),
                ("dwFileVersionMS", wintypes.DWORD),
                ("dwFileVersionLS", wintypes.DWORD),
                ("dwProductVersionMS", wintypes.DWORD),
                ("dwProductVersionLS", wintypes.DWORD),
                ("dwFileFlagsMask", wintypes.DWORD),
                ("dwFileFlags", wintypes.DWORD),
                ("dwFileOS", wintypes.DWORD),
                ("dwFileType", wintypes.DWORD),
                ("dwFileSubtype", wintypes.DWORD),
                ("dwFileDateMS", wintypes.DWORD),
                ("dwFileDateLS", wintypes.DWORD),
            ]

        info = ctypes.cast(p_val, ctypes.POINTER(VS_FIXEDFILEINFO)).contents
        ms = info.dwProductVersionMS or info.dwFileVersionMS
        ls = info.dwProductVersionLS or info.dwFileVersionLS
        major = (ms >> 16) & 0xFFFF
        minor = ms & 0xFFFF
        build = (ls >> 16) & 0xFFFF
        if major == 0 and minor == 0 and build == 0:
            return ""
        return f"{major}.{minor}.{build}"
    except Exception:
        return ""


def get_running_processes():
    """Devuelve un set en minúsculas con los nombres .exe en ejecución."""
    if sys.platform != "win32":
        return set()
    try:
        res = subprocess.run(
            ["tasklist", "/FO", "CSV", "/NH"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=4,
            creationflags=CREATE_NO_WINDOW,
        )
        procs = set()
        for line in res.stdout.splitlines():
            line = line.strip()
            if not line or not line.startswith('"'):
                continue
            name = line.split('","', 1)[0].lstrip('"').strip().lower()
            if name:
                procs.add(name)
        return procs
    except Exception:
        return set()


def read_app_configured_model(app_id, base_dir=""):
    """Lee desde disco el modelo real configurado en cada aplicación (sin subprocesos)."""
    home = os.path.expanduser("~")
    local_app = os.environ.get("LOCALAPPDATA", os.path.join(home, "AppData", "Local"))
    try:
        if app_id == "opencode":
            for p in [
                os.path.join(home, ".config", "opencode", "opencode.json"),
                os.path.join(home, ".opencode", "opencode.json"),
            ]:
                if os.path.exists(p):
                    with open(p, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    m = str(data.get("model", "")).strip()
                    if m.startswith("codemie/"):
                        return m[len("codemie/"):]
                    return m or None

        elif app_id == "hermes":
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

        elif app_id == "deepseek_harness":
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
                        if not prov or prov == "codemie":
                            return mod
                        return f"{prov}:{mod}"

        elif app_id == "claude":
            p = os.path.join(home, ".claude", "hub-model.json")
            if os.path.exists(p):
                with open(p, "r", encoding="utf-8") as f:
                    data = json.load(f)
                return str(data.get("targetModel", "")).strip() or None

        elif app_id == "vscode":
            candidates = []
            if base_dir:
                candidates.append(os.path.join(base_dir, ".vscode", "settings.json"))
            for p in candidates:
                if os.path.exists(p):
                    with open(p, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    m = str(data.get("codemie.model", "")).strip()
                    if m:
                        return m
            cfg_p = os.path.join(home, ".codemie", "codemie-cli.config.json")
            if os.path.exists(cfg_p):
                with open(cfg_p, "r", encoding="utf-8") as f:
                    cfg = json.load(f)
                prof = cfg.get("activeProfile", "airun-assistant-vscode")
                m = str(cfg.get("profiles", {}).get(prof, {}).get("model", "")).strip()
                if m:
                    return m
    except Exception:
        pass
    return None


def detect_local_versions(include_cli=False):
    """Detecta versiones instaladas de las apps y del CLI CodeMie de forma instantánea."""
    home = os.path.expanduser("~")
    local_app = os.environ.get("LOCALAPPDATA", os.path.join(home, "AppData", "Local"))
    roaming = os.environ.get("APPDATA", os.path.join(home, "AppData", "Roaming"))
    versions = {}

    try:
        cm_pkg = os.path.join(roaming, "npm", "node_modules", "@codemieai", "code", "package.json")
        if os.path.exists(cm_pkg):
            with open(cm_pkg, "r", encoding="utf-8") as f:
                versions["codemie_cli"] = str(json.load(f).get("version", "")).strip()
    except Exception:
        pass

    oc_exe = os.path.join(local_app, "Programs", "@opencode-aidesktop", "OpenCode.exe")
    v = get_pe_file_version(oc_exe)
    if v:
        versions["opencode"] = v

    try:
        oc_pkg = os.path.join(roaming, "npm", "node_modules", "opencode-ai", "package.json")
        if os.path.exists(oc_pkg):
            with open(oc_pkg, "r", encoding="utf-8") as f:
                oc_cli_v = str(json.load(f).get("version", "")).strip()
            if oc_cli_v:
                versions["opencode_cli"] = oc_cli_v
    except Exception:
        pass

    # Hermes Agent & Desktop desde disco (< 2ms, sin subproceso)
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

    dsh_exe = os.path.join(local_app, "Programs", "DeepSeek Harness", "DeepSeek Harness.exe")
    v = get_pe_file_version(dsh_exe)
    if v:
        versions["deepseek_harness"] = v

    # Claude Desktop vía Registro HKCU AppModel (no requiere permisos admin)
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
                            if not best_claude or _parse_ver_tuple(cand) > _parse_ver_tuple(best_claude):
                                best_claude = cand
                    except OSError:
                        break
            if best_claude:
                versions["claude"] = best_claude
        except Exception:
            pass

    if "claude" not in versions:
        try:
            winapps = r"C:\Program Files\WindowsApps"
            if os.path.isdir(winapps):
                for entry in os.listdir(winapps):
                    m = re.match(r"Claude_(\d+\.\d+\.\d+(?:\.\d+)?)", entry)
                    if m:
                        versions["claude"] = m.group(1)
                        break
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

    if include_cli:
        if "hermes" not in versions:
            try:
                res = subprocess.run(
                    "hermes --version",
                    shell=True,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=6,
                    creationflags=CREATE_NO_WINDOW,
                )
                m = re.search(r"v(\d+\.\d+\.\d+(?:\s*\([^)]+\))?)", res.stdout + res.stderr)
                if m:
                    versions["hermes"] = m.group(1)
            except Exception:
                pass
        if "opencode_cli" not in versions:
            try:
                res = subprocess.run(
                    "opencode --version",
                    shell=True,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=6,
                    creationflags=CREATE_NO_WINDOW,
                )
                m = re.search(r"(\d+\.\d+\.\d+)", res.stdout + res.stderr)
                if m:
                    versions["opencode_cli"] = m.group(1)
            except Exception:
                pass

    return versions


def _parse_ver_tuple(v):
    nums = [int(x) for x in re.findall(r"\d+", str(v or ""))[:4]]
    while len(nums) < 4:
        nums.append(0)
    return tuple(nums)


if getattr(sys, "frozen", False):
    BASE_DIR = os.path.dirname(os.path.abspath(sys.executable))
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# ==============================================================================
# CATÁLOGO DE MODELOS CODEMIE Y DEFINICIÓN DE LAS 5 APPS
# ==============================================================================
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

APPS = [
    {
        "id": "opencode",
        "name": "OpenCode Desktop",
        "badge": "Desktop",
        "desc": "Editor de código inteligente con app Electron y CLI sincronizados.",
        "desktop_exe": os.path.expandvars(r"%LOCALAPPDATA%\Programs\@opencode-aidesktop\OpenCode.exe"),
        "shortcut": os.path.expandvars(r"%APPDATA%\Microsoft\Windows\Start Menu\Programs\OpenCode.lnk"),
        "process_names": ["opencode.exe"],
        "can_restart": True,
        "sync_bat": "Sincronizar-OpenCode.bat",
        "open_bat": "Abrir-OpenCode.bat",
    },
    {
        "id": "hermes",
        "name": "Hermes Desktop",
        "badge": "Desktop",
        "desc": "Agente autónomo multi-paso con Keep-Alive estable y pool saneado.",
        "desktop_exe": os.path.expandvars(r"%LOCALAPPDATA%\hermes\hermes-agent\apps\desktop\release\win-unpacked\Hermes.exe"),
        "shortcut": os.path.expandvars(r"%APPDATA%\Microsoft\Windows\Start Menu\Programs\Hermes.lnk"),
        "process_names": ["hermes.exe"],
        "can_restart": True,
        "sync_bat": "Sincronizar-Hermes.bat",
        "open_bat": "Abrir-Hermes.bat",
    },
    {
        "id": "deepseek_harness",
        "name": "DeepSeek Harness",
        "badge": "Desktop",
        "desc": "Agente autónomo DeepSeek Harness conectado al gateway local.",
        "desktop_exe": os.path.expandvars(r"%LOCALAPPDATA%\Programs\DeepSeek Harness\DeepSeek Harness.exe"),
        "shortcut": os.path.expandvars(r"%APPDATA%\Microsoft\Windows\Start Menu\Programs\DeepSeek Harness.lnk"),
        "process_names": ["deepseek harness.exe"],
        "can_restart": True,
        "sync_bat": "Sincronizar-DeepSeekHarness.bat",
        "open_bat": "Abrir-DeepSeekHarness.bat",
    },
    {
        "id": "claude",
        "name": "Claude Desktop",
        "badge": "Desktop",
        "desc": "App oficial de Windows enrutada al proxy CodeMie en 127.0.0.1:4001.",
        "desktop_uri": "shell:AppsFolder\\Claude_pzs8sxrjxfjjc!Claude",
        "shortcut": os.path.expandvars(r"%APPDATA%\Microsoft\Windows\Start Menu\Programs\Claude.lnk"),
        "process_names": ["claude.exe"],
        "can_restart": True,
        "sync_bat": "Sincronizar-ClaudeDesktop.bat",
        "open_bat": "Abrir-ClaudeDesktop.bat",
    },
    {
        "id": "vscode",
        "name": "Visual Studio Code",
        "badge": "IDE",
        "desc": "Integración Copilot Chat & BYOK con modelos corporativos CodeMie.",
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
        "sync_bat": "Sincronizar-VSCode.bat",
        "open_bat": "Abrir-VSCode.bat",
    },
]

QUICK_MODELS = [
    {"id": "gpt-6-luna", "label": "GPT-6 Luna"},
    {"id": "claude-sonnet-4-5-20250929", "label": "Claude 4.5"},
    {"id": "claude-opus-5-5", "label": "Opus 5.5"},
    {"id": "gemini-3.8-flash", "label": "Gemini 3.8"},
    {"id": "deepseek-v4-pro", "label": "DeepSeek V4"},
]


# ==============================================================================
# BACKEND + JS BRIDGE (PYWEBVIEW API)
# ==============================================================================
class HubBackend:
    def __init__(self):
        self._lock = threading.Lock()
        self._logs = []
        self._log_seq = 0
        self._busy = False
        self._busy_label = ""
        self._theme = self._load_theme()
        self._current_model = self._load_saved_model()
        self._models_catalog = list(DEFAULT_MODELS_CATALOG)
        self._local_versions = detect_local_versions(include_cli=False)
        self._update_items = []
        self._update_cmds = {}
        self._updates_checking = False
        self._last_updates_check_str = ""
        self._update_notified = False
        self._diag_checks = []
        self._auth_status = "checking"
        self._auth_info = "Comprobando SSO..."
        self._proxy_running = False
        self._proxy_latency_ms = 0
        self._proxy_model_count = 0
        self._proxy_pid = 0
        self._proxy_started_at = ""
        self._proxy_uptime = ""
        self._proxy_health_ok = False
        self._auto_reconnect = True
        self._is_autostart_on = self._check_startup_status()
        self._last_check_str = "--:--:--"
        self._app_states = []
        self._proxy_fail_streak = 0
        self._last_auto_recover_ts = 0.0
        self._last_sso_refresh_ts = time.time()

        self._window = None
        self._tray_icon = None
        self._in_tray = False
        self._tray_notified = False
        self._force_quit = False
        self._monitors_started = False

        self._append_log(f"CodeMie AI Hub v4.1 iniciado · Ruta: {BASE_DIR}", "success")
        self._append_log(f"Modelo Hub: {self._current_model} · Bandeja y Guardián 24/7 activos.", "muted")
        self._init_update_items()
        self._check_proxy_sync()
        self._refresh_app_states_sync()

    def _init_update_items(self):
        vers = self._local_versions
        oc_desk = vers.get("opencode", "?")
        oc_cli = vers.get("opencode_cli", "")
        oc_local = f"{oc_desk}" + (f" / CLI {oc_cli}" if oc_cli else "")

        items = [
            {
                "id": "codemie_cli",
                "name": "CodeMie CLI & Proxy (@codemieai/code)",
                "source": "npm",
                "local_ver": vers.get("codemie_cli", "?"),
                "latest_ver": "Comprobando...",
                "status": "checking",
                "has_update_cmd": True,
                "note": "Actualiza el paquete global npm, reaplica parches Keep-Alive / Claude y reinicia el proxy 4001.",
            },
            {
                "id": "opencode",
                "name": "OpenCode (CLI / Desktop)",
                "source": "npm / Desktop",
                "local_ver": oc_local,
                "latest_ver": "Comprobando...",
                "status": "checking",
                "has_update_cmd": True,
                "note": "Actualiza OpenCode CLI vía npm; la app Desktop incluye auto-actualizador.",
            },
            {
                "id": "hermes",
                "name": "Hermes Agent & Desktop",
                "source": "git",
                "local_ver": vers.get("hermes", "?"),
                "latest_ver": "Comprobando...",
                "status": "checking",
                "has_update_cmd": True,
                "note": "Ejecuta 'hermes update' y resincroniza todos los perfiles locales.",
            },
            {
                "id": "claude",
                "name": "Claude Desktop",
                "source": "winget",
                "local_ver": vers.get("claude", "App Store"),
                "latest_ver": "Comprobando...",
                "status": "checking",
                "has_update_cmd": True,
                "note": "Actualización oficial vía winget (Anthropic.Claude).",
            },
            {
                "id": "vscode",
                "name": "Visual Studio Code",
                "source": "winget",
                "local_ver": vers.get("vscode", "?"),
                "latest_ver": "Comprobando...",
                "status": "checking",
                "has_update_cmd": True,
                "note": "Actualización oficial vía winget (Microsoft.VisualStudioCode).",
            },
            {
                "id": "deepseek_harness",
                "name": "DeepSeek Harness",
                "source": "Auto-update",
                "local_ver": vers.get("deepseek_harness", "?"),
                "latest_ver": "Auto-update app",
                "status": "ok",
                "has_update_cmd": False,
                "note": "Incluye actualizador automático integrado en la aplicación Desktop.",
            },
        ]
        cmds = {
            "codemie_cli": "npm install -g @codemieai/code@latest && node patch_proxy_stability.mjs && node patch_claude_proxy.mjs && codemie proxy stop & codemie proxy start --port 4001",
            "opencode": "npm install -g opencode-ai@latest",
            "hermes": "hermes update && node sync_hermes_configs.mjs",
            "claude": "winget upgrade --id Anthropic.Claude --accept-source-agreements --accept-package-agreements",
            "vscode": "winget upgrade --id Microsoft.VisualStudioCode --accept-source-agreements --accept-package-agreements",
        }
        with self._lock:
            self._update_items = items
            self._update_cmds = cmds

    # --------------------------------------------------------------------------
    # PREFERENCIAS Y ESTADO PERSISTENTE
    # --------------------------------------------------------------------------
    def _prefs_file(self):
        return os.path.join(BASE_DIR, "ui_prefs.json")

    def _load_theme(self):
        try:
            p = self._prefs_file()
            if os.path.exists(p):
                with open(p, "r", encoding="utf-8") as f:
                    t = json.load(f).get("theme", "dark")
                    if t in ("dark", "light"):
                        return t
        except Exception:
            pass
        return "dark"

    def _save_theme(self, theme):
        try:
            with open(self._prefs_file(), "w", encoding="utf-8") as f:
                json.dump({"theme": theme}, f, indent=2)
        except Exception:
            pass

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

    def _check_app_installed(self, app):
        desktop_exe = app.get("desktop_exe")
        if desktop_exe and os.path.exists(desktop_exe):
            return True
        shortcut = app.get("shortcut")
        if shortcut and os.path.exists(shortcut):
            return True
        if app.get("id") == "claude":
            if os.path.exists(os.path.expandvars(r"%LOCALAPPDATA%\Claude-3p")) or os.path.exists(os.path.expandvars(r"%APPDATA%\Claude")):
                return True
        if "desktop_uri" in app:
            return True
        return False

    def _refresh_app_states_sync(self):
        procs = get_running_processes()
        with self._lock:
            upd_map = {x["id"]: (x.get("status") == "update") for x in self._update_items}
        states = []
        for app in APPS:
            aid = app["id"]
            states.append({
                "id": aid,
                "name": app["name"],
                "badge": app["badge"],
                "desc": app["desc"],
                "can_restart": bool(app.get("can_restart", False)),
                "installed": self._check_app_installed(app),
                "running": any(p.lower() in procs for p in app.get("process_names", [])),
                "real_model": read_app_configured_model(aid, BASE_DIR),
                "version": self._local_versions.get(aid, ""),
                "update_available": bool(upd_map.get(aid, False)),
            })
        with self._lock:
            self._app_states = states
            self._last_check_str = time.strftime("%H:%M:%S")

    # --------------------------------------------------------------------------
    # API PÚBLICA PARA LA UI WEBVIEW
    # --------------------------------------------------------------------------
    def get_state(self, since_log_seq=0):
        since = int(since_log_seq or 0)
        with self._lock:
            new_logs = [l for l in self._logs if l["seq"] > since]
            return {
                "theme": self._theme,
                "current_model": self._current_model,
                "models_catalog": self._models_catalog,
                "local_versions": self._local_versions,
                "apps": self._app_states,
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
                "diag_checks": list(self._diag_checks),
                "last_check_str": self._last_check_str,
                "logs": new_logs,
            }

    def set_theme(self, theme):
        t = "light" if theme == "light" else "dark"
        self._theme = t
        self._save_theme(t)
        self._apply_native_window_chrome()
        return True

    def set_global_model(self, model_id):
        if model_id:
            self._persist_model(str(model_id))
            self._append_log(f"Modelo Hub cambiado a [{model_id}].", "cmd")
            self._update_tray_title()
        return True

    def sync_all(self):
        model = self._current_model
        self._run_bg(
            f'call Sincronizar-Todo.bat "{model}" --no-pause',
            f"Sincronizando 5 apps ({model})",
            on_done=lambda ok: (
                self._check_auth_sync(),
                self._check_proxy_sync(),
                self._refresh_app_states_sync(),
            ),
        )
        return True

    def sync_app(self, app_id, model_override=None):
        app = next((a for a in APPS if a["id"] == app_id), None)
        if not app:
            return False
        model = model_override or self._current_model
        self._run_bg(
            f'call {app["sync_bat"]} "{model}" --no-pause',
            f"Sincronizar {app['name']} ({model})",
            on_done=lambda ok: self._refresh_app_states_sync(),
        )
        return True

    def open_app(self, app_id):
        app = next((a for a in APPS if a["id"] == app_id), None)
        if not app:
            return False
        threading.Thread(target=lambda: self._open_app_sync(app), daemon=True).start()
        return True

    def _open_app_sync(self, app):
        try:
            if "desktop_uri" in app:
                self._append_log(f"Abriendo {app['name']}...", "success")
                os.startfile(app["desktop_uri"])
            elif app.get("desktop_exe") and os.path.exists(app["desktop_exe"]):
                self._append_log(f"Abriendo {app['name']}...", "success")
                os.startfile(app["desktop_exe"])
            elif app.get("shortcut") and os.path.exists(app["shortcut"]):
                self._append_log(f"Abriendo {app['name']}...", "success")
                os.startfile(app["shortcut"])
            elif app.get("open_bat") and os.path.exists(os.path.join(BASE_DIR, app["open_bat"])):
                self._append_log(f"Abriendo {app['name']} ({app['open_bat']})...", "success")
                subprocess.Popen(f'call "{app["open_bat"]}"', shell=True, cwd=BASE_DIR, creationflags=CREATE_NO_WINDOW)
            else:
                self._append_log(f"No se encontró lanzador para {app['name']}.", "error")
                return
            time.sleep(1.5)
            self._refresh_app_states_sync()
        except Exception as e:
            self._append_log(f"Error al abrir {app['name']}: {e}", "error")

    def restart_app(self, app_id):
        app = next((a for a in APPS if a["id"] == app_id), None)
        if not app:
            return False

        def _worker():
            self._append_log(f"Reiniciando {app['name']}...", "cmd")
            for p in app.get("process_names", []):
                try:
                    subprocess.run(["taskkill", "/F", "/IM", p], capture_output=True, creationflags=CREATE_NO_WINDOW, timeout=6)
                except Exception:
                    pass
            time.sleep(1.0)
            self._open_app_sync(app)

        threading.Thread(target=_worker, daemon=True).start()
        return True

    def toggle_proxy(self):
        if self._proxy_running:
            cmd = "codemie proxy stop & codemie proxy start --port 4001"
            label = "Reiniciando Proxy 4001"
        else:
            cmd = "codemie proxy start --port 4001"
            label = "Iniciando Proxy 4001"
        self._run_bg(cmd, label, on_done=lambda ok: (self._check_proxy_sync(), self._refresh_app_states_sync()))
        return True

    def run_reauth(self):
        reauth_bat = os.path.join(BASE_DIR, "Reautenticar-SSO.bat")
        if not os.path.exists(reauth_bat):
            self._append_log(f"No se encontró {reauth_bat}", "error")
            return False

        def _worker():
            self._append_log("Iniciando asistente 'codemie setup'...", "cmd")
            subprocess.run(f'cmd.exe /c start /wait "" "{reauth_bat}"', shell=True, cwd=BASE_DIR)
            self._show_window()
            self._check_auth_sync()
            self._check_proxy_sync()
            self._append_log("SSO completado. Sincronizando aplicaciones...", "success")
            self.sync_all()

        threading.Thread(target=_worker, daemon=True).start()
        return True

    def refresh_status(self):
        def _worker():
            refresh_windows_path(force=True)
            self._check_auth_sync()
            self._check_proxy_sync()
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

    def _set_update_item(self, item_id, **fields):
        with self._lock:
            for item in self._update_items:
                if item["id"] == item_id:
                    item.update(fields)
                    break

    def check_updates(self):
        if self._updates_checking:
            return True
        self._updates_checking = True

        def _run_out(cmd, timeout=12):
            try:
                res = subprocess.run(
                    cmd, shell=True, capture_output=True, text=True,
                    encoding="utf-8", errors="replace",
                    timeout=timeout, creationflags=CREATE_NO_WINDOW,
                )
                return (res.stdout or "").strip()
            except Exception:
                return ""

        def _fetch_npm_latest(pkg_name):
            try:
                _, data, _ = _http_get_json(
                    f"https://registry.npmjs.org/{pkg_name}/latest",
                    timeout=6.0,
                    bypass_proxy=False,
                )
                v = str(data.get("version", "")).strip()
                if v:
                    return v
            except Exception:
                pass
            return _run_out(f"npm view {pkg_name} version", timeout=10)

        def _check_codemie_cli(vers):
            cm_local = vers.get("codemie_cli", "?")
            cm_latest = _fetch_npm_latest("@codemieai/code")
            if cm_latest and cm_local != "?" and _parse_ver_tuple(cm_latest) > _parse_ver_tuple(cm_local):
                cm_status = "update"
            elif cm_latest:
                cm_status = "ok"
            else:
                cm_status = "unknown"
            self._set_update_item(
                "codemie_cli",
                local_ver=cm_local,
                latest_ver=cm_latest or "—",
                status=cm_status,
            )

        def _check_opencode(vers):
            oc_desk = vers.get("opencode", "?")
            oc_cli = vers.get("opencode_cli", "")
            oc_local = f"{oc_desk}" + (f" / CLI {oc_cli}" if oc_cli else "")
            oc_latest = _fetch_npm_latest("opencode-ai")
            cmp_local = oc_cli or (oc_desk if oc_desk != "?" else "")
            if oc_latest and cmp_local and _parse_ver_tuple(oc_latest) > _parse_ver_tuple(cmp_local):
                oc_status = "update"
            elif oc_latest:
                oc_status = "ok"
            else:
                oc_status = "unknown"
            self._set_update_item(
                "opencode",
                local_ver=oc_local,
                latest_ver=oc_latest or "—",
                status=oc_status,
            )

        def _check_hermes(vers):
            h_local = vers.get("hermes", "?")
            local_app = os.environ.get("LOCALAPPDATA", os.path.expanduser(r"~\AppData\Local"))
            h_repo = os.path.join(local_app, "hermes", "hermes-agent")
            h_behind = ""
            if os.path.isdir(os.path.join(h_repo, ".git")):
                _run_out(f'git -C "{h_repo}" fetch --quiet', timeout=10)
                h_behind = _run_out(f'git -C "{h_repo}" rev-list --count HEAD..@{{u}}', timeout=5)
            if h_behind.isdigit() and int(h_behind) > 0:
                h_status, h_latest = "update", f"+{h_behind} commits"
            elif h_behind == "0":
                h_status, h_latest = "ok", "Al día"
            else:
                h_status, h_latest = "unknown", "—"
            self._set_update_item(
                "hermes",
                local_ver=h_local,
                latest_ver=h_latest,
                status=h_status,
            )

        def _extract_winget_avail(winget_out, pkg_id):
            for line in winget_out.splitlines():
                if pkg_id in line:
                    vers_found = re.findall(r"\b\d+\.\d+\.\d+(?:\.\d+)?\b", line)
                    if len(vers_found) >= 2:
                        return vers_found[-1]
                    if len(vers_found) == 1:
                        return vers_found[0]
                    return "Disponible"
            return ""

        def _check_winget(vers):
            winget_out = _run_out("winget upgrade --accept-source-agreements --disable-interactivity", timeout=18)
            claude_avail = _extract_winget_avail(winget_out, "Anthropic.Claude")
            vsc_avail = _extract_winget_avail(winget_out, "Microsoft.VisualStudioCode")

            self._set_update_item(
                "claude",
                local_ver=vers.get("claude", "App Store"),
                latest_ver=claude_avail or ("Al día" if winget_out else "—"),
                status="update" if claude_avail else ("ok" if winget_out else "unknown"),
            )
            self._set_update_item(
                "vscode",
                local_ver=vers.get("vscode", "?"),
                latest_ver=vsc_avail or ("Al día" if winget_out else "—"),
                status="update" if vsc_avail else ("ok" if winget_out else "unknown"),
            )

        def _worker():
            try:
                refresh_windows_path()
                vers = detect_local_versions(include_cli=False)
                self._local_versions = vers

                # Reset checkable items cleanly without clearing the list
                for iid in ("codemie_cli", "opencode", "hermes", "claude", "vscode"):
                    self._set_update_item(iid, status="checking", latest_ver="Comprobando...")
                self._set_update_item(
                    "deepseek_harness",
                    local_ver=vers.get("deepseek_harness", "?"),
                    latest_ver="Auto-update app",
                    status="ok",
                )

                with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
                    futs = [
                        pool.submit(_check_codemie_cli, vers),
                        pool.submit(_check_opencode, vers),
                        pool.submit(_check_hermes, vers),
                        pool.submit(_check_winget, vers),
                    ]
                    concurrent.futures.wait(futs)

                self._last_updates_check_str = time.strftime("%H:%M:%S")
                self._refresh_app_states_sync()

                with self._lock:
                    avail = sum(1 for x in self._update_items if x["status"] == "update")
                if avail > 0 and not self._update_notified and self._in_tray and HAS_TRAY and self._tray_icon:
                    self._update_notified = True
                    try:
                        self._tray_icon.notify(
                            f"Hay {avail} actualización(es) lista(s) en CodeMie AI Hub.",
                            "Actualizaciones disponibles",
                        )
                    except Exception:
                        pass
            finally:
                self._updates_checking = False

        threading.Thread(target=_worker, daemon=True).start()
        return True

    def run_update(self, item_id):
        cmd = self._update_cmds.get(item_id)
        item = next((x for x in self._update_items if x["id"] == item_id), None)
        if not cmd or not item:
            return False
        self._run_bg(
            cmd,
            f"Actualizando {item['name']}",
            on_done=lambda ok: (self._check_proxy_sync(), self.check_updates(), self._refresh_app_states_sync()),
        )
        return True

    def update_all(self):
        with self._lock:
            pending = [x for x in self._update_items if x.get("status") == "update" and x.get("has_update_cmd")]
            cmds = dict(self._update_cmds)
        if not pending:
            return False
        pending.sort(key=lambda x: 0 if x["id"] == "codemie_cli" else 1)
        chained = " && ".join(cmds[x["id"]] for x in pending if x["id"] in cmds)
        if not chained:
            return False
        self._run_bg(
            chained,
            f"Actualizando {len(pending)} componentes",
            on_done=lambda ok: (self._check_proxy_sync(), self.check_updates(), self._refresh_app_states_sync()),
        )
        return True

    def repatch_cli(self):
        cmd = "node patch_proxy_stability.mjs && node patch_claude_proxy.mjs && codemie proxy stop & codemie proxy start --port 4001"
        self._run_bg(
            cmd,
            "Reaplicando parches y reiniciando Proxy 4001",
            on_done=lambda ok: (self._check_proxy_sync(), self.run_diagnostics()),
        )
        return True

    def run_diagnostics(self):
        def _worker():
            checks = []
            refresh_windows_path(force=True)
            node_path = shutil.which("node")
            codemie_path = shutil.which("codemie")
            cli_v = self._local_versions.get("codemie_cli", "?")

            checks.append({"ok": bool(node_path), "title": "Node.js", "detail": node_path or "No encontrado en PATH"})
            checks.append({"ok": bool(codemie_path), "title": f"CodeMie CLI (v{cli_v})", "detail": codemie_path or "No encontrado en PATH"})

            try:
                health_ok = False
                pid_info = ""
                try:
                    st_h, h_data, h_ms = _http_get_json("http://127.0.0.1:4001/health", timeout=1.5, bypass_proxy=True)
                    if st_h == 200 and h_data.get("status") == "ok":
                        health_ok = True
                        pid_val = h_data.get("pid") or 0
                        up = _format_uptime(h_data.get("startedAt", ""))
                        pid_info = f" · PID {pid_val}" + (f" · uptime {up}" if up else "")
                except Exception:
                    pass

                st_m, m_data, m_ms = _http_get_json(
                    "http://127.0.0.1:4001/v1/models",
                    headers={"Authorization": "Bearer codemie-proxy"},
                    timeout=3.5,
                    bypass_proxy=True,
                )
                cnt = len(m_data.get("data", []))
                checks.append({
                    "ok": st_m == 200 or health_ok,
                    "title": "Proxy 127.0.0.1:4001",
                    "detail": f"Activo · {cnt} modelos · {m_ms}ms{pid_info}",
                })
            except Exception as e:
                if health_ok:
                    checks.append({
                        "ok": True,
                        "title": "Proxy 127.0.0.1:4001",
                        "detail": f"Daemon local activo{pid_info} (catálogo remoto: {e})",
                    })
                else:
                    checks.append({"ok": False, "title": "Proxy 127.0.0.1:4001", "detail": f"Sin respuesta: {e}"})

            checks.append({"ok": self._auth_status == "ok", "title": "Sesión SSO", "detail": self._auth_info})

            roaming = os.environ.get("APPDATA", os.path.expanduser(r"~\AppData\Roaming"))
            proxy_dir = os.path.join(roaming, "npm", "node_modules", "@codemieai", "code", "dist", "providers", "plugins", "sso", "proxy")
            sso_proxy_js = os.path.join(proxy_dir, "sso.proxy.js")
            norm_js = os.path.join(proxy_dir, "plugins", "claude-request-normalizer.plugin.js")

            ok_ka = False
            if os.path.exists(sso_proxy_js):
                with open(sso_proxy_js, "r", encoding="utf-8", errors="replace") as f:
                    ok_ka = "CodeMie Hub Keep-Alive Stability Patch" in f.read()
            checks.append({"ok": ok_ka, "title": "Parche Keep-Alive 120s", "detail": "Aplicado en sso.proxy.js" if ok_ka else "Falta (pulsa Reparar)"})

            ok_cl = False
            if os.path.exists(norm_js):
                with open(norm_js, "r", encoding="utf-8", errors="replace") as f:
                    ok_cl = "CodeMie Hub Dynamic Mapping" in f.read()
            checks.append({"ok": ok_cl, "title": "Parche Claude Dinámico", "detail": "Aplicado en normalizer" if ok_cl else "Falta (pulsa Reparar)"})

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
            checks.append({"ok": ok_pool, "title": "Hermes Auth Pool", "detail": pool_msg})

            dsh_patch = os.path.join(os.path.expanduser("~"), ".dsh", "profiles", "desktop", "cordis.patch.yml")
            ok_dsh, dsh_msg = False, "No encontrado"
            if os.path.exists(dsh_patch):
                with open(dsh_patch, "r", encoding="utf-8", errors="replace") as f:
                    raw = f.read()
                ok_dsh = "reasoningEfforts:" in raw and "provider: codemie" in raw
                dsh_msg = "reasoningEfforts + codemie OK" if ok_dsh else "Requiere sincronizar DeepSeek Harness"
            checks.append({"ok": ok_dsh, "title": "DeepSeek Harness Config", "detail": dsh_msg})

            with self._lock:
                self._diag_checks = checks
            self._refresh_app_states_sync()

        threading.Thread(target=_worker, daemon=True).start()
        return True

    def repair_proxy(self):
        cmd = "node patch_proxy_stability.mjs && node patch_claude_proxy.mjs && codemie proxy stop & codemie proxy start --port 4001"
        self._run_bg(
            cmd,
            "Reparando parches y Proxy 4001",
            on_done=lambda ok: (self._check_proxy_sync(), self.run_diagnostics()),
        )
        return True

    def clear_logs(self):
        with self._lock:
            self._logs = []
        self._append_log("Registro limpio.", "muted")
        return True

    def open_web_panel(self):
        def _target():
            self._append_log("Abriendo panel web (http://localhost:3000/launcher)...", "info")
            try:
                _NO_PROXY_OPENER.open("http://localhost:3000/api/status", timeout=1)
                webbrowser.open("http://localhost:3000/launcher")
            except Exception:
                subprocess.Popen(
                    "node dist/index.js --no-open",
                    shell=True, cwd=BASE_DIR,
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    creationflags=CREATE_NO_WINDOW,
                )
                time.sleep(2)
                webbrowser.open("http://localhost:3000/launcher")

        threading.Thread(target=_target, daemon=True).start()
        return True

    # --------------------------------------------------------------------------
    # EJECUCIÓN DE SUBPROCESOS Y MONITORES INTERNOS
    # --------------------------------------------------------------------------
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
                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    text=True, encoding="utf-8", errors="replace",
                    creationflags=CREATE_NO_WINDOW,
                )
                for line in proc.stdout:
                    self._append_log(line.rstrip(), "info")
                proc.wait()
                ok = proc.returncode == 0
                if ok:
                    self._append_log(f"✓ [{label}] completado.", "success")
                else:
                    self._append_log(f"✗ [{label}] finalizó con código {proc.returncode}.", "error")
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
        threading.Thread(target=self._fetch_models_async, daemon=True).start()
        threading.Timer(1.2, self.check_updates).start()

    def _on_app_start(self):
        self._apply_native_window_chrome()
        self._start_monitors()
        if any(arg in sys.argv for arg in ["--startup", "--auto-auth", "--reauth"]):
            threading.Timer(1.5, self.run_reauth).start()

    def _monitor_loop(self):
        self._check_proxy_sync()
        self._check_auth_sync()
        self._refresh_app_states_sync()

        tick = 0
        while not self._force_quit:
            time.sleep(15)
            if self._force_quit:
                break
            tick += 1
            self._check_proxy_sync()
            self._refresh_app_states_sync()

            if tick % 8 == 0:
                self._check_auth_sync()

            if self._auto_reconnect and (time.time() - self._last_sso_refresh_ts) >= 1800:
                self._last_sso_refresh_ts = time.time()
                if self._auth_status == "ok":
                    try:
                        subprocess.run(
                            ["codemie", "profile", "refresh"],
                            capture_output=True, text=True, shell=True,
                            cwd=BASE_DIR, timeout=15, creationflags=CREATE_NO_WINDOW,
                        )
                        self._check_auth_sync()
                    except Exception:
                        pass

    def _fetch_models_async(self):
        try:
            refresh_windows_path()
            res = subprocess.run(
                "codemie models list",
                shell=True, capture_output=True, text=True,
                encoding="utf-8", errors="replace",
                timeout=12, creationflags=CREATE_NO_WINDOW,
            )
            lines = res.stdout.splitlines()
            parsed = []
            start = False
            for line in lines:
                if "───" in line:
                    start = True
                    continue
                if start and line.strip() and not line.startswith("Provider:") and "model(s) available" not in line:
                    parts = re.split(r"\s{2,}", line.strip())
                    if len(parts) >= 2:
                        m_id = parts[0].strip()
                        m_name = parts[1].strip()
                        m_type = parts[2].strip() if len(parts) > 2 else "model"
                        fam = "Otros"
                        if "claude" in m_id.lower():
                            fam = "Claude / Anthropic"
                        elif "gpt" in m_id.lower() or m_id.startswith(("o1", "o3", "o4")):
                            fam = "OpenAI / GPT"
                        elif "gemini" in m_id.lower():
                            fam = "Google Gemini"
                        elif any(k in m_id.lower() for k in ("deepseek", "qwen", "grok", "kimi")):
                            fam = "DeepSeek / Otros"
                        parsed.append({"id": m_id, "name": m_name, "family": fam, "type": m_type})
            if parsed:
                with self._lock:
                    self._models_catalog = parsed
        except Exception:
            pass

    def _check_auth_sync(self):
        try:
            refresh_windows_path()
            res = subprocess.run(
                ["codemie", "profile", "status"],
                capture_output=True, text=True, shell=True,
                cwd=BASE_DIR, creationflags=CREATE_NO_WINDOW,
            )
            out = (res.stdout + res.stderr).strip()
            auth_status_line = ""
            for line in out.splitlines():
                if "Auth Status" in line:
                    auth_status_line = line

            is_auth = False
            if "✓ Authenticated" in auth_status_line or "Authenticated (" in auth_status_line:
                is_auth = True
            elif "✓ Authenticated" in out and "No SSO credentials" not in out and "Not Authenticated" not in out:
                is_auth = True

            if is_auth:
                exp_m = re.search(r"expires in\s+([^)]+)", auth_status_line or out)
                exp = f" ({exp_m.group(1)})" if exp_m else ""
                self._auth_status = "ok"
                self._auth_info = f"SSO Activo{exp}"
            else:
                self._auth_status = "required"
                self._auth_info = "Requiere SSO"
        except Exception:
            self._auth_status = "error"
            self._auth_info = "Error SSO"

    def _check_proxy_sync(self):
        try:
            is_running = False
            model_count = 0
            latency_ms = 0
            health_ok = False
            health_ms = 0
            pid = self._proxy_pid
            started_at = self._proxy_started_at
            uptime = self._proxy_uptime

            # Fase 1: Liveness local (/health < 5ms, sin llamada upstream ni Cloudflare)
            try:
                st_h, h_data, h_ms = _http_get_json(
                    "http://127.0.0.1:4001/health",
                    timeout=1.5,
                    bypass_proxy=True,
                )
                if st_h == 200 and h_data.get("status") == "ok":
                    health_ok = True
                    health_ms = h_ms
                    pid = int(h_data.get("pid") or 0)
                    started_at = str(h_data.get("startedAt") or "")
                    uptime = _format_uptime(started_at)
            except Exception:
                pass

            # Fase 2: Catálogo de modelos con User-Agent válido (evita 403 Cloudflare)
            try:
                st_m, m_data, m_ms = _http_get_json(
                    "http://127.0.0.1:4001/v1/models",
                    headers={"Authorization": "Bearer codemie-proxy"},
                    timeout=4.0,
                    bypass_proxy=True,
                )
                if st_m == 200:
                    model_count = len(m_data.get("data", []))
                    latency_ms = m_ms
                    is_running = True
            except Exception:
                pass

            if not is_running and health_ok:
                # El daemon local está vivo aunque el catálogo upstream haya fallado temporalmente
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
                            shell=True, capture_output=True, text=True,
                            cwd=BASE_DIR, timeout=15, creationflags=CREATE_NO_WINDOW,
                        )
                        time.sleep(1.2)
                        try:
                            st2, d2, ms2 = _http_get_json(
                                "http://127.0.0.1:4001/v1/models",
                                headers={"Authorization": "Bearer codemie-proxy"},
                                timeout=3.0,
                                bypass_proxy=True,
                            )
                            if st2 == 200:
                                model_count = len(d2.get("data", []))
                                latency_ms = ms2
                                is_running = True
                                self._proxy_fail_streak = 0
                                self._append_log(f"✓ Guardián: Proxy 4001 restaurado ({model_count} modelos).", "success")
                        except Exception:
                            st_h2, h2, h2_ms = _http_get_json("http://127.0.0.1:4001/health", timeout=1.5, bypass_proxy=True)
                            if st_h2 == 200 and h2.get("status") == "ok":
                                is_running = True
                                health_ok = True
                                latency_ms = h2_ms
                                pid = int(h2.get("pid") or 0)
                                uptime = _format_uptime(h2.get("startedAt", ""))
                                self._proxy_fail_streak = 0
                                self._append_log("✓ Guardián: Proxy 4001 restaurado (/health OK).", "success")
                    except Exception as e:
                        self._append_log(f"Guardián no pudo reiniciar el proxy: {e}", "error")

            self._proxy_running = is_running
            self._proxy_health_ok = health_ok
            self._proxy_latency_ms = latency_ms
            self._proxy_model_count = model_count
            self._proxy_pid = pid if is_running else 0
            self._proxy_started_at = started_at if is_running else ""
            self._proxy_uptime = uptime if is_running else ""
            self._update_tray_title(f"{model_count} modelos" if is_running and model_count else "")
        except Exception:
            pass

    # --------------------------------------------------------------------------
    # WINDOWS STARTUP, CHROME NATIVO & BANDEJA DEL SISTEMA
    # --------------------------------------------------------------------------
    def _check_startup_status(self):
        try:
            import winreg
            key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_READ) as key:
                val, _ = winreg.QueryValueEx(key, "CodeMie AI Hub")
                if val:
                    return True
        except Exception:
            pass
        startup_dir = os.path.join(
            os.environ.get("APPDATA", ""),
            "Microsoft", "Windows", "Start Menu", "Programs", "Startup",
        )
        return os.path.exists(os.path.join(startup_dir, "CodeMie AI Hub.lnk"))

    def _configure_windows_startup(self, enable=True):
        installed_exe = os.path.join(
            os.environ.get("LOCALAPPDATA", os.path.expanduser(r"~\AppData\Local")),
            "Programs", "CodeMie AI Hub", "CodeMie-AI-Hub.exe",
        )
        if os.path.exists(installed_exe):
            exe_target = installed_exe
            work_dir = os.path.dirname(installed_exe)
            icon_file = os.path.join(work_dir, "app_icon.ico")
        elif getattr(sys, "frozen", False):
            exe_target = sys.executable
            work_dir = os.path.dirname(exe_target)
            icon_file = os.path.join(work_dir, "app_icon.ico")
        else:
            exe_target = os.path.join(BASE_DIR, "Launcher.vbs")
            work_dir = BASE_DIR
            icon_file = os.path.join(BASE_DIR, "app_icon.ico")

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
        except Exception:
            pass

        startup_dir = os.path.join(
            os.environ.get("APPDATA", ""),
            "Microsoft", "Windows", "Start Menu", "Programs", "Startup",
        )
        os.makedirs(startup_dir, exist_ok=True)
        lnk_path = os.path.join(startup_dir, "CodeMie AI Hub.lnk")

        if enable:
            try:
                import win32com.client
                shell = win32com.client.Dispatch("WScript.Shell")
                s = shell.CreateShortcut(lnk_path)
                s.TargetPath = exe_target
                s.Arguments = "--startup"
                s.WorkingDirectory = work_dir
                s.Description = "CodeMie AI Hub — Suite Desktop (Inicio y Renovación Diaria)"
                if os.path.exists(icon_file):
                    s.IconLocation = f"{icon_file},0"
                s.Save()
            except Exception:
                try:
                    icon_arg = f'$s.IconLocation = "{icon_file},0";' if os.path.exists(icon_file) else ""
                    ps_cmd = (
                        f'$ws = New-Object -ComObject WScript.Shell; '
                        f'$s = $ws.CreateShortcut("{lnk_path}"); '
                        f'$s.TargetPath = "{exe_target}"; '
                        f'$s.Arguments = "--startup"; '
                        f'$s.WorkingDirectory = "{work_dir}"; '
                        f'$s.Description = "CodeMie AI Hub"; '
                        f'{icon_arg} $s.Save()'
                    )
                    subprocess.run(["powershell", "-NoProfile", "-Command", ps_cmd], creationflags=CREATE_NO_WINDOW)
                except Exception:
                    pass
        else:
            if os.path.exists(lnk_path):
                try:
                    os.remove(lnk_path)
                except Exception:
                    pass

    def _find_window_hwnd(self):
        if sys.platform != "win32":
            return 0
        try:
            import ctypes
            return ctypes.windll.user32.FindWindowW(None, "CodeMie AI Hub")
        except Exception:
            return 0

    def _apply_native_window_chrome(self):
        if sys.platform != "win32":
            return
        try:
            import ctypes
            hwnd = self._find_window_hwnd()
            if not hwnd:
                return
            is_dark = 1 if self._theme == "dark" else 0
            dark_val = ctypes.c_int(is_dark)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(dark_val), ctypes.sizeof(dark_val))
            # BGR: #09090b -> 0x000b0909 | #fafafa -> 0x00fafafa
            cap_val = ctypes.c_int(0x000b0909 if is_dark else 0x00fafafa)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(cap_val), ctypes.sizeof(cap_val))

            icon_path = os.path.join(BASE_DIR, "app_icon.ico")
            if os.path.exists(icon_path):
                IMAGE_ICON = 1
                LR_LOADFROMFILE = 0x0010
                LR_DEFAULTSIZE = 0x0040
                WM_SETICON = 0x0080
                hicon_sm = ctypes.windll.user32.LoadImageW(None, icon_path, IMAGE_ICON, 16, 16, LR_LOADFROMFILE)
                hicon_lg = ctypes.windll.user32.LoadImageW(None, icon_path, IMAGE_ICON, 32, 32, LR_LOADFROMFILE | LR_DEFAULTSIZE)
                if hicon_sm:
                    ctypes.windll.user32.SendMessageW(hwnd, WM_SETICON, 0, hicon_sm)
                if hicon_lg:
                    ctypes.windll.user32.SendMessageW(hwnd, WM_SETICON, 1, hicon_lg)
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

    def _setup_tray(self):
        if not HAS_TRAY:
            return
        try:
            menu = pystray.Menu(
                pystray.MenuItem("Abrir CodeMie AI Hub", lambda icon, item: self._show_window(), default=True),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("Sincronizar Todo (5 Apps)", lambda icon, item: self.sync_all()),
                pystray.MenuItem("Reiniciar Proxy (4001)", lambda icon, item: self.toggle_proxy()),
                pystray.MenuItem(
                    "Guardián 24/7",
                    lambda icon, item: self.set_guardian(not self._auto_reconnect),
                    checked=lambda item: self._auto_reconnect,
                ),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("Salir completamente", lambda icon, item: self._quit_completely()),
            )
            self._tray_icon = pystray.Icon(
                "CodeMieAIHub",
                self._load_tray_image(),
                f"CodeMie AI Hub · {self._current_model}",
                menu,
            )
            self._tray_icon.run_detached()
        except Exception:
            self._tray_icon = None

    def _update_tray_title(self, extra=""):
        if not HAS_TRAY or self._tray_icon is None:
            return
        try:
            state = "Proxy OK" if self._proxy_running else "Proxy detenido"
            base = f"CodeMie AI Hub · {self._current_model} · {state}"
            if extra:
                base = f"{base} ({extra})"
            self._tray_icon.title = base[:120]
        except Exception:
            pass

    def _hide_to_tray(self):
        if not self._window:
            return
        self._in_tray = True
        try:
            self._window.hide()
        except Exception:
            pass
        self._append_log("Ventana oculta en la bandeja del sistema (Guardián activo).", "muted")
        if not self._tray_notified and HAS_TRAY and self._tray_icon:
            self._tray_notified = True
            try:
                self._tray_icon.notify(
                    "El Guardián sigue activo manteniendo tu conexión CodeMie estable.",
                    "CodeMie AI Hub en bandeja",
                )
            except Exception:
                pass

    def _show_window(self):
        if not self._window:
            return
        self._in_tray = False
        try:
            self._window.show()
            self._window.restore()
            self._apply_native_window_chrome()
        except Exception:
            pass

    def _quit_completely(self):
        self._force_quit = True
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
            if not self._force_quit and HAS_TRAY and self._tray_icon is not None:
                self._hide_to_tray()
                return False
            return True

        def on_minimized():
            if HAS_TRAY and self._tray_icon is not None and not self._force_quit:
                self._hide_to_tray()

        def on_shown():
            self._on_app_start()

        window.events.closing += on_closing
        window.events.minimized += on_minimized
        window.events.shown += on_shown

        self._setup_tray()


def main():
    api = HubBackend()
    ui_path = Path(BASE_DIR) / "ui" / "index.html"
    bg = "#09090b" if api._theme == "dark" else "#fafafa"

    window = webview.create_window(
        "CodeMie AI Hub",
        url=ui_path.as_uri(),
        js_api=api,
        width=1260,
        height=840,
        min_size=(1060, 720),
        background_color=bg,
    )
    api._attach_window(window)
    webview.start(func=api._on_app_start, gui="edgechromium", debug=False)


if __name__ == "__main__":
    main()
