"""Optional extended PDF/A and PDF/UA conversion adapter.

The pdftopdfa engine is a separate MPL-2.0-or-later dependency and requires
Python 3.12+. It builds semantic structure from document evidence, validates
the requested profiles with veraPDF, and reports author-review requirements.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

from core.safe_io import atomic_output_path, validate_destination, validate_input_file


PDFTOPDFA_PROFILES = ("2a", "2u", "3a", "3u")


def extended_standards_available() -> bool:
    """Whether the optional pdftopdfa engine is installed in this runtime."""
    try:
        return importlib.util.find_spec("pdftopdfa") is not None
    except (ImportError, ValueError):
        return False


def convert_extended_pdfa(
    source, output, profile="2a", *, pdfua=False,
    document_title=None, document_language=None,
):
    """Create PDF/A-2/3 A/U candidates, optionally dual-conformant with PDF/UA-1.

    The external engine uses veraPDF and fail-closed publication. A copied
    original is never reported as a successful conformance conversion.
    """
    if profile not in PDFTOPDFA_PROFILES:
        raise ValueError("Extended conversion supports PDF/A-2a/2u and PDF/A-3a/3u.")
    if pdfua and profile not in {"2a", "3a"}:
        raise ValueError("PDF/UA-1 output requires a PDF/A-2a or PDF/A-3a target.")
    if not extended_standards_available():
        raise FileNotFoundError(
            "The optional pdftopdfa engine is not installed. Install the free "
            "extended standards requirements with Python 3.12 or newer."
        )

    from pdftopdfa import convert_to_pdfa as engine_convert

    source_path = validate_input_file(source, suffixes=(".pdf",))
    destination = validate_destination(source_path, output)
    audit_path = destination.with_name(destination.name + ".quillora-audit.json")
    if audit_path.exists():
        audit_path.unlink()
    try:
        result = engine_convert(
            input_path=source_path,
            output_path=destination,
            level=profile,
            pdfua=bool(pdfua),
            validate=True,
            document_title=str(document_title).strip() if document_title else None,
            document_language=str(document_language).strip() if document_language else None,
        )
        target_produced = bool(getattr(result, "target_produced", False))
        success = bool(getattr(result, "success", False))
        warnings = list(getattr(result, "warnings", []) or [])
        report = {
            "path": destination,
            "profile": "PDF/A-" + profile,
            "pdfua_requested": bool(pdfua),
            "pdfua_status": str(getattr(result, "pdfua_status", "not_requested")),
            "success": success,
            "target_produced": target_produced,
            "conformant": success and target_produced and not bool(
                getattr(result, "validation_failed", False)
            ),
            "review_required": bool(getattr(result, "review_required", False)),
            "validation_failed": bool(getattr(result, "validation_failed", False)),
            "warnings": [str(item)[:2000] for item in warnings[:100]],
            "engine": "pdftopdfa (MPL-2.0-or-later)",
        }
        if not success or not target_produced:
            destination.unlink(missing_ok=True)
            raise RuntimeError(
                "The extended standards engine did not produce a validated target. "
                + " ".join(report["warnings"])[:3000]
            )
        return report
    except Exception:
        # Never leave an ambiguous or unvalidated output at the requested path.
        destination.unlink(missing_ok=True)
        raise
    finally:
        audit_path.unlink(missing_ok=True)
