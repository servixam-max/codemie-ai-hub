# -*- mode: python ; coding: utf-8 -*-


import os

payload_zip = os.path.join('build', 'release_stage', 'payload.zip')
if not os.path.exists(payload_zip):
    raise FileNotFoundError(
        f'Missing {payload_zip}. Run scripts/package_release.py before building Instalador-CodeMie-AI-Hub.'
    )

a = Analysis(
    ['installer_gui.py'],
    pathex=[],
    binaries=[],
    datas=[(payload_zip, '.'), ('app_icon.ico', '.')],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='Instalador-CodeMie-AI-Hub',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    version='version_installer.txt',
    icon=['app_icon.ico'],
)
