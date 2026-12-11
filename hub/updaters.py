#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Comprobación paralela de actualizaciones oficiales vía HTTPS puro."""

import re
import shutil
import subprocess
import concurrent.futures

from hub import HUB_VERSION, HUB_REPO, HUB_RELEASES_URL
from hub.win32_utils import (
    http_get_json,
    http_get_text,
    parse_ver_tuple,
    silent_subproc_kwargs,
)


def is_remote_newer(remote_ver, local_ver):
    """Compara versiones tolerando sufijos prerelease (-rc, -beta, fechas entre paréntesis)."""
    r_str = str(remote_ver or "").strip().lstrip("v")
    l_str = str(local_ver or "").strip().lstrip("v")
    if not r_str or not l_str or l_str == "?":
        return False
    # Limpiar extras tipo '1.0.0 (2026.9.24)' o '2.5.1 / CLI 1.19.6' y separar sufijo prerelease (-rc.5, -beta)
    l_core = l_str.split()[0].split("/")[0].strip()
    r_core = r_str.split()[0].strip()
    l_base, _, l_pre = l_core.partition("-")
    r_base, _, r_pre = r_core.partition("-")
    rt = parse_ver_tuple(r_base)
    lt = parse_ver_tuple(l_base)
    if rt != lt:
        return rt > lt
    # Igual tupla base: prerelease (-rc/-alpha/-beta) NO supera a estable
    if l_pre and not r_pre:
        return True
    if not l_pre and r_pre:
        return False
    if l_pre and r_pre:
        return parse_ver_tuple(r_pre) > parse_ver_tuple(l_pre)
    return False


def _yaml_scalar(text, key):
    m = re.search(rf"^{re.escape(key)}:\s*['\"]?([^\r\n'\"#]+)", text, re.MULTILINE)
    return m.group(1).strip() if m else ""


