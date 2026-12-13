"""Standards conversion helpers and accessible-PDF preflight checks.

PDF/A conversion is delegated to Ghostscript and must pass veraPDF afterwards.
PDF/UA preflight is intentionally diagnostic: automatic tagging cannot infer
reading order, semantic roles or meaningful image descriptions reliably.
"""
from __future__ import annotations

import shutil
import subprocess
import re
from pathlib import Path

import fitz

from core.safe_io import atomic_output_path, validate_destination, validate_input_file
from core.bundled_tools import bundled_executable


def pdfa_converter_status():
    return (bundled_executable("ghostscript", "bin", "gswin64c.exe") or shutil.which("gswin64c") or shutil.which("gswin32c") or shutil.which("gs"))



def pdfa_conversion_capabilities():
    """Describe conversion and validation coverage without conflating them."""
    return {
        "converter": "Ghostscript",
        "converter_available": bool(pdfa_converter_status()),
        "conversion_profiles": ["1b", "2b", "3b"],
        "validation_profiles": [
            "1a", "1b", "2a", "2b", "2u", "3a", "3b", "3u",
            "4", "4e", "4f",
        ],
        "not_yet_convertible": [
            "1a", "2a", "2u", "3a", "3u", "4", "4e", "4f",
        ],
        "note": (
            "veraPDF validates conformance; it does not convert documents. "
            "PDF/A level A requires semantic structure and accessibility, "
            "level U requires reliable Unicode mapping, and PDF/A-4 requires "
            "a PDF 2.0-aware conversion engine. Unsupported profiles are not "
            "advertised as convertible."
        ),
    }

def convert_to_pdfa(source, output, icc_profile, profile="2b", timeout=300):
    source = validate_input_file(source, suffixes=(".pdf",))
    destination = validate_destination(source, output)
    icc = validate_input_file(icc_profile, suffixes=(".icc", ".icm"))
    if profile not in {"1b", "2b", "3b"}:
        raise ValueError("Supported Ghostscript conversion targets are PDF/A-1b, PDF/A-2b and PDF/A-3b.")
    executable = pdfa_converter_status()
    if not executable:
        raise FileNotFoundError("Bundled Ghostscript is unavailable. Run Quillora's system self-check or reinstall the portable application.")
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
    # Conversion success is not a conformance claim. Run veraPDF automatically
    # when available and return its report alongside the candidate output.
    validation = None
    validation_error = None
    try:
        from core.smart_tools import SmartPDF
        validation = SmartPDF.validate_conformance(destination, profile=profile)
    except FileNotFoundError:
        validation_error = "veraPDF is unavailable; this output is an unverified conversion candidate."
    except Exception as exc:
        validation_error = f"veraPDF validation could not complete: {type(exc).__name__}: {exc}"
    return {
        "path": destination,
        "profile": "PDF/A-" + profile,
        "validation": validation,
        "conformant": bool(validation and validation.get("compliant")),
        "validation_error": validation_error,
        "message": (
            "veraPDF reports the requested profile as compliant."
            if validation and validation.get("compliant") else
            "Conversion produced a candidate file, but conformance was not verified. Review the veraPDF report or error before relying on it."
        ),
    }


def remediate_pdfua_metadata(source, output, title, language):
    """Apply document title and catalog language; does not create semantic tags."""
    source = validate_input_file(source, suffixes=(".pdf",))
    destination = validate_destination(source, output)
    title = str(title).strip()
    language = str(language).strip()
    if not title or len(title) > 300:
        raise ValueError("Document title must contain 1–300 characters.")
    if not re.fullmatch(r"[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})*", language):
        raise ValueError("Enter a valid BCP 47 language tag, such as en-US or sw-KE.")
    with fitz.open(source) as doc:
        if doc.needs_pass:
            raise ValueError("Unlock the PDF before accessibility remediation.")
        metadata = dict(doc.metadata or {})
        metadata["title"] = title
        doc.set_metadata(metadata)
        doc.xref_set_key(doc.pdf_catalog(), "Lang", "(" + language + ")")
        with atomic_output_path(destination) as temporary:
            doc.save(temporary, garbage=4, deflate=True)
    return {
        "path": destination,
        "title": title,
        "language": language,
        "remaining": [
            "Create and verify a semantic structure tree with correct roles.",
            "Review logical reading order and headings.",
            "Associate table headers and form controls with labels.",
            "Add meaningful alternative descriptions and mark decorative images.",
            "Validate with veraPDF and complete human accessibility review.",
        ],
    }


