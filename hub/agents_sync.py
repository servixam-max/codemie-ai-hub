#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Gestor unificado de Instrucciones Globales (CLAUDE.md / AGENTS.md / GROK.md) y Skills multi-agente."""

import os
import re
import json
import time
import shutil

from hub.sync_engine import BACKUP_ROOT

RULES_START = "<!-- CODEMIE-HUB-RULES:START -->"
RULES_END = "<!-- CODEMIE-HUB-RULES:END -->"

INSTRUCTION_PRESETS = [
    {
        "id": "es-clean",
        "name": "Español + Código limpio",
        "text": (
            "# Preferencias globales\n"
            "- Responde siempre en español claro y conciso.\n"
            "- Respeta los comentarios, docstrings y estilo existentes.\n"
            "- No dupliques lógica: reutiliza utilidades existentes y extrae helpers pequeños.\n"
            "- Verifica siempre los cambios ejecutando tests o comprobaciones tras editar."
        ),
    },
    {
        "id": "safe-api",
        "name": "Seguridad + Sin romper APIs",
        "text": (
            "# Seguridad y compatibilidad\n"
            "- No rompas contratos públicos, firmas ni esquemas de configuración existentes.\n"
            "- Nunca incluyas secretos, tokens, contraseñas ni datos personales en archivos o commits.\n"
            "- Ante errores repetidos o cambios de arquitectura no solicitados, consulta antes de continuar."
        ),
    },
]


def _default_rules_targets():
    home = os.path.expanduser("~")
    local_app = os.environ.get("LOCALAPPDATA", os.path.join(home, "AppData", "Local"))
    return [
        {"id": "claudecode", "name": "Claude Code", "path": os.path.join(home, ".claude", "CLAUDE.md")},
        {"id": "opencode", "name": "OpenCode", "path": os.path.join(home, ".config", "opencode", "AGENTS.md")},
        {"id": "codex", "name": "OpenAI Codex", "path": os.path.join(home, ".codex", "AGENTS.md")},
        {"id": "hermes", "name": "Hermes", "path": os.path.join(local_app, "hermes", "AGENTS.md")},
        {"id": "grok_cursor", "name": "Grok Build", "path": os.path.join(home, ".grok", "GROK.md")},
    ]


def _default_skill_roots():
    home = os.path.expanduser("~")
    local_app = os.environ.get("LOCALAPPDATA", os.path.join(home, "AppData", "Local"))
    return [
        {"id": "shared", "name": "Compartidas (.agents)", "path": os.path.join(home, ".agents", "skills")},
        {"id": "claudecode", "name": "Claude Code", "path": os.path.join(home, ".claude", "skills")},
        {"id": "opencode", "name": "OpenCode", "path": os.path.join(home, ".config", "opencode", "skills")},
        {"id": "codex", "name": "Codex", "path": os.path.join(home, ".codex", "skills")},
        {"id": "hermes", "name": "Hermes", "path": os.path.join(local_app, "hermes", "skills")},
    ]


