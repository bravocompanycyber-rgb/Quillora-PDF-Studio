"""Non-destructive health checks and safe local-environment recovery."""
from __future__ import annotations
import importlib
import platform
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path
from core.config import DATA_DIR, DATABASE_PATH, LOG_DIR, OUTPUT_DIR, TEMP_DIR
from core.database import initialize_database
from core.logger import get_logger

def run_diagnostics():
    checks = []
    supported = sys.version_info[:2] in ((3, 11), (3, 12)) and sys.maxsize > 2**32
    checks.append({"name": "Python runtime", "ok": supported,
                   "detail": f"{platform.python_version()} / {platform.architecture()[0]}", "optional": False})
    for module, label in (("fitz", "PyMuPDF"), ("PIL", "Pillow"),
                          ("PySide6", "Qt for Python"), ("qtawesome", "QtAwesome"),
                          ("pytesseract", "pytesseract")):
        try:
            loaded = importlib.import_module(module)
            checks.append({"name": label, "ok": True,
                           "detail": str(getattr(loaded, "__version__", "available")), "optional": False})
        except Exception as exc:
            checks.append({"name": label, "ok": False,
                           "detail": f"{type(exc).__name__}: {exc}", "optional": False})
    tesseract = shutil.which("tesseract")
    checks.append({"name": "Tesseract OCR", "ok": bool(tesseract),
                   "detail": tesseract or "Not installed; OCR is unavailable.",
                   "optional": True})
    for label, path in (("Application data", DATA_DIR), ("Logs", LOG_DIR),
                        ("Output folder", OUTPUT_DIR), ("Temporary files", TEMP_DIR)):
        try:
            path.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(prefix=".quillora-check-", dir=path, delete=True):
                pass
            checks.append({"name": label, "ok": True, "detail": str(path), "optional": False})
        except Exception as exc:
            checks.append({"name": label, "ok": False,
                           "detail": f"{path}: {type(exc).__name__}: {exc}", "optional": False})
    try:
        initialize_database()
        with sqlite3.connect(str(DATABASE_PATH), timeout=5) as connection:
            connection.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        checks.append({"name": "Local database", "ok": True, "detail": str(DATABASE_PATH), "optional": False})
    except Exception as exc:
        checks.append({"name": "Local database", "ok": False,
                       "detail": f"{type(exc).__name__}: {exc}", "optional": False})
    root = Path(__file__).resolve().parents[1]
    missing = [name for name in ("main.py", "requirements.txt", "start.bat", "assets/logo.ico")
               if not (root / name).is_file()]
    checks.append({"name": "Application files", "ok": not missing,
                   "detail": "All required files are present." if not missing else "Missing: " + ", ".join(missing),
                   "optional": False})
    failed = [item for item in checks if not item["ok"] and not item["optional"]]
    return {"healthy": not failed, "checks": checks, "failed_count": len(failed),
            "optional_warnings": sum(1 for item in checks if not item["ok"] and item["optional"])}

def repair_local_environment():
    repaired = []
    for path in (DATA_DIR, LOG_DIR, OUTPUT_DIR, TEMP_DIR):
        path.mkdir(parents=True, exist_ok=True)
        repaired.append(str(path))
    initialize_database()
    get_logger("quillora.diagnostics").info("Local environment self-repair completed.")
    return {"success": True, "repaired": repaired, "database": str(DATABASE_PATH),
            "message": "Application folders and database schema verified. Existing user files were preserved."}
