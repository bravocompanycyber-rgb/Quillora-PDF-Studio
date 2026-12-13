"""Local, privacy-conscious harness for user-supplied PDF repair corpora."""
from __future__ import annotations

import hashlib
import json
import tempfile
from pathlib import Path

import fitz

from core.smart_tools import SmartPDF


def _pdf_fingerprint(path: Path) -> tuple[int, str]:
    """Hash page count and extracted text without retaining document contents."""
    digest = hashlib.sha256()
    with fitz.open(path) as document:
        if document.needs_pass:
            raise ValueError("encrypted")
        digest.update(str(len(document)).encode("ascii"))
        for page in document:
            digest.update(b"\0PAGE\0")
            digest.update(page.get_text("text").encode("utf-8", errors="replace"))
        return len(document), digest.hexdigest()


def run_repair_corpus(folder, report_path=None, timeout=300):
    """Repair each PDF into a temporary directory and report measurable results.

    The input tree is read-only. Repaired outputs and extracted text are never
    retained. The JSON report contains basenames, hashes, page counts, status
    and exception types, not document contents or absolute source paths.
    """
    root = Path(folder).expanduser().resolve()
    if not root.is_dir() or root.is_symlink():
        raise ValueError("Choose an existing, non-symbolic-link PDF corpus directory.")
    sources = sorted(
        (item for item in root.rglob("*.pdf") if item.is_file() and not item.is_symlink()),
        key=lambda item: str(item).casefold(),
    )
    if not sources:
        raise ValueError("No PDF files were found in the selected corpus directory.")
    results = []
    with tempfile.TemporaryDirectory(prefix="quillora-repair-corpus-") as work:
        workdir = Path(work)
        for index, source in enumerate(sources, start=1):
            with source.open("rb") as source_stream:
                source_digest = hashlib.file_digest(source_stream, "sha256").hexdigest()
            entry = {
                "file": source.name,
                "source_sha256": source_digest,
                "source_bytes": source.stat().st_size,
                "status": "failed",
                "source_pages": None,
                "repaired_pages": None,
                "content_fingerprint_match": None,
                "repair_engine": "PyMuPDF then Ghostscript fallback",
                "error_type": None,
            }
            destination = workdir / f"repaired-{index:06d}.pdf"
            try:
                try:
                    source_pages, source_fingerprint = _pdf_fingerprint(source)
                except Exception:
                    source_pages, source_fingerprint = None, None
                SmartPDF.repair(source, destination, timeout=timeout)
                repaired_pages, repaired_fingerprint = _pdf_fingerprint(destination)
                entry["source_pages"] = source_pages
                entry["repaired_pages"] = repaired_pages
                if source_fingerprint is None:
                    entry["status"] = "recovered_unverified"
                else:
                    matched = (
                        source_pages == repaired_pages
                        and source_fingerprint == repaired_fingerprint
                    )
                    entry["content_fingerprint_match"] = matched
                    entry["status"] = "verified_same_text" if matched else "changed_review_required"
            except Exception as exc:
                entry["error_type"] = type(exc).__name__
            finally:
                destination.unlink(missing_ok=True)
            results.append(entry)
    summary = {
        "files_tested": len(results),
        "verified_same_text": sum(item["status"] == "verified_same_text" for item in results),
        "recovered_unverified": sum(item["status"] == "recovered_unverified" for item in results),
        "changed_review_required": sum(item["status"] == "changed_review_required" for item in results),
        "failed": sum(item["status"] == "failed" for item in results),
    }
    report = {
        "summary": summary,
        "privacy": "No extracted document text or repaired PDF outputs are retained.",
        "limitations": [
            "Matching page count and extracted-text fingerprints do not prove visual equivalence.",
            "Scanned/image-only pages require visual inspection or OCR comparison.",
            "Encrypted inputs require the password and are not automatically unlocked.",
            "Every recovered or changed document needs manual review before use.",
        ],
        "results": results,
    }
    if report_path:
        target = Path(report_path).expanduser().resolve()
        if target in sources:
            raise ValueError("The report destination cannot overwrite a source PDF.")
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.is_symlink():
            raise ValueError("The report destination cannot be a symbolic link.")
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=target.parent,
                prefix=".quillora-report-", suffix=".tmp", delete=False
            ) as stream:
                temporary = Path(stream.name)
                json.dump(report, stream, indent=2)
            temporary.replace(target)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
        report["report_path"] = str(target)
    return report
