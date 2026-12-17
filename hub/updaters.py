#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Comprobación paralela de actualizaciones oficiales vía HTTPS puro."""

import os
import re
import sys
import shutil
import subprocess
import concurrent.futures
from urllib.parse import urljoin

from hub import HUB_VERSION, HUB_REPO, HUB_RELEASES_URL
from hub.win32_utils import (
    get_pe_file_version,
    http_get_json,
    http_get_text,
    semver_sort_key,
    silent_subproc_kwargs,
)


def is_remote_newer(remote_ver, local_ver):
    """Compara versiones tolerando sufijos prerelease (-dev, -alpha, -beta, -rc, fechas entre paréntesis)."""
    r_str = str(remote_ver or "").strip()
    l_str = str(local_ver or "").strip()
    if not r_str or not l_str or l_str == "?":
        return False
    r_key = semver_sort_key(r_str)
    l_key = semver_sort_key(l_str)
    if r_key[1] < 0 or l_key[1] < 0:
        return False
    return r_key > l_key


def _yaml_scalar(text, key):
    m = re.search(rf"^{re.escape(key)}:\s*(?:>-\s*\r?\n\s*)?['\"]?([^\r\n'\"#]+)", text, re.MULTILINE)
    return m.group(1).strip() if m else ""


def _extract_x64_exe_url(yml, base_url=""):
    """Extrae la URL .exe de arquitectura x64 desde un feed YAML evitando arm64/aarch64."""
    text = str(yml or "")
    candidates = re.findall(r"https?://[^\s'\"]+\.exe(?:\?[^\s'\"]*)?", text, re.IGNORECASE)
    for url in candidates:
        low = url.lower()
        if any(arch in low for arch in ("x64", "amd64", "win64")) and not any(bad in low for bad in ("arm64", "aarch64")):
            return url
    for url in candidates:
        low = url.lower()
        if not any(bad in low for bad in ("arm64", "aarch64")):
            return url
    if base_url:
        for rel in re.findall(r"(?:url|path):\s*(?:>-\s*\r?\n\s*)?['\"]?([^\r\n'\"]+\.exe)", text, re.IGNORECASE):
            rel = rel.strip()
            low = rel.lower()
            if rel and not rel.startswith("http") and not any(bad in low for bad in ("arm64", "aarch64")):
                return urljoin(base_url, rel)
    return ""


def _is_claude_msix_installed():
    """Comprueba si Claude Desktop está instalado como paquete MSIX / Microsoft Store."""
    if sys.platform != "win32":
        return False
    try:
        import winreg
        reg_path = r"Software\Classes\Local Settings\Software\Microsoft\Windows\CurrentVersion\AppModel\Repository\Packages"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, reg_path, 0, winreg.KEY_READ) as k:
            idx = 0
            while True:
                try:
                    sub = winreg.EnumKey(k, idx)
                    idx += 1
                    if sub.startswith("Claude_"):
                        return True
                except OSError:
                    break
    except Exception:
        pass
    return False


def _detect_claudecode_install():
    """Detecta si Claude Code CLI usa binario nativo (~/.local/bin/claude.exe) o paquete npm."""
    home = os.path.expanduser("~")
    roaming = os.environ.get("APPDATA", os.path.join(home, "AppData", "Roaming"))
    npm_pkg = os.path.join(roaming, "npm", "node_modules", "@anthropic-ai", "claude-code", "package.json")
    native_exe = os.path.join(home, ".local", "bin", "claude.exe")
    which_claude = shutil.which("claude") or ""
    use_native = False
    if which_claude.lower().endswith(".exe"):
        use_native = True
    elif os.path.exists(native_exe):
        if not os.path.exists(npm_pkg):
            use_native = True
        else:
            try:
                import json
                with open(npm_pkg, "r", encoding="utf-8") as f:
                    npm_ver = str(json.load(f).get("version", "")).strip()
                nat_ver = get_pe_file_version(native_exe)
                if nat_ver and (not npm_ver or semver_sort_key(nat_ver) >= semver_sort_key(npm_ver)):
                    use_native = True
            except Exception:
                pass
    if use_native:
        return (
            "Claude CLI (nativo)",
            "claude update",
            "Actualización oficial nativa mediante 'claude update'.",
        )
    return (
        "npm",
        "npm install -g @anthropic-ai/claude-code@latest",
        "Actualización oficial vía npm (@anthropic-ai/claude-code).",
    )


