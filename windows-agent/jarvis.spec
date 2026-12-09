# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller: JARVIS Windows Agent -> dist/jarvis-windows.exe (onefile, sin consola)."""

a = Analysis(
    ["main.py"],
    pathex=[],
    binaries=[],
    datas=[("config.example.json", ".")],
    hiddenimports=[
        "pystray",
        "PIL._tkinter_finder",
        "speech_recognition",
        "edge_tts",
        "pygame",
        "pyautogui",
        "pycaw.pycaw",
        "comtypes",
        "psutil",
        "keyring",
        "cryptography.fernet",
        "websocket",
        "requests",
    ],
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
    name="jarvis-windows",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
