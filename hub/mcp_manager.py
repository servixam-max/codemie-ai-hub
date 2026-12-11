#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Gestor unificado de servidores MCP multi-aplicación (VS Code, Cursor, Claude, OpenCode, Windsurf)."""

import os
import re
import json
import copy
import time
import shutil

from hub.sync_engine import BACKUP_ROOT


def _default_mcp_targets():
    home = os.path.expanduser("~")
    roaming = os.environ.get("APPDATA", os.path.join(home, "AppData", "Roaming"))
    return [
        {
            "id": "vscode",
            "name": "VS Code",
            "path": os.path.join(roaming, "Code", "User", "mcp.json"),
            "root_key": "servers",
            "schema": "vscode",
        },
        {
            "id": "cursor",
            "name": "Grok Build (ex-Cursor)",
            "path": os.path.join(home, ".cursor", "mcp.json"),
            "root_key": "mcpServers",
            "schema": "standard",
        },
        {
            "id": "claudecode",
            "name": "Claude Code CLI",
            "path": os.path.join(home, ".claude.json"),
            "root_key": "mcpServers",
            "schema": "standard",
        },
        {
            "id": "opencode",
            "name": "OpenCode",
            "path": os.path.join(home, ".config", "opencode", "opencode.json"),
            "root_key": "mcp",
            "schema": "opencode",
        },
        {
            "id": "claude_desktop",
            "name": "Claude Desktop",
            "path": os.path.join(roaming, "Claude", "claude_desktop_config.json"),
            "root_key": "mcpServers",
            "schema": "standard",
        },
        {
            "id": "windsurf",
            "name": "Windsurf IDE",
            "path": os.path.join(home, ".codeium", "windsurf", "mcp_config.json"),
            "root_key": "mcpServers",
            "schema": "standard",
        },
    ]


MCP_TEMPLATES = [
    {
        "id": "filesystem",
        "name": "Filesystem (archivos locales)",
        "transport": "stdio",
        "command": "npx",
        "args": ["-y", "@modelcontextprotocol/server-filesystem", "%USERPROFILE%"],
        "env": {},
        "desc": "Acceso controlado de lectura/escritura a carpetas locales.",
    },
    {
        "id": "fetch",
        "name": "Fetch Web (HTTP / Markdown)",
        "transport": "stdio",
        "command": "uvx",
        "args": ["mcp-server-fetch"],
        "env": {},
        "desc": "Descarga y convierte páginas web en texto limpio para el LLM.",
    },
    {
        "id": "memory",
        "name": "Memory (grafo persistente)",
        "transport": "stdio",
        "command": "npx",
        "args": ["-y", "@modelcontextprotocol/server-memory"],
        "env": {},
        "desc": "Memoria persistente entre sesiones mediante grafo de conocimiento.",
    },
    {
        "id": "sequential-thinking",
        "name": "Sequential Thinking",
        "transport": "stdio",
        "command": "npx",
        "args": ["-y", "@modelcontextprotocol/server-sequential-thinking"],
        "env": {},
        "desc": "Razonamiento paso a paso estructurado para tareas complejas.",
    },
    {
        "id": "github",
        "name": "GitHub MCP",
        "transport": "stdio",
        "command": "npx",
        "args": ["-y", "@modelcontextprotocol/server-github"],
        "env": {"GITHUB_PERSONAL_ACCESS_TOKEN": ""},
        "desc": "Repositorios, PRs, issues y código de GitHub (requiere token).",
    },
    {
        "id": "playwright",
        "name": "Playwright Browser",
        "transport": "stdio",
        "command": "npx",
        "args": ["-y", "@playwright/mcp@latest"],
        "env": {},
        "desc": "Automatización web e inspección DOM real desde agentes.",
    },
]


def _slugify(val):
    s = re.sub(r"[^a-zA-Z0-9._-]+", "-", str(val or "").strip()).strip("-")
    return s or f"mcp-{int(time.time())}"


def _expand_str(val):
    if not isinstance(val, str):
        return val
    return os.path.expandvars(os.path.expanduser(val))


