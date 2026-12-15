#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Motor de sincronización unificado y gestión de copias de seguridad."""

import os
import re
import json
import time
import shutil
import subprocess

from hub.win32_utils import refresh_windows_path, silent_subproc_kwargs

BACKUP_ROOT = os.path.join(
    os.environ.get("LOCALAPPDATA", os.path.expanduser(r"~\AppData\Local")),
    "CodeMie AI Hub",
    "backups",
)


def _app_primary_config_files(app, base_dir):
    home = os.path.expanduser("~")
    local_app = os.environ.get("LOCALAPPDATA", os.path.join(home, "AppData", "Local"))
    roaming = os.environ.get("APPDATA", os.path.join(home, "AppData", "Roaming"))
    aid = app.get("id", "")
    mapping = {
        "opencode": [
            os.path.join(home, ".config", "opencode", "opencode.json"),
            os.path.join(home, ".opencode", "opencode.json"),
        ],
        "hermes": [
            os.path.join(local_app, "hermes", "config.yaml"),
            os.path.join(local_app, "hermes", "auth.json"),
        ],
        "deepseek_harness": [
            os.path.join(home, ".dsh", "profiles", "desktop", "cordis.patch.yml"),
        ],
        "claude": [
            os.path.join(home, ".claude", "hub-model.json"),
        ],
        "vscode": [
            os.path.join(home, ".codemie", "codemie-cli.config.json"),
            os.path.join(roaming, "Code", "User", "settings.json"),
        ],
        "claudecode": [os.path.join(home, ".claude", ".env")],
        "codex": [os.path.join(home, ".codex", "config.toml")],
        "aider": [os.path.join(home, ".aider.conf.yml")],
    }
    if aid in mapping:
        return mapping[aid]
    return []


def backup_app_configs(app, base_dir="", max_per_app=5):
    """Guarda snapshot previo a sincronizar (máximo N copias recientes por app)."""
    aid = app.get("id", "unknown")
    created = []
    ts = time.strftime("%Y%m%d-%H%M%S")
    app_dir = os.path.join(BACKUP_ROOT, aid)

    for src in _app_primary_config_files(app, base_dir):
        if not src or not os.path.isfile(src):
            continue
        try:
            os.makedirs(app_dir, exist_ok=True)
            bname = f"{ts}_{os.path.basename(src)}"
            dst = os.path.join(app_dir, bname)
            shutil.copy2(src, dst)
            meta = {
                "app_id": aid,
                "app_name": app.get("name", aid),
                "filename": os.path.basename(src),
                "original_path": src,
                "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            }
            with open(dst + ".meta.json", "w", encoding="utf-8") as mf:
                json.dump(meta, mf, indent=2, ensure_ascii=False)
            created.append(dst)
        except Exception:
            pass

    if os.path.isdir(app_dir):
        try:
            data_files = sorted(
                [
                    os.path.join(app_dir, f)
                    for f in os.listdir(app_dir)
                    if not f.endswith(".meta.json") and os.path.isfile(os.path.join(app_dir, f))
                ],
                key=lambda p: os.path.getmtime(p),
                reverse=True,
            )
            for old_f in data_files[max_per_app:]:
                try:
                    os.remove(old_f)
                except Exception:
                    pass
                if os.path.exists(old_f + ".meta.json"):
                    try:
                        os.remove(old_f + ".meta.json")
                    except Exception:
                        pass
        except Exception:
            pass
    return created


def list_backups(limit=30):
    """Lista las copias de seguridad más recientes ordenadas por fecha descendente."""
    if not os.path.isdir(BACKUP_ROOT):
        return []
    out = []
    for aid in os.listdir(BACKUP_ROOT):
        app_dir = os.path.join(BACKUP_ROOT, aid)
        if not os.path.isdir(app_dir):
            continue
        for fname in os.listdir(app_dir):
            if fname.endswith(".meta.json"):
                continue
            fpath = os.path.join(app_dir, fname)
            if not os.path.isfile(fpath):
                continue
            meta = {}
            if os.path.exists(fpath + ".meta.json"):
                try:
                    with open(fpath + ".meta.json", "r", encoding="utf-8") as mf:
                        meta = json.load(mf)
                except Exception:
                    pass
            if not meta.get("original_path"):
                continue
            out.append({
                "id": f"{aid}/{fname}",
                "app_id": meta.get("app_id", aid),
                "app_name": meta.get("app_name", aid),
                "filename": meta.get("filename", fname),
                "original_path": meta["original_path"],
                "created_at": meta.get("created_at", ""),
                "backup_path": fpath,
                "size_bytes": os.path.getsize(fpath),
                "_mtime": os.path.getmtime(fpath),
            })
    out.sort(key=lambda x: x["_mtime"], reverse=True)
    for x in out:
        x.pop("_mtime", None)
    return out[:limit]


def restore_backup(backup_path):
    """Restaura un archivo de configuración desde su snapshot validado en BACKUP_ROOT."""
    abs_root = os.path.abspath(BACKUP_ROOT)
    abs_target = os.path.abspath(str(backup_path or ""))
    if not abs_target.startswith(abs_root + os.sep) or not os.path.isfile(abs_target):
        return False, "Ruta de backup no válida."
    meta_path = abs_target + ".meta.json"
    if not os.path.exists(meta_path):
        return False, "Metadatos de origen no encontrados."
    try:
        with open(meta_path, "r", encoding="utf-8") as mf:
            meta = json.load(mf)
        orig = meta.get("original_path")
        if not orig:
            return False, "Ruta original vacía."
        os.makedirs(os.path.dirname(orig), exist_ok=True)
        shutil.copy2(abs_target, orig)
        return True, f"Restaurado {os.path.basename(orig)} ({meta.get('app_name', '')})"
    except Exception as e:
        return False, str(e)


_SECRET_LINE = re.compile(
    r"""(?ix)
    (["']?[\w.\-]*(?:api[_-]?key|token|secret|password|passwd|authorization|bearer|credential)[\w.\-]*["']?\s*[:=]\s*)
    (["']?)([^"'\r\n,}\]#]+)(["']?)
    """
)
_HIDDEN_FILES = {"auth.json"}
_SAFE_SECRET_VALUES = {"codemie-proxy", "true", "false", "null", "none", ""}
MAX_PREVIEW_BYTES = 16 * 1024


def redact_secrets(text):
    """Enmascara valores de claves sensibles (api_key, token, secret...) salvo el placeholder local."""
    def _sub(m):
        val = m.group(3).strip()
        if val.lower() in _SAFE_SECRET_VALUES:
            return m.group(0)
        return f"{m.group(1)}{m.group(2)}••••••••{m.group(4)}"

    return _SECRET_LINE.sub(_sub, text)


def inspect_app_files(app, base_dir):
    """Devuelve los archivos de configuración reales de una app con vista previa segura."""
    backups = list_backups(limit=200)
    out = []
    for path in _app_primary_config_files(app, base_dir):
        info = {
            "path": path,
            "name": os.path.basename(path),
            "exists": os.path.isfile(path),
            "size_bytes": 0,
            "modified_at": "",
            "content": "",
            "truncated": False,
            "hidden": False,
            "latest_backup": "",
        }
        if info["exists"]:
            try:
                st = os.stat(path)
                info["size_bytes"] = st.st_size
                info["modified_at"] = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(st.st_mtime))
                if os.path.basename(path).lower() in _HIDDEN_FILES:
                    info["hidden"] = True
                else:
                    with open(path, "r", encoding="utf-8", errors="replace") as f:
                        raw = f.read(MAX_PREVIEW_BYTES + 1)
                    info["truncated"] = len(raw) > MAX_PREVIEW_BYTES
                    info["content"] = redact_secrets(raw[:MAX_PREVIEW_BYTES])
            except Exception as e:
                info["content"] = f"<error: {e}>"
        norm = os.path.normcase(os.path.abspath(path))
        for b in backups:  # ya ordenados por fecha descendente
            if os.path.normcase(os.path.abspath(b.get("original_path", ""))) == norm:
                info["latest_backup"] = b["created_at"]
                break
        out.append(info)
    return out


