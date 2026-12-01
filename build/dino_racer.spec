# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller Spec cho DinoRacer Ultimate (Windows Desktop).
Loại trừ toàn bộ thư viện nặng không dùng ở runtime (sklearn, scipy, psycopg2, pandas, matplotlib...)
để bộ cài nhẹ tối đa (~25-35 MB sau khi nén nhạc OGG).
"""
from pathlib import Path

ROOT = Path(SPECPATH).parent

datas = [
    (str(ROOT / "assets"), "assets"),
    (str(ROOT / "config" / "neat_config.txt"), "config"),
]

excludes = [
    "sklearn",
    "scipy",
    "psycopg2",
    "pandas",
    "matplotlib",
    "django",
    "fastapi",
    "uvicorn",
    "twisted",
    "tkinter",
    "unittest",
    "pytest",
    "IPython",
    "jupyter",
]

a = Analysis(
    [str(ROOT / "main.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=datas,
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="DinoRacer",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    icon=str(ROOT / "assets" / "images" / "ui" / "app_icon.ico"),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="DinoRacer",
)