def _format_server_for_schema(server, schema, expand_paths=True):
    transport = str(server.get("transport") or "stdio").lower()
    env_raw = server.get("env") if isinstance(server.get("env"), dict) else {}
    headers_raw = server.get("headers") if isinstance(server.get("headers"), dict) else {}

    if transport == "http":
        url = str(server.get("url") or "").strip()
        if schema == "opencode":
            entry = {"type": "remote", "url": url, "enabled": True}
            if headers_raw:
                entry["headers"] = headers_raw
            return entry
        if schema == "vscode":
            entry = {"type": "http", "url": url}
            if headers_raw:
                entry["headers"] = headers_raw
            return entry
        entry = {"type": "http", "url": url}
        if headers_raw:
            entry["headers"] = headers_raw
        return entry

    cmd = str(server.get("command") or "").strip()
    args_list = [str(a) for a in (server.get("args") or []) if str(a).strip()]
    if expand_paths:
        args_list = [_expand_str(a) for a in args_list]

    if schema == "opencode":
        entry = {
            "type": "local",
            "command": [cmd] + args_list,
            "enabled": True,
        }
        if env_raw:
            entry["environment"] = {str(k): str(v) for k, v in env_raw.items()}
        return entry

    if schema == "vscode":
        entry = {"type": "stdio", "command": cmd, "args": args_list}
        if env_raw:
            entry["env"] = {str(k): str(v) for k, v in env_raw.items()}
        return entry

    entry = {"command": cmd, "args": args_list}
    if env_raw:
        entry["env"] = {str(k): str(v) for k, v in env_raw.items()}
    return entry


def _parse_external_server(sid, entry, schema):
    if not isinstance(entry, dict):
        return None
    if schema == "opencode":
        tp = str(entry.get("type") or "local").lower()
        if tp == "remote" or entry.get("url"):
            return {
                "id": sid,
                "name": sid,
                "transport": "http",
                "url": str(entry.get("url") or ""),
                "headers": entry.get("headers") if isinstance(entry.get("headers"), dict) else {},
                "command": "",
                "args": [],
                "env": {},
                "enabled": bool(entry.get("enabled", True)),
            }
        cmd_arr = entry.get("command")
        if isinstance(cmd_arr, list) and cmd_arr:
            cmd = str(cmd_arr[0])
            args = [str(x) for x in cmd_arr[1:]]
        else:
            cmd = str(cmd_arr or "")
            args = []
        return {
            "id": sid,
            "name": sid,
            "transport": "stdio",
            "command": cmd,
            "args": args,
            "env": entry.get("environment") if isinstance(entry.get("environment"), dict) else {},
            "url": "",
            "headers": {},
            "enabled": bool(entry.get("enabled", True)),
        }

    url = str(entry.get("url") or entry.get("serverUrl") or "").strip()
    if url or str(entry.get("type") or "").lower() in ("http", "sse", "remote"):
        return {
            "id": sid,
            "name": sid,
            "transport": "http",
            "url": url,
            "headers": entry.get("headers") if isinstance(entry.get("headers"), dict) else {},
            "command": "",
            "args": [],
            "env": {},
            "enabled": True,
        }

    cmd = str(entry.get("command") or "").strip()
    if not cmd:
        return None
    args = entry.get("args") if isinstance(entry.get("args"), list) else []
    env = entry.get("env") if isinstance(entry.get("env"), dict) else {}
    return {
        "id": sid,
        "name": sid,
        "transport": "stdio",
        "command": cmd,
        "args": [str(a) for a in args],
        "env": {str(k): str(v) for k, v in env.items()},
        "url": "",
        "headers": {},
        "enabled": True,
    }