def build_initial_update_items(active_apps, local_versions):
    """Genera los ítems de actualización iniciales sin bloquear ni lanzar subprocesos."""
    vers = local_versions or {}
    items = [
        {
            "id": "codemie_hub",
            "name": "CodeMie AI Hub (App Principal)",
            "source": "GitHub Releases",
            "local_ver": HUB_VERSION,
            "latest_ver": "Comprobando...",
            "status": "checking",
            "update_kind": "hub_self",
            "has_update_cmd": False,
            "download_url": HUB_RELEASES_URL,
            "release_url": HUB_RELEASES_URL,
            "note": "Aplicación principal WebView2. Permite descarga y actualización automática en 1 clic.",
        },
        {
            "id": "codemie_cli",
            "name": "CodeMie CLI & Proxy (@codemieai/code)",
            "source": "npm",
            "local_ver": vers.get("codemie_cli", "?"),
            "latest_ver": "Comprobando...",
            "status": "checking",
            "update_kind": "cmd",
            "has_update_cmd": True,
            "update_cmd": "npm install -g @codemieai/code@latest && node patch_proxy_stability.mjs && node patch_claude_proxy.mjs && codemie proxy stop & codemie proxy start --port 4001",
            "note": "Actualiza el proxy SSO global, reaplica parches Keep-Alive / Claude y reinicia el puerto 4001.",
        },
    ]

    for app in active_apps:
        aid = app["id"]
        if aid == "opencode":
            oc_desk = vers.get("opencode", "?")
            oc_cli = vers.get("opencode_cli", "")
            items.append({
                "id": "opencode",
                "name": "OpenCode (Desktop / CLI)",
                "source": "opencode.ai + npm",
                "local_ver": f"{oc_desk}" + (f" / CLI {oc_cli}" if oc_cli else ""),
                "latest_ver": "Comprobando...",
                "status": "checking",
                "update_kind": "cmd",
                "has_update_cmd": True,
                "update_cmd": "npm install -g opencode-ai@latest",
                "download_url": "https://opencode.ai/download",
                "note": "Comprueba la versión oficial Desktop y actualiza OpenCode CLI vía npm.",
            })
        elif aid == "hermes":
            items.append({
                "id": "hermes",
                "name": "Hermes Agent & Desktop",
                "source": "GitHub Releases",
                "local_ver": vers.get("hermes", "?"),
                "latest_ver": "Comprobando...",
                "status": "checking",
                "update_kind": "cmd",
                "has_update_cmd": True,
                "update_cmd": "hermes update && node sync_hermes_configs.mjs",
                "release_url": "https://github.com/NousResearch/hermes-agent/releases/latest",
                "note": "Ejecuta 'hermes update' y resincroniza todos los perfiles locales.",
            })
        elif aid == "deepseek_harness":
            items.append({
                "id": "deepseek_harness",
                "name": "DeepSeek Harness",
                "source": "Feed oficial HTTPS",
                "local_ver": vers.get("deepseek_harness", "?"),
                "latest_ver": "Comprobando...",
                "status": "checking",
                "update_kind": "installer_exe",
                "has_update_cmd": False,
                "download_url": "",
                "note": "Comprueba el canal stable oficial y descarga el instalador si hay versión nueva.",
            })
        elif aid == "vscode":
            items.append({
                "id": "vscode",
                "name": "Visual Studio Code",
                "source": "API Microsoft",
                "local_ver": vers.get("vscode", "?"),
                "latest_ver": "Comprobando...",
                "status": "checking",
                "update_kind": "installer_exe",
                "has_update_cmd": True,
                "update_cmd": "winget upgrade --id Microsoft.VisualStudioCode --accept-source-agreements --accept-package-agreements",
                "download_url": "",
                "note": "Consulta directa a update.code.visualstudio.com (instalación en 1 clic).",
            })
        elif aid == "claude":
            items.append({
                "id": "claude",
                "name": "Claude Desktop",
                "source": "winget",
                "local_ver": vers.get("claude", "App Store"),
                "latest_ver": "Bajo demanda",
                "status": "idle",
                "update_kind": "cmd",
                "has_update_cmd": True,
                "update_cmd": "winget upgrade --id Anthropic.Claude --accept-source-agreements --accept-package-agreements",
                "note": "Se consulta vía winget al pulsar 'Comprobar ahora' para mantener 0 subprocesos en reposo.",
            })
        elif aid == "codex":
            items.append({
                "id": "codex",
                "name": "OpenAI Codex CLI",
                "source": "npm",
                "local_ver": vers.get("codex", "?"),
                "latest_ver": "Comprobando...",
                "status": "checking",
                "update_kind": "cmd",
                "has_update_cmd": True,
                "update_cmd": "npm install -g @openai/codex@latest",
                "note": "Actualización oficial vía npm (@openai/codex).",
            })
        elif aid == "claudecode":
            items.append({
                "id": "claudecode",
                "name": "Claude Code CLI",
                "source": "npm",
                "local_ver": vers.get("claudecode", "?"),
                "latest_ver": "Comprobando...",
                "status": "checking",
                "update_kind": "cmd",
                "has_update_cmd": True,
                "update_cmd": "npm install -g @anthropic-ai/claude-code@latest",
                "note": "Actualización oficial vía npm (@anthropic-ai/claude-code).",
            })
        elif aid == "aider":
            items.append({
                "id": "aider",
                "name": "Aider CLI",
                "source": "PyPI",
                "local_ver": vers.get("aider", "?"),
                "latest_ver": "Comprobando...",
                "status": "checking",
                "update_kind": "cmd",
                "has_update_cmd": True,
                "update_cmd": "pip install -U aider-chat",
                "note": "Consulta oficial a PyPI (aider-chat).",
            })
        else:
            items.append({
                "id": aid,
                "name": app.get("name", aid),
                "source": "App / Extensión",
                "local_ver": vers.get(aid, "Configurada"),
                "latest_ver": "Auto-update",
                "status": "ok",
                "update_kind": "none",
                "has_update_cmd": False,
                "note": app.get("desc", "Actualización gestionada por la propia aplicación."),
            })
    return items


