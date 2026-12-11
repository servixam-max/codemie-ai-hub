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
        "cursor": [
            os.path.join(roaming, "Cursor", "User", "settings.json"),
            os.path.join(home, ".cursor", ".env"),
            os.path.join(home, ".grok", "config.toml"),
        ],
        "claudecode": [os.path.join(home, ".claude", ".env")],
        "codex": [os.path.join(home, ".codex", "config.toml")],
        "aider": [os.path.join(home, ".aider.conf.yml")],
        "continue_dev": [os.path.join(home, ".continue", "config.yaml")],
        "windsurf": [os.path.join(roaming, "Windsurf", "User", "settings.json")],
        "cline_roo": [os.path.join(home, ".codemie", "cline-roo-proxy.json")],
    }
    if aid in mapping:
        return mapping[aid]
    cfg_p = app.get("config_path", "")
    if cfg_p:
        return [os.path.expandvars(os.path.expanduser(cfg_p))]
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


def _deep_set_json(obj, dot_path, value):
    parts = [p for p in str(dot_path or "").split(".") if p]
    if not parts:
        return
    cur = obj
    for part in parts[:-1]:
        if not isinstance(cur.get(part), dict):
            cur[part] = {}
        cur = cur[part]
    cur[parts[-1]] = value


def _upsert_env_file(path, updates):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    lines = []
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            lines = f.read().splitlines()
    remaining = dict(updates)
    new_lines = []
    for line in lines:
        m = re.match(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=", line)
        if m and m.group(1) in remaining:
            k = m.group(1)
            new_lines.append(f"{k}={remaining.pop(k)}")
        else:
            new_lines.append(line)
    for k, v in remaining.items():
        new_lines.append(f"{k}={v}")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(new_lines) + "\n")


def _sync_continue_yaml(model_id, log_cb):
    home = os.path.expanduser("~")
    cfg_path = os.path.join(home, ".continue", "config.yaml")
    os.makedirs(os.path.dirname(cfg_path), exist_ok=True)

    block = "\n".join([
        f"  - name: CodeMie ({model_id})",
        "    provider: openai",
        f"    model: {model_id}",
        "    apiBase: http://127.0.0.1:4001/v1",
        "    apiKey: codemie-proxy",
        "    roles:",
        "      - chat",
        "      - edit",
        "      - apply",
    ])
    marked = f"  # BEGIN CODEMIE HUB\n{block}\n  # END CODEMIE HUB"

    if not os.path.exists(cfg_path):
        content = "\n".join([
            "name: CodeMie Proxy Config",
            "version: 1.0.0",
            "schema: v1",
            "",
            "models:",
            marked,
            "",
        ])
    else:
        with open(cfg_path, "r", encoding="utf-8", errors="replace") as f:
            raw = f.read()
        if "# BEGIN CODEMIE HUB" in raw and "# END CODEMIE HUB" in raw:
            content = re.sub(
                r"[ \t]*# BEGIN CODEMIE HUB.*?# END CODEMIE HUB",
                marked,
                raw,
                flags=re.DOTALL,
            )
        elif re.search(r"^models:\s*$", raw, re.MULTILINE):
            content = re.sub(r"^models:\s*$", f"models:\n{marked}", raw, count=1, flags=re.MULTILINE)
        else:
            content = raw.rstrip() + f"\n\nmodels:\n{marked}\n"

    with open(cfg_path, "w", encoding="utf-8") as f:
        f.write(content)
    log_cb(f"✓ Continue.dev actualizado en {cfg_path} (modelo: {model_id})", "success")
    return True


