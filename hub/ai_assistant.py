#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Asistente IA de integraciones y pruebas en vivo sobre el proxy local CodeMie."""

import re
import json
import time
import urllib.error
import concurrent.futures

from hub.win32_utils import http_post_json

PROXY_CHAT_URL = "http://127.0.0.1:4001/v1/chat/completions"
PROXY_HEADERS = {"Authorization": "Bearer codemie-proxy"}


def test_model_live(model_id):
    """Envía una petición real mínima al proxy 4001 para comprobar el modelo activo."""
    target = str(model_id or "gpt-6-luna").strip()
    payload = {
        "model": target,
        "messages": [{"role": "user", "content": "Responde únicamente con OK."}],
        "max_tokens": 16,
        "temperature": 0,
    }
    try:
        status, data, ms = http_post_json(
            PROXY_CHAT_URL,
            payload,
            headers=PROXY_HEADERS,
            timeout=25.0,
            bypass_proxy=True,
        )
        choices = data.get("choices") or []
        txt = ""
        if choices and isinstance(choices[0], dict):
            msg = choices[0].get("message") or {}
            txt = str(msg.get("content") or "").strip()
        return {
            "ok": status == 200 and bool(choices),
            "model": target,
            "latency_ms": ms,
            "preview": txt[:60] or "OK",
            "error": "",
        }
    except urllib.error.HTTPError as he:
        err_body = he.read().decode("utf-8", errors="replace")[:180]
        return {"ok": False, "model": target, "latency_ms": 0, "preview": "", "error": f"HTTP {he.code}: {err_body}"}
    except Exception as e:
        return {"ok": False, "model": target, "latency_ms": 0, "preview": "", "error": str(e)}


def _extract_suggested_app(text):
    """Extrae el bloque JSON {"action": "create_custom_app", "app": {...}} y devuelve (app, clean_reply)."""
    if not text:
        return None, ""
    decoder = json.JSONDecoder()
    for m in re.finditer(r"\{", text):
        idx = m.start()
        try:
            parsed, end_idx = decoder.raw_decode(text, idx)
        except Exception:
            continue
        if (
            isinstance(parsed, dict)
            and parsed.get("action") == "create_custom_app"
            and isinstance(parsed.get("app"), dict)
            and parsed["app"].get("name")
        ):
            clean = text
            fence_start = text.rfind("```", 0, idx)
            fence_end = text.find("```", end_idx)
            if fence_start != -1 and fence_end != -1 and "\n" in text[fence_start:idx]:
                clean = (text[:fence_start] + text[fence_end + 3:]).strip()
            else:
                clean = (text[:idx] + text[end_idx:]).strip()
            return parsed["app"], clean
    return None, text.strip()


def ask_integration_assistant(history, user_message, model_id, active_apps, catalog_apps):
    """Consulta al modelo elegido de CodeMie para integrar cualquier aplicación externa."""
    target_model = str(model_id or "gpt-6-luna").strip()
    active_names = ", ".join(a.get("name", "") for a in active_apps)
    cat_names = ", ".join(f"{a.get('name')} ({a.get('id')})" for a in catalog_apps)

    system_prompt = (
        "Eres el Asistente de Integraciones de CodeMie AI Hub en Windows.\n"
        "Tu trabajo es ayudar a cualquier usuario con acceso al proxy local de CodeMie a conectar "
        "nuevas aplicaciones Desktop, IDEs o CLIs, diagnosticar configuraciones o recomendar modelos.\n\n"
        "Datos del proxy local de CodeMie:\n"
        "- OpenAI-compatible Base URL: http://127.0.0.1:4001/v1\n"
        "- Anthropic-compatible Base URL: http://127.0.0.1:4001\n"
        "- API Key: codemie-proxy\n\n"
        f"Apps activas del usuario: {active_names}\n"
        f"Catálogo disponible en el Hub: {cat_names}\n\n"
        "Reglas:\n"
        "1. Responde siempre en español claro, conciso y práctico (sin rodeos).\n"
        "2. Si la app que pide el usuario YA está en el catálogo del Hub, indícale que puede activarla directamente en la pestaña Catálogo.\n"
        "3. Si el usuario pide conectar una aplicación nueva fuera del catálogo (por ejemplo Zed, LM Studio, Obsidian Copilot, Cline, Roo Code, Goose, Warp, JetBrains, etc.), "
        "explica brevemente los pasos en 2-4 viñetas (sin pegar configuraciones largas repetidas) e incluye SIEMPRE al final un único bloque ```json válido con este esquema exacto para que el Hub pueda añadirla con 1 clic:\n"
        '```json\n'
        '{\n'
        '  "action": "create_custom_app",\n'
        '  "app": {\n'
        '    "name": "Nombre legible",\n'
        '    "badge": "Desktop | IDE | CLI",\n'
        '    "desc": "Descripción breve en español",\n'
        '    "protocol": "openai | anthropic",\n'
        '    "launch_cmd": "ruta/al/exe o comando CLI (opcional)",\n'
        '    "config_format": "launch_env | env | json | yaml | toml",\n'
        '    "config_path": "ruta en Windows (ej. %USERPROFILE%\\\\.app\\\\config.json) o vacío si launch_env",\n'
        '    "base_url_key": "clave base URL (ej. OPENAI_BASE_URL o openai.apiBase)",\n'
        '    "api_key_key": "clave API key (ej. OPENAI_API_KEY o apiKey)",\n'
        '    "model_key": "clave de modelo (ej. model o CODEMIE_MODEL)"\n'
        '  }\n'
        '}\n'
        '```'
    )

    msgs = [{"role": "system", "content": system_prompt}]
    for h in (history or [])[-8:]:
        role = h.get("role")
        content = str(h.get("text") or "").strip()
        if role in ("user", "assistant") and content:
            msgs.append({"role": role, "content": content})
    msgs.append({"role": "user", "content": str(user_message or "").strip()})

    payload = {
        "model": target_model,
        "messages": msgs,
        "max_tokens": 3000,
        "temperature": 0.2,
    }
    try:
        status, data, ms = http_post_json(
            PROXY_CHAT_URL,
            payload,
            headers=PROXY_HEADERS,
            timeout=60.0,
            bypass_proxy=True,
        )
        choices = data.get("choices") or []
        reply = ""
        if choices and isinstance(choices[0], dict):
            reply = str((choices[0].get("message") or {}).get("content") or "").strip()
        if status != 200 or not reply:
            return {"ok": False, "model": target_model, "latency_ms": ms, "reply": "", "suggested_app": None, "error": f"Respuesta inesperada ({status})"}
        suggested, clean_reply = _extract_suggested_app(reply)
        return {
            "ok": True,
            "model": target_model,
            "latency_ms": ms,
            "reply": clean_reply or reply,
            "suggested_app": suggested,
            "error": "",
        }
    except urllib.error.HTTPError as he:
        err_body = he.read().decode("utf-8", errors="replace")[:240]
        return {"ok": False, "model": target_model, "latency_ms": 0, "reply": "", "suggested_app": None, "error": f"HTTP {he.code}: {err_body}"}
    except Exception as e:
        return {"ok": False, "model": target_model, "latency_ms": 0, "reply": "", "suggested_app": None, "error": str(e)}