def _backup_file(path, backup_root=BACKUP_ROOT):
    if not path or not os.path.isfile(path):
        return None
    try:
        mcp_bdir = os.path.join(backup_root, "mcp")
        os.makedirs(mcp_bdir, exist_ok=True)
        ts = time.strftime("%Y%m%d-%H%M%S")
        dst = os.path.join(mcp_bdir, f"{ts}_{os.path.basename(path)}")
        shutil.copy2(path, dst)
        meta = {
            "app_id": "mcp",
            "app_name": "Servidores MCP",
            "filename": os.path.basename(path),
            "original_path": path,
            "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        }
        with open(dst + ".meta.json", "w", encoding="utf-8") as mf:
            json.dump(meta, mf, indent=2, ensure_ascii=False)
        return dst
    except Exception:
        return None


class McpManager:
    def __init__(self, base_dir, targets=None, backup_root=BACKUP_ROOT):
        self.base_dir = base_dir
        self.file_path = os.path.join(base_dir, "mcp_servers.json")
        self.targets = list(targets) if targets is not None else _default_mcp_targets()
        self.backup_root = backup_root
        self._servers = []
        self._managed_ids = set()
        self.load()

    def load(self):
        if not os.path.exists(self.file_path):
            self._servers = []
            self._managed_ids = set()
            return
        try:
            with open(self.file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            raw_srvs = data.get("servers", [])
            if isinstance(raw_srvs, list):
                self._servers = [self._normalize_server(s) for s in raw_srvs if isinstance(s, dict) and s.get("id")]
            raw_managed = data.get("managed_ids", [])
            if isinstance(raw_managed, list):
                self._managed_ids = {str(x) for x in raw_managed if x}
            for s in self._servers:
                self._managed_ids.add(s["id"])
        except Exception:
            self._servers = []
            self._managed_ids = set()

    def save(self):
        os.makedirs(self.base_dir, exist_ok=True)
        payload = {
            "servers": self._servers,
            "managed_ids": sorted(self._managed_ids | {s["id"] for s in self._servers}),
            "updatedAt": time.strftime("%Y-%m-%d %H:%M:%S"),
        }
        with open(self.file_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2, ensure_ascii=False)

    def _default_target_ids(self):
        return [t["id"] for t in self.targets]

    def _normalize_server(self, raw):
        sid = _slugify(raw.get("id") or raw.get("name"))
        transport = str(raw.get("transport") or "stdio").lower()
        if transport not in ("stdio", "http"):
            transport = "stdio"

        raw_args = raw.get("args", [])
        if isinstance(raw_args, str):
            args = [x for x in raw_args.split() if x]
        elif isinstance(raw_args, list):
            args = [str(x) for x in raw_args if str(x).strip()]
        else:
            args = []

        env = raw.get("env") if isinstance(raw.get("env"), dict) else {}
        headers = raw.get("headers") if isinstance(raw.get("headers"), dict) else {}
        targets = raw.get("targets") if isinstance(raw.get("targets"), list) and raw.get("targets") else self._default_target_ids()
        valid_tids = {t["id"] for t in self.targets}
        clean_targets = [str(t) for t in targets if str(t) in valid_tids] or list(valid_tids)

        return {
            "id": sid,
            "name": str(raw.get("name") or sid).strip(),
            "transport": transport,
            "command": str(raw.get("command") or "").strip(),
            "args": args,
            "env": {str(k): str(v) for k, v in env.items() if str(k).strip()},
            "url": str(raw.get("url") or "").strip(),
            "headers": {str(k): str(v) for k, v in headers.items() if str(k).strip()},
            "targets": clean_targets,
            "enabled": bool(raw.get("enabled", True)),
            "desc": str(raw.get("desc") or "").strip(),
        }

    def get_servers(self):
        return [copy.deepcopy(s) for s in self._servers]

    def get_targets_status(self):
        out = []
        for t in self.targets:
            p = t["path"]
            exists = os.path.exists(p)
            count = 0
            if exists:
                try:
                    with open(p, "r", encoding="utf-8") as f:
                        d = json.load(f)
                    sec = d.get(t["root_key"], {})
                    if isinstance(sec, dict):
                        count = len(sec)
                except Exception:
                    pass
            out.append({
                "id": t["id"],
                "name": t["name"],
                "path": p,
                "exists": exists,
                "server_count": count,
            })
        return out

    def save_server(self, raw):
        srv = self._normalize_server(raw)
        if srv["transport"] == "stdio" and not srv["command"]:
            return {"ok": False, "error": "Indica un comando válido (ej. npx, uvx, node, python)."}
        if srv["transport"] == "http" and not srv["url"]:
            return {"ok": False, "error": "Indica una URL HTTP/HTTPS válida."}

        self._managed_ids.add(srv["id"])
        replaced = False
        for idx, existing in enumerate(self._servers):
            if existing["id"] == srv["id"]:
                self._servers[idx] = srv
                replaced = True
                break
        if not replaced:
            self._servers.append(srv)
        self.save()
        return {"ok": True, "server": srv}

    def delete_server(self, server_id):
        before = len(self._servers)
        self._servers = [s for s in self._servers if s["id"] != server_id]
        if len(self._servers) != before:
            self._managed_ids.add(server_id)
            self.save()
            return True
        return False

    def toggle_server(self, server_id, enabled):
        for s in self._servers:
            if s["id"] == server_id:
                s["enabled"] = bool(enabled)
                self.save()
                return True
        return False

    def replace_all_servers(self, servers_list):
        clean = []
        for item in servers_list or []:
            if isinstance(item, dict):
                norm = self._normalize_server(item)
                clean.append(norm)
                self._managed_ids.add(norm["id"])
        self._servers = clean
        self.save()

    def import_from_apps(self):
        imported = []
        existing_map = {s["id"]: s for s in self._servers}
        for t in self.targets:
            p = t["path"]
            if not os.path.exists(p):
                continue
            try:
                with open(p, "r", encoding="utf-8") as f:
                    doc = json.load(f)
                section = doc.get(t["root_key"], {})
                if not isinstance(section, dict):
                    continue
                for sid, entry in section.items():
                    parsed = _parse_external_server(sid, entry, t["schema"])
                    if not parsed:
                        continue
                    norm_id = _slugify(sid)
                    if norm_id in existing_map:
                        if t["id"] not in existing_map[norm_id]["targets"]:
                            existing_map[norm_id]["targets"].append(t["id"])
                        continue
                    parsed["id"] = norm_id
                    parsed["targets"] = [t["id"]]
                    srv = self._normalize_server(parsed)
                    self._servers.append(srv)
                    self._managed_ids.add(norm_id)
                    existing_map[norm_id] = srv
                    imported.append(srv["id"])
            except Exception:
                continue
        if imported or existing_map:
            self.save()
        return {"ok": True, "imported": imported, "count": len(imported)}

    def sync_to_apps(self, target_ids=None, create_missing=False):
        selected = set(target_ids) if target_ids else {t["id"] for t in self.targets}
        updated_targets = []
        errors = []
        active_by_id = {s["id"]: s for s in self._servers}

        for t in self.targets:
            tid = t["id"]
            if tid not in selected:
                continue
            p = t["path"]
            want_for_target = [
                s for s in self._servers
                if s.get("enabled", True) and tid in s.get("targets", [])
            ]
            exists = os.path.exists(p)
            if not exists and not create_missing:
                # Si no existe el fichero todavía, lo creamos sólo si la carpeta padre del IDE existe
                # o si el usuario tiene servidores explícitos asignados a este destino
                parent_exists = os.path.isdir(os.path.dirname(p))
                if not (parent_exists and want_for_target):
                    continue

            try:
                doc = {}
                if exists:
                    _backup_file(p, backup_root=self.backup_root)
                    with open(p, "r", encoding="utf-8") as f:
                        loaded = json.load(f)
                    if isinstance(loaded, dict):
                        doc = loaded

                rkey = t["root_key"]
                section = doc.get(rkey)
                if not isinstance(section, dict):
                    section = {}

                # Eliminar únicamente los gestionados por el Hub que estén desactivados o quitados
                for mid in list(self._managed_ids):
                    if mid in section:
                        srv = active_by_id.get(mid)
                        if not srv or not srv.get("enabled", True) or tid not in srv.get("targets", []):
                            del section[mid]

                # Escribir/actualizar servidores activos para este destino
                for srv in want_for_target:
                    section[srv["id"]] = _format_server_for_schema(srv, t["schema"])

                doc[rkey] = section
                os.makedirs(os.path.dirname(p), exist_ok=True)
                with open(p, "w", encoding="utf-8") as f:
                    json.dump(doc, f, indent=2, ensure_ascii=False)
                updated_targets.append(tid)
            except Exception as e:
                errors.append(f"{t['name']}: {e}")

        return {"ok": len(errors) == 0, "updated": updated_targets, "errors": errors}
