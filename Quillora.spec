# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_all

pyside = collect_all("PySide6")
fitz = collect_all("fitz")
tess = collect_all("pytesseract")
icons = collect_all("qtawesome")
markdown = collect_all("markdown")

datas = pyside[0] + fitz[0] + tess[0] + icons[0] + markdown[0] + [("assets", "assets"), ("docs", "docs")]
binaries = pyside[1] + fitz[1] + tess[1] + icons[1] + markdown[1]
hiddenimports = pyside[2] + fitz[2] + tess[2] + icons[2] + markdown[2]

a = Analysis(["main.py"], pathex=[], binaries=binaries, datas=datas,
             hiddenimports=hiddenimports, hookspath=[], hooksconfig={},
             runtime_hooks=[], excludes=[], noarchive=False)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True,
          name="Quillora PDF Studio", debug=False,
          bootloader_ignore_signals=False, strip=False, upx=False,
          console=False, icon="assets/logo.ico")
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False,
               name="Quillora PDF Studio")
