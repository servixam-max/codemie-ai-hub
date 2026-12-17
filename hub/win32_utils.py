#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Utilidades nativas Win32, HTTP sin proxy de sistema y procesos sin consolas."""

import os
import re
import sys
import json
import time
import subprocess
import urllib.request
import urllib.error
from datetime import datetime, timezone

from hub import HUB_USER_AGENT

if sys.platform == "win32":
    try:
        import ctypes
        hwnd_console = ctypes.windll.kernel32.GetConsoleWindow()
        if hwnd_console:
            ctypes.windll.user32.ShowWindow(hwnd_console, 0)
    except Exception:
        pass

CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0
NO_PROXY_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
_PATH_REFRESHED = False
_SINGLE_INSTANCE_MUTEX = None
_WAKE_EVENT_HANDLE = None
WAKE_EVENT_NAME = "Local\\CodeMieAIHub_WakeEvent_v7"


def silent_subproc_kwargs():
    """Devuelve kwargs para ocultar completamente consolas CMD/PowerShell en Windows."""
    if sys.platform != "win32":
        return {}
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = 0
    return {
        "creationflags": CREATE_NO_WINDOW,
        "startupinfo": si,
    }


def refresh_windows_path(force=False):
    """Refresca PATH desde el Registro de Windows y garantiza Node.js y npm global."""
    global _PATH_REFRESHED
    if sys.platform != "win32":
        return os.environ.get("PATH", "")
    if _PATH_REFRESHED and not force:
        return os.environ.get("PATH", "")

    parts = [
        r"C:\Program Files\nodejs",
        os.path.join(os.environ.get("APPDATA", ""), "npm"),
        os.path.join(os.path.expanduser("~"), ".local", "bin"),
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "hermes", "bin"),
    ]
    try:
        import winreg
        for root_key, sub_key in [
            (winreg.HKEY_CURRENT_USER, r"Environment"),
            (winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"),
        ]:
            try:
                with winreg.OpenKey(root_key, sub_key, 0, winreg.KEY_READ) as k:
                    val, _ = winreg.QueryValueEx(k, "Path")
                    if val:
                        parts.extend(os.path.expandvars(val).split(";"))
            except Exception:
                pass
    except Exception:
        pass

    parts.extend(os.environ.get("PATH", "").split(";"))

    seen = set()
    cleaned = []
    for p in parts:
        p = p.strip()
        if not p:
            continue
        norm = p.rstrip("\\/").lower()
        if norm and norm not in seen:
            seen.add(norm)
            cleaned.append(p)

    new_path = ";".join(cleaned)
    os.environ["PATH"] = new_path
    _PATH_REFRESHED = True
    return new_path


refresh_windows_path()


def http_get_json(url, headers=None, timeout=4.0, bypass_proxy=True):
    """Realiza HTTP GET JSON con User-Agent explícito y bypass opcional de proxy."""
    hdrs = {
        "User-Agent": HUB_USER_AGENT,
        "Accept": "application/json",
    }
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, headers=hdrs)
    opener = NO_PROXY_OPENER if bypass_proxy else urllib.request.build_opener()
    t0 = time.perf_counter()
    with opener.open(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8", errors="replace")
        ms = int((time.perf_counter() - t0) * 1000)
        data = json.loads(raw) if raw.strip() else {}
        return resp.status, data, ms


def http_get_text(url, headers=None, timeout=5.0, bypass_proxy=False):
    """Realiza HTTP GET texto plano (ej. feeds YAML) con User-Agent explícito."""
    hdrs = {
        "User-Agent": HUB_USER_AGENT,
        "Accept": "text/plain, text/yaml, */*",
    }
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, headers=hdrs)
    opener = NO_PROXY_OPENER if bypass_proxy else urllib.request.build_opener()
    t0 = time.perf_counter()
    with opener.open(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8", errors="replace")
        ms = int((time.perf_counter() - t0) * 1000)
        return resp.status, raw, ms


def http_post_json(url, payload, headers=None, timeout=30.0, bypass_proxy=True):
    """Realiza HTTP POST JSON con User-Agent explícito y bypass opcional de proxy."""
    hdrs = {
        "User-Agent": HUB_USER_AGENT,
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    if headers:
        hdrs.update(headers)
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers=hdrs, method="POST")
    opener = NO_PROXY_OPENER if bypass_proxy else urllib.request.build_opener()
    t0 = time.perf_counter()
    with opener.open(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8", errors="replace")
        ms = int((time.perf_counter() - t0) * 1000)
        data = json.loads(raw) if raw.strip() else {}
        return resp.status, data, ms


def download_file(url, dest_path, progress_cb=None, timeout=90.0):
    """Descarga un binario remoto con User-Agent y reporte de progreso."""
    req = urllib.request.Request(url, headers={"User-Agent": HUB_USER_AGENT})
    os.makedirs(os.path.dirname(dest_path), exist_ok=True)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        total = int(resp.headers.get("Content-Length") or 0)
        done = 0
        with open(dest_path, "wb") as out:
            while True:
                chunk = resp.read(65536)
                if not chunk:
                    break
                out.write(chunk)
                done += len(chunk)
                if progress_cb and total > 0:
                    progress_cb(min(100, int(done * 100 / total)), done, total)
    if not os.path.exists(dest_path) or os.path.getsize(dest_path) == 0:
        raise RuntimeError("Archivo descargado vacío.")
    return dest_path


def format_uptime(iso_started_at):
    """Formatea un timestamp ISO UTC de inicio a duración compacta legible."""
    if not iso_started_at:
        return ""
    try:
        s = str(iso_started_at).strip()
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        secs = max(0, int((datetime.now(timezone.utc) - dt).total_seconds()))
        days, rem = divmod(secs, 86400)
        hours, rem = divmod(rem, 3600)
        mins, _ = divmod(rem, 60)
        if days > 0:
            return f"{days}d {hours}h"
        if hours > 0:
            return f"{hours}h {mins}m"
        return f"{max(1, mins)}m"
    except Exception:
        return ""


def parse_ver_tuple(v):
    nums = [int(x) for x in re.findall(r"\d+", str(v or ""))[:4]]
    while len(nums) < 4:
        nums.append(0)
    return tuple(nums)


def semver_sort_key(v):
    """Devuelve tupla ordenable (nums, is_stable, stage_rank, pre_nums) para comparar semver y prereleases."""
    s = str(v or "").strip()
    if s.lower().startswith("v") and len(s) > 1 and s[1].isdigit():
        s = s[1:]
    core = s.split()[0].split("/")[0].strip() if s else ""
    if not core or not re.search(r"\d", core):
        return ((0, 0, 0, 0), -1, -1, (0, 0, 0, 0))
    base, _, pre = core.partition("-")
    if not re.search(r"\d", base):
        return ((0, 0, 0, 0), -1, -1, (0, 0, 0, 0))
    base_tuple = parse_ver_tuple(base)
    if not pre:
        return (base_tuple, 1, 99, (0, 0, 0, 0))
    pre_low = pre.lower()
    if "dev" in pre_low:
        stage = 0
    elif re.search(r"(?:^|[._-])(alpha|a)(?=$|[._-]|\d)", pre_low):
        stage = 1
    elif re.search(r"(?:^|[._-])(beta|b)(?=$|[._-]|\d)", pre_low):
        stage = 2
    elif re.search(r"(?:^|[._-])rc(?=$|[._-]|\d)", pre_low):
        stage = 3
    else:
        stage = 4
    return (base_tuple, 0, stage, parse_ver_tuple(pre))


def pick_higher_version(*candidates):
    """Elige la versión semántica válida más alta entre candidatos (descarta '0.0.0' y strings sin X.Y)."""
    best = ""
    best_key = None
    for cand in candidates:
        s = str(cand or "").strip()
        if not s or not re.search(r"\d+\.\d+", s):
            continue
        clean = s[1:] if s.lower().startswith("v") and len(s) > 1 and s[1].isdigit() else s
        base = clean.split()[0].split("/")[0].partition("-")[0]
        if parse_ver_tuple(base) == (0, 0, 0, 0):
            continue
        key = semver_sort_key(clean)
        if best_key is None or key > best_key:
            best_key = key
            best = clean
    return best


def get_pe_file_version(exe_path):
    """Lee ProductVersion/FileVersion (StringFileInfo con fallback VS_FIXEDFILEINFO) vía Win32 API."""
    if sys.platform != "win32" or not exe_path or not os.path.exists(exe_path):
        return ""
    try:
        import ctypes
        from ctypes import wintypes
        ver = ctypes.windll.version
        size = ver.GetFileVersionInfoSizeW(exe_path, None)
        if not size:
            return ""
        buf = ctypes.create_string_buffer(size)
        if not ver.GetFileVersionInfoW(exe_path, 0, size, buf):
            return ""

        # 1. Preferir StringFileInfo para conservar sufijos semver (-rc.1, -beta) cuando existan
        try:
            trans_ptr = ctypes.c_void_p()
            trans_len = wintypes.UINT()
            pairs = []
            if ver.VerQueryValueW(buf, "\\VarFileInfo\\Translation", ctypes.byref(trans_ptr), ctypes.byref(trans_len)) and trans_len.value >= 4:
                cnt = trans_len.value // 4
                arr = ctypes.cast(trans_ptr, ctypes.POINTER(wintypes.WORD))
                for i in range(cnt):
                    pairs.append((arr[i * 2], arr[i * 2 + 1]))
            pairs.append((0x0409, 0x04B0))
            ver_re = re.compile(r"^v?(\d+\.\d+(?:\.\d+)?(?:-[A-Za-z0-9._-]+)?)$")
            for lang_id, cp in pairs:
                for key_name in ("FileVersion", "ProductVersion"):
                    sub = f"\\StringFileInfo\\{lang_id:04x}{cp:04x}\\{key_name}"
                    sp_ptr = ctypes.c_void_p()
                    sp_len = wintypes.UINT()
                    if ver.VerQueryValueW(buf, sub, ctypes.byref(sp_ptr), ctypes.byref(sp_len)) and sp_ptr.value and sp_len.value > 1:
                        raw = ctypes.wstring_at(sp_ptr.value).strip()
                        raw_clean = raw.split()[0].split(",")[0].strip()
                        m = ver_re.match(raw_clean)
                        if m and not m.group(1).startswith("0.0.0"):
                            cand = m.group(1)
                            # Normalizar 4 segmentos tipo 2.5.1.0 -> 2.5.1 si acaba en .0
                            if re.match(r"^\d+\.\d+\.\d+\.0$", cand):
                                cand = cand[:-2]
                            return cand
        except Exception:
            pass

        # 2. Fallback numérico VS_FIXEDFILEINFO
        p_val = ctypes.c_void_p()
        l_val = wintypes.UINT()
        if not ver.VerQueryValueW(buf, "\\", ctypes.byref(p_val), ctypes.byref(l_val)):
            return ""

        class VS_FIXEDFILEINFO(ctypes.Structure):
            _fields_ = [
                ("dwSignature", wintypes.DWORD),
                ("dwStrucVersion", wintypes.DWORD),
                ("dwFileVersionMS", wintypes.DWORD),
                ("dwFileVersionLS", wintypes.DWORD),
                ("dwProductVersionMS", wintypes.DWORD),
                ("dwProductVersionLS", wintypes.DWORD),
                ("dwFileFlagsMask", wintypes.DWORD),
                ("dwFileFlags", wintypes.DWORD),
                ("dwFileOS", wintypes.DWORD),
                ("dwFileType", wintypes.DWORD),
                ("dwFileSubtype", wintypes.DWORD),
                ("dwFileDateMS", wintypes.DWORD),
                ("dwFileDateLS", wintypes.DWORD),
            ]

        info = ctypes.cast(p_val, ctypes.POINTER(VS_FIXEDFILEINFO)).contents
        ms = info.dwProductVersionMS or info.dwFileVersionMS
        ls = info.dwProductVersionLS or info.dwFileVersionLS
        major = (ms >> 16) & 0xFFFF
        minor = ms & 0xFFFF
        build = (ls >> 16) & 0xFFFF
        if major == 0 and minor == 0 and build == 0:
            return ""
        return f"{major}.{minor}.{build}"
    except Exception:
        return ""


def get_running_processes():
    """Devuelve un set en minúsculas con los .exe activos vía Win32 Toolhelp32 (0 subprocesos)."""
    if sys.platform != "win32":
        return set()
    try:
        import ctypes
        from ctypes import wintypes

        TH32CS_SNAPPROCESS = 0x00000002
        INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value

        class PROCESSENTRY32W(ctypes.Structure):
            _fields_ = [
                ("dwSize", wintypes.DWORD),
                ("cntUsage", wintypes.DWORD),
                ("th32ProcessID", wintypes.DWORD),
                ("th32DefaultHeapID", ctypes.c_size_t),
                ("th32ModuleID", wintypes.DWORD),
                ("cntThreads", wintypes.DWORD),
                ("th32ParentProcessID", wintypes.DWORD),
                ("pcPriClassBase", wintypes.LONG),
                ("dwFlags", wintypes.DWORD),
                ("szExeFile", wintypes.WCHAR * 260),
            ]

        kernel32 = ctypes.windll.kernel32
        kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
        kernel32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
        kernel32.Process32FirstW.restype = wintypes.BOOL
        kernel32.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
        kernel32.Process32NextW.restype = wintypes.BOOL
        kernel32.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]

        snap = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
        if not snap or snap == INVALID_HANDLE_VALUE:
            return set()
        procs = set()
        try:
            pe = PROCESSENTRY32W()
            pe.dwSize = ctypes.sizeof(PROCESSENTRY32W)
            ok = kernel32.Process32FirstW(snap, ctypes.byref(pe))
            while ok:
                exe = str(pe.szExeFile or "").strip().lower()
                if exe:
                    procs.add(exe)
                ok = kernel32.Process32NextW(snap, ctypes.byref(pe))
        finally:
            kernel32.CloseHandle(snap)
        return procs
    except Exception:
        return set()


def ensure_single_instance(
    window_title="CodeMie AI Hub",
    startup_mode=False,
    mutex_name="Local\\CodeMieAIHub_SingleInstance_v5",
    wake_event_name=WAKE_EVENT_NAME,
):
    """Garantiza instancia única en Windows; despierta por evento si es apertura manual o sale en silencio si es --startup."""
    global _SINGLE_INSTANCE_MUTEX, _WAKE_EVENT_HANDLE
    if sys.platform != "win32":
        return True
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        user32 = ctypes.windll.user32
        _SINGLE_INSTANCE_MUTEX = kernel32.CreateMutexW(None, False, mutex_name)
        if kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
            if not startup_mode:
                ev = kernel32.OpenEventW(0x0002, False, wake_event_name)  # EVENT_MODIFY_STATE
                if ev:
                    kernel32.SetEvent(ev)
                    kernel32.CloseHandle(ev)
                else:
                    hwnd = user32.FindWindowW(None, window_title)
                    if hwnd:
                        user32.ShowWindow(hwnd, 9)  # SW_RESTORE
                        user32.SetForegroundWindow(hwnd)
            return False
        _WAKE_EVENT_HANDLE = kernel32.CreateEventW(None, False, False, wake_event_name)
    except Exception:
        pass
    return True


class SingleInstanceWakeListener:
    """Escucha el evento Win32 de despertar cuando el usuario abre un segundo acceso directo (0% CPU)."""

    def __init__(self, callback, event_handle=None):
        self.callback = callback
        self._event_handle = event_handle
        self._thread = None
        self._stop_requested = False

    def start(self):
        if sys.platform != "win32":
            return False
        handle = self._event_handle if self._event_handle is not None else _WAKE_EVENT_HANDLE
        if not handle:
            return False

        import ctypes
        import threading

        def _loop():
            kernel32 = ctypes.windll.kernel32
            while not self._stop_requested:
                res = kernel32.WaitForSingleObject(handle, 500)
                if res == 0 and not self._stop_requested:  # WAIT_OBJECT_0
                    try:
                        self.callback()
                    except Exception:
                        pass

        self._thread = threading.Thread(target=_loop, daemon=True)
        self._thread.start()
        return True

    def stop(self):
        self._stop_requested = True
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1.0)


