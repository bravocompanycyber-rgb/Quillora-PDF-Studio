"""Resolve native tools shipped inside the portable Windows distribution."""
from __future__ import annotations

import os
from pathlib import Path

from core.config import ROOT_DIR


VENDOR_DIR = ROOT_DIR / "vendor"


def bundled_executable(*parts: str) -> str | None:
    candidate = VENDOR_DIR.joinpath(*parts)
    return str(candidate) if candidate.is_file() else None


def bundled_verapdf_cli() -> str | None:
    """Find the veraPDF batch launcher even when IzPack adds a nested folder."""
    root = VENDOR_DIR / "verapdf"
    if not root.is_dir() or root.is_symlink():
        return None
    matches = sorted(
        (item for item in root.rglob("verapdf.bat") if item.is_file() and not item.is_symlink()),
        key=lambda item: (len(item.parts), str(item).lower()),
    )
    return str(matches[0]) if matches else None



def bundled_fynepdf_cli() -> str | None:
    """Find the standalone FynePDF PDF/A converter in the portable bundle."""
    root = VENDOR_DIR / "fynepdf-pdfa"
    if not root.is_dir() or root.is_symlink():
        return None
    preferred = root / "fynepdf-pdfa.exe"
    if preferred.is_file() and not preferred.is_symlink():
        return str(preferred)
    matches = sorted(
        (item for item in root.rglob("fynepdf-pdfa.exe") if item.is_file() and not item.is_symlink()),
        key=lambda item: (len(item.parts), str(item).lower()),
    )
    return str(matches[0]) if matches else None

def configure_bundled_tools() -> dict:
    """Put bundled tools on this process' PATH without changing system settings."""

    if not VENDOR_DIR.is_dir():
        return {"bundled": False, "tools": {}}

    tesseract = bundled_executable("tesseract", "tesseract.exe")
    ghostscript = bundled_executable("ghostscript", "bin", "gswin64c.exe")
    libreoffice = bundled_executable("libreoffice", "program", "soffice.exe")
    java = bundled_executable("java", "bin", "java.exe")
    verapdf = bundled_verapdf_cli()
    fynepdf = bundled_fynepdf_cli()

    directories = [
        VENDOR_DIR / "tesseract",
        VENDOR_DIR / "ghostscript" / "bin",
        VENDOR_DIR / "libreoffice" / "program",
        VENDOR_DIR / "libreoffice" / "URE" / "bin",
        VENDOR_DIR / "libreoffice" / "URE" / "lib",
        VENDOR_DIR / "java" / "bin",
        VENDOR_DIR / "java" / "bin" / "server",
        VENDOR_DIR / "fynepdf-pdfa",
        Path(verapdf).parent if verapdf else VENDOR_DIR / "verapdf" / "bin",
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
            "fynepdf_pdfa": fynepdf,
        },
    }



def smoke_test_bundled_tools(timeout=25) -> list[dict]:
    """Launch every bundled native utility using only its packaged paths."""
    import subprocess
    import tempfile

    tools = configure_bundled_tools().get("tools", {})
    checks = []
    commands = (
        ("Tesseract OCR", "tesseract", ["--list-langs"], False),
        ("Ghostscript PDF/A", "ghostscript", ["--version"], False),
        ("LibreOffice conversion", "libreoffice", ["--version"], False),
        ("Java runtime", "java", ["-version"], False),
        ("veraPDF validator", "verapdf", ["--version"], True),
        ("FynePDF PDF/A converter", "fynepdf_pdfa", ["--version"], False),
    )
    with tempfile.TemporaryDirectory(prefix="quillora-tool-check-") as profile:
        profile_path = Path(profile)
        roaming = profile_path / "Roaming"
        local = profile_path / "Local"
        roaming.mkdir()
        local.mkdir()
        environment = os.environ.copy()
        existing = environment.get("JAVA_TOOL_OPTIONS", "").strip()
        option = f'-Duser.home="{profile_path}"'
        environment["JAVA_TOOL_OPTIONS"] = (existing + " " + option).strip()
        environment["APPDATA"] = str(roaming)
        environment["LOCALAPPDATA"] = str(local)
        environment["USERPROFILE"] = str(profile_path)
        environment["HOME"] = str(profile_path)

        for label, key, arguments, is_batch in commands:
            executable = tools.get(key)
            if not executable:
                checks.append({"name": label, "ok": False, "detail": "Bundled executable is missing."})
                continue
            try:
                if is_batch:
                    command = f'"{executable}" ' + " ".join(arguments)
                    result = subprocess.run(
                        command, shell=(os.name == "nt"), capture_output=True,
                        text=True, timeout=max(5, int(timeout)), check=False,
                        env=environment,
                    )
                else:
                    result = subprocess.run(
                        [executable, *arguments], capture_output=True, text=True,
                        timeout=max(5, int(timeout)), check=False, env=environment,
                    )
                output = (result.stdout or "") + "\n" + (result.stderr or "")
                ok = result.returncode == 0
                if key == "tesseract":
                    ok = ok and any(line.strip() == "eng" for line in output.splitlines())
                    if not ok and result.returncode == 0:
                        output += "\nEnglish tessdata is missing."
                checks.append({
                    "name": label, "ok": ok,
                    "detail": output.strip()[-500:] or f"Exit code {result.returncode}",
                })
            except Exception as exc:
                checks.append({
                    "name": label, "ok": False,
                    "detail": f"{type(exc).__name__}: {exc}",
                })
    return checks