def check_all_updates(active_apps, local_versions, full=False, on_update=None):
    """Ejecuta comprobaciones HTTPS en paralelo; winget solo corre si full=True."""
    vers = local_versions or {}
    active_ids = {a["id"] for a in active_apps}

    def _emit(item_id, **fields):
        if on_update:
            on_update(item_id, **fields)

    def _npm_latest(pkg):
        try:
            _, data, _ = http_get_json(f"https://registry.npmjs.org/{pkg}/latest", timeout=6.0, bypass_proxy=False)
            return str(data.get("version", "")).strip()
        except Exception:
            return ""

    def _chk_hub():
        try:
            _, data, _ = http_get_json(f"https://api.github.com/repos/{HUB_REPO}/releases/latest", timeout=6.0, bypass_proxy=False)
            tag = str(data.get("tag_name", "")).strip()
            latest_v = tag.lstrip("v") if tag else ""
            rel_url = str(data.get("html_url", "")).strip() or HUB_RELEASES_URL
            dl_url = rel_url
            for asset in data.get("assets", []) or []:
                aname = str(asset.get("name", ""))
                if aname.startswith("Instalador-CodeMie-AI-Hub") and aname.endswith(".exe"):
                    dl_url = str(asset.get("browser_download_url", "")).strip() or dl_url
                    break
            st = "update" if is_remote_newer(latest_v, HUB_VERSION) else ("ok" if latest_v else "unknown")
            _emit("codemie_hub", local_ver=HUB_VERSION, latest_ver=latest_v or "—", status=st, download_url=dl_url, release_url=rel_url)
        except Exception:
            _emit("codemie_hub", local_ver=HUB_VERSION, latest_ver="—", status="unknown")

    def _chk_cli():
        loc = vers.get("codemie_cli", "?")
        lat = _npm_latest("@codemieai/code")
        st = "update" if is_remote_newer(lat, loc) else ("ok" if lat else "unknown")
        _emit("codemie_cli", local_ver=loc, latest_ver=lat or "—", status=st)

    def _chk_opencode():
        desk_loc = vers.get("opencode", "?")
        cli_loc = vers.get("opencode_cli", "")
        loc_txt = f"{desk_loc}" + (f" / CLI {cli_loc}" if cli_loc else "")
        desk_lat = ""
        cli_lat = _npm_latest("opencode-ai")
        dl_url = "https://opencode.ai/download"
        try:
            _, yml, _ = http_get_text("https://opencode.ai/update/api/latest/desktop/opencode/latest.yml", timeout=5.0, bypass_proxy=False)
            desk_lat = _yaml_scalar(yml, "version")
            m = re.search(r"https?://[^\s'\"]+(?:x64|amd64|win)[^\s'\"]*\.exe", yml, re.IGNORECASE)
            if m:
                dl_url = m.group(0)
        except Exception:
            pass
        if not desk_lat:
            try:
                _, gh, _ = http_get_json("https://api.github.com/repos/anomalyco/opencode/releases/latest", timeout=5.0, bypass_proxy=False)
                desk_lat = str(gh.get("tag_name", "")).lstrip("v")
            except Exception:
                pass
        need_cli = is_remote_newer(cli_lat, cli_loc)
        need_desk = is_remote_newer(desk_lat, desk_loc)
        lat_txt = (f"Desktop {desk_lat}" if desk_lat else "") + (f" / CLI {cli_lat}" if cli_lat else "")
        st = "update" if (need_cli or need_desk) else ("ok" if lat_txt else "unknown")
        _emit("opencode", local_ver=loc_txt, latest_ver=lat_txt or "—", status=st, download_url=dl_url)

    def _chk_hermes():
        loc = vers.get("hermes", "?")
        lat = ""
        rel_url = "https://github.com/NousResearch/hermes-agent/releases/latest"
        try:
            _, data, _ = http_get_json("https://api.github.com/repos/NousResearch/hermes-agent/releases/latest", timeout=6.0, bypass_proxy=False)
            lat = str(data.get("tag_name", "")).strip().lstrip("v")
            rel_url = str(data.get("html_url", "")).strip() or rel_url
        except Exception:
            pass
        st = "update" if is_remote_newer(lat, loc) else ("ok" if lat else "unknown")
        _emit("hermes", local_ver=loc, latest_ver=lat or "—", status=st, release_url=rel_url)

    def _chk_deepseek():
        loc = vers.get("deepseek_harness", "?")
        lat = ""
        dl_url = ""
        try:
            _, yml, _ = http_get_text("https://download.deepseek.com/dsh-desk/feeds/win-x64/stable.yml", timeout=5.0, bypass_proxy=False)
            lat = _yaml_scalar(yml, "version")
            m = re.search(r"https?://[^\s'\"]+\.exe", yml)
            if m:
                dl_url = m.group(0)
        except Exception:
            pass
        st = "update" if is_remote_newer(lat, loc) else ("ok" if lat else "unknown")
        _emit("deepseek_harness", local_ver=loc, latest_ver=lat or "—", status=st, download_url=dl_url)

    def _chk_vscode():
        loc = vers.get("vscode", "?")
        lat = ""
        dl_url = ""
        try:
            _, data, _ = http_get_json("https://update.code.visualstudio.com/api/update/win32-x64-user/stable/latest", timeout=5.0, bypass_proxy=False)
            lat = str(data.get("name", "")).strip()
            dl_url = str(data.get("url", "")).strip()
        except Exception:
            pass
        st = "update" if is_remote_newer(lat, loc) else ("ok" if lat else "unknown")
        _emit("vscode", local_ver=loc, latest_ver=lat or "—", status=st, download_url=dl_url)

    def _chk_npm_app(aid, pkg):
        loc = vers.get(aid, "?")
        lat = _npm_latest(pkg)
        st = "update" if is_remote_newer(lat, loc) else ("ok" if lat else "unknown")
        _emit(aid, local_ver=loc, latest_ver=lat or "—", status=st)

    def _chk_aider():
        loc = vers.get("aider", "?")
        lat = ""
        try:
            _, data, _ = http_get_json("https://pypi.org/pypi/aider-chat/json", timeout=5.0, bypass_proxy=False)
            lat = str(data.get("info", {}).get("version", "")).strip()
        except Exception:
            pass
        st = "update" if is_remote_newer(lat, loc) else ("ok" if lat else "unknown")
        _emit("aider", local_ver=loc, latest_ver=lat or "—", status=st)

    def _chk_claude_winget():
        if not full:
            _emit("claude", local_ver=vers.get("claude", "App Store"), latest_ver="Bajo demanda", status="idle")
            return
        winget_exe = shutil.which("winget")
        if not winget_exe:
            _emit("claude", local_ver=vers.get("claude", "App Store"), latest_ver="—", status="unknown")
            return
        try:
            res = subprocess.run(
                [winget_exe, "upgrade", "--accept-source-agreements", "--disable-interactivity"],
                shell=False, capture_output=True, text=True, encoding="utf-8", errors="replace",
                timeout=18, **silent_subproc_kwargs(),
            )
            out = (res.stdout or "").strip()
            avail = ""
            for line in out.splitlines():
                if "Anthropic.Claude" in line:
                    vf = re.findall(r"\b\d+\.\d+\.\d+(?:\.\d+)?\b", line)
                    avail = vf[-1] if vf else "Disponible"
                    break
            _emit(
                "claude",
                local_ver=vers.get("claude", "App Store"),
                latest_ver=avail or ("Al día" if out else "—"),
                status="update" if avail else ("ok" if out else "unknown"),
            )
        except Exception:
            _emit("claude", local_ver=vers.get("claude", "App Store"), latest_ver="—", status="unknown")

    tasks = [_chk_hub, _chk_cli]
    if "opencode" in active_ids:
        tasks.append(_chk_opencode)
    if "hermes" in active_ids:
        tasks.append(_chk_hermes)
    if "deepseek_harness" in active_ids:
        tasks.append(_chk_deepseek)
    if "vscode" in active_ids:
        tasks.append(_chk_vscode)
    if "claude" in active_ids:
        tasks.append(_chk_claude_winget)
    if "codex" in active_ids:
        tasks.append(lambda: _chk_npm_app("codex", "@openai/codex"))
    if "claudecode" in active_ids:
        tasks.append(lambda: _chk_npm_app("claudecode", "@anthropic-ai/claude-code"))
    if "aider" in active_ids:
        tasks.append(_chk_aider)

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        futs = [pool.submit(fn) for fn in tasks]
        concurrent.futures.wait(futs)
