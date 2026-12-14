"""Smart diagnostics, safe repair, compression and comparison for local PDFs.

Repair always writes a separate output file. Compression never overwrites the source.
"""
from __future__ import annotations

from difflib import unified_diff
from pathlib import Path
from io import BytesIO
import os
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET

import pymupdf as fitz
from PIL import Image, ImageChops

from core.safe_io import atomic_output_path, validate_destination, validate_input_file
from core.bundled_tools import bundled_executable, bundled_verapdf_cli


class _PasswordProtectedPDF(ValueError):
    pass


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
    def repair(source, output, timeout=300):
        """Recover a PDF into a separate verified copy using two local engines.

        PyMuPDF performs the preferred structural rewrite. If it cannot open or
        rewrite the file, bundled Ghostscript is tried as a recovery fallback.
        The original file is never modified.
        """
        source = SmartPDF._source(source)
        destination = validate_destination(source, output)
        mupdf_error = None

        try:
            with fitz.open(str(source)) as doc:
                if doc.needs_pass:
                    raise _PasswordProtectedPDF("Unlock the PDF before attempting repair.")
                with atomic_output_path(destination) as temporary:
                    doc.save(
                        str(temporary), garbage=4, deflate=True, clean=True,
                        incremental=False,
                    )
                    with fitz.open(str(temporary)) as check:
                        if check.needs_pass or len(check) == 0 or len(check) != len(doc):
                            raise RuntimeError("The structural rewrite failed PDF verification.")
            return destination
        except _PasswordProtectedPDF:
            raise
        except Exception as exc:
            mupdf_error = exc

        executable = (
            bundled_executable("ghostscript", "bin", "gswin64c.exe")
            or shutil.which("gswin64c") or shutil.which("gswin32c") or shutil.which("gs")
        )
        if not executable:
            raise RuntimeError(
                "The PDF could not be repaired by the primary engine, and the local "
                f"recovery engine is unavailable. Primary error: {mupdf_error}"
            ) from mupdf_error

        with atomic_output_path(destination) as temporary:
            command = [
                executable, "-dSAFER", "-dBATCH", "-dNOPAUSE",
                "-sDEVICE=pdfwrite", "-dCompatibilityLevel=1.7",
                "-dPDFSETTINGS=/prepress", "-dDetectDuplicateImages=true",
                "-dCompressFonts=true", "-sOutputFile=" + str(temporary),
                str(source),
            ]
            try:
                result = subprocess.run(
                    command, capture_output=True, text=True,
                    timeout=max(10, int(timeout)), check=False,
                )
            except subprocess.TimeoutExpired as exc:
                raise TimeoutError("PDF recovery exceeded the time limit.") from exc
            if result.returncode != 0 or not temporary.is_file() or temporary.stat().st_size == 0:
                detail = (result.stderr or result.stdout or "No recovery details returned.").strip()
                raise RuntimeError(
                    "Both PDF repair attempts failed. Primary engine: "
                    f"{mupdf_error}. Recovery engine: {detail[-1800:]}"
                )
            try:
                with fitz.open(str(temporary)) as check:
                    if check.needs_pass or len(check) == 0:
                        raise RuntimeError("The recovery engine produced an invalid PDF.")
            except Exception as exc:
                raise RuntimeError("The recovery engine output failed PDF verification.") from exc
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
    def smart_compress(source, output, level="balanced", allow_lossy=False):
        """Choose the smallest verified output from safe optimization candidates.

        Lossy image recompression is opt-in. The original is considered as a
        candidate too, so this operation never deliberately returns a larger
        file when an unchanged copy is smaller. Only one best candidate is
        retained at a time to limit temporary disk usage.
        """
        source = SmartPDF._source(source)
        destination = validate_destination(source, output)
        if level not in {"fast", "balanced", "maximum"}:
            raise ValueError("Choose fast, balanced, or maximum compression.")
        before = source.stat().st_size
        best_path = source
        best_size = before
        selected = "original"
        lossy_used = False
        skipped_profiles = []

        with tempfile.TemporaryDirectory(
            prefix="quillora-smart-compress-", dir=str(destination.parent)
        ) as work:
            work_dir = Path(work)
            lossless_path = work_dir / "lossless.pdf"
            SmartPDF.compress(source, lossless_path, level)
            lossless_size = lossless_path.stat().st_size
            if lossless_size < best_size:
                best_path, best_size, selected = lossless_path, lossless_size, "lossless"
            else:
                lossless_path.unlink(missing_ok=True)

            if allow_lossy:
                # Progressively stronger image profiles; discard every candidate
                # that does not provide a material reduction.
                for quality, dimension in ((85, 2400), (75, 1800), (65, 1400)):
                    candidate = work_dir / f"images-q{quality}-d{dimension}.pdf"
                    try:
                        SmartPDF.compress_images(
                            source, candidate, quality=quality, max_dimension=dimension
                        )
                        with fitz.open(candidate) as check:
                            if check.needs_pass or len(check) == 0:
                                raise RuntimeError("Candidate failed PDF verification.")
                            candidate_size = candidate.stat().st_size
                        minimum_gain = max(1024, int(best_size * 0.01))
                        if candidate_size <= best_size - minimum_gain:
                            if best_path != source:
                                best_path.unlink(missing_ok=True)
                            best_path, best_size = candidate, candidate_size
                            selected = f"lossy-q{quality}-d{dimension}"
                            lossy_used = True
                        else:
                            candidate.unlink(missing_ok=True)
                    except Exception as exc:
                        candidate.unlink(missing_ok=True)
                        skipped_profiles.append(f"q{quality}: {type(exc).__name__}")

            with atomic_output_path(destination) as temporary:
                shutil.copyfile(best_path, temporary)
                with fitz.open(temporary) as verification:
                    if verification.needs_pass or len(verification) == 0:
                        raise RuntimeError("Compressed output failed PDF verification.")

        after = destination.stat().st_size
        saved = max(0, before - after)
        message = (
            "No smaller verified output was found; an unchanged copy was saved."
            if selected == "original" else
            "Image quality may have been reduced. Review the output before sharing."
            if lossy_used else
            "Lossless optimization selected the smallest output."
        )
        if skipped_profiles:
            message += " Some lossy profiles were skipped after processing errors."
        return {
            "path": destination,
            "before_bytes": before,
            "after_bytes": after,
            "saved_bytes": saved,
            "reduction_percent": round(saved * 100 / before, 2) if before else 0.0,
            "selected_profile": selected,
            "lossy": lossy_used,
            "skipped_profiles": skipped_profiles,
            "message": message,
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
                    page = doc.reload_page(page)
                    for rect in matches:
                        # Reload after applying redactions: PyMuPDF invalidates
                        # cached page objects during content-stream updates.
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
        """Add a labelled AcroForm field to an existing PDF page."""
        source = SmartPDF._source(source)
        destination = validate_destination(source, output)
        name = str(field_name).strip()
        label = str(label or name).strip()
        if not name or len(name) > 100:
            raise ValueError("Field name must contain 1–100 characters.")
        if len(label) > 200:
            raise ValueError("Field label must not exceed 200 characters.")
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
            existing_names = {
                widget.field_name
                for page in doc
                for widget in (page.widgets() or [])
                if widget.field_name
            }
            if name in existing_names:
                raise ValueError(f"A form field named '{name}' already exists.")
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
            widget.field_label = label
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
                with fitz.open(str(temporary)) as check:
                    if len(check) != len(doc):
                        raise RuntimeError("Created form failed page-count verification.")
                    names = {
                        item.field_name
                        for check_page in check
                        for item in (check_page.widgets() or [])
                    }
                    if name not in names:
                        raise RuntimeError("Created form field was not preserved in the output.")
        return destination


    @staticmethod
    def compress_images(source, output, quality=75, max_dimension=2000):
        """Lossily downsample eligible embedded images into a separate PDF copy."""
        source = SmartPDF._source(source)
        destination = validate_destination(source, output)
        quality, max_dimension = int(quality), int(max_dimension)
        if not 35 <= quality <= 95:
            raise ValueError("JPEG quality must be between 35 and 95.")
        if not 500 <= max_dimension <= 10000:
            raise ValueError("Maximum image dimension must be between 500 and 10,000 pixels.")
        before = source.stat().st_size
        processed = skipped = 0
        with tempfile.TemporaryDirectory(prefix="quillora-images-") as temp_dir:
            with fitz.open(str(source)) as doc:
                if doc.needs_pass:
                    raise ValueError("Unlock the PDF before compressing images.")
                seen = set()
                for page in doc:
                    for info in page.get_images(full=True):
                        xref = int(info[0])
                        smask = int(info[1]) if len(info) > 1 else 0
                        if not xref or xref in seen:
                            continue
                        seen.add(xref)
                        if smask:
                            skipped += 1
                            continue
                        try:
                            raw = doc.extract_image(xref).get("image", b"")
                            if len(raw) < 12000:
                                skipped += 1
                                continue
                            with Image.open(BytesIO(raw)) as original:
                                original.load()
                                width, height = original.size
                                if min(width, height) < 200:
                                    skipped += 1
                                    continue
                                if original.mode in ("RGBA", "LA") or "transparency" in original.info:
                                    rgba = original.convert("RGBA")
                                    image = Image.new("RGB", rgba.size, "white")
                                    image.paste(rgba, mask=rgba.getchannel("A"))
                                else:
                                    image = original.convert("RGB")
                                if max(image.size) > max_dimension:
                                    scale = max_dimension / max(image.size)
                                    image = image.resize(
                                        (max(1, round(width * scale)), max(1, round(height * scale))),
                                        Image.Resampling.LANCZOS,
                                    )
                                target = Path(temp_dir) / f"image_{xref}.jpg"
                                image.save(target, "JPEG", quality=quality, optimize=True, progressive=True)
                            if target.stat().st_size >= len(raw) and max(width, height) <= max_dimension:
                                skipped += 1
                                continue
                            page.replace_image(xref, filename=str(target))
                            processed += 1
                        except Exception:
                            skipped += 1
                with atomic_output_path(destination) as temporary:
                    doc.save(str(temporary), garbage=4, deflate=True, clean=True)
        after = destination.stat().st_size
        return {
            "path": destination, "before_bytes": before, "after_bytes": after,
            "saved_bytes": max(0, before - after),
            "reduction_percent": round(max(0, before - after) * 100 / before, 2) if before else 0.0,
            "images_processed": processed, "images_skipped": skipped,
            "lossy": True, "quality": quality, "max_dimension": max_dimension,
            "message": "Image optimization completed; inspect clarity and layout." if processed
                       else "No eligible embedded images were changed.",
        }

    @staticmethod
    def visual_compare(first, second, output_directory, dpi=96, threshold=24):
        """Render corresponding pages and save PNG overlays for visible differences."""
        first, second = SmartPDF._source(first), SmartPDF._source(second)
        folder = Path(output_directory).expanduser().resolve()
        folder.mkdir(parents=True, exist_ok=True)
        dpi, threshold = int(dpi), int(threshold)
        if not 48 <= dpi <= 200:
            raise ValueError("Comparison DPI must be between 48 and 200.")
        if not 1 <= threshold <= 100:
            raise ValueError("Pixel threshold must be between 1 and 100.")
        changed = []
        with fitz.open(str(first)) as left, fitz.open(str(second)) as right:
            if left.needs_pass or right.needs_pass:
                raise ValueError("Unlock both PDFs before visual comparison.")
            total = max(len(left), len(right))
            left_count, right_count = len(left), len(right)
            for index in range(total):
                if index >= left_count or index >= right_count:
                    changed.append({"page": index + 1,
                                    "status": "added" if index >= left_count else "removed",
                                    "changed_percent": 100.0, "diff_file": None})
                    continue
                a = Image.open(BytesIO(left[index].get_pixmap(dpi=dpi, alpha=False).tobytes("png"))).convert("RGB")
                b = Image.open(BytesIO(right[index].get_pixmap(dpi=dpi, alpha=False).tobytes("png"))).convert("RGB")
                width, height = max(a.width, b.width), max(a.height, b.height)
                ca, cb = Image.new("RGB", (width, height), "white"), Image.new("RGB", (width, height), "white")
                ca.paste(a, (0, 0)); cb.paste(b, (0, 0))
                difference = ImageChops.difference(ca, cb)
                mask = difference.convert("L").point(lambda value: 255 if value > threshold else 0)
                hist = mask.histogram()
                changed_pixels = sum(hist[1:])
                if changed_pixels:
                    ratio = changed_pixels / (width * height)
                    overlay = Image.blend(ca, cb, 0.5)
                    overlay.paste(Image.new("RGB", overlay.size, (230, 40, 40)), mask=mask)
                    diff_path = folder / f"visual_diff_page_{index + 1:04d}.png"
                    overlay.save(diff_path, "PNG", optimize=True)
                    changed.append({"page": index + 1, "status": "changed",
                                    "changed_percent": round(ratio * 100, 3),
                                    "diff_file": str(diff_path)})
        return {
            "first_pages": left_count, "second_pages": right_count,
            "compared_pages": max(left_count, right_count), "changed_pages": len(changed),
            "changes": changed, "output_directory": str(folder),
            "method": f"Rendered pixel comparison at {dpi} DPI (threshold {threshold}/255).",
            "limitation": "Rendering differences, font substitution and antialiasing may appear; inspect saved images.",
        }


    @staticmethod
    def list_form_fields(source):
        """Return a safe, display-ready summary of existing AcroForm fields."""
        source = SmartPDF._source(source)
        fields = []
        with fitz.open(str(source)) as doc:
            if doc.needs_pass:
                raise ValueError("Unlock the PDF before inspecting form fields.")
            for page_index, page in enumerate(doc):
                for widget in page.widgets() or []:
                    fields.append({
                        "page": page_index + 1,
                        "name": widget.field_name or "",
                        "type": widget.field_type_string or "unknown",
                        "value": str(widget.field_value or ""),
                        "choices": list(widget.choice_values or []),
                    })
        return fields

    @staticmethod
    def fill_form_fields(source, output, values):
        """Fill existing AcroForm fields, validate values and verify the saved copy."""
        source = SmartPDF._source(source)
        destination = validate_destination(source, output)
        if not isinstance(values, dict) or not values:
            raise ValueError("Provide at least one form field value.")
        normalized = {}
        for key, value in values.items():
            name = str(key).strip()
            if not name or len(name) > 200:
                raise ValueError("Form field names must contain 1–200 characters.")
            if name in normalized:
                raise ValueError(f"Duplicate form field value supplied for '{name}'.")
            normalized[name] = value

        updated = []
        expected_types = {}
        with fitz.open(str(source)) as doc:
            if doc.needs_pass:
                raise ValueError("Unlock the PDF before filling form fields.")
            pages = list(doc)
            radio_groups = {}
            for page in pages:
                for widget in page.widgets() or []:
                    if widget.field_type == fitz.PDF_WIDGET_TYPE_RADIOBUTTON:
                        radio_groups.setdefault(widget.field_name or "", []).append(widget)
            for name, widgets in radio_groups.items():
                if name not in normalized:
                    continue
                selected_value = str(normalized[name])
                states = {str(widget.on_state()) for widget in widgets if widget.on_state() is not None}
                if selected_value not in states:
                    raise ValueError(
                        f"'{selected_value}' is not an allowed radio option for field '{name}'."
                    )
                parent_xref = next((widget.rb_parent for widget in widgets if widget.rb_parent), None)
                for widget in widgets:
                    on_state = widget.on_state()
                    if str(on_state) == selected_value:
                        widget.field_value = on_state
                        if parent_xref is not None:
                            doc.xref_set_key(widget.xref, "AS", f"/{on_state}")
                    else:
                        widget.field_value = "Off"
                        doc.xref_set_key(widget.xref, "AS", "/Off")
                    widget.update()
                if parent_xref is not None:
                    doc.xref_set_key(parent_xref, "V", f"/{selected_value}")
                expected_types[name] = "radio"
                updated.append(name)

            for page in pages:
                for widget in page.widgets() or []:
                    name = widget.field_name or ""
                    if name not in normalized or widget.field_type == fitz.PDF_WIDGET_TYPE_RADIOBUTTON:
                        continue
                    value = normalized[name]
                    if widget.field_type == fitz.PDF_WIDGET_TYPE_TEXT:
                        text_value = "" if value is None else str(value)
                        if len(text_value) > 10000:
                            raise ValueError(f"Value for '{name}' is too long.")
                        max_length = int(getattr(widget, "text_maxlen", 0) or 0)
                        if not max_length:
                            # MaxLen is stored on the field dictionary (parent).
                            parent_key = doc.xref_get_key(widget.xref, "Parent")
                            if parent_key[0] == "xref":
                                parent_xref = int(parent_key[1].split()[0])
                                max_key = doc.xref_get_key(parent_xref, "MaxLen")
                                if max_key[0] == "int":
                                    max_length = int(max_key[1])
                        if max_length and len(text_value) > max_length:
                            raise ValueError(
                                f"Value for '{name}' exceeds its {max_length}-character field limit."
                            )
                        widget.field_value = text_value
                        expected_types[name] = "text"
                    elif widget.field_type == fitz.PDF_WIDGET_TYPE_CHECKBOX:
                        if isinstance(value, bool):
                            checked = value
                        else:
                            raw = str(value).strip().casefold()
                            on_state = str(widget.on_state() or "Yes")
                            if raw in {"off", "false", "0", "no", ""}:
                                checked = False
                            elif raw in {"on", "true", "1", "yes", on_state.casefold()}:
                                checked = True
                            else:
                                raise ValueError(
                                    f"Use a clear checked/unchecked value for checkbox '{name}'."
                                )
                        widget.field_value = widget.on_state() if checked else "Off"
                        expected_types[name] = "checkbox"
                        normalized[name] = checked
                    elif widget.field_type in (fitz.PDF_WIDGET_TYPE_COMBOBOX, fitz.PDF_WIDGET_TYPE_LISTBOX):
                        choice = str(value)
                        choices = list(widget.choice_values or [])
                        if choice not in choices:
                            raise ValueError(f"'{choice}' is not an allowed choice for field '{name}'.")
                        widget.field_value = choice
                        expected_types[name] = "choice"
                    else:
                        raise ValueError(f"Unsupported field type for '{name}'.")
                    widget.update()
                    updated.append(name)

            missing = sorted(set(normalized) - set(updated))
            if missing:
                raise ValueError("Unknown form field(s): " + ", ".join(missing))
            with atomic_output_path(destination) as temporary:
                doc.save(str(temporary), garbage=4, deflate=True)
                persisted = {}
                with fitz.open(str(temporary)) as check:
                    if len(check) != len(doc):
                        raise RuntimeError("Filled form failed page-count verification.")
                    for check_page in check:
                        for item in check_page.widgets() or []:
                            name = item.field_name
                            if name not in normalized:
                                continue
                            if item.field_type == fitz.PDF_WIDGET_TYPE_RADIOBUTTON:
                                value = item.field_value
                                if str(value) not in {"Off", "None", ""} and value is not False:
                                    persisted[name] = value
                                elif name not in persisted:
                                    persisted[name] = value
                            else:
                                persisted[name] = item.field_value
                for name, expected in normalized.items():
                    if name not in persisted:
                        raise RuntimeError(f"Filled field '{name}' was not preserved.")
                    kind = expected_types.get(name)
                    actual = persisted[name]
                    if kind == "text" and str(actual or "") != str(expected or ""):
                        raise RuntimeError(f"Filled value for '{name}' failed verification.")
                    if kind == "choice" and str(actual) != str(expected):
                        raise RuntimeError(f"Selected option for '{name}' failed verification.")
                    if kind == "checkbox":
                        actual_checked = str(actual).casefold() not in {"off", "false", "0", ""}
                        if actual_checked != bool(expected):
                            raise RuntimeError(f"Checkbox '{name}' failed verification.")
                    if kind == "radio" and str(actual) != str(expected):
                        raise RuntimeError(f"Selected radio option for '{name}' failed verification.")
        return {"path": destination, "updated_fields": updated, "updated_count": len(updated)}


    @staticmethod
    def validate_conformance(source, profile="2b", timeout=180):
        """Validate PDF/A or PDF/UA using the optional veraPDF CLI."""
        source = SmartPDF._source(source)
        profiles = {
            "1a", "1b", "2a", "2b", "2u", "3a", "3b", "3u",
            "4", "4e", "4f", "ua1", "ua2",
        }
        profile = str(profile).lower().strip()
        if profile not in profiles:
            raise ValueError("Choose a supported PDF/A or PDF/UA validation profile.")
        executable = (bundled_verapdf_cli() or shutil.which("verapdf") or shutil.which("verapdf.bat"))
        if not executable:
            raise FileNotFoundError(
                "veraPDF was not found. Install the veraPDF desktop/CLI package and add its CLI to PATH."
            )
        try:
            command = (
                f'"{executable}" -f {profile} "{source}"'
                if os.name == "nt" and str(executable).lower().endswith(".bat")
                else [executable, "-f", profile, str(source)]
            )
            # veraPDF/Java may create per-user configuration files. Redirect
            # its user profile to a temporary directory that is removed on exit.
            with tempfile.TemporaryDirectory(prefix="quillora-verapdf-") as profile_dir:
                profile_path = Path(profile_dir)
                roaming = profile_path / "Roaming"
                local = profile_path / "Local"
                roaming.mkdir()
                local.mkdir()
                environment = os.environ.copy()
                java_home_option = f'-Duser.home="{profile_path}"'
                existing_java_options = environment.get("JAVA_TOOL_OPTIONS", "").strip()
                environment["JAVA_TOOL_OPTIONS"] = (
                    (existing_java_options + " " + java_home_option).strip()
                )
                environment["APPDATA"] = str(roaming)
                environment["LOCALAPPDATA"] = str(local)
                environment["USERPROFILE"] = str(profile_path)
                environment["HOME"] = str(profile_path)
                completed = subprocess.run(
                    command,
                    shell=(os.name == "nt" and str(executable).lower().endswith(".bat")),
                    capture_output=True, text=True,
                    timeout=max(10, min(int(timeout), 600)),
                    check=False, env=environment,
                )
        except subprocess.TimeoutExpired as exc:
            raise TimeoutError("veraPDF validation exceeded the time limit.") from exc
        output = completed.stdout or ""
        try:
            root = ET.fromstring(output)
        except ET.ParseError as exc:
            detail = (completed.stderr or output or "No validator output")[-3000:]
            raise RuntimeError(f"Could not read veraPDF report: {detail}") from exc
        reports = root.findall(".//validationReport")
        if not reports:
            raise RuntimeError("veraPDF returned no validation report.")
        results = [{
            "profile": report.attrib.get("profileName", profile),
            "compliant": report.attrib.get("isCompliant", "false").lower() == "true",
            "statement": report.attrib.get("statement", ""),
        } for report in reports]
        return {
            "file": source.name, "profile": profile, "results": results,
            "compliant": all(item["compliant"] for item in results),
            "exit_code": completed.returncode,
            "report": output[-12000:],
            "note": "Validation only. A passing machine check does not replace human accessibility review, especially for PDF/UA.",
        }

    @staticmethod
    def external_validator_status():
        """Detect standards validators without claiming conformance."""
        return {
            "veraPDF": (bundled_verapdf_cli() or shutil.which("verapdf") or shutil.which("verapdf.bat")),
            "notes": "Bundled in the portable release; source builds may provide veraPDF on PATH. Availability is not conformance.",
        }
