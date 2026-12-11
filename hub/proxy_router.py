#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Configuración del enrutador proxy v6 (alias + fallback) y lector ligero de telemetría."""

import os
import json
import copy
import time

CODEMIE_DIR = os.path.join(os.path.expanduser("~"), ".codemie")
ROUTER_CONFIG_PATH = os.path.join(CODEMIE_DIR, "hub-router.json")
TELEMETRY_LOG_PATH = os.path.join(CODEMIE_DIR, "hub-telemetry.jsonl")

DEFAULT_ROUTER_CONFIG = {
    "enabled": True,
    "expose_aliases_in_models": True,
    "fallback_enabled": True,
    "strip_unsupported_reasoning": True,
    "telemetry_enabled": True,
    "aliases": {
        "codemie-default": "@active",
        "codemie-fast": "gpt-5-mini-2025-08-07",
        "codemie-code": "claude-sonnet-4-5-20250929",
        "codemie-reasoning": "gpt-6-luna",
    },
    "fallback_chain": [
        "gpt-6-luna",
        "claude-sonnet-4-5-20250929",
        "gpt-5-2025-08-07",
    ],
}


def get_router_plugin_paths():
    appdata = os.environ.get("APPDATA", os.path.join(os.path.expanduser("~"), "AppData", "Roaming"))
    plugins_dir = os.path.join(
        appdata,
        "npm",
        "node_modules",
        "@codemieai",
        "code",
        "dist",
        "providers",
        "plugins",
        "sso",
        "proxy",
        "plugins",
    )
    return (
        os.path.join(plugins_dir, "codemie-hub-router.plugin.js"),
        os.path.join(plugins_dir, "index.js"),
    )


def is_router_plugin_installed():
    plugin_path, index_path = get_router_plugin_paths()
    if not (os.path.exists(plugin_path) and os.path.exists(index_path)):
        return False
    try:
        with open(index_path, "r", encoding="utf-8", errors="replace") as f:
            txt = f.read()
        return "codemie-hub-router.plugin.js" in txt and "CodeMieHubRouterPlugin" in txt
    except Exception:
        return False


def _sanitize_router_config(raw):
    cfg = copy.deepcopy(DEFAULT_ROUTER_CONFIG)
    if not isinstance(raw, dict):
        return cfg

    for bkey in ("enabled", "expose_aliases_in_models", "fallback_enabled", "strip_unsupported_reasoning", "telemetry_enabled"):
        if bkey in raw:
            cfg[bkey] = bool(raw[bkey])

    raw_aliases = raw.get("aliases")
    if isinstance(raw_aliases, dict):
        clean_aliases = {}
        for k, v in raw_aliases.items():
            ak = str(k or "").strip()
            av = str(v or "").strip()
            if ak and av:
                clean_aliases[ak] = av
        if clean_aliases:
            cfg["aliases"] = clean_aliases

    raw_chain = raw.get("fallback_chain")
    if isinstance(raw_chain, list):
        seen = set()
        chain = []
        for item in raw_chain:
            m = str(item or "").strip()
            if m and m not in seen:
                seen.add(m)
                chain.append(m)
        cfg["fallback_chain"] = chain

    return cfg


def load_router_config():
    if not os.path.exists(ROUTER_CONFIG_PATH):
        cfg = copy.deepcopy(DEFAULT_ROUTER_CONFIG)
        save_router_config(cfg)
        return cfg
    try:
        with open(ROUTER_CONFIG_PATH, "r", encoding="utf-8") as f:
            raw = json.load(f)
        return _sanitize_router_config(raw)
    except Exception:
        return copy.deepcopy(DEFAULT_ROUTER_CONFIG)


def save_router_config(raw_cfg):
    cfg = _sanitize_router_config(raw_cfg)
    cfg["updatedAt"] = time.strftime("%Y-%m-%d %H:%M:%S")
    os.makedirs(CODEMIE_DIR, exist_ok=True)
    with open(ROUTER_CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)
    return cfg


def _format_event_time(ts_iso):
    if not ts_iso:
        return ""
    s = str(ts_iso)
    t_idx = s.find("T")
    if t_idx != -1 and len(s) >= t_idx + 9:
        return s[t_idx + 1:t_idx + 9]
    return s[:19]


