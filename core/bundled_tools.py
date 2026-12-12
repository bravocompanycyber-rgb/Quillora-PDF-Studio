"""Resolve native tools shipped inside the portable Windows distribution."""
from __future__ import annotations

import os
from pathlib import Path
import shutil

from core.config import ROOT_DIR


VENDOR_DIR = ROOT_DIR / "vendor"


def bundled_executable(*parts: str) -> str | None:
    candidate = VENDOR_DIR.joinpath(*parts)
    return str(candidate) if candidate.is_file() else None


def configure_bundled_tools() -> dict:
    """Put bundled tools on this process' PATH without changing system settings."""
    if not VENDOR_DIR.is_dir():
        return {"bundled": False, "tools": {}}

    tesseract = bundled_executable("tesseract", "tesseract.exe")
    ghostscript = bundled_executable("ghostscript", "bin", "gswin64c.exe")
    libreoffice = bundled_executable("libreoffice", "program", "soffice.exe")
    java = bundled_executable("java", "bin", "java.exe")
    verapdf = bundled_executable("verapdf", "bin", "verapdf.bat")

    directories = [
        VENDOR_DIR / "tesseract",
        VENDOR_DIR / "ghostscript" / "bin",
        VENDOR_DIR / "libreoffice" / "program",
        VENDOR_DIR / "libreoffice" / "URE" / "bin",
        VENDOR_DIR / "libreoffice" / "URE" / "lib",
        VENDOR_DIR / "java" / "bin",
        VENDOR_DIR / "java" / "bin" / "server",
        VENDOR_DIR / "verapdf" / "bin",
    ]
    existing = [str(path) for path in directories if path.is_dir()]
    current = os.environ.get("PATH", "")
    os.environ["PATH"] = os.pathsep.join(existing + ([current] if current else []))

    tessdata = VENDOR_DIR / "tesseract" / "tessdata"
    if tessdata.is_dir():
        os.environ["TESSDATA_PREFIX"] = str(tessdata)

    gs_root = VENDOR_DIR / "ghostscript"
    gs_paths = [
        gs_root / "lib",
        gs_root / "Resource" / "Init",
        gs_root / "Resource" / "Font",
        gs_root / "Resource" / "ColorSpace",
    ]
    os.environ["GS_LIB"] = os.pathsep.join(str(path) for path in gs_paths if path.is_dir())

    java_home = VENDOR_DIR / "java"
    if java_home.is_dir():
        os.environ["JAVA_HOME"] = str(java_home)

    if tesseract:
        try:
            import pytesseract
            pytesseract.pytesseract.tesseract_cmd = tesseract
        except Exception:
            pass

    return {
        "bundled": True,
        "tools": {
            "tesseract": tesseract,
            "ghostscript": ghostscript,
            "libreoffice": libreoffice,
            "java": java,
            "verapdf": verapdf,
        },
    }