def _structure_tree_audit(doc, struct_root_value):
    """Walk indirect structure elements and collect semantic tag counts."""
    references = re.findall(r"(\d+)\s+\d+\s+R", str(struct_root_value or ""))
    stack = [int(value) for value in references]
    visited = set()
    tags = []
    figures_without_alt = 0
    while stack:
        xref = stack.pop()
        if xref in visited or xref <= 0:
            continue
        visited.add(xref)
        try:
            tag_type, tag_value = doc.xref_get_key(xref, "S")
            tag = str(tag_value).strip().lstrip("/") if tag_type == "name" else ""
            if tag:
                tags.append(tag)
                if tag == "Figure":
                    alt_type, alt_value = doc.xref_get_key(xref, "Alt")
                    if alt_type in {"null", "none"} or not str(alt_value).strip():
                        figures_without_alt += 1
            child_type, child_value = doc.xref_get_key(xref, "K")
            if child_type in {"array", "xref", "dict"}:
                stack.extend(int(value) for value in re.findall(
                    r"(\d+)\s+\d+\s+R", str(child_value)
                ))
        except Exception:
            continue
    counts = {}
    for tag in tags:
        counts[tag] = counts.get(tag, 0) + 1
    return counts, figures_without_alt


def accessibility_preflight(source):
    """Return PDF/UA metadata, table, figure and form remediation findings."""
    source = validate_input_file(source, suffixes=(".pdf",))
    findings = []
    structure_tags = {}
    with fitz.open(source) as doc:
        metadata = doc.metadata or {}
        if not metadata.get("title"):
            findings.append({"severity": "high", "issue": "Missing document title", "action": "Set a meaningful title in document properties."})
        catalog = doc.pdf_catalog()
        lang_type, lang_value = doc.xref_get_key(catalog, "Lang")
        if lang_type == "null" or not lang_value:
            findings.append({"severity": "high", "issue": "Missing catalog document language", "action": "Use the metadata remediation tool to set a BCP 47 language tag."})
        struct_type, struct_value = doc.xref_get_key(catalog, "StructTreeRoot")
        if struct_type == "null":
            findings.append({"severity": "critical", "issue": "No tagged structure tree detected", "action": "Remediate with a tagged-PDF authoring tool; title/language metadata alone cannot create semantic tags."})
        else:
            structure_tags, figures_without_alt = _structure_tree_audit(doc, struct_value)
            table_count = structure_tags.get("Table", 0)
            header_count = structure_tags.get("TH", 0)
            data_cell_count = structure_tags.get("TD", 0)
            if table_count:
                if not header_count:
                    findings.append({
                        "severity": "high",
                        "issue": "Tagged table elements have no TH header cells",
                        "action": "Mark actual header cells as TH and associate them with the relevant data cells.",
                    })
                if not data_cell_count:
                    findings.append({
                        "severity": "high",
                        "issue": "Tagged tables have no TD data cells",
                        "action": "Review the table structure and tag data cells as TD.",
                    })
                findings.append({
                    "severity": "review",
                    "issue": f"{table_count} semantic table element(s) detected",
                    "action": "Manually verify row order, header scope/associations, merged cells and table reading order.",
                })
            if figures_without_alt:
                findings.append({
                    "severity": "high",
                    "issue": f"{figures_without_alt} Figure element(s) lack alternative text",
                    "action": "Add meaningful /Alt descriptions to informative figures; mark decorative content appropriately.",
                })
            findings.append({
                "severity": "review",
                "issue": "Tagged reading order requires human review",
                "action": "Check heading hierarchy, paragraph sequence, table reading order, links and form controls with a screen reader.",
            })
        if not doc.get_toc():
            findings.append({"severity": "medium", "issue": "No document outline", "action": "Add a logical bookmark/heading outline where appropriate."})
        missing_form_labels = []
        for number, page in enumerate(doc, start=1):
            if not page.get_text("text").strip():
                findings.append({"severity": "medium", "issue": f"Page {number} has no extractable text", "action": "Check OCR and reading order; image-only pages need accessible text alternatives."})
            images = page.get_images(full=True)
            if images:
                findings.append({"severity": "review", "issue": f"Page {number} contains {len(images)} image(s)", "action": "Review each meaningful image for an appropriate alternative description; decorative images should be marked accordingly."})
            for widget in page.widgets() or []:
                if not str(widget.field_label or "").strip():
                    missing_form_labels.append(widget.field_name or f"Page {number} unnamed field")
        if missing_form_labels:
            findings.append({
                "severity": "high",
                "issue": f"{len(missing_form_labels)} form field(s) have no accessible label",
                "action": "Provide a meaningful field label for: " + ", ".join(missing_form_labels[:12]),
            })
    return {
        "file": source.name,
        "findings": findings,
        "structure_tags": structure_tags,
        "automated_compliance_claim": False,
        "note": "Automated checks cannot prove correct reading order, table header scope, semantic meaning or meaningful alternative text. Complete remediation and validate with veraPDF plus human review.",
    }
