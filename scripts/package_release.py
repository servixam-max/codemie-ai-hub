#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Prepara los artefactos distribuibles para GitHub Releases / Windows:
1) build/release_stage/payload.zip -> embebido en Instalador-CodeMie-AI-Hub.exe
2) dist/releases/CodeMie-AI-Hub-<tag>-Windows.zip -> paquete portátil con instalador 1-clic
"""

import argparse
import hashlib
import os
import shutil
import subprocess
import zipfile
from pathlib import Path

RUNTIME_FILES = [
    "app_icon.ico",
    "launcher_gui.py",
    "launcher_gui.pyw",
    "installer_gui.py",
    "install_to_system.py",
    "Launcher.vbs",
    "Launcher.bat",
    "Instalar.bat",
    "Reautenticar-SSO.bat",
    "Refrescar-SSO.bat",
    "Sincronizar-Todo.bat",
    "Sincronizar-OpenCode.bat",
    "Abrir-OpenCode.bat",
    "Sincronizar-Hermes.bat",
    "Abrir-Hermes.bat",
    "Sincronizar-DeepSeekHarness.bat",
    "Abrir-DeepSeekHarness.bat",
    "Sincronizar-ClaudeDesktop.bat",
    "Abrir-ClaudeDesktop.bat",
    "Sincronizar-VSCode.bat",
    "Abrir-VSCode.bat",
    "sync_opencode_configs.mjs",
    "sync_hermes_configs.mjs",
    "sync_deepseek_harness_configs.mjs",
    "sync_claude_configs.mjs",
    "sync_vscode_configs.mjs",
    "sync_claudecode_configs.mjs",
    "sync_codex_configs.mjs",
    "sync_aider_configs.mjs",
    "patch_claude_proxy.mjs",
    "patch_proxy_stability.mjs",
    "patch_proxy_resilience.mjs",
    "package.json",
    "package-lock.json",
    "requirements.txt",
    "INSTRUCCIONES.md",
    "QUICKSTART.md",
    "README.md",
]


def write_zip_from_dir(src_dir: Path, out_zip: Path, top_folder: str = "") -> None:
    out_zip.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for path in sorted(src_dir.rglob("*")):
            if path.is_file():
                rel = path.relative_to(src_dir)
                arcname = str(Path(top_folder) / rel) if top_folder else str(rel)
                zf.write(path, arcname)


def install_prod_node_modules(bundle_dir: Path, root_dir: Path) -> None:
    if (bundle_dir / "package.json").exists() and (bundle_dir / "package-lock.json").exists():
        npm_cmd = shutil.which("npm") or "npm"
        res = subprocess.run(
            f'"{npm_cmd}" ci --omit=dev --ignore-scripts --no-audit --no-fund',
            shell=True,
            cwd=str(bundle_dir),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if res.returncode == 0 and (bundle_dir / "node_modules").exists():
            print(f"[OK] Dependencias Node de produccion instaladas en staging ({bundle_dir / 'node_modules'}).")
            return
        print(f"[WARN] npm ci --omit=dev fallo ({res.returncode}), usando node_modules local...")
    src_nm = root_dir / "node_modules"
    if src_nm.exists():
        shutil.copytree(src_nm, bundle_dir / "node_modules", dirs_exist_ok=True)


def write_portable_ps_installer(out_path: Path, version: str) -> None:
    ps = f"""$ErrorActionPreference = 'Stop'
