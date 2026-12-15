#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Idiomas del backend: detección del idioma de Windows y textos de la bandeja del sistema."""

import sys

SUPPORTED_LANGS = ("es", "en", "pt", "de")

# Identificadores primarios de idioma de Windows (LANGID & 0x3FF)
_PRIMARY_LANGID = {0x0A: "es", 0x09: "en", 0x16: "pt", 0x07: "de"}


def detect_os_lang(default="en"):
    """Detecta el idioma de la interfaz de Windows (es / en / pt / de)."""
    if sys.platform != "win32":
        return default
    try:
        import ctypes
        langid = ctypes.windll.kernel32.GetUserDefaultUILanguage()
        return _PRIMARY_LANGID.get(langid & 0x3FF, default)
    except Exception:
        return default


def normalize_lang(value, default="en"):
    v = str(value or "").strip().lower()[:2]
    return v if v in SUPPORTED_LANGS else default


TRAY = {
    "es": {
        "open": "Abrir CodeMie AI Hub",
        "quick_model": "Modelo rápido (+ Sincronizar)",
        "profiles": "Perfiles",
        "sync": "Sincronizar apps activas",
        "restart_proxy": "Reiniciar Proxy (4001)",
        "renew_sso": "Renovar SSO",
        "benchmark": "Medir modelos favoritos",
        "sso_ok": "SSO OK",
        "sso_req": "SSO req.",
        "guardian": "Guardián 24/7",
        "quit": "Salir completamente",
        "proxy_ok": "Proxy OK",
        "proxy_down": "Proxy detenido",
        "models": "modelos",
        "tray_title": "CodeMie AI Hub en bandeja",
        "tray_msg": "El Guardián sigue activo manteniendo tu conexión CodeMie estable.",
        "update_title": "Actualizaciones disponibles",
        "update_msg": "Hay {n} actualización(es) lista(s) en CodeMie AI Hub.",
        "hub_update_title": "Nueva versión de CodeMie AI Hub",
        "hub_update_msg": "Disponible {v}. Ábrelo desde la bandeja y actualiza en 1 clic.",
        "sso_soon_title": "Sesión SSO próxima a caducar",
        "sso_soon_msg": "Caduca en ~{m} min. Pulsa SSO en el Hub para renovarla.",
        "sso_exp_title": "Sesión SSO caducada",
        "sso_exp_msg": "Abre CodeMie AI Hub o pulsa 'Renovar SSO' en la bandeja.",
    },
    "en": {
        "open": "Open CodeMie AI Hub",
        "quick_model": "Quick model (+ Sync)",
        "profiles": "Profiles",
        "sync": "Sync active apps",
        "restart_proxy": "Restart Proxy (4001)",
        "renew_sso": "Renew SSO",
        "benchmark": "Benchmark favorites",
        "sso_ok": "SSO OK",
        "sso_req": "SSO req.",
        "guardian": "Guardian 24/7",
        "quit": "Quit completely",
        "proxy_ok": "Proxy OK",
        "proxy_down": "Proxy stopped",
        "models": "models",
        "tray_title": "CodeMie AI Hub in tray",
        "tray_msg": "The Guardian keeps running and your CodeMie connection stable.",
        "update_title": "Updates available",
        "update_msg": "{n} update(s) ready in CodeMie AI Hub.",
        "hub_update_title": "New CodeMie AI Hub version",
        "hub_update_msg": "{v} is available. Open it from the tray and update in 1 click.",
        "sso_soon_title": "SSO session about to expire",
        "sso_soon_msg": "Expires in ~{m} min. Click SSO in the Hub to renew it.",
        "sso_exp_title": "SSO session expired",
        "sso_exp_msg": "Open CodeMie AI Hub or choose 'Renew SSO' in the tray.",
    },
    "pt": {
        "open": "Abrir CodeMie AI Hub",
        "quick_model": "Modelo rápido (+ Sincronizar)",
        "profiles": "Perfis",
        "sync": "Sincronizar apps ativos",
        "restart_proxy": "Reiniciar Proxy (4001)",
        "renew_sso": "Renovar SSO",
        "benchmark": "Medir modelos favoritos",
        "sso_ok": "SSO OK",
        "sso_req": "SSO req.",
        "guardian": "Guardião 24/7",
        "quit": "Sair completamente",
        "proxy_ok": "Proxy OK",
        "proxy_down": "Proxy parado",
        "models": "modelos",
        "tray_title": "CodeMie AI Hub na bandeja",
        "tray_msg": "O Guardião continua ativo mantendo sua conexão CodeMie estável.",
        "update_title": "Atualizações disponíveis",
        "update_msg": "Há {n} atualização(ões) pronta(s) no CodeMie AI Hub.",
        "hub_update_title": "Nova versão do CodeMie AI Hub",
        "hub_update_msg": "{v} disponível. Abra pela bandeja e atualize com 1 clique.",
        "sso_soon_title": "Sessão SSO prestes a expirar",
        "sso_soon_msg": "Expira em ~{m} min. Clique em SSO no Hub para renová-la.",
        "sso_exp_title": "Sessão SSO expirada",
        "sso_exp_msg": "Abra o CodeMie AI Hub ou escolha 'Renovar SSO' na bandeja.",
    },
    "de": {
        "open": "CodeMie AI Hub öffnen",
        "quick_model": "Schnellmodell (+ Sync)",
        "profiles": "Profile",
        "sync": "Aktive Apps synchronisieren",
        "restart_proxy": "Proxy neu starten (4001)",
        "renew_sso": "SSO erneuern",
        "benchmark": "Favoriten testen",
        "sso_ok": "SSO OK",
        "sso_req": "SSO nötig",
        "guardian": "Wächter 24/7",
        "quit": "Vollständig beenden",
        "proxy_ok": "Proxy OK",
        "proxy_down": "Proxy gestoppt",
        "models": "Modelle",
        "tray_title": "CodeMie AI Hub im Infobereich",
        "tray_msg": "Der Wächter läuft weiter und hält Ihre CodeMie-Verbindung stabil.",
        "update_title": "Updates verfügbar",
        "update_msg": "{n} Update(s) in CodeMie AI Hub bereit.",
        "hub_update_title": "Neue CodeMie AI Hub-Version",
        "hub_update_msg": "{v} verfügbar. Öffnen Sie es über den Infobereich und aktualisieren Sie mit 1 Klick.",
        "sso_soon_title": "SSO-Sitzung läuft bald ab",
        "sso_soon_msg": "Läuft in ~{m} Min. ab. Klicken Sie im Hub auf SSO zum Erneuern.",
        "sso_exp_title": "SSO-Sitzung abgelaufen",
        "sso_exp_msg": "Öffnen Sie CodeMie AI Hub oder wählen Sie 'SSO erneuern' im Infobereich.",
    },
}


def tray_text(lang, key, **kw):
    table = TRAY.get(normalize_lang(lang), TRAY["en"])
    txt = table.get(key) or TRAY["en"].get(key, key)
    try:
        return txt.format(**kw) if kw else txt
    except Exception:
        return txt
