"""Optional Office document bridge using python-docx and LibreOffice.

PDF-to-DOCX is an editable text/image reconstruction, not a pixel-identical
conversion. DOCX/ODT/RTF/PowerPoint/Excel to PDF is delegated to LibreOffice.
All outputs are written atomically and source files are never overwritten.
"""
from __future__ import annotations

from io import BytesIO
from pathlib import Path
import shutil
import subprocess
import tempfile

import pymupdf as fitz

from core.safe_io import atomic_output_path, validate_destination, validate_input_file
from core.bundled_tools import bundled_executable


OFFICE_INPUTS = (".docx", ".doc", ".odt", ".rtf", ".pptx", ".ppt", ".xlsx", ".xls", ".ods")


def libreoffice_status() -> str | None:
    """Return a usable LibreOffice executable, if installed."""
    return (bundled_executable("libreoffice", "program", "soffice.exe") or shutil.which("soffice") or shutil.which("soffice.exe") or shutil.which("libreoffice"))


def pdf_to_docx(source, output):
    """Reconstruct editable DOCX paragraphs and images from a PDF.

    Text order follows PyMuPDF's block order. Original typography, columns,
    tables, vector artwork and precise positioning cannot be guaranteed.
    """
    source = validate_input_file(source, suffixes=(".pdf",))
    destination = validate_destination(source, output)
    if destination.suffix.lower() != ".docx":
        raise ValueError("The output filename must end in .docx.")
    try:
        from docx import Document
        from docx.shared import Inches, Pt
    except ImportError as exc:
        raise RuntimeError("The DOCX export component is missing from this build. Run Quillora's system self-check or reinstall the portable application.") from exc

    docx = Document()
    docx.core_properties.title = source.stem
    page_count = 0
    text_blocks = 0
    images = 0
    with fitz.open(source) as pdf:
        if pdf.needs_pass:
            raise ValueError("Unlock the PDF before exporting it to DOCX.")
        for page_index, page in enumerate(pdf):
            if page_index:
                docx.add_page_break()
            page_count += 1
            data = page.get_text("dict", sort=True)
            for block in data.get("blocks", []):
                if block.get("type") == 1 and block.get("image"):
                    try:
                        paragraph = docx.add_paragraph()
                        paragraph.alignment = 1
                        paragraph.add_run().add_picture(
                            BytesIO(block["image"]), width=Inches(5.8)
                        )
                        images += 1
                    except Exception:
                        continue
                elif block.get("type") == 0:
                    lines = []
                    sizes = []
                    for line in block.get("lines", []):
                        value = "".join(span.get("text", "") for span in line.get("spans", []))
                        if value.strip():
                            lines.append(value)
                            sizes.extend(float(span.get("size", 10)) for span in line.get("spans", []) if span.get("text", "").strip())
                    if lines:
                        paragraph = docx.add_paragraph()
                        paragraph.paragraph_format.space_after = Pt(2)
                        run = paragraph.add_run("\n".join(lines))
                        run.font.name = "Arial"
                        if sizes:
                            run.font.size = Pt(max(6, min(36, sum(sizes) / len(sizes))))
                        text_blocks += 1

    with atomic_output_path(destination) as temporary:
        docx.save(str(temporary))
    return {
        "output": str(destination), "pages": page_count,
        "text_blocks": text_blocks, "images": images,
        "note": "Editable reconstruction; review columns, tables, fonts and page layout.",
    }


def office_to_pdf(source, output, timeout=180, pdfua=False):
    """Convert Office documents to PDF; optionally request tagged PDF/UA from Writer.

    PDF/UA export is supported only for Writer-compatible input. Source document
    styles, headings, language and image alternatives must be authored correctly.
    """
    source = validate_input_file(source, suffixes=OFFICE_INPUTS)
    destination = validate_destination(source, output)
    if destination.suffix.lower() != ".pdf":
        raise ValueError("The output filename must end in .pdf.")
    if pdfua and source.suffix.lower() not in {".docx", ".doc", ".odt", ".rtf"}:
        raise ValueError("Tagged PDF/UA export currently supports Word/Writer documents only.")
    executable = libreoffice_status()
    if not executable:
        raise FileNotFoundError(
            "Bundled LibreOffice is unavailable. Run Quillora's system self-check or reinstall the portable application."
        )
    with tempfile.TemporaryDirectory(prefix="quillora-office-") as work:
        workdir = Path(work)
        profile = (workdir / "profile").as_uri()
        export_filter = "pdf"
        if pdfua:
            options = (
                '{"UseTaggedPDF":{"type":"boolean","value":"true"},'
                '"PDFUACompliance":{"type":"boolean","value":"true"}}'
            )
            export_filter = f"pdf:writer_pdf_Export:{options}"
        command = [
            executable, "--headless", "--nologo", "--nodefault", "--nolockcheck",
            f"-env:UserInstallation={profile}", "--convert-to", export_filter,
            "--outdir", str(workdir), str(source),
        ]
        try:
            result = subprocess.run(
                command, capture_output=True, text=True, timeout=max(10, int(timeout)),
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise TimeoutError("Office conversion exceeded the time limit.") from exc
        generated = workdir / f"{source.stem}.pdf"
        if result.returncode != 0 or not generated.is_file() or generated.stat().st_size == 0:
            detail = (result.stderr or result.stdout or "No conversion details were returned.").strip()
            raise RuntimeError(f"LibreOffice could not convert this document: {detail[:1200]}")
        # Re-open the generated PDF before committing it to the requested destination.
        with fitz.open(generated) as check:
            if check.is_repaired or len(check) == 0:
                raise RuntimeError("The converted PDF failed structural verification.")
        with atomic_output_path(destination) as temporary:
            shutil.copyfile(generated, temporary)
    with fitz.open(destination) as final_pdf:
        page_count = len(final_pdf)
    result = {"output": str(destination), "pages": page_count, "pdfua_requested": bool(pdfua)}
    if pdfua:
        from core.smart_tools import SmartPDF
        try:
            result["veraPDF"] = SmartPDF.validate_conformance(destination, "ua1")
        except FileNotFoundError:
            result["validation_note"] = "Tagged PDF/UA export was requested; install veraPDF to validate conformance."
    return result

def office_to_pdfua(source, output, timeout=180):
    """Create a tagged PDF/UA candidate from a semantically structured Writer file."""
    return office_to_pdf(source, output, timeout=timeout, pdfua=True)