def cleanup_duplicate_startup_entries():
    """Elimina accesos heredados en carpeta Startup y claves Run duplicadas del Hub."""
    cleaned = []
    if sys.platform != "win32":
        return cleaned
    startup_dir = os.path.join(
        os.environ.get("APPDATA", ""),
        "Microsoft", "Windows", "Start Menu", "Programs", "Startup",
    )
    for fname in ("CodeMie AI Hub.lnk", "Codemie Proxy (2).lnk", "CodeMie AI Hub.vbs"):
        p = os.path.join(startup_dir, fname)
        if os.path.exists(p):
            try:
                os.remove(p)
                cleaned.append(f"Startup\\{fname}")
            except Exception:
                pass
    try:
        import winreg
        run_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
        to_delete = []
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, run_path, 0, winreg.KEY_READ) as key:
            idx = 0
            while True:
                try:
                    name, val, _ = winreg.EnumValue(key, idx)
                    idx += 1
                    low = str(val or "").lower()
                    if name != "CodeMie AI Hub" and ("codemie-ai-hub.exe" in low or ("codemie" in low and "launcher.vbs" in low)):
                        to_delete.append(name)
                except OSError:
                    break
        if to_delete:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, run_path, 0, winreg.KEY_SET_VALUE) as key:
                for name in to_delete:
                    try:
                        winreg.DeleteValue(key, name)
                        cleaned.append(f"HKCU\\Run\\{name}")
                    except Exception:
                        pass
    except Exception:
        pass
    return cleaned


