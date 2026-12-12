# -*- mode: python ; coding: utf-8 -*-

from PyInstaller.utils.hooks import collect_all

pyside = collect_all("PySide6")
fitz_data = collect_all("fitz")
pytess = collect_all("pytesseract")

datas = (
    pyside[0] +
    fitz_data[0] +
    pytess[0] +
    [("assets", "assets")]
)

binaries = (
    pyside[1] +
    fitz_data[1] +
    pytess[1]
)

hiddenimports = (
    pyside[2] +
    fitz_data[2] +
    pytess[2]
)

a = Analysis(
    ["main.py"],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Quillora PDF Studio",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon="assets/logo.ico"
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="Quillora PDF Studio"
)