def read_telemetry_summary(limit=80):
    empty = {
        "total_requests": 0,
        "error_count": 0,
        "error_rate": 0.0,
        "fallback_count": 0,
        "avg_latency_ms": 0,
        "p95_latency_ms": 0,
        "total_prompt_tokens": 0,
        "total_completion_tokens": 0,
        "total_tokens": 0,
        "by_model": [],
        "by_client": [],
        "latency_series": [],
        "recent_events": [],
    }
    if not os.path.exists(TELEMETRY_LOG_PATH):
        return empty

    events = []
    try:
        with open(TELEMETRY_LOG_PATH, "r", encoding="utf-8", errors="replace") as f:
            lines = f.read().splitlines()[-400:]
        for line in lines:
            line = line.strip()
            if not line:
                continue
            try:
                ev = json.loads(line)
                if isinstance(ev, dict):
                    events.append(ev)
            except Exception:
                continue
    except Exception:
        return empty

    if not events:
        return empty

    latencies = []
    err_count = 0
    fb_count = 0
    sum_prompt = 0
    sum_comp = 0
    sum_total = 0
    by_model_map = {}
    by_client_map = {}

    for ev in events:
        status = int(ev.get("status") or 200)
        lat = max(0, int(ev.get("latencyMs") or 0))
        pt = max(0, int(ev.get("promptTokens") or 0))
        ct = max(0, int(ev.get("completionTokens") or 0))
        tt = max(0, int(ev.get("totalTokens") or (pt + ct)))
        fb = str(ev.get("fallbackUsed") or "").strip()
        model = str(ev.get("resolvedModel") or ev.get("requestedModel") or "desconocido").strip()
        client_raw = str(ev.get("client") or "unknown").strip()
        client_key = client_raw.split("/")[0].split(" ")[0][:28] or "unknown"

        latencies.append(lat)
        if status >= 400:
            err_count += 1
        if fb:
            fb_count += 1
        sum_prompt += pt
        sum_comp += ct
        sum_total += tt

        bucket = by_model_map.setdefault(model, {"model": model, "count": 0, "errors": 0, "lat_sum": 0, "tokens": 0})
        bucket["count"] += 1
        if status >= 400:
            bucket["errors"] += 1
        bucket["lat_sum"] += lat
        bucket["tokens"] += tt

        cb = by_client_map.setdefault(client_key, {"client": client_key, "count": 0, "errors": 0, "lat_sum": 0, "tokens": 0})
        cb["count"] += 1
        if status >= 400:
            cb["errors"] += 1
        cb["lat_sum"] += lat
        cb["tokens"] += tt

    lat_sorted = sorted(latencies)
    avg_lat = int(round(sum(latencies) / len(latencies)))
    p95_idx = min(len(lat_sorted) - 1, int(len(lat_sorted) * 0.95))
    p95_lat = lat_sorted[p95_idx]

    by_model = []
    for m, b in by_model_map.items():
        by_model.append({
            "model": m,
            "count": b["count"],
            "errors": b["errors"],
            "avg_latency_ms": int(round(b["lat_sum"] / max(1, b["count"]))),
            "tokens": b["tokens"],
        })
    by_model.sort(key=lambda x: x["count"], reverse=True)

    by_client = []
    for c, b in by_client_map.items():
        by_client.append({
            "client": c,
            "count": b["count"],
            "errors": b["errors"],
            "avg_latency_ms": int(round(b["lat_sum"] / max(1, b["count"]))),
            "tokens": b["tokens"],
        })
    by_client.sort(key=lambda x: x["count"], reverse=True)

    latency_series = []
    for ev in events[-24:]:
        latency_series.append({
            "latency_ms": max(0, int(ev.get("latencyMs") or 0)),
            "ok": int(ev.get("status") or 200) < 400,
            "fallback": bool(str(ev.get("fallbackUsed") or "").strip()),
            "model": str(ev.get("resolvedModel") or ev.get("requestedModel") or ""),
        })

    recent = []
    for ev in reversed(events[-limit:]):
        pt = max(0, int(ev.get("promptTokens") or 0))
        ct = max(0, int(ev.get("completionTokens") or 0))
        tt = max(0, int(ev.get("totalTokens") or (pt + ct)))
        recent.append({
            "time": _format_event_time(ev.get("ts", "")),
            "path": str(ev.get("path") or ""),
            "client": str(ev.get("client") or "unknown")[:36],
            "requested_model": str(ev.get("requestedModel") or ""),
            "resolved_model": str(ev.get("resolvedModel") or ""),
            "alias_used": ev.get("aliasUsed"),
            "fallback_used": ev.get("fallbackUsed"),
            "status": int(ev.get("status") or 200),
            "latency_ms": max(0, int(ev.get("latencyMs") or 0)),
            "tokens": tt,
            "error": str(ev.get("error") or ""),
        })

    return {
        "total_requests": len(events),
        "error_count": err_count,
        "error_rate": round((err_count / len(events)) * 100.0, 1),
        "fallback_count": fb_count,
        "avg_latency_ms": avg_lat,
        "p95_latency_ms": p95_lat,
        "total_prompt_tokens": sum_prompt,
        "total_completion_tokens": sum_comp,
        "total_tokens": sum_total,
        "by_model": by_model[:10],
        "by_client": by_client[:8],
        "latency_series": latency_series,
        "recent_events": recent,
    }


def export_telemetry_csv():
    """Genera un CSV limpio en UTF-8 con el historial reciente del proxy."""
    import csv
    import io
    summary = read_telemetry_summary(400)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["hora", "cliente", "modelo_solicitado", "modelo_resuelto", "alias", "fallback", "estado", "latencia_ms", "tokens", "error"])
    for ev in summary.get("recent_events", []):
        writer.writerow([
            ev.get("time", ""),
            ev.get("client", ""),
            ev.get("requested_model", ""),
            ev.get("resolved_model", ""),
            ev.get("alias_used") or "",
            ev.get("fallback_used") or "",
            ev.get("status", ""),
            ev.get("latency_ms", 0),
            ev.get("tokens", 0),
            ev.get("error", ""),
        ])
    return buf.getvalue()


def clear_telemetry():
    try:
        if os.path.exists(TELEMETRY_LOG_PATH):
            os.remove(TELEMETRY_LOG_PATH)
        return True
    except Exception:
        return False