$src = $PSScriptRoot
$target = Join-Path $env:LOCALAPPDATA 'Programs\\CodeMie AI Hub'
Write-Host "Instalando CodeMie AI Hub {version} en $target..." -ForegroundColor Cyan
taskkill /F /IM CodeMie-AI-Hub.exe 2>$null | Out-Null
Start-Sleep -Milliseconds 400
New-Item -ItemType Directory -Path $target -Force | Out-Null
$preserve = @('user_apps.json', 'ui_prefs.json', 'selected_model.json', 'mcp_servers.json', 'global_instructions.json')
Get-ChildItem -Path $src -Force | Where-Object {{ $_.Name -notin @('Instalar-Windows.ps1') }} | ForEach-Object {{
    $dest = Join-Path $target $_.Name
    if ($_.PSIsContainer) {{
        if ($_.Name -eq '_internal' -and (Test-Path $dest)) {{ Remove-Item $dest -Recurse -Force -ErrorAction SilentlyContinue }}
        Copy-Item -Path $_.FullName -Destination $dest -Recurse -Force
    }} else {{
        if (($_.Name -in $preserve) -and (Test-Path $dest)) {{ return }}
        Copy-Item -Path $_.FullName -Destination $dest -Force
    }}
}}
$oldPub = Join-Path $target 'public'
if (Test-Path $oldPub) {{ Remove-Item $oldPub -Recurse -Force -ErrorAction SilentlyContinue }}
$exe = Join-Path $target 'CodeMie-AI-Hub.exe'
$ico = Join-Path $target 'app_icon.ico'
$ws = New-Object -ComObject WScript.Shell
$deskDirs = @("$env:USERPROFILE\\Desktop")
Get-ChildItem -Path $env:USERPROFILE -Directory -Filter 'OneDrive*' -ErrorAction SilentlyContinue | ForEach-Object {{
    $deskDirs += (Join-Path $_.FullName 'Desktop')
}}
foreach ($d in ($deskDirs | Select-Object -Unique)) {{
    if (Test-Path $d) {{
        $s = $ws.CreateShortcut((Join-Path $d 'CodeMie AI Hub.lnk'))
        $s.TargetPath = $exe
        $s.WorkingDirectory = $target
        $s.Description = 'CodeMie AI Hub {version}'
        if (Test-Path $ico) {{ $s.IconLocation = "$ico,0" }}
        $s.Save()
    }}
}}
$smDir = Join-Path $env:APPDATA 'Microsoft\\Windows\\Start Menu\\Programs\\CodeMie AI Hub'
New-Item -ItemType Directory -Path $smDir -Force | Out-Null
$sm = $ws.CreateShortcut((Join-Path $smDir 'CodeMie AI Hub.lnk'))
$sm.TargetPath = $exe; $sm.WorkingDirectory = $target
if (Test-Path $ico) {{ $sm.IconLocation = "$ico,0" }}
$sm.Save()
$stDir = Join-Path $env:APPDATA 'Microsoft\\Windows\\Start Menu\\Programs\\Startup'
foreach ($leg in @('CodeMie AI Hub.lnk', 'Codemie Proxy (2).lnk', 'CodeMie AI Hub.vbs')) {{
    $stLnk = Join-Path $stDir $leg
    if (Test-Path $stLnk) {{ Remove-Item $stLnk -Force -ErrorAction SilentlyContinue }}
}}
$reg = 'HKCU:\\Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\CodeMieAIHub'
New-Item -Path $reg -Force | Out-Null
Set-ItemProperty -Path $reg -Name 'DisplayName' -Value 'CodeMie AI Hub'
Set-ItemProperty -Path $reg -Name 'DisplayVersion' -Value '{version.lstrip("v")}'
Set-ItemProperty -Path $reg -Name 'Publisher' -Value 'CodeMie'
Set-ItemProperty -Path $reg -Name 'InstallLocation' -Value $target
if (Test-Path $ico) {{ Set-ItemProperty -Path $reg -Name 'DisplayIcon' -Value $ico }}
Set-ItemProperty -Path 'HKCU:\\Software\\Microsoft\\Windows\\CurrentVersion\\Run' -Name 'CodeMie AI Hub' -Value ('"' + $exe + '" --startup')
Write-Host "Instalacion completada. Abriendo CodeMie AI Hub..." -ForegroundColor Green
Start-Process -FilePath $exe -WorkingDirectory $target
"""
    out_path.write_text(ps, encoding="utf-8")


def write_sha256sums(release_dir: Path, tag: str) -> Path:
    """Genera SHA256SUMS.txt para todos los binarios de una tag en dist/releases."""
    lines = []
    files = sorted(
        [p for p in release_dir.iterdir() if p.is_file() and tag in p.name and p.suffix.lower() in (".exe", ".zip")],
        key=lambda x: x.name.lower(),
    )
    for fp in files:
        h = hashlib.sha256()
        with fp.open("rb") as f:
            for chunk in iter(lambda: f.read(1024 * 1024), b""):
                h.update(chunk)
        lines.append(f"{h.hexdigest().lower()}  {fp.name}")
    out_file = release_dir / "SHA256SUMS.txt"
    out_file.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
    print(f"[OK] SHA256SUMS.txt -> {out_file} ({len(lines)} archivo(s))")
    return out_file


def main() -> int:
    parser = argparse.ArgumentParser(description="Empaqueta payload.zip y el ZIP portátil de Release.")
    parser.add_argument("--version", default="v8.2.0", help="Etiqueta de versión (ej. v8.2.0)")
    parser.add_argument("--checksums-only", action="store_true", help="Solo genera dist/releases/SHA256SUMS.txt para la versión")
    args = parser.parse_args()

    tag = args.version if args.version.startswith("v") else f"v{args.version}"
    root_dir = Path(__file__).resolve().parent.parent
    release_dir = root_dir / "dist" / "releases"
    if args.checksums_only:
        release_dir.mkdir(parents=True, exist_ok=True)
        write_sha256sums(release_dir, tag)
        return 0

    compiled_dir = root_dir / "dist" / "CodeMie-AI-Hub"
    if not (compiled_dir / "CodeMie-AI-Hub.exe").exists():
        raise FileNotFoundError(f"No se encontró {compiled_dir / 'CodeMie-AI-Hub.exe'}. Ejecuta PyInstaller CodeMie-AI-Hub.spec primero.")

    stage_root = root_dir / "build" / "release_stage"
    bundle_dir = stage_root / "bundle"
    if stage_root.exists():
        shutil.rmtree(stage_root)
    bundle_dir.mkdir(parents=True, exist_ok=True)

    shutil.copytree(compiled_dir, bundle_dir, dirs_exist_ok=True)
    for dname in ("hub", "ui"):
        sd = root_dir / dname
        if sd.exists():
            shutil.copytree(sd, bundle_dir / dname, dirs_exist_ok=True)

    for fname in RUNTIME_FILES:
        sp = root_dir / fname
        if sp.exists():
            shutil.copy2(sp, bundle_dir / fname)

    install_prod_node_modules(bundle_dir, root_dir)
    write_portable_ps_installer(bundle_dir / "Instalar-Windows.ps1", tag)

    payload_zip = stage_root / "payload.zip"
    write_zip_from_dir(bundle_dir, payload_zip)
    print(f"[OK] payload.zip -> {payload_zip} ({payload_zip.stat().st_size / (1024*1024):.2f} MB)")

    portable_zip = release_dir / f"CodeMie-AI-Hub-{tag}-Windows.zip"
    write_zip_from_dir(bundle_dir, portable_zip, top_folder=f"CodeMie-AI-Hub-{tag}-Windows")
    print(f"[OK] Portable ZIP -> {portable_zip} ({portable_zip.stat().st_size / (1024*1024):.2f} MB)")
    write_sha256sums(release_dir, tag)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
