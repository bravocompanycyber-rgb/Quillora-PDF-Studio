"""PDF font inventory and local substitute detection for Quillora."""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

import fitz  # PyMuPDF


_WINDOWS_FONT_DIRS = (
    Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts",
    Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "Windows" / "Fonts",
)


def _normalize_family(name: str) -> str:
    base = str(name or "").split("+")[-1]
    base = re.sub(r"(?i)(bold|italic|oblique|regular|medium|light|black|semi|demi)", " ", base)
    base = re.sub(r"[^A-Za-z0-9]+", " ", base).strip().lower()
    return re.sub(r"\s+", " ", base)


def _scan_local_fonts() -> list[dict[str, str]]:
    """Return installed font files with normalized family names."""
    found: list[dict[str, str]] = []
    seen: set[str] = set()
    roots = [path for path in _WINDOWS_FONT_DIRS if path.is_dir()]
    roots.extend(
        path
        for path in (
            Path("/usr/share/fonts"),
            Path("/usr/local/share/fonts"),
            Path.home() / ".fonts",
            Path.home() / "Library" / "Fonts",
            Path("/Library/Fonts"),
        )
        if path.is_dir()
    )
    for root in roots:
        try:
            candidates = list(root.rglob("*"))
        except OSError:
            continue
        for file_path in candidates:
            if not file_path.is_file():
                continue
            if file_path.suffix.lower() not in {".ttf", ".otf", ".ttc", ".otc"}:
                continue
            key = str(file_path).lower()
            if key in seen:
                continue
            seen.add(key)
            family = _normalize_family(file_path.stem)
            if not family:
                continue
            found.append({"family": family, "display": file_path.stem, "path": str(file_path)})
    return found


def _best_fallback(pdf_family: str, local_fonts: list[dict[str, str]]) -> dict[str, str] | None:
    target = _normalize_family(pdf_family)
    if not target:
        return None
    for item in local_fonts:
        if item["family"] == target:
            return {"family": item["display"], "path": item["path"]}
    target_tokens = set(target.split())
    best = None
    best_score = 0
    for item in local_fonts:
        tokens = set(item["family"].split())
        if not tokens:
            continue
        score = len(target_tokens & tokens)
        if score > best_score:
            best_score = score
            best = item
    if best and best_score > 0:
        return {"family": best["display"], "path": best["path"]}
    return None


def inspect_pdf_fonts(source: str | Path) -> dict[str, Any]:
    """Inspect fonts used by a PDF and report embedded/installed/missing status."""
    path = Path(source)
    if not path.is_file():
        raise FileNotFoundError(f"PDF not found: {path}")

    local_fonts = _scan_local_fonts()
    inventory: dict[str, dict[str, Any]] = {}

    doc = fitz.open(path)
    try:
        for page_index, page in enumerate(doc, start=1):
            try:
                fonts = page.get_fonts(full=True) or []
            except Exception:
                fonts = []
            for font_info in fonts:
                try:
                    xref = int(font_info[0])
                    name = str(font_info[3] or font_info[4] or f"xref-{xref}")
                except Exception:
                    continue
                key = name
                entry = inventory.setdefault(
                    key,
                    {
                        "pdf_font": name,
                        "pages": [],
                        "status": "missing",
                        "fallback": None,
                        "_xref": xref,
                    },
                )
                if page_index not in entry["pages"]:
                    entry["pages"].append(page_index)

                if entry["status"] != "embedded":
                    try:
                        extracted = doc.extract_font(xref)
                        if len(extracted) >= 4 and extracted[3]:
                            entry["status"] = "embedded"
                    except Exception:
                        pass
    finally:
        doc.close()

    for entry in inventory.values():
        if entry["status"] == "embedded":
            entry.pop("_xref", None)
            continue
        family = _normalize_family(entry["pdf_font"])
        exact = any(item["family"] == family for item in local_fonts)
        if exact:
            entry["status"] = "installed"
            entry["fallback"] = None
        else:
            entry["status"] = "missing"
            entry["fallback"] = _best_fallback(entry["pdf_font"], local_fonts)
        entry.pop("_xref", None)

    fonts = sorted(inventory.values(), key=lambda item: item["pdf_font"].lower())
    return {
        "font_files_scanned": len(local_fonts),
        "fonts": fonts,
    }
