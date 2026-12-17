#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Instalador de CodeMie AI Hub v10.0 para Windows
==============================================================================
Asistente nativo autocontenido (ES / EN / PT / DE):
- Comprueba automáticamente WebView2, Node.js, @codemieai/code y sesión SSO.
- Extrae el paquete compilado v10.0 (CodeMie-AI-Hub.exe, WebView2 UI y scripts)
  desde payload.zip embebido o desde la carpeta local de distribución.
- Prepara requisitos (Node.js LTS vía winget, @codemieai/code y parches proxy).
- Configura accesos directos en Escritorio, Menú Inicio e Inicio con Windows.
- Registra la entrada oficial de desinstalación en Windows (DisplayVersion 10.0.4)
  e incluye modo de desinstalación limpia en 1 clic.
==============================================================================
"""

import os
import sys
import glob
import json
import shutil
import subprocess
import threading
import time
import zipfile
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

if sys.platform == "win32":
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            import ctypes
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass

    try:
        import ctypes
        hwnd = ctypes.windll.kernel32.GetConsoleWindow()
        if hwnd:
            ctypes.windll.user32.ShowWindow(hwnd, 0)
    except Exception:
        pass

CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0
APP_VERSION = "10.0.4"
LANG_ORDER = ("es", "en", "pt", "de")

PRESERVED_USER_FILES = {
    "user_apps.json",
    "ui_prefs.json",
    "selected_model.json",
    "mcp_servers.json",
    "global_instructions.json",
}


def detect_installer_lang():
    """Detecta el idioma de Windows (es / pt / de / en) para iniciar el instalador localizado."""
    if sys.platform != "win32":
        return "en"
    try:
        import ctypes
        prim = ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF
        return {0x0A: "es", 0x16: "pt", 0x07: "de"}.get(prim, "en")
    except Exception:
        return "en"


INST_I18N = {
    "es": {
        "win_title": f"Instalador · CodeMie AI Hub v{APP_VERSION}",
        "subtitle": "Instalador guiado para Windows · Prepara Node.js, CodeMie CLI, Resiliencia Proxy y Asistente Inicial",
        "pre_title": "Comprobación previa del equipo:",
        "recheck": "Re-comprobar",
        "checking": "Comprobando...",
        "info_title": "Componentes incluidos en CodeMie AI Hub v10.0:",
        "info_1": "• 8 apps nativas verificadas (OpenCode, Hermes, DeepSeek, Claude, VS Code y CLIs).",
        "info_2": "• 5 temas + 5 acentos (ES/EN/PT/DE), Telemetría de Resiliencia y Asistente Zero-to-Ready.",
        "info_3": "• Gestor MCP, Reglas Globales, Skills, Paquete Soporte Anónimo y Auto-actualización SHA-256.",
        "dir_title": "Carpeta de instalación",
        "browse": "Examinar...",
        "chk_desktop": "Crear acceso directo en el Escritorio",
        "chk_startmenu": "Crear acceso directo en el Menú Inicio",
        "chk_startup": "Iniciar automáticamente con Windows (recomendado)",
        "chk_prereq": "Preparar requisitos automáticamente (Node.js, CodeMie CLI y parches proxy)",
        "chk_launch": "Abrir CodeMie AI Hub al terminar la instalación",
        "ready": "Listo para instalar.",
        "cancel": "Cancelar",
        "close": "Cerrar",
        "install": "Instalar ahora",
        "installing": "Instalando...",
        "launch_hub": "Iniciar CodeMie AI Hub",
        "retry": "Reintentar",
        "uninstall": "Desinstalar",
        "uninst_confirm_title": "Desinstalar CodeMie AI Hub",
        "uninst_confirm_msg": "¿Deseas desinstalar CodeMie AI Hub completamente (accesos directos, registro de Windows y archivos en {dir})?",
        "uninst_running": "Desinstalando CodeMie AI Hub de Windows...",
        "uninst_done_title": "Desinstalación completada",
        "uninst_done_msg": "CodeMie AI Hub se ha eliminado correctamente del equipo.",
        "done_title": "Instalación completada",
        "done_msg": f"CodeMie AI Hub v{APP_VERSION} se ha instalado correctamente en:\n\n{{dir}}",
        "err_title": "Error de instalación",
        "err_msg": "No se pudo completar la instalación:\n\n{err}",
        "st_kill": "Cerrando instancias previas de CodeMie AI Hub...",
        "st_dir": "Preparando carpeta de destino...",
        "st_extract": f"Extrayendo paquete completo v{APP_VERSION}...",
        "st_files": "Instalando archivos ({idx}/{total})...",
        "st_copy": "Copiando ejecutable y módulos locales...",
        "st_scripts": "Copiando scripts y runtime WebView2...",
        "st_uninst": "Creando desinstalador y registro de Windows...",
        "st_shortcuts": "Configurando accesos directos...",
        "st_node": "Instalando Node.js LTS vía winget (puede tardar 1-2 min)...",
        "st_cli": "Instalando CodeMie CLI (@codemieai/code)...",
        "st_patches": "Aplicando parches del proxy local...",
        "st_done": "Instalación completada.",
        "st_err": "Error: {err}",
        "lang_btn": "Idioma: ES",
        "pre_wv2_win11": "Incluido en Windows 11",
        "pre_wv2_pend": "Pendiente",
        "pre_node_miss": "No instalado (se instalará con winget)",
        "pre_cli_ok": "Disponible",
        "pre_cli_miss": "No instalado (se instalará vía npm)",
        "pre_sso_lbl": "Sesión SSO",
        "pre_sso_ok": "Credenciales detectadas",
        "pre_sso_miss": "Se abrirá asistente tras instalar",
    },
    "en": {
        "win_title": f"Setup · CodeMie AI Hub v{APP_VERSION}",
        "subtitle": "Guided Windows Installer · Prepares Node.js, CodeMie CLI, Proxy Resilience & Setup Wizard",
        "pre_title": "System prerequisite check:",
        "recheck": "Re-check",
        "checking": "Checking...",
        "info_title": "Included in CodeMie AI Hub v10.0:",
        "info_1": "• 8 verified native apps (OpenCode, Hermes, DeepSeek, Claude, VS Code & CLIs).",
        "info_2": "• 5 themes + 5 accents (ES/EN/PT/DE), Resilience Telemetry & Zero-to-Ready Wizard.",
        "info_3": "• Unified MCP, Global Rules, Skills, Anonymous Support Bundle & SHA-256 Auto-Update.",
        "dir_title": "Installation folder",
        "browse": "Browse...",
        "chk_desktop": "Create Desktop shortcut",
        "chk_startmenu": "Create Start Menu shortcut",
        "chk_startup": "Start automatically with Windows (recommended)",
        "chk_prereq": "Automatically prepare prerequisites (Node.js, CodeMie CLI & proxy patches)",
        "chk_launch": "Launch CodeMie AI Hub when setup finishes",
        "ready": "Ready to install.",
        "cancel": "Cancel",
        "close": "Close",
        "install": "Install now",
        "installing": "Installing...",
        "launch_hub": "Launch CodeMie AI Hub",
        "retry": "Retry",
        "uninstall": "Uninstall",
        "uninst_confirm_title": "Uninstall CodeMie AI Hub",
        "uninst_confirm_msg": "Completely remove CodeMie AI Hub (shortcuts, Windows registry entries and files in {dir})?",
        "uninst_running": "Removing CodeMie AI Hub from Windows...",
        "uninst_done_title": "Uninstall complete",
        "uninst_done_msg": "CodeMie AI Hub was cleanly removed from this PC.",
        "done_title": "Installation complete",
        "done_msg": f"CodeMie AI Hub v{APP_VERSION} was installed successfully in:\n\n{{dir}}",
        "err_title": "Installation error",
        "err_msg": "Could not complete installation:\n\n{err}",
        "st_kill": "Closing running CodeMie AI Hub instances...",
        "st_dir": "Preparing target folder...",
        "st_extract": f"Extracting full package v{APP_VERSION}...",
        "st_files": "Installing files ({idx}/{total})...",
        "st_copy": "Copying executable and local modules...",
        "st_scripts": "Copying scripts and WebView2 UI runtime...",
        "st_uninst": "Creating uninstaller & Windows registry entry...",
        "st_shortcuts": "Configuring shortcuts...",
        "st_node": "Installing Node.js LTS via winget (may take 1-2 min)...",
        "st_cli": "Installing CodeMie CLI (@codemieai/code)...",
        "st_patches": "Applying local proxy patches...",
        "st_done": "Installation completed.",
        "st_err": "Error: {err}",
        "lang_btn": "Lang: EN",
        "pre_wv2_win11": "Included in Windows 11",
        "pre_wv2_pend": "Pending",
        "pre_node_miss": "Not installed (will install via winget)",
        "pre_cli_ok": "Available",
        "pre_cli_miss": "Not installed (will install via npm)",
        "pre_sso_lbl": "SSO Session",
        "pre_sso_ok": "Credentials detected",
        "pre_sso_miss": "Wizard will open after setup",
    },
    "pt": {
        "win_title": f"Instalador · CodeMie AI Hub v{APP_VERSION}",
        "subtitle": "Instalador guiado para Windows · Prepara Node.js, CodeMie CLI, Resiliência Proxy e Assistente Inicial",
        "pre_title": "Verificação prévia do computador:",
        "recheck": "Verificar",
        "checking": "Verificando...",
        "info_title": "Componentes incluídos no CodeMie AI Hub v10.0:",
        "info_1": "• 8 apps nativos verificados (OpenCode, Hermes, DeepSeek, Claude, VS Code e CLIs).",
        "info_2": "• 5 temas + 5 destaques (ES/EN/PT/DE), Telemetria de Resiliência e Assistente Zero-to-Ready.",
        "info_3": "• Gestor MCP, Regras Globais, Skills, Pacote Suporte Anônimo e Auto-atualização SHA-256.",
        "dir_title": "Pasta de instalação",
        "browse": "Procurar...",
        "chk_desktop": "Criar atalho na Área de Trabalho",
        "chk_startmenu": "Criar atalho no Menu Iniciar",
        "chk_startup": "Iniciar automaticamente com o Windows (recomendado)",
        "chk_prereq": "Preparar requisitos automaticamente (Node.js, CodeMie CLI e patches proxy)",
        "chk_launch": "Abrir o CodeMie AI Hub ao concluir a instalação",
        "ready": "Pronto para instalar.",
        "cancel": "Cancelar",
        "close": "Fechar",
        "install": "Instalar agora",
        "installing": "Instalando...",
        "launch_hub": "Iniciar CodeMie AI Hub",
        "retry": "Tentar novamente",
        "uninstall": "Desinstalar",
        "uninst_confirm_title": "Desinstalar CodeMie AI Hub",
        "uninst_confirm_msg": "Deseja remover o CodeMie AI Hub completamente (atalhos, registro do Windows e arquivos em {dir})?",
        "uninst_running": "Removendo CodeMie AI Hub do Windows...",
        "uninst_done_title": "Desinstalação concluída",
        "uninst_done_msg": "O CodeMie AI Hub foi removido com segurança deste computador.",
        "done_title": "Instalação concluída",
        "done_msg": f"CodeMie AI Hub v{APP_VERSION} foi instalado com sucesso em:\n\n{{dir}}",
        "err_title": "Erro de instalação",
        "err_msg": "Não foi possível concluir a instalação:\n\n{err}",
        "st_kill": "Encerrando instâncias anteriores do CodeMie AI Hub...",
        "st_dir": "Preparando pasta de destino...",
        "st_extract": f"Extraindo pacote completo v{APP_VERSION}...",
        "st_files": "Instalando arquivos ({idx}/{total})...",
        "st_copy": "Copiando executável e módulos locais...",
        "st_scripts": "Copiando scripts e runtime WebView2...",
        "st_uninst": "Criando desinstalador e registro do Windows...",
        "st_shortcuts": "Configurando atalhos...",
        "st_node": "Instalando Node.js LTS via winget (pode levar 1-2 min)...",
        "st_cli": "Instalando CodeMie CLI (@codemieai/code)...",
        "st_patches": "Aplicando patches no proxy local...",
        "st_done": "Instalação concluída.",
        "st_err": "Erro: {err}",
        "lang_btn": "Idioma: PT",
        "pre_wv2_win11": "Incluído no Windows 11",
        "pre_wv2_pend": "Pendente",
        "pre_node_miss": "Não instalado (será instalado via winget)",
        "pre_cli_ok": "Disponível",
        "pre_cli_miss": "Não instalado (será instalado via npm)",
        "pre_sso_lbl": "Sessão SSO",
        "pre_sso_ok": "Credenciais detectadas",
        "pre_sso_miss": "Assistente abrirá após instalar",
    },
    "de": {
        "win_title": f"Setup · CodeMie AI Hub v{APP_VERSION}",
        "subtitle": "Geführtes Windows-Setup · Richtet Node.js, CodeMie CLI, Proxy-Resilienz & Assistenten ein",
        "pre_title": "Systemvoraussetzungen:",
        "recheck": "Neu prüfen",
        "checking": "Prüfe...",
        "info_title": "Enthalten in CodeMie AI Hub v10.0:",
        "info_1": "• 8 geprüfte native Apps (OpenCode, Hermes, DeepSeek, Claude, VS Code & CLIs).",
        "info_2": "• 5 Designs + 5 Akzente (ES/EN/PT/DE), Resilienz-Telemetrie & Zero-to-Ready-Assistent.",
        "info_3": "• MCP-Manager, Globale Regeln, Skills, Anonymes Support-Paket & SHA-256-Auto-Update.",
        "dir_title": "Installationsordner",
        "browse": "Durchsuchen...",
        "chk_desktop": "Desktop-Verknüpfung erstellen",
        "chk_startmenu": "Startmenü-Verknüpfung erstellen",
        "chk_startup": "Automatisch mit Windows starten (empfohlen)",
        "chk_prereq": "Voraussetzungen automatisch einrichten (Node.js, CodeMie CLI & Proxy-Patches)",
        "chk_launch": "CodeMie AI Hub nach Abschluss starten",
        "ready": "Bereit zur Installation.",
        "cancel": "Abbrechen",
        "close": "Schließen",
        "install": "Jetzt installieren",
        "installing": "Installiere...",
        "launch_hub": "CodeMie AI Hub starten",
        "retry": "Wiederholen",
        "uninstall": "Deinstallieren",
        "uninst_confirm_title": "CodeMie AI Hub deinstallieren",
        "uninst_confirm_msg": "CodeMie AI Hub vollständig entfernen (Verknüpfungen, Windows-Registry und Ordner {dir})?",
        "uninst_running": "Entferne CodeMie AI Hub von Windows...",
        "uninst_done_title": "Deinstallation abgeschlossen",
        "uninst_done_msg": "CodeMie AI Hub wurde sauber vom System entfernt.",
        "done_title": "Installation abgeschlossen",
        "done_msg": f"CodeMie AI Hub v{APP_VERSION} wurde erfolgreich installiert in:\n\n{{dir}}",
        "err_title": "Installationsfehler",
        "err_msg": "Installation konnte nicht abgeschlossen werden:\n\n{err}",
        "st_kill": "Laufende CodeMie AI Hub-Instanzen werden beendet...",
        "st_dir": "Zielordner wird vorbereitet...",
        "st_extract": f"Entpacke Gesamtpaket v{APP_VERSION}...",
        "st_files": "Installiere Dateien ({idx}/{total})...",
        "st_copy": "Kopiere Programmdateien und lokale Module...",
        "st_scripts": "Kopiere Skripte und WebView2-UI...",
        "st_uninst": "Erstelle Deinstallationsprogramm & Registry-Eintrag...",
        "st_shortcuts": "Richte Verknüpfungen ein...",
        "st_node": "Installiere Node.js LTS via winget (ca. 1-2 Min.)...",
        "st_cli": "Installiere CodeMie CLI (@codemieai/code)...",
        "st_patches": "Wende lokale Proxy-Patches an...",
        "st_done": "Installation abgeschlossen.",
        "st_err": "Fehler: {err}",
        "lang_btn": "Sprache: DE",
        "pre_wv2_win11": "In Windows 11 enthalten",
        "pre_wv2_pend": "Ausstehend",
        "pre_node_miss": "Nicht installiert (wird via winget installiert)",
        "pre_cli_ok": "Verfügbar",
        "pre_cli_miss": "Nicht installiert (wird via npm installiert)",
        "pre_sso_lbl": "SSO-Sitzung",
        "pre_sso_ok": "Zugangsdaten erkannt",
        "pre_sso_miss": "Assistent startet nach Setup",
    },
}


def is_windows_startup_enabled():
    """Comprueba si existe entrada de inicio automático de CodeMie AI Hub en HKCU Run."""
    if sys.platform != "win32":
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_READ) as k:
            val, _ = winreg.QueryValueEx(k, "CodeMie AI Hub")
            return bool(str(val or "").strip())
    except Exception:
        return False


def refresh_process_path_from_registry():
    """Recarga PATH de HKLM y HKCU para detectar Node.js y npm recién instalados sin reiniciar Windows."""
    if sys.platform != "win32":
        return
    parts = []
    try:
        import winreg
        for root_k, sub_k in (
            (winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"),
            (winreg.HKEY_CURRENT_USER, r"Environment"),
        ):
            try:
                with winreg.OpenKey(root_k, sub_k) as k:
                    val, _ = winreg.QueryValueEx(k, "Path")
                    if val:
                        parts.extend(str(val).split(";"))
            except Exception:
                pass
    except Exception:
        pass
    appdata = os.environ.get("APPDATA", os.path.expanduser(r"~\AppData\Roaming"))
    extra = [
        os.path.join(appdata, "npm"),
        r"C:\Program Files\nodejs",
        os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser(r"~\AppData\Local")), "Programs", "nodejs"),
    ]
    parts.extend(extra)
    seen = set()
    clean = []
    for p in parts + os.environ.get("PATH", "").split(";"):
        ps = os.path.expandvars(p.strip().strip('"'))
        if ps and ps.lower() not in seen and os.path.isdir(ps):
            seen.add(ps.lower())
            clean.append(ps)
    if clean:
        os.environ["PATH"] = ";".join(clean)


def detect_environment_prereqs(lang="es"):
    """Comprueba requisitos del sistema destino (WebView2, Node.js, CodeMie CLI y SSO)."""
    S = INST_I18N.get(lang, INST_I18N["en"])
    refresh_process_path_from_registry()
    home = os.path.expanduser("~")
    appdata = os.environ.get("APPDATA", os.path.join(home, "AppData", "Roaming"))

    # 1. Edge WebView2 Runtime
    wv2_ok = False
    wv2_detail = S["pre_wv2_win11"]
    if sys.platform == "win32":
        try:
            ver_info = sys.getwindowsversion()
            if ver_info.build >= 22000:
                wv2_ok = True
        except Exception:
            pass
        if not wv2_ok:
            try:
                import winreg
                for rk in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
                    for sub in (
                        r"SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}",
                        r"SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}",
                    ):
                        try:
                            with winreg.OpenKey(rk, sub) as k:
                                pv, _ = winreg.QueryValueEx(k, "pv")
                                if pv:
                                    wv2_ok = True
                                    wv2_detail = f"Runtime {pv}"
                                    break
                        except Exception:
                            pass
                    if wv2_ok:
                        break
            except Exception:
                pass
    else:
        wv2_ok = True

    # 2. Node.js
    node_exe = shutil.which("node")
    node_ver = ""
    if node_exe:
        try:
            r = subprocess.run([node_exe, "--version"], capture_output=True, text=True, timeout=4, creationflags=CREATE_NO_WINDOW)
            if r.returncode == 0:
                node_ver = r.stdout.strip()
        except Exception:
            pass
    node_ok = bool(node_exe and node_ver)

    # 3. CodeMie CLI (@codemieai/code)
    cli_pkg = os.path.join(appdata, "npm", "node_modules", "@codemieai", "code", "package.json")
    cli_ver = ""
    if os.path.exists(cli_pkg):
        try:
            with open(cli_pkg, "r", encoding="utf-8") as f:
                cli_ver = str(json.load(f).get("version", "")).strip()
        except Exception:
            pass
    cli_exe = shutil.which("codemie")
    cli_ok = bool(cli_ver or cli_exe)

    # 4. Sesión SSO guardada
    cred_dir = os.path.join(home, ".codemie", "credentials")
    sso_files = glob.glob(os.path.join(cred_dir, "sso-*.enc")) if os.path.isdir(cred_dir) else []
    sso_ok = bool(sso_files)

    return {
        "webview2": {"ok": wv2_ok, "label": "Edge WebView2", "detail": wv2_detail if wv2_ok else S["pre_wv2_pend"]},
        "node": {"ok": node_ok, "label": "Node.js", "detail": node_ver if node_ok else S["pre_node_miss"]},
        "codemie_cli": {"ok": cli_ok, "label": "CodeMie CLI", "detail": f"v{cli_ver}" if cli_ver else (S["pre_cli_ok"] if cli_ok else S["pre_cli_miss"])},
        "sso": {"ok": sso_ok, "label": S["pre_sso_lbl"], "detail": S["pre_sso_ok"] if sso_ok else S["pre_sso_miss"]},
        "winget_available": bool(shutil.which("winget")),
    }

if getattr(sys, "frozen", False):
    SOURCE_DIR = os.path.dirname(os.path.abspath(sys.executable))
    BUNDLE_DIR = getattr(sys, "_MEIPASS", SOURCE_DIR)
else:
    SOURCE_DIR = os.path.dirname(os.path.abspath(__file__))
    BUNDLE_DIR = SOURCE_DIR

DEFAULT_INSTALL_DIR = os.path.join(
    os.environ.get("LOCALAPPDATA", os.path.expanduser(r"~\AppData\Local")),
    "Programs",
    "CodeMie AI Hub",
)

# Paleta monocromática alineada con CodeMie AI Hub v4.2
COLORS = {
    "bg": "#09090b",
    "card_bg": "#121215",
    "card_border": "#27272a",
    "text_main": "#fafafa",
    "text_muted": "#a1a1aa",
    "text_dim": "#71717a",
    "btn_primary_bg": "#fafafa",
    "btn_primary_hover": "#e4e4e7",
    "btn_primary_fg": "#09090b",
    "btn_sec_bg": "#27272a",
    "accent_ok": "#22c55e",
    "accent_warn": "#f59e0b",
}


def create_windows_shortcut(target_exe, shortcut_path, icon_path=None, description="CodeMie AI Hub", arguments=""):
    """Crea un acceso directo .lnk nativo en Windows."""
    try:
        import win32com.client
        shell = win32com.client.Dispatch("WScript.Shell")
        shortcut = shell.CreateShortcut(shortcut_path)
        shortcut.TargetPath = target_exe
        if arguments:
            shortcut.Arguments = arguments
        shortcut.WorkingDirectory = os.path.dirname(target_exe)
        shortcut.Description = description
        if icon_path and os.path.exists(icon_path):
            shortcut.IconLocation = f"{icon_path},0"
        shortcut.Save()
        return True
    except Exception:
        pass

    try:
        working_dir = os.path.dirname(target_exe)
        icon_arg = f'$s.IconLocation = "{icon_path},0";' if (icon_path and os.path.exists(icon_path)) else ""
        args_arg = f'$s.Arguments = "{arguments}";' if arguments else ""
        ps_cmd = (
            f'$ws = New-Object -ComObject WScript.Shell; '
            f'$s = $ws.CreateShortcut("{shortcut_path}"); '
            f'$s.TargetPath = "{target_exe}"; '
            f'{args_arg} '
            f'$s.WorkingDirectory = "{working_dir}"; '
            f'$s.Description = "{description}"; '
            f'{icon_arg} '
            f'$s.Save()'
        )
        subprocess.run(["powershell", "-NoProfile", "-Command", ps_cmd], creationflags=CREATE_NO_WINDOW, check=True)
        return True
    except Exception:
        return False


def register_uninstall_entry(install_dir, uninstaller_bat, icon_path):
    """Registra la aplicación en Aplicaciones Instaladas de Windows (HKCU)."""
    if sys.platform != "win32":
        return
    try:
        import winreg
        key_path = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\CodeMieAIHub"
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key_path) as key:
            winreg.SetValueEx(key, "DisplayName", 0, winreg.REG_SZ, "CodeMie AI Hub")
            winreg.SetValueEx(key, "DisplayVersion", 0, winreg.REG_SZ, APP_VERSION)
            winreg.SetValueEx(key, "Publisher", 0, winreg.REG_SZ, "CodeMie")
            winreg.SetValueEx(key, "InstallLocation", 0, winreg.REG_SZ, install_dir)
            if os.path.exists(icon_path):
                winreg.SetValueEx(key, "DisplayIcon", 0, winreg.REG_SZ, icon_path)
            winreg.SetValueEx(key, "UninstallString", 0, winreg.REG_SZ, f'cmd.exe /c "{uninstaller_bat}"')
            winreg.SetValueEx(key, "NoModify", 0, winreg.REG_DWORD, 1)
            winreg.SetValueEx(key, "NoRepair", 0, winreg.REG_DWORD, 1)
    except Exception:
        pass


class CodeMieInstallerApp:
    def __init__(self, root):
        self.root = root
        self.lang = detect_installer_lang()
        self._installing_now = False
        self._install_finished = False
        self.root.title(self.t("win_title"))
        self.root.configure(bg=COLORS["bg"])

        for base in (BUNDLE_DIR, SOURCE_DIR):
            icon_path = os.path.join(base, "app_icon.ico")
            if os.path.exists(icon_path):
                try:
                    self.root.iconbitmap(icon_path)
                    break
                except Exception:
                    pass

        self.upgrade_mode = "--upgrade" in sys.argv
        self.target_dir_var = tk.StringVar(value=DEFAULT_INSTALL_DIR)
        self.chk_desktop_var = tk.BooleanVar(value=True)
        self.chk_start_menu_var = tk.BooleanVar(value=True)
        self.chk_startup_var = tk.BooleanVar(value=is_windows_startup_enabled() if self.upgrade_mode else True)
        self.chk_prep_env_var = tk.BooleanVar(value=True)
        self.chk_launch_var = tk.BooleanVar(value=True)
        self.prereq_labels = {}

        self.setup_styles()
        self.build_ui()
        self.setup_geometry(780, 740)
        self.refresh_prereqs_ui()
        if self.upgrade_mode:
            self.root.after(350, self.start_installation)

    def setup_geometry(self, min_width, min_height):
        self.root.update_idletasks()
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        req_w = self.main_frame.winfo_reqwidth() + 8 if hasattr(self, "main_frame") else min_width
        req_h = self.main_frame.winfo_reqheight() + 8 if hasattr(self, "main_frame") else min_height
        width = min(max(640, sw - 40), max(min_width, req_w))
        height = min(max(520, sh - 70), max(min_height, req_h))
        x = max(0, int((sw - width) / 2))
        y = max(0, int((sh - height) / 2) - 16)
        self.root.geometry(f"{width}x{height}+{x}+{y}")
        self.root.resizable(False, False)

    def setup_styles(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(
            "Mono.Horizontal.TProgressbar",
            background=COLORS["text_main"],
            troughcolor=COLORS["card_bg"],
            bordercolor=COLORS["card_border"],
            lightcolor=COLORS["text_main"],
            darkcolor=COLORS["text_main"],
            borderwidth=0,
        )

    def build_ui(self):
        self.main_frame = tk.Frame(self.root, bg=COLORS["bg"], padx=26, pady=18)
        self.main_frame.pack(fill=tk.BOTH, expand=True)

        header = tk.Frame(self.main_frame, bg=COLORS["bg"])
        header.pack(fill=tk.X, pady=(0, 12))

        h_top = tk.Frame(header, bg=COLORS["bg"])
        h_top.pack(fill=tk.X)

        tk.Label(
            h_top,
            text="CodeMie AI Hub",
            font=("Segoe UI", 18, "bold"),
            fg=COLORS["text_main"],
            bg=COLORS["bg"],
        ).pack(side=tk.LEFT)

        tk.Label(
            h_top,
            text=f"v{APP_VERSION}",
            font=("Consolas", 9, "bold"),
            fg=COLORS["text_muted"],
            bg=COLORS["card_bg"],
            highlightbackground=COLORS["card_border"],
            highlightthickness=1,
            padx=8,
            pady=2,
        ).pack(side=tk.LEFT, padx=(10, 0))

        self.btn_lang = tk.Button(
            h_top,
            text=self.t("lang_btn"),
            font=("Consolas", 9, "bold"),
            bg=COLORS["btn_sec_bg"],
            fg=COLORS["text_main"],
            activebackground=COLORS["card_border"],
            activeforeground=COLORS["text_main"],
            relief=tk.FLAT,
            cursor="hand2",
            padx=10,
            pady=3,
            command=self.toggle_language,
        )
        self.btn_lang.pack(side=tk.RIGHT)

        self.lbl_subtitle = tk.Label(
            header,
            text=self.t("subtitle"),
            font=("Segoe UI", 10),
            fg=COLORS["text_muted"],
            bg=COLORS["bg"],
        )
        self.lbl_subtitle.pack(anchor="w", pady=(4, 0))

        pre_card = tk.Frame(
            self.main_frame,
            bg=COLORS["card_bg"],
            highlightbackground=COLORS["card_border"],
            highlightthickness=1,
            padx=16,
            pady=11,
        )
        pre_card.pack(fill=tk.X, pady=(0, 10))

        pre_hdr = tk.Frame(pre_card, bg=COLORS["card_bg"])
        pre_hdr.pack(fill=tk.X, pady=(0, 6))
        self.lbl_pre_title = tk.Label(
            pre_hdr,
            text=self.t("pre_title"),
            font=("Segoe UI", 10, "bold"),
            fg=COLORS["text_main"],
            bg=COLORS["card_bg"],
        )
        self.lbl_pre_title.pack(side=tk.LEFT)
        self.btn_recheck = tk.Button(
            pre_hdr,
            text=self.t("recheck"),
            font=("Segoe UI", 9),
            bg=COLORS["btn_sec_bg"],
            fg=COLORS["text_main"],
            relief=tk.FLAT,
            cursor="hand2",
            padx=9,
            pady=2,
            command=self.refresh_prereqs_ui,
        )
        self.btn_recheck.pack(side=tk.RIGHT)

        for key in ("webview2", "node", "codemie_cli", "sso"):
            row = tk.Frame(pre_card, bg=COLORS["card_bg"])
            row.pack(fill=tk.X, pady=2)
            lbl_st = tk.Label(row, text="[...]", font=("Consolas", 9, "bold"), fg=COLORS["text_muted"], bg=COLORS["card_bg"], width=7, anchor="w")
            lbl_st.pack(side=tk.LEFT)
            lbl_name = tk.Label(row, text=key, font=("Segoe UI", 9, "bold"), fg=COLORS["text_main"], bg=COLORS["card_bg"], width=15, anchor="w")
            lbl_name.pack(side=tk.LEFT)
            lbl_det = tk.Label(row, text=self.t("checking"), font=("Consolas", 9), fg=COLORS["text_muted"], bg=COLORS["card_bg"], anchor="w")
            lbl_det.pack(side=tk.LEFT, fill=tk.X, expand=True)
            self.prereq_labels[key] = (lbl_st, lbl_name, lbl_det)

        info_card = tk.Frame(
            self.main_frame,
            bg=COLORS["card_bg"],
            highlightbackground=COLORS["card_border"],
            highlightthickness=1,
            padx=16,
            pady=10,
        )
        info_card.pack(fill=tk.X, pady=(0, 10))

        self.lbl_info_title = tk.Label(
            info_card,
            text=self.t("info_title"),
            font=("Segoe UI", 9, "bold"),
            fg=COLORS["text_main"],
            bg=COLORS["card_bg"],
        )
        self.lbl_info_title.pack(anchor="w")

        self.info_item_labels = []
        for k in ("info_1", "info_2", "info_3"):
            lbl = tk.Label(
                info_card,
                text=self.t(k),
                font=("Segoe UI", 9),
                fg=COLORS["text_muted"],
                bg=COLORS["card_bg"],
            )
            lbl.pack(anchor="w", pady=(3, 0))
            self.info_item_labels.append((k, lbl))

        dir_frame = tk.Frame(
            self.main_frame,
            bg=COLORS["card_bg"],
            highlightbackground=COLORS["card_border"],
            highlightthickness=1,
            padx=16,
            pady=12,
        )
        dir_frame.pack(fill=tk.X, pady=(0, 10))

        self.lbl_dir_title = tk.Label(
            dir_frame,
            text=self.t("dir_title"),
            font=("Segoe UI", 10, "bold"),
            fg=COLORS["text_main"],
            bg=COLORS["card_bg"],
        )
        self.lbl_dir_title.pack(anchor="w")

        dir_input_row = tk.Frame(dir_frame, bg=COLORS["card_bg"])
        dir_input_row.pack(fill=tk.X, pady=(7, 0))

        self.txt_dir = tk.Entry(
            dir_input_row,
            textvariable=self.target_dir_var,
            font=("Consolas", 9),
            bg=COLORS["bg"],
            fg=COLORS["text_main"],
            insertbackground=COLORS["text_main"],
            relief=tk.FLAT,
            highlightbackground=COLORS["card_border"],
            highlightthickness=1,
        )
        self.txt_dir.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=5, padx=(0, 8))

        self.btn_browse = tk.Button(
            dir_input_row,
            text=self.t("browse"),
            font=("Segoe UI", 9),
            bg=COLORS["btn_sec_bg"],
            fg=COLORS["text_main"],
            activebackground=COLORS["card_border"],
            activeforeground=COLORS["text_main"],
            relief=tk.FLAT,
            cursor="hand2",
            padx=12,
            pady=4,
            command=self.browse_target_dir,
        )
        self.btn_browse.pack(side=tk.RIGHT)

        opts_frame = tk.Frame(self.main_frame, bg=COLORS["bg"])
        opts_frame.pack(fill=tk.X, pady=(0, 10))

        chk_opts = dict(
            font=("Segoe UI", 9),
            fg=COLORS["text_main"],
            bg=COLORS["bg"],
            selectcolor=COLORS["card_bg"],
            activebackground=COLORS["bg"],
            activeforeground=COLORS["text_main"],
        )
        self.chk_desktop = tk.Checkbutton(opts_frame, text=self.t("chk_desktop"), variable=self.chk_desktop_var, **chk_opts)
        self.chk_desktop.pack(anchor="w", pady=(0, 2))
        self.chk_startmenu = tk.Checkbutton(opts_frame, text=self.t("chk_startmenu"), variable=self.chk_start_menu_var, **chk_opts)
        self.chk_startmenu.pack(anchor="w", pady=(0, 2))
        self.chk_startup = tk.Checkbutton(opts_frame, text=self.t("chk_startup"), variable=self.chk_startup_var, **chk_opts)
        self.chk_startup.pack(anchor="w", pady=(0, 2))
        self.chk_prereq = tk.Checkbutton(opts_frame, text=self.t("chk_prereq"), variable=self.chk_prep_env_var, **chk_opts)
        self.chk_prereq.pack(anchor="w", pady=(0, 2))
        self.chk_launch = tk.Checkbutton(opts_frame, text=self.t("chk_launch"), variable=self.chk_launch_var, **chk_opts)
        self.chk_launch.pack(anchor="w")

        self.progress_frame = tk.Frame(self.main_frame, bg=COLORS["bg"])
        self.progress_frame.pack(fill=tk.X, pady=(0, 8))

        self.lbl_status = tk.Label(
            self.progress_frame,
            text=self.t("ready"),
            font=("Consolas", 9),
            fg=COLORS["text_muted"],
            bg=COLORS["bg"],
        )
        self.lbl_status.pack(anchor="w", pady=(0, 5))

        self.progressbar = ttk.Progressbar(
            self.progress_frame,
            orient=tk.HORIZONTAL,
            length=100,
            mode="determinate",
            style="Mono.Horizontal.TProgressbar",
        )
        self.progressbar.pack(fill=tk.X)

        bottom_row = tk.Frame(self.main_frame, bg=COLORS["bg"])
        bottom_row.pack(fill=tk.X, side=tk.BOTTOM, pady=(6, 0))

        self.btn_cancel = tk.Button(
            bottom_row,
            text=self.t("cancel"),
            font=("Segoe UI", 9),
            bg=COLORS["btn_sec_bg"],
            fg=COLORS["text_muted"],
            relief=tk.FLAT,
            cursor="hand2",
            padx=14,
            pady=6,
            command=self.root.destroy,
        )
        self.btn_cancel.pack(side=tk.LEFT)

        self.btn_uninstall = tk.Button(
            bottom_row,
            text=self.t("uninstall"),
            font=("Segoe UI", 9),
            bg=COLORS["btn_sec_bg"],
            fg=COLORS["accent_warn"],
            relief=tk.FLAT,
            cursor="hand2",
            padx=12,
            pady=6,
            command=self.start_uninstall,
        )
        if self.has_existing_install():
            self.btn_uninstall.pack(side=tk.LEFT, padx=(8, 0))

        self.btn_install = tk.Button(
            bottom_row,
            text=self.t("install"),
            font=("Segoe UI", 10, "bold"),
            bg=COLORS["btn_primary_bg"],
            fg=COLORS["btn_primary_fg"],
            activebackground=COLORS["btn_primary_hover"],
            activeforeground=COLORS["btn_primary_fg"],
            relief=tk.FLAT,
            cursor="hand2",
            padx=20,
            pady=6,
            command=self.start_installation,
        )
        self.btn_install.pack(side=tk.RIGHT)

    def t(self, key, **kw):
        table = INST_I18N.get(self.lang, INST_I18N["en"])
        txt = table.get(key) or INST_I18N["en"].get(key, key)
        return txt.format(**kw) if kw else txt

    def has_existing_install(self):
        target_dir = os.path.normpath(self.target_dir_var.get() or DEFAULT_INSTALL_DIR)
        if os.path.exists(os.path.join(target_dir, "CodeMie-AI-Hub.exe")):
            return True
        if sys.platform == "win32":
            try:
                import winreg
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Uninstall\CodeMieAIHub"):
                    return True
            except Exception:
                pass
        return False

    def toggle_language(self):
        idx = LANG_ORDER.index(self.lang) if self.lang in LANG_ORDER else 0
        self.lang = LANG_ORDER[(idx + 1) % len(LANG_ORDER)]
        self.apply_language_ui()
        self.refresh_prereqs_ui()

    def apply_language_ui(self):
        self.root.title(self.t("win_title"))
        self.btn_lang.config(text=self.t("lang_btn"))
        self.lbl_subtitle.config(text=self.t("subtitle"))
        self.lbl_pre_title.config(text=self.t("pre_title"))
        self.btn_recheck.config(text=self.t("recheck"))
        self.lbl_info_title.config(text=self.t("info_title"))
        for k, lbl in self.info_item_labels:
            lbl.config(text=self.t(k))
        self.lbl_dir_title.config(text=self.t("dir_title"))
        self.btn_browse.config(text=self.t("browse"))
        self.chk_desktop.config(text=self.t("chk_desktop"))
        self.chk_startmenu.config(text=self.t("chk_startmenu"))
        self.chk_startup.config(text=self.t("chk_startup"))
        self.chk_prereq.config(text=self.t("chk_prereq"))
        self.chk_launch.config(text=self.t("chk_launch"))
        if hasattr(self, "btn_uninstall"):
            self.btn_uninstall.config(text=self.t("uninstall"))
        if not self._installing_now and not self._install_finished:
            self.lbl_status.config(text=self.t("ready"))
            self.btn_cancel.config(text=self.t("cancel"))
            self.btn_install.config(text=self.t("install"))
        elif self._install_finished:
            self.btn_cancel.config(text=self.t("close"))
            self.btn_install.config(text=self.t("launch_hub"))

    def refresh_prereqs_ui(self):
        lang_snap = self.lang
        def _chk():
            res = detect_environment_prereqs(lang=lang_snap)
            def _apply():
                for k, (lbl_st, lbl_name, lbl_det) in self.prereq_labels.items():
                    item = res.get(k, {})
                    ok = bool(item.get("ok"))
                    lbl_st.config(text="[OK]" if ok else "[PEND]", fg=COLORS["accent_ok"] if ok else COLORS["accent_warn"])
                    lbl_name.config(text=item.get("label", k))
                    lbl_det.config(text=item.get("detail", ""))
            self.root.after(0, _apply)
        threading.Thread(target=_chk, daemon=True).start()

    def browse_target_dir(self):
        selected = filedialog.askdirectory(initialdir=self.target_dir_var.get())
        if selected:
            self.target_dir_var.set(os.path.normpath(selected))

    def update_status(self, text, percent):
        def _update():
            self.lbl_status.config(text=text)
            self.progressbar["value"] = percent
        self.root.after(0, _update)

    def start_installation(self):
        self._installing_now = True
        self.btn_install.config(state=tk.DISABLED, text=self.t("installing"))
        self.btn_cancel.config(state=tk.DISABLED)
        if hasattr(self, "btn_uninstall"):
            self.btn_uninstall.config(state=tk.DISABLED)
        self.txt_dir.config(state=tk.DISABLED)
        threading.Thread(target=self._installation_worker, daemon=True).start()

    def start_uninstall(self):
        target_dir = os.path.normpath(self.target_dir_var.get() or DEFAULT_INSTALL_DIR)
        if not messagebox.askyesno(
            self.t("uninst_confirm_title"),
            self.t("uninst_confirm_msg", dir=target_dir),
        ):
            return
        self._installing_now = True
        self.btn_install.config(state=tk.DISABLED)
        self.btn_cancel.config(state=tk.DISABLED)
        if hasattr(self, "btn_uninstall"):
            self.btn_uninstall.config(state=tk.DISABLED)
        threading.Thread(target=self._uninstall_worker, args=(target_dir,), daemon=True).start()

    def _uninstall_worker(self, target_dir):
        try:
            self.update_status(self.t("uninst_running"), 25)
            subprocess.run(
                ["taskkill", "/F", "/IM", "CodeMie-AI-Hub.exe"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=CREATE_NO_WINDOW,
            )
            time.sleep(0.5)

            home_dir = os.environ.get("USERPROFILE", os.path.expanduser("~"))
            for d_dir in dict.fromkeys([os.path.join(home_dir, "Desktop")] + glob.glob(os.path.join(home_dir, "OneDrive*", "Desktop"))):
                lnk = os.path.join(d_dir, "CodeMie AI Hub.lnk")
                if os.path.exists(lnk):
                    try:
                        os.remove(lnk)
                    except Exception:
                        pass

            appdata = os.environ.get("APPDATA", "")
            sm_dir = os.path.join(appdata, "Microsoft", "Windows", "Start Menu", "Programs", "CodeMie AI Hub")
            if os.path.exists(sm_dir):
                shutil.rmtree(sm_dir, ignore_errors=True)
            st_dir = os.path.join(appdata, "Microsoft", "Windows", "Start Menu", "Programs", "Startup")
            for leg in ("CodeMie AI Hub.lnk", "Codemie Proxy (2).lnk", "CodeMie AI Hub.vbs"):
                lp = os.path.join(st_dir, leg)
                if os.path.exists(lp):
                    try:
                        os.remove(lp)
                    except Exception:
                        pass

            self.update_status(self.t("uninst_running"), 60)
            if sys.platform == "win32":
                import winreg
                for rpath, vname in (
                    (r"Software\Microsoft\Windows\CurrentVersion\Run", "CodeMie AI Hub"),
                    (r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run", "CodeMie AI Hub"),
                ):
                    try:
                        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, rpath, 0, winreg.KEY_SET_VALUE) as k:
                            winreg.DeleteValue(k, vname)
                    except Exception:
                        pass
                try:
                    winreg.DeleteKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Uninstall\CodeMieAIHub")
                except Exception:
                    pass

            if os.path.isdir(target_dir):
                shutil.rmtree(target_dir, ignore_errors=True)
            self.update_status(self.t("uninst_done_title"), 100)

            def _done_un():
                self._installing_now = False
                if hasattr(self, "btn_uninstall"):
                    self.btn_uninstall.pack_forget()
                self.btn_install.config(state=tk.NORMAL, text=self.t("install"))
                self.btn_cancel.config(state=tk.NORMAL, text=self.t("close"))
                self.refresh_prereqs_ui()
                messagebox.showinfo(self.t("uninst_done_title"), self.t("uninst_done_msg"))

            self.root.after(0, _done_un)
        except Exception as e:
            def _err_un():
                self._installing_now = False
                self.update_status(self.t("st_err", err=e), 0)
                self.btn_install.config(state=tk.NORMAL)
                self.btn_cancel.config(state=tk.NORMAL)
                if hasattr(self, "btn_uninstall"):
                    self.btn_uninstall.config(state=tk.NORMAL)
                messagebox.showerror(self.t("err_title"), self.t("err_msg", err=e))

            self.root.after(0, _err_un)

    def _find_payload_zip(self):
        for base in (BUNDLE_DIR, SOURCE_DIR):
            cand = os.path.join(base, "payload.zip")
            if os.path.exists(cand):
                return cand
        return ""

    def _installation_worker(self):
        target_dir = os.path.normpath(self.target_dir_var.get())
        try:
            self.update_status(self.t("st_kill"), 5)
            subprocess.run(
                ["taskkill", "/F", "/T", "/IM", "CodeMie-AI-Hub.exe"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=CREATE_NO_WINDOW,
            )
            exe_target = os.path.join(target_dir, "CodeMie-AI-Hub.exe")
            for _ in range(12):
                time.sleep(0.25)
                if not os.path.exists(exe_target):
                    break
                try:
                    with open(exe_target, "ab"):
                        pass
                    break
                except OSError:
                    pass

            self.update_status(self.t("st_dir"), 10)
            os.makedirs(target_dir, exist_ok=True)
            for old_f in glob.glob(os.path.join(target_dir, "**", "*.old"), recursive=True):
                try:
                    os.remove(old_f)
                except Exception:
                    pass
            stale_pub = os.path.join(target_dir, "public")
            if os.path.isdir(stale_pub):
                shutil.rmtree(stale_pub, ignore_errors=True)

            def _safe_copy2(src, dst):
                try:
                    return shutil.copy2(src, dst)
                except OSError as exc:
                    if getattr(exc, "winerror", None) != 32 and not isinstance(exc, PermissionError):
                        raise
                    old_dst = dst + ".old"
                    try:
                        if os.path.exists(old_dst):
                            os.remove(old_dst)
                        os.replace(dst, old_dst)
                        return shutil.copy2(src, dst)
                    except Exception:
                        if os.path.exists(dst) and os.path.getsize(src) == os.path.getsize(dst):
                            return dst
                        raise

            payload_zip = self._find_payload_zip()
            if payload_zip:
                self.update_status(self.t("st_extract"), 15)
                with zipfile.ZipFile(payload_zip, "r") as zf:
                    members = zf.infolist()
                    total = max(1, len(members))
                    old_internal = os.path.join(target_dir, "_internal")
                    for _retry in range(4):
                        if not os.path.exists(old_internal):
                            break
                        shutil.rmtree(old_internal, ignore_errors=True)
                        if os.path.exists(old_internal):
                            time.sleep(0.25)
                    for idx, member in enumerate(members, 1):
                        norm_m = member.filename.replace("\\", "/").lstrip("/")
                        dest_m = os.path.join(target_dir, norm_m)
                        if "/" not in norm_m.rstrip("/") and os.path.basename(norm_m) in PRESERVED_USER_FILES and os.path.exists(dest_m):
                            continue
                        try:
                            zf.extract(member, target_dir)
                        except OSError as exc:
                            if getattr(exc, "winerror", None) != 32 and not isinstance(exc, PermissionError):
                                raise
                            old_m = dest_m + ".old"
                            try:
                                if os.path.exists(old_m):
                                    os.remove(old_m)
                                os.replace(dest_m, old_m)
                                zf.extract(member, target_dir)
                            except Exception:
                                if not (os.path.exists(dest_m) and os.path.getsize(dest_m) == member.file_size):
                                    raise
                        if idx % 25 == 0 or idx == total:
                            pct = 15 + int((idx / total) * 62)
                            self.update_status(self.t("st_files", idx=idx, total=total), pct)
            else:
                self.update_status(self.t("st_copy"), 25)
                compiled_dir = os.path.join(SOURCE_DIR, "dist", "CodeMie-AI-Hub")
                if os.path.exists(compiled_dir):
                    for item in os.listdir(compiled_dir):
                        s_item = os.path.join(compiled_dir, item)
                        d_item = os.path.join(target_dir, item)
                        if os.path.isdir(s_item):
                            if item == "_internal" and os.path.exists(d_item):
                                shutil.rmtree(d_item, ignore_errors=True)
                            shutil.copytree(s_item, d_item, dirs_exist_ok=True, copy_function=_safe_copy2)
                        else:
                            if item in PRESERVED_USER_FILES and os.path.exists(d_item):
                                continue
                            _safe_copy2(s_item, d_item)
                elif os.path.exists(os.path.join(SOURCE_DIR, "CodeMie-AI-Hub.exe")):
                    for item in os.listdir(SOURCE_DIR):
                        if item in ("Instalador-CodeMie-AI-Hub.exe",):
                            continue
                        s_item = os.path.join(SOURCE_DIR, item)
                        d_item = os.path.join(target_dir, item)
                        if os.path.isdir(s_item):
                            shutil.copytree(s_item, d_item, dirs_exist_ok=True, copy_function=_safe_copy2)
                        else:
                            if item in PRESERVED_USER_FILES and os.path.exists(d_item):
                                continue
                            _safe_copy2(s_item, d_item)

                self.update_status(self.t("st_scripts"), 55)
                files_to_copy = [
                    "app_icon.ico", "launcher_gui.py", "launcher_gui.pyw",
                    "Launcher.vbs", "Launcher.bat",
                    "Reautenticar-SSO.bat", "Refrescar-SSO.bat", "Sincronizar-Todo.bat",
                    "Sincronizar-OpenCode.bat", "Abrir-OpenCode.bat",
                    "Sincronizar-Hermes.bat", "Abrir-Hermes.bat",
                    "Sincronizar-DeepSeekHarness.bat", "Abrir-DeepSeekHarness.bat",
                    "Sincronizar-ClaudeDesktop.bat", "Abrir-ClaudeDesktop.bat",
                    "Sincronizar-VSCode.bat", "Abrir-VSCode.bat",
                    "sync_opencode_configs.mjs", "sync_hermes_configs.mjs",
                    "sync_deepseek_harness_configs.mjs", "sync_claude_configs.mjs",
                    "sync_vscode_configs.mjs", "patch_claude_proxy.mjs", "patch_proxy_stability.mjs",
                    "sync_claudecode_configs.mjs",
                    "sync_codex_configs.mjs", "sync_aider_configs.mjs",
                    "install_to_system.py", "package.json", "requirements.txt",
                    "LICENSE", "CHANGELOG.md", "README.md",
                ]
                for fname in files_to_copy:
                    sp = os.path.join(SOURCE_DIR, fname)
                    dp = os.path.join(target_dir, fname)
                    if fname in PRESERVED_USER_FILES and os.path.exists(dp):
                        continue
                    if os.path.exists(sp):
                        shutil.copy2(sp, dp)

                for dname in ("hub", "ui", "node_modules"):
                    sd = os.path.join(SOURCE_DIR, dname)
                    if os.path.exists(sd):
                        shutil.copytree(sd, os.path.join(target_dir, dname), dirs_exist_ok=True)

            main_exe = os.path.join(target_dir, "CodeMie-AI-Hub.exe")
            if not os.path.exists(main_exe):
                main_exe = os.path.join(target_dir, "Launcher.vbs")
            icon_file = os.path.join(target_dir, "app_icon.ico")

            self.update_status(self.t("st_uninst"), 82)
            uninstaller_bat = os.path.join(target_dir, "Desinstalar-CodeMie-AI-Hub.bat")
            self.create_uninstaller(target_dir, uninstaller_bat)
            register_uninstall_entry(target_dir, uninstaller_bat, icon_file)

            self.update_status(self.t("st_shortcuts"), 92)
            if self.chk_desktop_var.get():
                home_dir = os.environ.get("USERPROFILE", "")
                desktop_dirs = [os.path.join(home_dir, "Desktop")]
                desktop_dirs.extend(glob.glob(os.path.join(home_dir, "OneDrive*", "Desktop")))
                created_desk = False
                for d_dir in dict.fromkeys(desktop_dirs):
                    if os.path.exists(d_dir):
                        desk_lnk = os.path.join(d_dir, "CodeMie AI Hub.lnk")
                        if create_windows_shortcut(main_exe, desk_lnk, icon_file, f"CodeMie AI Hub v{APP_VERSION} — Suite Multi-App"):
                            created_desk = True
                if not created_desk and os.path.exists(desktop_dirs[0]):
                    create_windows_shortcut(main_exe, os.path.join(desktop_dirs[0], "CodeMie AI Hub.lnk"), icon_file)

            if self.chk_start_menu_var.get():
                sm_dir = os.path.join(
                    os.environ.get("APPDATA", ""),
                    "Microsoft", "Windows", "Start Menu", "Programs", "CodeMie AI Hub",
                )
                os.makedirs(sm_dir, exist_ok=True)
                create_windows_shortcut(main_exe, os.path.join(sm_dir, "CodeMie AI Hub.lnk"), icon_file, f"CodeMie AI Hub v{APP_VERSION}")
                create_windows_shortcut(uninstaller_bat, os.path.join(sm_dir, "Desinstalar CodeMie AI Hub.lnk"), icon_file, "Desinstalar CodeMie AI Hub")

            st_dir = os.path.join(
                os.environ.get("APPDATA", ""),
                "Microsoft", "Windows", "Start Menu", "Programs", "Startup",
            )
            for leg in ("CodeMie AI Hub.lnk", "Codemie Proxy (2).lnk", "CodeMie AI Hub.vbs"):
                startup_lnk = os.path.join(st_dir, leg)
                if os.path.exists(startup_lnk):
                    try:
                        os.remove(startup_lnk)
                    except Exception:
                        pass

            if self.chk_startup_var.get():
                try:
                    import winreg
                    key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
                    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_SET_VALUE) as key:
                        winreg.SetValueEx(key, "CodeMie AI Hub", 0, winreg.REG_SZ, f'"{main_exe}" --startup')
                    try:
                        app_path = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"
                        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, app_path, 0, winreg.KEY_READ | winreg.KEY_SET_VALUE) as ak:
                            aval, _ = winreg.QueryValueEx(ak, "CodeMie AI Hub")
                            if isinstance(aval, (bytes, bytearray)) and len(aval) > 0 and aval[0] == 3:
                                winreg.DeleteValue(ak, "CodeMie AI Hub")
                    except Exception:
                        pass
                except Exception:
                    pass

            if self.chk_prep_env_var.get():
                pre = detect_environment_prereqs(lang=self.lang)
                if not pre["node"]["ok"] and pre.get("winget_available"):
                    self.update_status(self.t("st_node"), 94)
                    try:
                        subprocess.run(
                            ["winget", "install", "-e", "--id", "OpenJS.NodeJS.LTS", "--silent", "--accept-source-agreements", "--accept-package-agreements"],
                            capture_output=True, text=True, timeout=240, creationflags=CREATE_NO_WINDOW,
                        )
                        refresh_process_path_from_registry()
                    except Exception:
                        pass

                pre = detect_environment_prereqs(lang=self.lang)
                npm_cmd = shutil.which("npm")
                if not pre["codemie_cli"]["ok"] and npm_cmd:
                    self.update_status(self.t("st_cli"), 96)
                    try:
                        subprocess.run(
                            f'"{npm_cmd}" install -g @codemieai/code@latest',
                            shell=True, capture_output=True, text=True, timeout=180, creationflags=CREATE_NO_WINDOW,
                        )
                        refresh_process_path_from_registry()
                    except Exception:
                        pass

                node_cmd = shutil.which("node")
                if node_cmd:
                    self.update_status(self.t("st_patches"), 98)
                    for pscript in ("patch_proxy_stability.mjs", "patch_claude_proxy.mjs", "patch_proxy_resilience.mjs"):
                        sp = os.path.join(target_dir, pscript)
                        if os.path.exists(sp):
                            try:
                                subprocess.run([node_cmd, sp], cwd=target_dir, capture_output=True, timeout=20, creationflags=CREATE_NO_WINDOW)
                            except Exception:
                                pass

            final_pre = detect_environment_prereqs(lang=self.lang)
            needs_onboarding = not (
                final_pre["node"]["ok"] and final_pre["codemie_cli"]["ok"] and final_pre["sso"]["ok"]
            )
            launch_args = ["--onboarding"] if needs_onboarding else []

            self.update_status(self.t("st_done"), 100)
            time.sleep(0.4)

            def _on_success():
                self._installing_now = False
                self._install_finished = True
                self.refresh_prereqs_ui()
                self.btn_install.config(
                    state=tk.NORMAL,
                    text=self.t("launch_hub"),
                    command=lambda: self.launch_and_close(main_exe, launch_args),
                )
                self.btn_cancel.config(state=tk.NORMAL, text=self.t("close"))
                if self.chk_launch_var.get():
                    self.launch_and_close(main_exe, launch_args)
                else:
                    messagebox.showinfo(
                        self.t("done_title"),
                        self.t("done_msg", dir=target_dir),
                    )

            self.root.after(0, _on_success)

        except Exception as e:
            def _on_error():
                self._installing_now = False
                self.update_status(self.t("st_err", err=e), 0)
                messagebox.showerror(self.t("err_title"), self.t("err_msg", err=e))
                self.btn_install.config(state=tk.NORMAL, text=self.t("retry"))
                self.btn_cancel.config(state=tk.NORMAL)
            self.root.after(0, _on_error)

    def launch_and_close(self, exe_path, args=None):
        try:
            cmd = [exe_path] + list(args or [])
            subprocess.Popen(cmd, cwd=os.path.dirname(exe_path), creationflags=CREATE_NO_WINDOW)
        except Exception:
            try:
                if hasattr(os, "startfile") and sys.platform == "win32":
                    os.startfile(exe_path)
            except Exception:
                pass
        self.root.destroy()

    def create_uninstaller(self, install_dir, uninstaller_bat):
        lines = [
            "@echo off",
            "chcp 65001 >nul",
            "title Desinstalador de CodeMie AI Hub",
            "cls",
            "echo ======================================================================",
            "echo               Desinstalador de CodeMie AI Hub",
            "echo ======================================================================",
            "echo.",
            'set /p CONFIRM="Escribe S para desinstalar o N para cancelar (S/N): "',
            'if /i not "%CONFIRM%"=="S" (',
            "    echo Operacion cancelada.",
            "    pause",
            "    exit /b 0",
            ")",
            "echo Cerrando instancia activa...",
            'taskkill /F /IM "CodeMie-AI-Hub.exe" >nul 2>nul',
            "echo Eliminando accesos directos y registro...",
            'del /f /q "%USERPROFILE%\\Desktop\\CodeMie AI Hub.lnk" 2>nul',
            'for /d %%D in ("%USERPROFILE%\\OneDrive*") do del /f /q "%%D\\Desktop\\CodeMie AI Hub.lnk" 2>nul',
            'rmdir /s /q "%APPDATA%\\Microsoft\\Windows\\Start Menu\\Programs\\CodeMie AI Hub" 2>nul',
            'del /f /q "%APPDATA%\\Microsoft\\Windows\\Start Menu\\Programs\\Startup\\CodeMie AI Hub.lnk" 2>nul',
            'reg delete "HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\CodeMieAIHub" /f 2>nul',
            'reg delete "HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Run" /v "CodeMie AI Hub" /f 2>nul',
            'cd /d "%TEMP%"',
            f'rmdir /s /q "{install_dir}" 2>nul',
            "echo.",
            "echo CodeMie AI Hub ha sido desinstalado correctamente.",
            "pause",
            "exit /b 0",
        ]
        with open(uninstaller_bat, "w", encoding="utf-8") as f:
            f.write("\r\n".join(lines) + "\r\n")


def main():
    root = tk.Tk()
    CodeMieInstallerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
