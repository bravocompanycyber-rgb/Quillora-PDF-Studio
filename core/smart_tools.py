"""Smart diagnostics, safe repair, compression and comparison for local PDFs.

Repair always writes a separate output file. Compression never overwrites the source.
"""
from __future__ import annotations

from difflib import unified_diff
from pathlib import Path
import shutil

import fitz

from core.safe_io import atomic_output_path, validate_destination, validate_input_file


class SmartPDF:
    """Defensive PDF maintenance operations."""

    @staticmethod
    def _source(path):
        return validate_input_file(path, suffixes=(".pdf",))

    @staticmethod
    def inspect(source):
        source = SmartPDF._source(source)
        stat = source.stat()
        report = {
            "file": source.name,
            "path": str(source),
            "size_bytes": stat.st_size,
            "pages": 0,
            "encrypted": False,
            "metadata": {},
            "image_count": 0,
            "text_characters": 0,
            "form_fields": 0,
            "warnings": [],
            "health": "healthy",
        }
        try:
            with fitz.open(str(source)) as doc:
                report["encrypted"] = bool(doc.needs_pass)
                if doc.needs_pass:
                    report["warnings"].append("Password-protected: unlock before a full inspection.")
                else:
                    report["pages"] = len(doc)
                    report["metadata"] = dict(doc.metadata or {})
                    for page in doc:
                        report["text_characters"] += len(page.get_text("text"))
                        report["image_count"] += len(page.get_images(full=True))
                        widgets = list(page.widgets() or [])
                        report["form_fields"] += len(widgets)
                    if report["pages"] == 0:
                        report["warnings"].append("The document contains no pages.")
                    if report["pages"] and report["text_characters"] == 0:
                        report["warnings"].append(
                            "No selectable text found. This may be a scanned document; run OCR and review its output."
                        )
                    if report["size_bytes"] > 100 * 1024 * 1024:
                        report["warnings"].append("Large file (>100 MB): use batch or low-memory workflows.")
        except Exception as exc:
            report["warnings"].append(f"Could not fully open this PDF: {type(exc).__name__}: {exc}")
            report["health"] = "needs_attention"
            return report
        report["health"] = "needs_attention" if report["warnings"] else "healthy"
        return report

    @staticmethod
    def repair(source, output):
        """Rebuild a readable PDF into a new file; never modify the source."""
        source = SmartPDF._source(source)
        destination = validate_destination(source, output)
        with fitz.open(str(source)) as doc:
            if doc.needs_pass:
                raise ValueError("Unlock the PDF before attempting repair.")
            if len(doc) == 0:
                raise ValueError("The PDF has no pages and cannot be repaired automatically.")
            with atomic_output_path(destination) as temporary:
                doc.save(
                    str(temporary), garbage=4, deflate=True, clean=True,
                    incremental=False,
                )
        # Verify the saved output before reporting success.
        with fitz.open(str(destination)) as check:
            if check.needs_pass or len(check) == 0:
                destination.unlink(missing_ok=True)
                raise ValueError("The repaired output did not pass verification.")
        return destination

    @staticmethod
    def compress(source, output, level="balanced"):
        """Lossless structural optimisation; no page rasterisation or quality loss."""
        source = SmartPDF._source(source)
        destination = validate_destination(source, output)
        if level not in {"fast", "balanced", "maximum"}:
            raise ValueError("Choose fast, balanced, or maximum compression.")
        options = {
            "fast": {"garbage": 2, "deflate": True, "clean": False},
            "balanced": {"garbage": 3, "deflate": True, "clean": True},
            "maximum": {"garbage": 4, "deflate": True, "clean": True,
                        "deflate_images": True, "deflate_fonts": True},
        }[level]
        before = source.stat().st_size
        with fitz.open(str(source)) as doc:
            if doc.needs_pass:
                raise ValueError("Unlock the PDF before compressing it.")
            with atomic_output_path(destination) as temporary:
                doc.save(str(temporary), **options)
        after = destination.stat().st_size
        return {
            "path": destination,
            "before_bytes": before,
            "after_bytes": after,
            "saved_bytes": max(0, before - after),
            "reduction_percent": round(max(0, before - after) * 100 / before, 2) if before else 0.0,
            "grew": after > before,
            "message": (
                "The optimized file is larger; keep the original."
                if after > before else
                "No size reduction was possible; the source may already be optimized."
                if after == before else
                "Compression completed. Review the output before replacing or sharing the source."
            ),
        }

    @staticmethod
    def compare(first, second):
        """Return page-by-page selectable-text differences (not a pixel comparison)."""
        first, second = SmartPDF._source(first), SmartPDF._source(second)
        with fitz.open(str(first)) as left, fitz.open(str(second)) as right:
            if left.needs_pass or right.needs_pass:
                raise ValueError("Unlock both PDFs before comparing them.")
            page_count = max(len(left), len(right))
            changes = []
            for index in range(page_count):
                a = left[index].get_text("text").splitlines() if index < len(left) else []
                b = right[index].get_text("text").splitlines() if index < len(right) else []
                if a != b:
                    diff = list(unified_diff(
                        a, b, fromfile=f"First / page {index + 1}",
                        tofile=f"Second / page {index + 1}", lineterm=""
                    ))
                    changes.append({
                        "page": index + 1,
                        "status": "added" if index >= len(left) else
                                  "removed" if index >= len(right) else "changed",
                        "diff": diff,
                    })
            return {
                "first_pages": len(left),
                "second_pages": len(right),
                "changed_pages": len(changes),
                "changes": changes,
                "method": "selectable text comparison",
                "limitation": "This does not compare visual layout, images, handwriting or scanned content.",
            }

    @staticmethod
    def replace_text(source, output, old_text, new_text):
        """Replace searchable text by redacting its old bounds and inserting replacement text.

        This is a visual content replacement, not an in-place glyph/font editor. The replacement
        uses a standard font and white background; inspect the output for layout changes.
        """
        source = SmartPDF._source(source)
        destination = validate_destination(source, output)
        old_text, new_text = str(old_text).strip(), str(new_text)
        if not old_text or len(old_text) > 500:
            raise ValueError("Enter a search phrase of 1–500 characters.")
        if len(new_text) > 2000:
            raise ValueError("Replacement text is limited to 2,000 characters.")
        with fitz.open(str(source)) as doc:
            if doc.needs_pass:
                raise ValueError("Unlock the PDF before editing it.")
            found = 0
            for page in doc:
                matches = page.search_for(old_text)
                for rect in matches:
                    page.add_redact_annot(rect, fill=(1, 1, 1))
                    found += 1
                if matches:
                    page.apply_redactions(images=0, graphics=0, text=0)
                    for rect in matches:
                        # insert_textbox can silently return a negative spare-height
                        # value when the replacement does not fit. Use a baseline
                        # insertion so the replacement is reliably written.
                        baseline = fitz.Point(rect.x0, max(rect.y1 - 2, rect.y0 + 9))
                        page.insert_text(
                            baseline, new_text, fontsize=max(8, min(12, rect.height * 0.8)),
                            fontname="helv", color=(0, 0, 0), overlay=True,
                        )
            if not found:
                raise ValueError("No matching selectable text was found.")
            with atomic_output_path(destination) as temporary:
                doc.save(str(temporary), garbage=4, deflate=True)
        return destination

    @staticmethod
    def create_form_field(source, output, page_number, field_name, field_type,
                          x0, y0, x1, y1, label=""):
        """Add one AcroForm field to an existing PDF page."""
        source = SmartPDF._source(source)
        destination = validate_destination(source, output)
        name = str(field_name).strip()
        if not name or len(name) > 100:
            raise ValueError("Field name must contain 1–100 characters.")
        types = {
            "text": fitz.PDF_WIDGET_TYPE_TEXT,
            "checkbox": fitz.PDF_WIDGET_TYPE_CHECKBOX,
            "choice": fitz.PDF_WIDGET_TYPE_COMBOBOX,
        }
        if field_type not in types:
            raise ValueError("Field type must be text, checkbox, or choice.")
        with fitz.open(str(source)) as doc:
            if doc.needs_pass:
                raise ValueError("Unlock the PDF before creating form fields.")
            index = int(page_number) - 1
            if not 0 <= index < len(doc):
                raise IndexError("Choose a valid 1-based page number.")
            page = doc[index]
            rect = fitz.Rect(float(x0), float(y0), float(x1), float(y1))
            if rect.is_empty or not page.rect.contains(rect):
                raise ValueError("The form field rectangle must fit inside the selected page.")
            widget = fitz.Widget()
            widget.field_name = name
            widget.field_type = types[field_type]
            widget.rect = rect
            widget.field_label = str(label or name)[:200]
            if field_type == "choice":
                widget.choice_values = ["Option 1", "Option 2", "Option 3"]
                widget.field_value = "Option 1"
            elif field_type == "checkbox":
                widget.field_value = "Off"
            else:
                widget.field_value = ""
            page.add_widget(widget)
            with atomic_output_path(destination) as temporary:
                doc.save(str(temporary), garbage=4, deflate=True)
        return destination

    @staticmethod
    def external_validator_status():
        """Detect standards validators without claiming conformance."""
        return {
            "veraPDF": shutil.which("verapdf"),
            "notes": "Install/configure veraPDF separately to validate PDF/A or PDF/UA. Availability is not conformance.",
        }