class GlobalHotkeyListener:
    """Escucha un atajo global de Windows vía Win32 RegisterHotKey (0% CPU, 0 subprocesos)."""

    HOTKEY_PRESETS = {
        "ctrl+alt+m": (0x0002 | 0x0001, 0x4D),   # Ctrl+Alt+M
        "ctrl+alt+h": (0x0002 | 0x0001, 0x48),   # Ctrl+Alt+H
        "ctrl+shift+m": (0x0002 | 0x0004, 0x4D), # Ctrl+Shift+M
        "ctrl+alt+c": (0x0002 | 0x0001, 0x43),   # Ctrl+Alt+C
    }

    def __init__(self, hotkey_str, callback):
        self.hotkey_str = str(hotkey_str or "").strip().lower()
        self.callback = callback
        self._thread = None
        self._thread_id = 0
        self._active = False
        self._stop_requested = False

    def start(self):
        if sys.platform != "win32" or self.hotkey_str not in self.HOTKEY_PRESETS:
            self._active = False
            return False

        import ctypes
        import threading
        from ctypes import wintypes

        mods, vk = self.HOTKEY_PRESETS[self.hotkey_str]
        ready_evt = threading.Event()
        reg_ok = {"val": False}

        def _loop():
            user32 = ctypes.windll.user32
            kernel32 = ctypes.windll.kernel32
            self._thread_id = kernel32.GetCurrentThreadId()
            HOTKEY_ID = 0x5A01
            MOD_NOREPEAT = 0x4000
            WM_HOTKEY = 0x0312

            ok = bool(user32.RegisterHotKey(None, HOTKEY_ID, mods | MOD_NOREPEAT, vk))
            reg_ok["val"] = ok
            self._active = ok
            ready_evt.set()
            if not ok:
                return

            msg = wintypes.MSG()
            last_fire = 0.0
            try:
                while not self._stop_requested:
                    ret = user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
                    if ret <= 0:
                        break
                    if msg.message == WM_HOTKEY and msg.wParam == HOTKEY_ID:
                        now = time.monotonic()
                        if (now - last_fire) < 0.28:
                            continue
                        last_fire = now

                        def _fire():
                            try:
                                self.callback()
                            except Exception:
                                pass

                        threading.Thread(target=_fire, daemon=True).start()
            finally:
                try:
                    user32.UnregisterHotKey(None, HOTKEY_ID)
                except Exception:
                    pass
                self._active = False

        self._thread = threading.Thread(target=_loop, daemon=True)
        self._thread.start()
        ready_evt.wait(timeout=1.5)
        return reg_ok["val"]

    def stop(self):
        self._stop_requested = True
        if sys.platform == "win32" and self._thread_id:
            try:
                import ctypes
                ctypes.windll.user32.PostThreadMessageW(self._thread_id, 0x0012, 0, 0)
            except Exception:
                pass
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1.0)
        self._active = False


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
            "http://127.0.0.1:4001/v1/chat/completions",
            payload,
            headers={"Authorization": "Bearer codemie-proxy"},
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


