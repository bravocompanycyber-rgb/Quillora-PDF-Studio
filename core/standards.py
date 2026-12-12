"""Standards conversion helpers and accessible-PDF preflight checks.

PDF/A conversion is delegated to Ghostscript and must pass veraPDF afterwards.
PDF/UA preflight is intentionally diagnostic: automatic tagging cannot infer
reading order, semantic roles or meaningful image descriptions reliably.
"""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import fitz

from core.safe_io import atomic_output_path, validate_destination, validate_input_file


def pdfa_converter_status():
    return shutil.which("gswin64c") or shutil.which("gswin32c") or shutil.which("gs")


def convert_to_pdfa(source, output, icc_profile, profile="2b", timeout=300):
    source = validate_input_file(source, suffixes=(".pdf",))
    destination = validate_destination(source, output)
    icc = validate_input_file(icc_profile, suffixes=(".icc", ".icm"))
    if profile not in {"1b", "2b", "3b"}:
        raise ValueError("Supported Ghostscript conversion targets are PDF/A-1b, PDF/A-2b and PDF/A-3b.")
    executable = pdfa_converter_status()
    if not executable:
        raise FileNotFoundError("Ghostscript was not found. Install Ghostscript and ensure gswin64c is on PATH.")
    # A temporary definition file binds the output intent to the supplied ICC profile.
    with atomic_output_path(destination) as temporary:
        definition = temporary.with_suffix(".PDFA_def.ps")
        icc_literal = str(icc.resolve()).replace("\\", "/").replace("(", "\\(").replace(")", "\\)")
        definition.write_text(
            "%!\n"
            f"/ICCProfile ({icc_literal}) def\n"
            "[ /Title (Quillora PDF/A conversion) /DOCINFO pdfmark\n"
            "[/_objdef {icc_PDFA} /type /stream /OBJ pdfmark\n"
            "[{icc_PDFA} << /N 3 >> /PUT pdfmark\n"
            "[{icc_PDFA} ICCProfile (r) file /PUT pdfmark\n"
            "[/_objdef {OutputIntent_PDFA} /type /dict /OBJ pdfmark\n"
            "[{OutputIntent_PDFA} <<\n"
            "  /Type /OutputIntent\n"
            "  /S /GTS_PDFA1\n"
            "  /DestOutputProfile {icc_PDFA}\n"
            "  /OutputConditionIdentifier (sRGB IEC61966-2.1)\n"
            ">> /PUT pdfmark\n"
            "[{Catalog} <</OutputIntents [ {OutputIntent_PDFA} ]>> /PUT pdfmark\n",
            encoding="ascii",
        )
        command = [
            executable, "-dPDFA=" + profile[0], "-dBATCH", "-dNOPAUSE",
            "-dNOOUTERSAVE", "-sDEVICE=pdfwrite", "-dPDFACompatibilityPolicy=1",
            "-sColorConversionStrategy=RGB", "-sProcessColorModel=DeviceRGB", "-dUseCIEColor",
            "-sOutputFile=" + str(temporary), str(definition), str(source),
        ]
        try:
            result = subprocess.run(command, capture_output=True, text=True, timeout=timeout)
        finally:
            definition.unlink(missing_ok=True)
        if result.returncode != 0 or not temporary.exists() or temporary.stat().st_size == 0:
            raise RuntimeError("Ghostscript PDF/A conversion failed: " + (result.stderr or result.stdout)[-3000:])
    return {"path": destination, "profile": "PDF/A-" + profile,
            "message": "Conversion completed. Run veraPDF validation before relying on conformance."}


def accessibility_preflight(source):
    """Return a practical PDF/UA remediation checklist, not a compliance claim."""
    source = validate_input_file(source, suffixes=(".pdf",))
    findings = []
    with fitz.open(source) as doc:
        metadata = doc.metadata or {}
        if not metadata.get("title"):
            findings.append({"severity": "high", "issue": "Missing document title", "action": "Set a meaningful title in document properties."})
        if not metadata.get("language"):
            findings.append({"severity": "high", "issue": "Missing document language", "action": "Set the primary language using an accessibility-aware PDF authoring tool."})
        if not doc.get_toc():
            findings.append({"severity": "medium", "issue": "No document outline", "action": "Add a logical bookmark/heading outline where appropriate."})
        for number, page in enumerate(doc, start=1):
            if not page.get_text("text").strip():
                findings.append({"severity": "medium", "issue": f"Page {number} has no extractable text", "action": "Check OCR and reading order; image-only pages need accessible text alternatives."})
            images = page.get_images(full=True)
            if images:
                findings.append({"severity": "review", "issue": f"Page {number} contains {len(images)} image(s)", "action": "Review each meaningful image for an appropriate alternative description; decorative images should be marked accordingly."})
    return {
        "file": source.name,
        "findings": findings,
        "automated_compliance_claim": False,
        "note": "This preflight cannot infer semantic tags, correct reading order, table headers, form labels or image meaning. Complete remediation in a tagged-PDF authoring workflow and validate with veraPDF plus human review.",
    }