def benchmark_models(model_ids, prompt=None):
    """Compara en paralelo 1-6 modelos contra el proxy local midiendo latencia y tokens/s."""
    used_prompt = str(prompt or "").strip() or "Responde en una sola frase corta confirmando tu nombre y capacidad principal."
    unique_models = []
    seen = set()
    for mid in (model_ids or []):
        m = str(mid or "").strip()
        if m and m not in seen:
            seen.add(m)
            unique_models.append(m)
    unique_models = unique_models[:6]
    if not unique_models:
        return {"ok": False, "prompt": used_prompt, "timestamp": time.strftime("%H:%M:%S"), "results": [], "error": "Selecciona al menos 1 modelo."}

    def _run_one(target):
        payload = {
            "model": target,
            "messages": [{"role": "user", "content": used_prompt}],
            "max_tokens": 96,
            "temperature": 0,
        }
        try:
            status, data, ms = http_post_json(
                PROXY_CHAT_URL,
                payload,
                headers=PROXY_HEADERS,
                timeout=35.0,
                bypass_proxy=True,
            )
            choices = data.get("choices") or []
            usage = data.get("usage") or {}
            pt = int(usage.get("prompt_tokens") or usage.get("input_tokens") or 0)
            ct = int(usage.get("completion_tokens") or usage.get("output_tokens") or 0)
            preview = ""
            if choices and isinstance(choices[0], dict):
                preview = str((choices[0].get("message") or {}).get("content") or "").replace("\n", " ").strip()[:100]
            tps = round((ct / max(0.05, ms / 1000.0)), 1) if ct > 0 else 0.0
            ok = status == 200 and bool(choices)
            return {
                "model": target,
                "ok": ok,
                "latency_ms": ms,
                "prompt_tokens": pt,
                "completion_tokens": ct,
                "tokens_per_sec": tps,
                "preview": preview or ("OK" if ok else ""),
                "error": "" if ok else f"HTTP {status}",
            }
        except urllib.error.HTTPError as he:
            err_body = he.read().decode("utf-8", errors="replace").replace("\n", " ")[:150]
            return {
                "model": target,
                "ok": False,
                "latency_ms": 0,
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "tokens_per_sec": 0.0,
                "preview": "",
                "error": f"HTTP {he.code}: {err_body}",
            }
        except Exception as e:
            return {
                "model": target,
                "ok": False,
                "latency_ms": 0,
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "tokens_per_sec": 0.0,
                "preview": "",
                "error": str(e)[:150],
            }

    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=min(4, len(unique_models))) as pool:
        futs = [pool.submit(_run_one, m) for m in unique_models]
        for fut in concurrent.futures.as_completed(futs):
            results.append(fut.result())

    results.sort(key=lambda r: (not r["ok"], r["latency_ms"] if r["latency_ms"] > 0 else 999999))
    return {
        "ok": True,
        "prompt": used_prompt,
        "timestamp": time.strftime("%H:%M:%S"),
        "results": results,
    }
