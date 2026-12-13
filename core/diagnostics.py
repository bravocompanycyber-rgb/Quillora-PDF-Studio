"""Local diagnostics and bounded self-repair for the packaged application."""
from __future__ import annotations

import importlib
import platform
import shutil
import sys
import tempfile
from pathlib import Path

from core.config import DATA_DIR, DATABASE_PATH, LOG_DIR, OUTPUT_DIR, TEMP_DIR
from core.database import initialize_database
from core.logger import get_logger, purge_legacy_logs
from core.bundled_tools import bundled_executable, bundled_verapdf_cli, bundled_fynepdf_cli, configure_bundled_tools, smoke_test_bundled_tools


def _application_root() -> Path:
    """Return the source root or PyInstaller's bundled resource directory."""
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    return Path(__file__).resolve().parents[1]


def _required_application_files() -> tuple[str, ...]:
    # Source-only setup scripts and requirements are intentionally not bundled.
    if getattr(sys, "frozen", False):
        return (
            "assets/logo.ico", "docs/FAQ.md",
            "vendor/tesseract/tesseract.exe",
            "vendor/ghostscript/bin/gswin64c.exe", "vendor/ghostscript/iccprofiles/default_rgb.icc",
            "vendor/libreoffice/program/soffice.exe",
            "vendor/java/bin/java.exe", "vendor/fynepdf-pdfa/fynepdf-pdfa.exe",
        )
    return ("main.py", "requirements.txt", "start.bat", "assets/logo.ico")


def cleanup_application_temp() -> dict:
    """Remove only Quillora-owned temporary entries; never follow symlinks."""
    if TEMP_DIR.is_symlink():
        return {"removed": 0, "failures": ["Refusing to clean a symbolic-link temporary directory."]}
    TEMP_DIR.mkdir(parents=True, exist_ok=True)
    removed = 0
    failures = []
    for item in TEMP_DIR.iterdir():
        try:
            if item.is_symlink() or item.is_file():
                item.unlink()
            elif item.is_dir():
                shutil.rmtree(item)
            else:
                continue
            removed += 1
        except OSError as exc:
            failures.append(f"{item.name}: {type(exc).__name__}")
    return {"removed": removed, "failures": failures}


def run_diagnostics():
    checks = []
    supported = sys.version_info[:2] in ((3, 11), (3, 12)) and sys.maxsize > 2**32
    checks.append({
        "name": "Embedded application runtime" if getattr(sys, "frozen", False) else "Python runtime",
        "ok": supported,
        "detail": f"{platform.python_version()} / {platform.architecture()[0]}",
        "optional": False,
    })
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
    frozen = bool(getattr(sys, "frozen", False))
    native_tools = (
        ("Tesseract OCR", bundled_executable("tesseract", "tesseract.exe") or shutil.which("tesseract")),
        ("Ghostscript PDF/A", bundled_executable("ghostscript", "bin", "gswin64c.exe") or shutil.which("gswin64c")),
        ("LibreOffice conversion", bundled_executable("libreoffice", "program", "soffice.exe") or shutil.which("soffice")),
        ("veraPDF conformance", bundled_verapdf_cli() or shutil.which("verapdf.bat") or shutil.which("verapdf")),
        ("Java runtime for veraPDF", bundled_executable("java", "bin", "java.exe") or shutil.which("java")),
        ("FynePDF PDF/A converter", bundled_fynepdf_cli()),
    )
    for label, executable in native_tools:
        checks.append({
            "name": label,
            "ok": bool(executable),
            "detail": executable or "Required native tool is not available.",
            "optional": not frozen,
        })

    if frozen:
        configure_bundled_tools()
        for item in smoke_test_bundled_tools():
            checks.append({**item, "optional": False})
    for label, path in (("Application data", DATA_DIR),
                        ("Output folder", OUTPUT_DIR), ("Temporary files", TEMP_DIR)):
        try:
            path.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(prefix=".quillora-check-", dir=path, delete=True):
                pass
            checks.append({"name": label, "ok": True, "detail": str(path), "optional": False})
        except Exception as exc:
            checks.append({"name": label, "ok": False,
                           "detail": f"{type(exc).__name__}: {exc}", "optional": False})
    log_purge = purge_legacy_logs()
    checks.append({
        "name": "Persistent application logs",
        "ok": not log_purge["failures"] and not (LOG_DIR.exists() and any(LOG_DIR.glob("*.log*"))),
        "detail": "Legacy Quillora logs are absent; new log files are disabled.",
        "optional": False,
    })
    try:
        initialize_database()
        if DATABASE_PATH.exists():
            raise RuntimeError("A persistent document database is still present.")
        checks.append({"name": "Privacy-safe local storage", "ok": True,
                       "detail": "No persistent document-history database is used.", "optional": False})
    except Exception as exc:
        checks.append({"name": "Privacy-safe local storage", "ok": False,
                       "detail": f"{type(exc).__name__}: {exc}", "optional": False})
    root = _application_root()
    missing = [name for name in _required_application_files() if not (root / name).is_file()]
    checks.append({"name": "Application files", "ok": not missing,
                   "detail": "Required files are present." if not missing else "Missing: " + ", ".join(missing),
                   "optional": False})
    failed = [item for item in checks if not item["ok"] and not item["optional"]]
    return {"healthy": not failed, "checks": checks, "failed_count": len(failed),
            "optional_warnings": sum(1 for item in checks if not item["ok"] and item["optional"])}


def repair_local_environment():
    repaired = []
    for path in (DATA_DIR, OUTPUT_DIR, TEMP_DIR):
        path.mkdir(parents=True, exist_ok=True)
        repaired.append(str(path))
    cleanup = cleanup_application_temp()
    initialize_database()
    log_purge = purge_legacy_logs()
    tool_setup = configure_bundled_tools()
    diagnostics = run_diagnostics()
    get_logger("quillora.diagnostics").info("Local environment self-repair completed.")
    return {
        "success": not cleanup["failures"] and not log_purge["failures"] and diagnostics["healthy"],
        "repaired": repaired,
        "temporary_items_removed": cleanup["removed"],
        "cleanup_failures": cleanup["failures"],
        "legacy_logs_removed": log_purge["removed"],
        "log_cleanup_failures": log_purge["failures"],
        "bundled_tools": tool_setup,
        "diagnostics": diagnostics,
        "storage": "No persistent document-history database is used.",
        "message": "Quillora-owned folders, temporary files, tool paths and private local storage were checked. Existing user files were preserved. Only Quillora's own temporary files were cleaned; user documents were not touched.",
    }
