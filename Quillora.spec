# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path
from PyInstaller.utils.hooks import collect_all

pyside = collect_all("PySide6")
fitz = collect_all("fitz")
tess = collect_all("pytesseract")
icons = collect_all("qtawesome")
markdown = collect_all("markdown")
pyhanko = collect_all("pyhanko")
certvalidator = collect_all("pyhanko_certvalidator")
docx = collect_all("docx")
fonttools = collect_all("fontTools")
try:
    extended_standards = collect_all("pdftopdfa")
except Exception:
    # Optional: source/portable builds without the Python 3.12+ extra remain usable.
    extended_standards = ([], [], [])

vendor_data = [(str(Path("vendor")), "vendor")] if Path("vendor").is_dir() else []
datas = pyside[0] + fitz[0] + tess[0] + icons[0] + markdown[0] + pyhanko[0] + certvalidator[0] + docx[0] + fonttools[0] + extended_standards[0] + [("assets", "assets"), ("docs", "docs")] + vendor_data
binaries = pyside[1] + fitz[1] + tess[1] + icons[1] + markdown[1] + pyhanko[1] + certvalidator[1] + docx[1] + fonttools[1] + extended_standards[1]
hiddenimports = pyside[2] + fitz[2] + tess[2] + icons[2] + markdown[2] + pyhanko[2] + certvalidator[2] + docx[2] + fonttools[2] + extended_standards[2]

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