def get_window_rect_and_scale(hwnd):
    """Devuelve rectángulo físico de ventana y factor DPI vía Win32 API (0 subprocesos)."""
    if sys.platform != "win32" or not hwnd:
        return {"x": 100, "y": 80, "w": 1300, "h": 860, "scale": 1.0}
    try:
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.windll.user32
        rect = wintypes.RECT()
        if not user32.GetWindowRect(wintypes.HWND(hwnd), ctypes.byref(rect)):
            return {"x": 100, "y": 80, "w": 1300, "h": 860, "scale": 1.0}
        try:
            dpi = user32.GetDpiForWindow(wintypes.HWND(hwnd))
            scale = (dpi / 96.0) if dpi else 1.0
        except Exception:
            scale = 1.0
        return {
            "x": int(rect.left),
            "y": int(rect.top),
            "w": int(rect.right - rect.left),
            "h": int(rect.bottom - rect.top),
            "scale": float(scale),
        }
    except Exception:
        return {"x": 100, "y": 80, "w": 1300, "h": 860, "scale": 1.0}


def get_monitor_work_area(hwnd):
    """Devuelve (x, y, w, h) del área útil del monitor actual sin tapar la barra de tareas."""
    if sys.platform != "win32" or not hwnd:
        return (0, 0, 1280, 800)
    try:
        import ctypes
        from ctypes import wintypes

        class MONITORINFO(ctypes.Structure):
            _fields_ = [
                ("cbSize", wintypes.DWORD),
                ("rcMonitor", wintypes.RECT),
                ("rcWork", wintypes.RECT),
                ("dwFlags", wintypes.DWORD),
            ]

        user32 = ctypes.windll.user32
        hmon = user32.MonitorFromWindow(wintypes.HWND(hwnd), 2)  # MONITOR_DEFAULTTONEAREST
        if not hmon:
            return (0, 0, 1280, 800)
        mi = MONITORINFO()
        mi.cbSize = ctypes.sizeof(MONITORINFO)
        if not user32.GetMonitorInfoW(hmon, ctypes.byref(mi)):
            return (0, 0, 1280, 800)
        w = mi.rcWork.right - mi.rcWork.left
        h = mi.rcWork.bottom - mi.rcWork.top
        return (int(mi.rcWork.left), int(mi.rcWork.top), int(w), int(h))
    except Exception:
        return (0, 0, 1280, 800)


