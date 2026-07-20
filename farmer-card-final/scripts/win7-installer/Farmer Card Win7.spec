# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['I:\\REACT-PROJECT\\farmer-card-final\\scripts\\win7-launcher.py'],
    pathex=[],
    binaries=[],
    datas=[('I:\\REACT-PROJECT\\farmer-card-final\\scripts\\win7-installer\\7za.exe', '.'), ('I:\\REACT-PROJECT\\farmer-card-final\\scripts\\win7-installer\\payload.7z', '.')],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='Farmer Card Win7',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