def _detect_aider_update_cmd():
    """Selecciona el gestor correcto para actualizar Aider CLI (uv / pipx / pip)."""
    home = os.path.expanduser("~")
    aider_local = os.path.join(home, ".local", "bin", "aider.exe")
    if shutil.which("uv") and os.path.exists(aider_local):
        return "uv tool upgrade aider-chat"
    if shutil.which("pipx"):
        return "pipx upgrade aider-chat"
    return "pip install -U aider-chat"


def build_initial_update_items(active_apps, local_versions):
    """Genera los ítems de actualización iniciales sin bloquear ni lanzar subprocesos."""
    vers = local_versions or {}
    claude_is_msix = _is_claude_msix_installed()
    cc_src, cc_cmd, cc_note = _detect_claudecode_install()
    aider_cmd = _detect_aider_update_cmd()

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
            "release_notes": "",
            "note": "Aplicación principal WebView2. Permite descarga y actualización automática en 1 clic.",
        },
        {
            "id": "codemie_cli",
            "name": "CodeMie CLI & Proxy (@codemieai/code)",
            "source": "npm",
            "local_ver": vers.get("codemie_cli", "?"),
            "latest_ver": "Comprobando...",
            "status": "checking",
            "update_kind": "codemie_cli_managed",
            "has_update_cmd": True,
            "update_cmd": "__managed__:codemie_cli",
            "note": "Actualiza @codemieai/code, reaplica los parches (Keep-Alive, Claude) y reinicia el puerto 4001 de forma segura.",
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
                "update_kind": "dual",
                "need_desk": False,
                "need_cli": False,
                "desk_local": oc_desk,
                "desk_latest": "",
                "cli_local": oc_cli,
                "cli_latest": "",
                "has_update_cmd": True,
                "update_cmd": "npm install -g opencode-ai@latest",
                "download_url": "https://opencode.ai/download",
                "note": "Comprueba la versión oficial Desktop x64 y actualiza OpenCode CLI vía npm por separado.",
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
                "update_cmd": "hermes update --yes && node sync_hermes_configs.mjs",
                "release_url": "https://github.com/NousResearch/hermes-agent/releases/latest",
                "note": "Ejecuta 'hermes update --yes' sin pausas y resincroniza todos los perfiles locales.",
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
                "note": "Comprueba el canal stable oficial y descarga el instalador x64 si hay versión nueva.",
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
                "update_cmd": "winget upgrade --id Microsoft.VisualStudioCode --accept-source-agreements --accept-package-agreements --disable-interactivity",
                "download_url": "",
                "note": "Consulta directa a update.code.visualstudio.com (instalación en 1 clic).",
            })
        elif aid == "claude":
            if claude_is_msix:
                items.append({
                    "id": "claude",
                    "name": "Claude Desktop",
                    "source": "Microsoft Store",
                    "local_ver": vers.get("claude", "App Store"),
                    "latest_ver": "Microsoft Store",
                    "status": "ok",
                    "update_kind": "store",
                    "has_update_cmd": False,
                    "update_cmd": "",
                    "download_url": "ms-windows-store://downloadsandupdates",
                    "note": "Instalada desde Microsoft Store (MSIX). Pulsa 'Comprobar ahora' para verificar winget o ábrela en Store.",
                })
            else:
                items.append({
                    "id": "claude",
                    "name": "Claude Desktop",
                    "source": "winget",
                    "local_ver": vers.get("claude", "App Store"),
                    "latest_ver": "Bajo demanda",
                    "status": "idle",
                    "update_kind": "cmd",
                    "has_update_cmd": True,
                    "update_cmd": "winget upgrade --id Anthropic.Claude --accept-source-agreements --accept-package-agreements --disable-interactivity",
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
                "source": cc_src,
                "local_ver": vers.get("claudecode", "?"),
                "latest_ver": "Comprobando...",
                "status": "checking",
                "update_kind": "cmd",
                "has_update_cmd": True,
                "update_cmd": cc_cmd,
                "note": cc_note,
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
                "update_cmd": aider_cmd,
                "note": f"Consulta oficial a PyPI (actualización vía {aider_cmd.split()[0]}).",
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
            rel_notes = str(data.get("body") or "").strip()[:2400]
            dl_url = rel_url
            sha_url = ""
            for asset in data.get("assets", []) or []:
                aname = str(asset.get("name", ""))
                burl = str(asset.get("browser_download_url", "")).strip()
                if aname.startswith("Instalador-CodeMie-AI-Hub") and aname.endswith(".exe") and burl:
                    dl_url = burl
                elif aname.upper() == "SHA256SUMS.TXT" and burl:
                    sha_url = burl
            st = "update" if is_remote_newer(latest_v, HUB_VERSION) else ("ok" if latest_v else "unknown")
            _emit("codemie_hub", local_ver=HUB_VERSION, latest_ver=latest_v or "—", status=st, download_url=dl_url, sha256_url=sha_url, release_url=rel_url, release_notes=rel_notes)
        except Exception:
            _emit("codemie_hub", local_ver=HUB_VERSION, latest_ver="—", status="unknown")

    def _chk_cli():
        loc = vers.get("codemie_cli", "?")
        lat = _npm_latest("@codemieai/code")
        st = "update" if is_remote_newer(lat, loc) else ("ok" if (lat and loc and loc != "?") else "unknown")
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
            found = _extract_x64_exe_url(yml, base_url="https://opencode.ai/update/api/latest/desktop/opencode/")
            if found:
                dl_url = found
        except Exception:
            pass
        if not desk_lat:
            try:
                _, gh, _ = http_get_json("https://api.github.com/repos/anomalyco/opencode/releases/latest", timeout=5.0, bypass_proxy=False)
                desk_lat = str(gh.get("tag_name", "")).lstrip("v")
                for asset in gh.get("assets", []) or []:
                    aname = str(asset.get("name", "")).lower()
                    if aname.endswith(".exe") and any(a in aname for a in ("x64", "amd64", "win64")) and "arm64" not in aname:
                        dl_url = str(asset.get("browser_download_url", "")).strip() or dl_url
                        break
            except Exception:
                pass
        need_cli = is_remote_newer(cli_lat, cli_loc)
        need_desk = is_remote_newer(desk_lat, desk_loc)
        lat_txt = (f"Desktop {desk_lat}" if desk_lat else "") + (f" / CLI {cli_lat}" if cli_lat else "")
        st = "update" if (need_cli or need_desk) else ("ok" if lat_txt else "unknown")
        _emit(
            "opencode",
            local_ver=loc_txt,
            latest_ver=lat_txt.strip(" /") or "—",
            status=st,
            download_url=dl_url,
            need_desk=need_desk,
            need_cli=need_cli,
            desk_local=desk_loc,
            desk_latest=desk_lat,
            cli_local=cli_loc,
            cli_latest=cli_lat,
        )

    def _chk_hermes():
        loc = vers.get("hermes", "?")
        lat = ""
        rel_url = "https://github.com/NousResearch/hermes-agent/releases/latest"
        rel_notes = ""
        try:
            _, data, _ = http_get_json("https://api.github.com/repos/NousResearch/hermes-agent/releases/latest", timeout=6.0, bypass_proxy=False)
            lat = str(data.get("tag_name", "")).strip().lstrip("v")
            rel_url = str(data.get("html_url", "")).strip() or rel_url
            rel_notes = str(data.get("body") or "").strip()[:2400]
        except Exception:
            pass
        st = "update" if is_remote_newer(lat, loc) else ("ok" if (lat and loc and loc != "?") else "unknown")
        _emit("hermes", local_ver=loc, latest_ver=lat or "—", status=st, release_url=rel_url, release_notes=rel_notes)

    def _chk_deepseek():
        loc = vers.get("deepseek_harness", "?")
        lat = ""
        dl_url = ""
        try:
            _, yml, _ = http_get_text("https://download.deepseek.com/dsh-desk/feeds/win-x64/stable.yml", timeout=5.0, bypass_proxy=False)
            lat = _yaml_scalar(yml, "version")
            dl_url = _extract_x64_exe_url(yml, base_url="https://download.deepseek.com/dsh-desk/feeds/win-x64/")
        except Exception:
            pass
        st = "update" if is_remote_newer(lat, loc) else ("ok" if (lat and loc and loc != "?") else "unknown")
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
        st = "update" if is_remote_newer(lat, loc) else ("ok" if (lat and loc and loc != "?") else "unknown")
        _emit("vscode", local_ver=loc, latest_ver=lat or "—", status=st, download_url=dl_url)

    def _chk_npm_app(aid, pkg):
        loc = vers.get(aid, "?")
        lat = _npm_latest(pkg)
        st = "update" if is_remote_newer(lat, loc) else ("ok" if (lat and loc and loc != "?") else "unknown")
        _emit(aid, local_ver=loc, latest_ver=lat or "—", status=st)

    def _chk_aider():
        loc = vers.get("aider", "?")
        lat = ""
        try:
            _, data, _ = http_get_json("https://pypi.org/pypi/aider-chat/json", timeout=5.0, bypass_proxy=False)
            lat = str(data.get("info", {}).get("version", "")).strip()
        except Exception:
            pass
        st = "update" if is_remote_newer(lat, loc) else ("ok" if (lat and loc and loc != "?") else "unknown")
        _emit("aider", local_ver=loc, latest_ver=lat or "—", status=st)

    def _chk_claude_winget():
        is_msix = _is_claude_msix_installed()
        loc_ver = vers.get("claude", "App Store")
        if not full:
            if is_msix:
                _emit(
                    "claude",
                    local_ver=loc_ver,
                    latest_ver="Microsoft Store",
                    status="ok",
                    update_kind="store",
                    has_update_cmd=False,
                    update_cmd="",
                    download_url="ms-windows-store://downloadsandupdates",
                )
            else:
                _emit("claude", local_ver=loc_ver, latest_ver="Bajo demanda", status="idle")
            return
        winget_exe = shutil.which("winget")
        if not winget_exe:
            if is_msix:
                _emit("claude", local_ver=loc_ver, latest_ver="Microsoft Store", status="ok", update_kind="store")
            else:
                _emit("claude", local_ver=loc_ver, latest_ver="—", status="unknown")
            return
        try:
            res = subprocess.run(
                [winget_exe, "upgrade", "--id", "Anthropic.Claude", "--accept-source-agreements", "--disable-interactivity"],
                stdin=subprocess.DEVNULL,
                shell=False, capture_output=True, text=True, encoding="utf-8", errors="replace",
                timeout=18, **silent_subproc_kwargs(),
            )
            out = (res.stdout or "").strip()
            avail = ""
            for line in out.splitlines():
                if "Anthropic.Claude" in line:
                    vf = re.findall(r"\b\d+\.\d+\.\d+(?:\.\d+)?\b", line)
                    if len(vf) >= 2 and is_remote_newer(vf[-1], vf[-2]):
                        avail = vf[-1]
                    elif vf and is_remote_newer(vf[-1], loc_ver):
                        avail = vf[-1]
                    break
            if avail:
                _emit(
                    "claude",
                    local_ver=loc_ver,
                    latest_ver=avail,
                    status="update",
                    update_kind="cmd",
                    has_update_cmd=True,
                    update_cmd="winget upgrade --id Anthropic.Claude --accept-source-agreements --accept-package-agreements --disable-interactivity",
                )
            elif is_msix:
                _emit(
                    "claude",
                    local_ver=loc_ver,
                    latest_ver="Microsoft Store",
                    status="ok",
                    update_kind="store",
                    has_update_cmd=False,
                    update_cmd="",
                    download_url="ms-windows-store://downloadsandupdates",
                )
            else:
                _emit(
                    "claude",
                    local_ver=loc_ver,
                    latest_ver="Al día" if out else "—",
                    status="ok" if out else "unknown",
                )
        except Exception:
            if is_msix:
                _emit("claude", local_ver=loc_ver, latest_ver="Microsoft Store", status="ok", update_kind="store")
            else:
                _emit("claude", local_ver=loc_ver, latest_ver="—", status="unknown")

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