def set_window_rect_phys(hwnd, x, y, w, h):
    """Posiciona y redimensiona la ventana en píxeles físicos sin activar el marco estándar."""
    if sys.platform != "win32" or not hwnd:
        return False
    try:
        import ctypes
        from ctypes import wintypes
        return bool(ctypes.windll.user32.SetWindowPos(
            wintypes.HWND(hwnd),
            None,
            int(x),
            int(y),
            int(w),
            int(h),
            0x0044,  # SWP_NOZORDER | SWP_SHOWWINDOW
        ))
    except Exception:
        return False


def set_dwm_corner_preference(hwnd, rounded=True):
    """Aplica esquinas redondeadas nativas en Windows 11 (2=DWMWCP_ROUND, 1=DWMWCP_DONOTROUND)."""
    if sys.platform != "win32" or not hwnd:
        return False
    try:
        import ctypes
        val = ctypes.c_int(2 if rounded else 1)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(val), ctypes.sizeof(val))
        return True
    except Exception:
        return False


def set_dwm_backdrop(hwnd, mode="mica"):
    """Aplica material nativo Win11 22H2+ (DWMWA_SYSTEMBACKDROP_TYPE=38: 2=Mica, 4=Tabbed, 1=None)."""
    if sys.platform != "win32" or not hwnd:
        return False
    try:
        import ctypes
        code = {"none": 1, "mica": 2, "acrylic": 3, "tabbed": 4}.get(str(mode or "").lower(), 2)
        val = ctypes.c_int(code)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 38, ctypes.byref(val), ctypes.sizeof(val))
        return True
    except Exception:
        return False


def set_window_topmost(hwnd, topmost=True):
    """Activa o desactiva Always-On-Top sin robar foco al calcular la Quick Bar."""
    if sys.platform != "win32" or not hwnd:
        return False
    try:
        import ctypes
        from ctypes import wintypes
        insert_after = wintypes.HWND(-1 if topmost else -2)
        return bool(ctypes.windll.user32.SetWindowPos(
            wintypes.HWND(hwnd),
            insert_after,
            0, 0, 0, 0,
            0x0003 | 0x0010,  # SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE
        ))
    except Exception:
        return False