def _backup_rule_file(path, backup_root=BACKUP_ROOT):
    if not path or not os.path.isfile(path):
        return None
    try:
        bdir = os.path.join(backup_root, "rules")
        os.makedirs(bdir, exist_ok=True)
        ts = time.strftime("%Y%m%d-%H%M%S")
        dst = os.path.join(bdir, f"{ts}_{os.path.basename(path)}")
        shutil.copy2(path, dst)
        meta = {
            "app_id": "rules",
            "app_name": "Instrucciones Globales",
            "filename": os.path.basename(path),
            "original_path": path,
            "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        }
        with open(dst + ".meta.json", "w", encoding="utf-8") as mf:
            json.dump(meta, mf, indent=2, ensure_ascii=False)
        return dst
    except Exception:
        return None


def _merge_managed_block(existing_text, new_rules):
    body = str(new_rules or "").strip()
    block = f"{RULES_START}\n{body}\n{RULES_END}\n" if body else ""
    src = str(existing_text or "")

    pattern = re.compile(
        re.escape(RULES_START) + r"[\s\S]*?" + re.escape(RULES_END) + r"\r?\n?",
        re.MULTILINE,
    )
    if pattern.search(src):
        if block:
            return pattern.sub(lambda _m: block, src, count=1)
        return pattern.sub("", src, count=1).rstrip() + "\n"

    if not block:
        return src
    if src.strip():
        return src.rstrip() + "\n\n" + block
    return block


class InstructionsManager:
    """Administra reglas globales en global_instructions.md y las sincroniza con marcadores seguros."""

    def __init__(self, base_dir, targets=None, backup_root=BACKUP_ROOT):
        self.base_dir = base_dir
        self.master_path = os.path.join(base_dir, "global_instructions.md")
        self.targets = list(targets) if targets is not None else _default_rules_targets()
        self.backup_root = backup_root

    def get_text(self):
        if os.path.exists(self.master_path):
            try:
                with open(self.master_path, "r", encoding="utf-8") as f:
                    return f.read()
            except Exception:
                pass
        return ""

    def save_text(self, text):
        os.makedirs(self.base_dir, exist_ok=True)
        clean = str(text or "")
        with open(self.master_path, "w", encoding="utf-8") as f:
            f.write(clean)
        return True

    def get_targets_status(self):
        out = []
        for t in self.targets:
            p = t["path"]
            exists = os.path.exists(p)
            has_hub_block = False
            size_kb = 0.0
            if exists:
                try:
                    size_kb = round(os.path.getsize(p) / 1024.0, 1)
                    with open(p, "r", encoding="utf-8", errors="replace") as f:
                        has_hub_block = RULES_START in f.read()
                except Exception:
                    pass
            out.append({
                "id": t["id"],
                "name": t["name"],
                "path": p,
                "exists": exists,
                "has_hub_block": has_hub_block,
                "size_kb": size_kb,
            })
        return out

    def get_state(self):
        return {
            "text": self.get_text(),
            "targets": self.get_targets_status(),
            "presets": list(INSTRUCTION_PRESETS),
        }

    def import_from_target(self, target_id):
        t = next((x for x in self.targets if x["id"] == target_id), None)
        if not t or not os.path.exists(t["path"]):
            return {"ok": False, "error": "Archivo de instrucciones no encontrado."}
        try:
            with open(t["path"], "r", encoding="utf-8", errors="replace") as f:
                raw = f.read()
            m = re.search(re.escape(RULES_START) + r"\s*([\s\S]*?)\s*" + re.escape(RULES_END), raw)
            extracted = m.group(1).strip() if m else raw.strip()
            self.save_text(extracted)
            return {"ok": True, "text": extracted, "source": t["name"]}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def sync_to_targets(self, target_ids=None, text=None):
        if text is not None:
            self.save_text(text)
        master_text = self.get_text().strip()
        if not master_text:
            return {"ok": False, "updated": [], "errors": ["Escribe o importa instrucciones antes de sincronizar."]}

        selected = set(target_ids) if target_ids else {t["id"] for t in self.targets}
        updated = []
        errors = []
        for t in self.targets:
            if t["id"] not in selected:
                continue
            p = t["path"]
            try:
                os.makedirs(os.path.dirname(p), exist_ok=True)
                existing = ""
                if os.path.isfile(p):
                    _backup_rule_file(p, backup_root=self.backup_root)
                    with open(p, "r", encoding="utf-8", errors="replace") as f:
                        existing = f.read()
                merged = _merge_managed_block(existing, master_text)
                with open(p, "w", encoding="utf-8") as f:
                    f.write(merged)
                updated.append(t["name"])
            except Exception as e:
                errors.append(f"{t['name']}: {e}")

        return {"ok": len(errors) == 0 and len(updated) > 0, "updated": updated, "errors": errors}


def _parse_skill_frontmatter(skill_md_path, fallback_id):
    name = fallback_id
    desc = ""
    try:
        with open(skill_md_path, "r", encoding="utf-8", errors="replace") as f:
            txt = f.read(4096)
        m = re.match(r"^\s*---\s*\r?\n([\s\S]*?)\r?\n---", txt)
        if m:
            fm = m.group(1)
            nm = re.search(r"^name:\s*['\"]?(.+?)['\"]?\s*$", fm, re.MULTILINE)
            dm = re.search(r"^description:\s*['\"]?(.+?)['\"]?\s*$", fm, re.MULTILINE)
            if nm:
                name = nm.group(1).strip()
            if dm:
                desc = dm.group(1).strip()
    except Exception:
        pass
    return name, desc


def _slugify(val):
    s = re.sub(r"[^a-zA-Z0-9._-]+", "-", str(val or "").strip().lower()).strip("-")
    return s or f"skill-{int(time.time())}"


class SkillsManager:
    """Descubre y sincroniza carpetas de Skills (SKILL.md) entre Claude, OpenCode, Codex y Hermes."""

    def __init__(self, roots=None):
        self.roots = list(roots) if roots is not None else _default_skill_roots()

    def scan_skills(self):
        skills_map = {}
        roots_status = []
        for r in self.roots:
            rid = r["id"]
            rpath = r["path"]
            exists = os.path.isdir(rpath)
            cnt = 0
            if exists:
                try:
                    for entry in sorted(os.listdir(rpath)):
                        full = os.path.join(rpath, entry)
                        sfile = os.path.join(full, "SKILL.md")
                        if os.path.isdir(full) and os.path.isfile(sfile):
                            cnt += 1
                            sid = entry
                            if sid not in skills_map:
                                sname, sdesc = _parse_skill_frontmatter(sfile, sid)
                                skills_map[sid] = {
                                    "id": sid,
                                    "name": sname,
                                    "description": sdesc[:180],
                                    "source_dir": full,
                                    "source_root": rid,
                                    "present_in": [],
                                }
                            if rid not in skills_map[sid]["present_in"]:
                                skills_map[sid]["present_in"].append(rid)
                except Exception:
                    pass
            roots_status.append({
                "id": rid,
                "name": r["name"],
                "path": rpath,
                "exists": exists,
                "count": cnt,
            })

        skills_list = sorted(skills_map.values(), key=lambda x: x["name"].lower())
        return {"roots": roots_status, "skills": skills_list}

    def sync_skill(self, skill_id, target_root_ids):
        data = self.scan_skills()
        skill = next((s for s in data["skills"] if s["id"] == skill_id), None)
        if not skill:
            return {"ok": False, "copied": [], "errors": [f"Skill '{skill_id}' no encontrada."]}

        src_dir = skill["source_dir"]
        targets = set(target_root_ids or [])
        copied = []
        errors = []
        for r in self.roots:
            if r["id"] not in targets:
                continue
            dst_dir = os.path.join(r["path"], skill["id"])
            if os.path.normcase(os.path.abspath(dst_dir)) == os.path.normcase(os.path.abspath(src_dir)):
                continue
            try:
                os.makedirs(r["path"], exist_ok=True)
                shutil.copytree(src_dir, dst_dir, dirs_exist_ok=True)
                copied.append(r["name"])
            except Exception as e:
                errors.append(f"{r['name']}: {e}")
        return {"ok": len(errors) == 0, "copied": copied, "errors": errors}

    def sync_all_skills(self, target_root_ids):
        data = self.scan_skills()
        targets = set(target_root_ids or [])
        if not targets:
            return {"ok": False, "count": 0, "errors": ["Selecciona al menos un destino."]}
        total_copies = 0
        errors = []
        for sk in data["skills"]:
            res = self.sync_skill(sk["id"], targets)
            total_copies += len(res.get("copied", []))
            errors.extend(res.get("errors", []))
        return {"ok": len(errors) == 0, "count": total_copies, "errors": errors}

    def create_quick_skill(self, skill_id, name, description, instructions, target_root_ids):
        sid = _slugify(skill_id or name)
        clean_name = str(name or sid).strip()
        clean_desc = str(description or "").strip() or f"Skill {clean_name} gestionada desde CodeMie AI Hub."
        body = str(instructions or "").strip() or f"# {clean_name}\n\nSigue estas instrucciones al ejecutar tareas relacionadas."
        targets = set(target_root_ids or []) or {r["id"] for r in self.roots}

        md = f"---\nname: {sid}\ndescription: {clean_desc}\n---\n\n{body}\n"
        created = []
        errors = []
        for r in self.roots:
            if r["id"] not in targets:
                continue
            try:
                sdir = os.path.join(r["path"], sid)
                os.makedirs(sdir, exist_ok=True)
                with open(os.path.join(sdir, "SKILL.md"), "w", encoding="utf-8") as f:
                    f.write(md)
                created.append(r["name"])
            except Exception as e:
                errors.append(f"{r['name']}: {e}")
        return {"ok": len(errors) == 0 and len(created) > 0, "skill_id": sid, "created": created, "errors": errors}