def restore_latest_app_backup(app, base_dir):
    """Restaura la copia más reciente de cada archivo de configuración de la app."""
    backups = list_backups(limit=400)
    restored, errors = [], []
    for path in _app_primary_config_files(app, base_dir):
        norm = os.path.normcase(os.path.abspath(path))
        hit = next(
            (b for b in backups if os.path.normcase(os.path.abspath(b.get("original_path", ""))) == norm),
            None,
        )
        if not hit:
            continue
        ok, msg = restore_backup(hit["backup_path"])
        (restored if ok else errors).append(os.path.basename(path) if ok else msg)
    return restored, errors


def sync_app_now(app, model_id, base_dir, registry, log_cb):
    """Sincroniza una aplicación nativa (script .mjs directo sin consola) con backup previo."""
    backup_app_configs(app, base_dir=base_dir)

    refresh_windows_path()
    script_name = app.get("sync_script", "")
    script_path = os.path.join(base_dir, script_name) if script_name else ""
    node_exe = shutil.which("node")

    env = os.environ.copy()
    env["CODEMIE_MODEL"] = model_id

    if node_exe and script_path and os.path.exists(script_path):
        proc = subprocess.Popen(
            [node_exe, script_path, model_id],
            shell=False,
            cwd=base_dir,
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
            log_cb(line.rstrip(), "info")
        proc.wait()
        return proc.returncode == 0

    sync_bat = app.get("sync_bat", "")
    if sync_bat and os.path.exists(os.path.join(base_dir, sync_bat)):
        proc = subprocess.Popen(
            f'call "{sync_bat}" "{model_id}" --no-pause',
            shell=True,
            cwd=base_dir,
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
            log_cb(line.rstrip(), "info")
        proc.wait()
        return proc.returncode == 0

    log_cb(f"No se encontró sincronizador para {app.get('name')}.", "error")
    return False
