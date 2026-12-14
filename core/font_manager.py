"""Local PDF font inventory, missing-font warnings and deterministic fallback selection.

No network requests are made. Installed fonts are rescanned on each call so newly
installed fonts are detected without restarting Quillora.
"""
from __future__ import annotations

from difflib import get_close_matches
from pathlib import Path
import os
import re
import sys

import pymupdf as fitz


def _normalise(name: str) -> str:
    name = str(name or "").split("+")[-1]
    name = re.sub(r"^[A-Z]{6}\+", "", name)
    name = re.sub(r"[^a-z0-9]", "", name.casefold())
    for suffix in ("regular", "book", "roman", "psmt"):
        if name.endswith(suffix) and len(name) > len(suffix) + 2:
            name = name[:-len(suffix)]
    return name


def font_directories() -> list[Path]:
    roots = []
    if sys.platform == "win32":
        windir = Path(os.environ.get("WINDIR", r"C:\Windows"))
        roots.extend([windir / "Fonts", Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft/Windows/Fonts"])
    elif sys.platform == "darwin":
        roots.extend([Path("/System/Library/Fonts"), Path("/Library/Fonts"), Path.home() / "Library/Fonts"])
    else:
        roots.extend([Path("/usr/share/fonts"), Path("/usr/local/share/fonts"), Path.home() / ".fonts", Path.home() / ".local/share/fonts"])
    return [p for p in roots if p.is_dir()]


def installed_font_inventory() -> list[dict]:
    """Rescan installed font files and names; fontTools is optional but recommended."""
    records, seen = [], set()
    try:
        from fontTools.ttLib import TTFont
    except ImportError:
        TTFont = None
    extensions = {".ttf", ".otf", ".ttc"}
    for root in font_directories():
        try:
            files = root.rglob("*")
            for path in files:
                if path.suffix.casefold() not in extensions or not path.is_file():
                    continue
                try:
                    stat = path.stat()
                    key = (str(path.resolve()).casefold(), stat.st_mtime_ns, stat.st_size)
                    if key in seen:
                        continue
                    seen.add(key)
                    names = set()
                    if TTFont:
                        font = TTFont(str(path), lazy=True)
                        for entry in font["name"].names:
                            if entry.nameID in (1, 4, 6, 16, 17):
                                try:
                                    value = entry.toUnicode().strip()
                                    if value:
                                        names.add(value)
                                except Exception:
                                    pass
                        font.close()
                    if not names:
                        names.add(path.stem)
                    for name in names:
                        records.append({"family": name, "path": str(path)})
                except Exception:
                    continue
        except (OSError, PermissionError):
            continue
    return records


def inspect_pdf_fonts(source) -> dict:
    """Report exact PDF font names, embedded status and currently installed matches."""
    source = Path(source)
    inventory = installed_font_inventory()
    by_name = {}
    for item in inventory:
        by_name.setdefault(_normalise(item["family"]), []).append(item)
    found = {}
    with fitz.open(source) as doc:
        if doc.needs_pass:
            raise ValueError("Unlock the PDF before inspecting its fonts.")
        for page_number, page in enumerate(doc, 1):
            for block in page.get_text("dict").get("blocks", []):
                for line in block.get("lines", []):
                    for span in line.get("spans", []):
                        raw = str(span.get("font", "")).strip()
                        if not raw:
                            continue
                        key = _normalise(raw)
                        record = found.setdefault(key, {
                            "pdf_font": raw, "pages": set(), "embedded": False,
                            "installed": [], "fallback": None,
                        })
                        record["pages"].add(page_number)
            for font in page.get_fonts(full=True):
                base = str(font[3] or "")
                key = _normalise(base)
                if key in found:
                    found[key]["embedded"] = True
    available = list(by_name)
    result = []
    for key, item in found.items():
        matches = by_name.get(key, [])
        fallback = None
        if not item["embedded"] and not matches and available:
            similar = get_close_matches(key, available, n=3, cutoff=0.48)
            if similar:
                fallback = by_name[similar[0]][0]
        result.append({
            "pdf_font": item["pdf_font"], "pages": sorted(item["pages"]),
            "embedded": item["embedded"], "installed": bool(matches),
            "installed_files": sorted({x["path"] for x in matches}),
            "fallback": fallback,
            "status": "embedded" if item["embedded"] else "installed" if matches else "missing",
        })
    return {"fonts": sorted(result, key=lambda x: x["pdf_font"].casefold()),
            "font_files_scanned": len({x["path"] for x in inventory}),
            "rescan_performed": True}


def resolve_installed_font(pdf_font: str) -> dict | None:
    """Resolve a requested PDF family against a fresh local inventory."""
    key = _normalise(pdf_font)
    inventory = installed_font_inventory()
    exact = [x for x in inventory if _normalise(x["family"]) == key]
    if exact:
        return exact[0]
    names = {_normalise(x["family"]): x for x in inventory}
    close = get_close_matches(key, list(names), n=1, cutoff=0.60)
    return names[close[0]] if close else None
