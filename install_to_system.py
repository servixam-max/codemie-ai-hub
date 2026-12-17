#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import os
import sys
import glob
import shutil
import subprocess
import time

def install():
    source_dir = os.path.dirname(os.path.abspath(__file__))
    target_dir = os.path.join(
        os.environ.get("LOCALAPPDATA", os.path.expanduser(r"~\AppData\Local")),
        "Programs",
        "CodeMie AI Hub"
    )

    print(f"Instalando CodeMie AI Hub v10.0.5 en: {target_dir}")
    # Cerrar instancia en ejecución para evitar bloqueos al actualizar el ejecutable
    subprocess.run(
        ["taskkill", "/F", "/T", "/IM", "CodeMie-AI-Hub.exe"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL
    )
    time.sleep(0.9)
    os.makedirs(target_dir, exist_ok=True)

    for old_f in glob.glob(os.path.join(target_dir, "**", "*.old"), recursive=True):
        try:
            os.remove(old_f)
        except Exception:
            pass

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

    # Limpiar archivos obsoletos de versiones anteriores en el destino
    for old_rel in (
        "sync_cursor_configs.mjs",
        "patch_hub_router.mjs",
        "Launcher-Web.bat",
        os.path.join("hub", "proxy_router.py"),
        os.path.join("hub", "ai_assistant.py"),
    ):
        old_p = os.path.join(target_dir, old_rel)
        if os.path.exists(old_p):
            try:
                os.remove(old_p)
            except Exception:
                pass

    for leg_dir in ("public",):
        leg_p = os.path.join(target_dir, leg_dir)
        if os.path.isdir(leg_p):
            shutil.rmtree(leg_p, ignore_errors=True)

    # 1. Copiar ejecutable compilado CodeMie-AI-Hub y sus dependencias
    compiled_dir = os.path.join(source_dir, "dist", "CodeMie-AI-Hub")
    if os.path.exists(compiled_dir):
        print(f"Copiando archivos compilados desde {compiled_dir}...")
        for item in os.listdir(compiled_dir):
            s_item = os.path.join(compiled_dir, item)
            d_item = os.path.join(target_dir, item)
            if os.path.isdir(s_item):
                if item == "_internal" and os.path.exists(d_item):
                    shutil.rmtree(d_item, ignore_errors=True)
                shutil.copytree(s_item, d_item, dirs_exist_ok=True, copy_function=_safe_copy2)
            else:
                _safe_copy2(s_item, d_item)

    # 2. Copiar instalador single-file si existe
    installer_exe = os.path.join(source_dir, "dist", "Instalador-CodeMie-AI-Hub.exe")
    if os.path.exists(installer_exe):
        shutil.copy2(installer_exe, os.path.join(target_dir, "Instalador-CodeMie-AI-Hub.exe"))

    # 3. Copiar scripts y componentes principales
    files_to_copy = [
        "app_icon.ico",
        "launcher_gui.py",
        "launcher_gui.pyw",
        "Launcher.vbs",
        "Launcher.bat",
        "Reautenticar-SSO.bat",
        "Refrescar-SSO.bat",
        "Sincronizar-Todo.bat",
        "Sincronizar-OpenCode.bat",
        "Abrir-OpenCode.bat",
        "Sincronizar-Hermes.bat",
        "Abrir-Hermes.bat",
        "Sincronizar-ClaudeDesktop.bat",
        "Abrir-ClaudeDesktop.bat",
        "Sincronizar-VSCode.bat",
        "Abrir-VSCode.bat",
        "Sincronizar-DeepSeekHarness.bat",
        "Abrir-DeepSeekHarness.bat",
        "sync_opencode_configs.mjs",
        "sync_hermes_configs.mjs",
        "sync_claude_configs.mjs",
        "patch_claude_proxy.mjs",
        "patch_proxy_stability.mjs",
        "patch_proxy_resilience.mjs",
        "sync_vscode_configs.mjs",
        "sync_deepseek_harness_configs.mjs",
        "sync_claudecode_configs.mjs",
        "sync_codex_configs.mjs",
        "sync_aider_configs.mjs",
        "selected_model.json",
        "package.json",
        "requirements.txt",
        "LICENSE",
        "CHANGELOG.md",
        "README.md"
    ]

    preserved_user_files = {
        "user_apps.json",
        "ui_prefs.json",
        "selected_model.json",
        "mcp_servers.json",
        "global_instructions.json",
    }

    for fname in files_to_copy:
        s_path = os.path.join(source_dir, fname)
        d_path = os.path.join(target_dir, fname)
        if fname in preserved_user_files and os.path.exists(d_path):
            continue
        if os.path.exists(s_path):
            shutil.copy2(s_path, d_path)

    # 4. Copiar directorios web y módulos (hub, ui WebView2, node_modules)
    print("Copiando runtime y módulos...")
    for dname in ["hub", "ui", "node_modules"]:
        s_dir = os.path.join(source_dir, dname)
        if os.path.exists(s_dir):
            d_dir = os.path.join(target_dir, dname)
            shutil.copytree(s_dir, d_dir, dirs_exist_ok=True)

    # 5. Configurar desinstalador
    uninstaller_bat = os.path.join(target_dir, "Desinstalar-CodeMie-AI-Hub.bat")
    with open(uninstaller_bat, "w", encoding="utf-8") as f:
        f.write("\r\n".join([
            "@echo off",
            "chcp 65001 >nul",
            "title Desinstalador de CodeMie AI Hub",
            "color 0C",
            "cls",
            'echo ======================================================================',
            'echo             🗑️ Desinstalador de CodeMie AI Hub',
            'echo ======================================================================',
            'echo.',
            'echo Eliminando accesos directos...',
            'del /f /q "%USERPROFILE%\\Desktop\\CodeMie AI Hub.lnk" 2>nul',
            'for /d %%D in ("%USERPROFILE%\\OneDrive*") do del /f /q "%%D\\Desktop\\CodeMie AI Hub.lnk" 2>nul',
            'rmdir /s /q "%APPDATA%\\Microsoft\\Windows\\Start Menu\\Programs\\CodeMie AI Hub" 2>nul',
            'del /f /q "%APPDATA%\\Microsoft\\Windows\\Start Menu\\Programs\\Startup\\CodeMie AI Hub.lnk" 2>nul',
            'del /f /q "%APPDATA%\\Microsoft\\Windows\\Start Menu\\Programs\\Startup\\Codemie Proxy (2).lnk" 2>nul',
            'echo Eliminando registro de Windows...',
            'reg delete "HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\CodeMieAIHub" /f 2>nul',
            'reg delete "HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Run" /v "CodeMie AI Hub" /f 2>nul',
            'echo Eliminando archivos del programa...',
            'cd /d "%TEMP%"',
            f'rmdir /s /q "{target_dir}" 2>nul',
            'echo.',
            'echo ✨ CodeMie AI Hub ha sido desinstalado correctamente.',
            'pause',
            'exit /b 0'
        ]) + "\r\n")

    # Registro en Windows
    try:
        import winreg
        key_path = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\CodeMieAIHub"
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key_path) as key:
            winreg.SetValueEx(key, "DisplayName", 0, winreg.REG_SZ, "CodeMie AI Hub")
            winreg.SetValueEx(key, "DisplayVersion", 0, winreg.REG_SZ, "10.0.5")
            winreg.SetValueEx(key, "Publisher", 0, winreg.REG_SZ, "CodeMie")
            winreg.SetValueEx(key, "InstallLocation", 0, winreg.REG_SZ, target_dir)
            icon_file = os.path.join(target_dir, "app_icon.ico")
            if os.path.exists(icon_file):
                winreg.SetValueEx(key, "DisplayIcon", 0, winreg.REG_SZ, icon_file)
            winreg.SetValueEx(key, "UninstallString", 0, winreg.REG_SZ, f'cmd.exe /c "{uninstaller_bat}"')
            winreg.SetValueEx(key, "NoModify", 0, winreg.REG_DWORD, 1)
            winreg.SetValueEx(key, "NoRepair", 0, winreg.REG_DWORD, 1)
        print("✓ Registrado en 'Aplicaciones Instaladas' de Windows")
    except Exception as e:
        print(f"Aviso registro: {e}")

    # 6. Crear accesos directos
    main_exe = os.path.join(target_dir, "CodeMie-AI-Hub.exe")
    icon_file = os.path.join(target_dir, "app_icon.ico")

    def create_shortcut(target, lnk_path, icon=None, desc="CodeMie AI Hub", arguments=""):
        try:
            import win32com.client
            shell = win32com.client.Dispatch("WScript.Shell")
            s = shell.CreateShortcut(lnk_path)
            s.TargetPath = target
            if arguments:
                s.Arguments = arguments
            s.WorkingDirectory = os.path.dirname(target)
            s.Description = desc
            if icon and os.path.exists(icon):
                s.IconLocation = f"{icon},0"
            s.Save()
            return True
        except Exception:
            pass
        try:
            wdir = os.path.dirname(target)
            icon_arg = f'$s.IconLocation = "{icon},0";' if (icon and os.path.exists(icon)) else ""
            args_arg = f'$s.Arguments = "{arguments}";' if arguments else ""
            ps_cmd = (
                f'$ws = New-Object -ComObject WScript.Shell; '
                f'$s = $ws.CreateShortcut("{lnk_path}"); '
                f'$s.TargetPath = "{target}"; '
                f'{args_arg} '
                f'$s.WorkingDirectory = "{wdir}"; '
                f'$s.Description = "{desc}"; '
                f'{icon_arg} '
                f'$s.Save()'
            )
            subprocess.run(["powershell", "-NoProfile", "-Command", ps_cmd], check=True)
            return True
        except Exception as e:
            print(f"Error creando acceso {lnk_path}: {e}")
            return False

    home_dir = os.environ.get("USERPROFILE", "")
    desktop_dirs = [os.path.join(home_dir, "Desktop")]
    desktop_dirs.extend(glob.glob(os.path.join(home_dir, "OneDrive*", "Desktop")))
    for d_dir in dict.fromkeys(desktop_dirs):
        if os.path.exists(d_dir):
            desk_lnk = os.path.join(d_dir, "CodeMie AI Hub.lnk")
            create_shortcut(main_exe, desk_lnk, icon_file, "CodeMie AI Hub v10.0.5 — Suite Multi-App")
            print(f"✓ Acceso directo creado en: {desk_lnk}")

    start_menu = os.path.join(
        os.environ.get("APPDATA", ""),
        "Microsoft", "Windows", "Start Menu", "Programs", "CodeMie AI Hub"
    )
    os.makedirs(start_menu, exist_ok=True)
    sm_lnk = os.path.join(start_menu, "CodeMie AI Hub.lnk")
    create_shortcut(main_exe, sm_lnk, icon_file, "CodeMie AI Hub v10.0.5")
    print(f"✓ Acceso directo creado en Menú Inicio: {sm_lnk}")

    # Limpiar accesos directos duplicados/heredados en Startup (se inicia solo vía HKCU Run)
    startup_dir = os.path.join(
        os.environ.get("APPDATA", ""),
        "Microsoft", "Windows", "Start Menu", "Programs", "Startup"
    )
    for leg in ("CodeMie AI Hub.lnk", "Codemie Proxy (2).lnk", "CodeMie AI Hub.vbs"):
        startup_lnk = os.path.join(startup_dir, leg)
        if os.path.exists(startup_lnk):
            try:
                os.remove(startup_lnk)
                print(f"✓ Acceso directo duplicado eliminado de Startup: {startup_lnk}")
            except Exception:
                pass

    # Registrar en HKCU Run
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
        print("✓ Clave de Registro de Inicio configurada en HKCU Run")
    except Exception as e:
        print(f"Aviso registro HKCU Run: {e}")

    print("\n✨ ¡Instalación v10.0.5 completada con éxito!")

if __name__ == "__main__":
    install()