def _sync_windsurf(model_id, log_cb):
    home = os.path.expanduser("~")
    roaming = os.environ.get("APPDATA", os.path.join(home, "AppData", "Roaming"))
    settings_path = os.path.join(roaming, "Windsurf", "User", "settings.json")
    os.makedirs(os.path.dirname(settings_path), exist_ok=True)
    data = {}
    if os.path.exists(settings_path):
        try:
            with open(settings_path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            data = {}
    data["windsurf.model"] = model_id
    data["codemie.model"] = model_id
    data["openai.apiBase"] = "http://127.0.0.1:4001/v1"
    with open(settings_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

    env_path = os.path.join(home, ".windsurf", ".env")
    _upsert_env_file(env_path, {
        "OPENAI_BASE_URL": "http://127.0.0.1:4001/v1",
        "OPENAI_API_KEY": "codemie-proxy",
        "WINDSURF_MODEL": model_id,
    })
    log_cb(f"✓ Windsurf IDE configurado ({settings_path}) con modelo {model_id}", "success")
    return True


def _sync_cline_roo(model_id, log_cb):
    home = os.path.expanduser("~")
    ref_path = os.path.join(home, ".codemie", "cline-roo-proxy.json")
    os.makedirs(os.path.dirname(ref_path), exist_ok=True)
    payload = {
        "provider": "OpenAI Compatible",
        "baseUrl": "http://127.0.0.1:4001/v1",
        "apiKey": "codemie-proxy",
        "model": model_id,
    }
    with open(ref_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    log_cb(f"✓ Referencia Cline / Roo Code guardada en {ref_path}", "success")
    log_cb("  En VS Code -> Cline/Roo Settings elige 'OpenAI Compatible': URL http://127.0.0.1:4001/v1 | Key codemie-proxy", "info")
    return True


def _sync_declarative_custom(app, model_id, registry, log_cb):
    fmt = app.get("config_format", "launch_env")
    protocol = app.get("protocol", "openai")
    base_url = "http://127.0.0.1:4001" if protocol == "anthropic" else "http://127.0.0.1:4001/v1"

    registry.update_custom_saved_model(app["id"], model_id)

    if fmt == "launch_env" or not app.get("config_path"):
        log_cb(f"✓ {app['name']} configurada por inyección de entorno al abrir (modelo: {model_id}).", "success")
        return True

    cfg_path = os.path.expandvars(os.path.expanduser(app["config_path"]))
    os.makedirs(os.path.dirname(cfg_path), exist_ok=True)
    bkey = app.get("base_url_key") or ("ANTHROPIC_BASE_URL" if protocol == "anthropic" else "OPENAI_BASE_URL")
    akey = app.get("api_key_key") or ("ANTHROPIC_API_KEY" if protocol == "anthropic" else "OPENAI_API_KEY")
    mkey = app.get("model_key") or "model"

    if fmt == "env":
        _upsert_env_file(cfg_path, {bkey: base_url, akey: "codemie-proxy", mkey: model_id})
    elif fmt == "json":
        data = {}
        if os.path.exists(cfg_path):
            try:
                with open(cfg_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
            except Exception:
                data = {}
        _deep_set_json(data, bkey, base_url)
        _deep_set_json(data, akey, "codemie-proxy")
        _deep_set_json(data, mkey, model_id)
        with open(cfg_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    elif fmt in ("yaml", "toml"):
        sep = ": " if fmt == "yaml" else " = "
        q = lambda s: f'"{s}"' if fmt == "toml" else s
        updates = {bkey.split(".")[-1]: q(base_url), akey.split(".")[-1]: q("codemie-proxy"), mkey.split(".")[-1]: q(model_id)}
        lines = []
        if os.path.exists(cfg_path):
            with open(cfg_path, "r", encoding="utf-8", errors="replace") as f:
                lines = f.read().splitlines()
        out_lines = []
        for line in lines:
            matched = False
            for k, val in list(updates.items()):
                if re.match(rf"^\s*{re.escape(k)}\s*[:=]", line):
                    out_lines.append(f"{k}{sep}{val}")
                    updates.pop(k)
                    matched = True
                    break
            if not matched:
                out_lines.append(line)
        for k, val in updates.items():
            out_lines.append(f"{k}{sep}{val}")
        with open(cfg_path, "w", encoding="utf-8") as f:
            f.write("\n".join(out_lines) + "\n")

    log_cb(f"✓ {app['name']} sincronizada en {cfg_path} (modelo: {model_id}).", "success")
    return True


def sync_app_now(app, model_id, base_dir, registry, log_cb):
    """Sincroniza una aplicación (script .mjs directo sin consola o declarativa) con backup previo."""
    backup_app_configs(app, base_dir=base_dir)
    mode = app.get("sync_mode", "script")

    if mode == "continue_yaml":
        return _sync_continue_yaml(model_id, log_cb)
    if mode == "windsurf_json":
        return _sync_windsurf(model_id, log_cb)
    if mode == "manual_copy":
        return _sync_cline_roo(model_id, log_cb)
    if mode == "declarative" or app.get("is_custom"):
        return _sync_declarative_custom(app, model_id, registry, log_cb)

    # Modo script Node (.mjs) directo sin abrir cmd/bat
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
