"""Practical page-content editing helpers with explicit layout safeguards."""
from __future__ import annotations

from pathlib import Path
from collections import Counter
import html
import unicodedata

import pymupdf as fitz

from core.safe_io import atomic_output_path, validate_destination, validate_input_file
from core.font_manager import resolve_installed_font


def _standard_font(span):
    name = str((span or {}).get("font", "")).lower()
    bold = "bold" in name or "black" in name or "demi" in name
    italic = "italic" in name or "oblique" in name
    if "courier" in name or "mono" in name:
        return "hebi" if bold and italic else "hebo" if bold else "heit" if italic else "cour"
    return "hebi" if bold and italic else "hebo" if bold else "heit" if italic else "helv"


def _embedded_font_for_span(doc, page, span, replacement_text=''):
    """Return an embeddable source font buffer when the PDF contains one."""
    wanted = str((span or {}).get("font", "")).split("+")[-1].lower()
    if not wanted:
        return None, None
    for font_info in page.get_fonts(full=True):
        try:
            xref = int(font_info[0])
            base_name = str(font_info[3] or "").split("+")[-1].lower()
            if base_name != wanted:
                continue
            extracted = doc.extract_font(xref)
            if len(extracted) >= 4 and extracted[3]:
                font_buffer = extracted[3]
                if replacement_text:
                    try:
                        font = fitz.Font(fontbuffer=font_buffer)
                        if any(not char.isspace() and not font.has_glyph(ord(char)) for char in replacement_text):
                            continue
                    except Exception:
                        continue
                return f"qedit{xref}", font_buffer
        except Exception:
            continue
    return None, None


def _requires_complex_shaping(text):
    """Detect scripts that need HarfBuzz shaping or non-Latin font fallback."""
    for character in str(text):
        codepoint = ord(character)
        bidi = unicodedata.bidirectional(character)
        if bidi in {"R", "AL", "AN"} or unicodedata.combining(character):
            return True
        if codepoint > 0x024F:
            return True
    return False


def _insert_replacement_text(page, rect, text, fontname, fontsize, colour, rtl=False):
    """Insert complex-script text through Story/HarfBuzz, with safe fit checking."""
    lines = str(text).replace("\\r\\n", "\\n").replace("\\r", "\\n").split("\\n")
    markup = "<br/>".join(html.escape(line) for line in lines)
    rgb = "#{:02x}{:02x}{:02x}".format(
        *(max(0, min(255, round(channel * 255))) for channel in colour)
    )
    direction = "rtl" if rtl else "ltr"
    alignment = "right" if rtl else "left"
    css = (
        "body { margin: 0; padding: 0; } "
        f"p {{ margin: 0; padding: 0; color: {rgb}; direction: {direction}; "
        f"text-align: {alignment}; font-family: sans-serif; font-size: {fontsize}pt; }}"
    )
    result = page.insert_htmlbox(
        rect, f"<p>{markup}</p>", css=css, scale_low=0.75, overlay=True,
    )
    spare_height = result[0] if isinstance(result, tuple) else result
    if spare_height < 0:
        raise ValueError(
            "The complex-script replacement does not fit in the available area. "
            "Use shorter text or edit the source document."
        )
    return result


def _solid_background_colour(page, rect, minimum_ratio=0.62):
    """Estimate a nearby flat fill; reject image/gradient backgrounds conservatively."""
    sample_rect = (fitz.Rect(rect) + (-3, -2, 3, 2)) & page.rect
    pix = page.get_pixmap(clip=sample_rect, matrix=fitz.Matrix(2, 2), alpha=False)
    if pix.n < 3 or pix.width * pix.height < 16:
        raise ValueError("The text background is too small to reconstruct safely.")
    raw = pix.samples
    counts = Counter()
    totals = {}
    for offset in range(0, len(raw), pix.n):
        rgb = tuple(raw[offset + channel] for channel in range(3))
        bucket = tuple(channel // 16 for channel in rgb)
        counts[bucket] += 1
        if bucket not in totals:
            totals[bucket] = [0, 0, 0, 0]
        totals[bucket][0] += rgb[0]
        totals[bucket][1] += rgb[1]
        totals[bucket][2] += rgb[2]
        totals[bucket][3] += 1
    bucket, count = counts.most_common(1)[0]
    if count / (pix.width * pix.height) < minimum_ratio:
        raise ValueError(
            "The selected text is on a non-uniform background. "
            "Automatic background reconstruction was refused to avoid damaging artwork."
        )
    sums = totals[bucket]
    return tuple(round(sums[index] / sums[3] / 255, 4) for index in range(3))


def replace_text_with_style(source, output, old_text, new_text):
    """Replace searchable text using its embedded font when it is extractable.

    The source font size, colour and style are retained where possible. Text
    shaping, kerning, background reconstruction and exact line wrapping cannot
    be guaranteed; every edited page must be visually reviewed.
    """
    source = validate_input_file(source, suffixes=(".pdf",))
    destination = validate_destination(source, output)
    old_text, new_text = str(old_text).strip(), str(new_text)
    if not old_text or len(old_text) > 500 or len(new_text) > 2000:
        raise ValueError("Search phrase must be 1–500 characters; replacement is limited to 2,000.")
    replacements = 0
    with fitz.open(source) as doc:
        if doc.needs_pass:
            raise ValueError("Unlock the PDF before editing it.")
        for page in doc:
            matches = page.search_for(old_text)
            if not matches:
                continue

            # Capture style and line geometry before redaction changes the page.
            lines = []
            for block in page.get_text("dict").get("blocks", []):
                for line in block.get("lines", []):
                    line_rect = fitz.Rect(line.get("bbox", (0, 0, 0, 0)))
                    for span in line.get("spans", []):
                        span_rect = fitz.Rect(span.get("bbox", (0, 0, 0, 0)))
                        lines.append((span_rect, line_rect, span))

            plans = []
            for match in matches:
                candidates = []
                for span_rect, line_rect, span in lines:
                    intersection = span_rect & match
                    if not intersection.is_empty:
                        candidates.append((intersection.get_area(), line_rect, span))
                span = max(candidates, key=lambda item: item[0])[2] if candidates else {}
                line_rect = max(candidates, key=lambda item: item[0])[1] if candidates else match
                size = max(6.0, min(72.0, float(span.get("size", 11))))
                colour = int(span.get("color", 0))
                rgb = (((colour >> 16) & 255) / 255,
                       ((colour >> 8) & 255) / 255,
                       (colour & 255) / 255)
                complex_shaping = _requires_complex_shaping(new_text)
                font_alias, font_buffer = (
                    (None, None) if complex_shaping
                    else _embedded_font_for_span(doc, page, span, new_text)
                )
                installed_font = None
                if not font_buffer and not complex_shaping and span.get("font"):
                    installed_font = resolve_installed_font(span.get("font"))
                background = _solid_background_colour(page, match)
                plans.append((match, line_rect, size, rgb, _standard_font(span),
                              font_alias, font_buffer, installed_font, background, complex_shaping))

            for rect, *plan_tail in plans:
                background = plan_tail[-2]
                page.add_redact_annot(rect, fill=background)
            page.apply_redactions(images=0, graphics=0, text=0)
            page = doc.reload_page(page)

            for rect, line_rect, size, rgb, fallback_font, font_alias, font_buffer, installed_font, background, complex_shaping in plans:
                right_edge = max(rect.x1, line_rect.x1)
                available_width = max(4, page.rect.x1 - 12 - rect.x0)
                width = min(
                    available_width,
                    max(rect.width + 24, right_edge - rect.x0 + 8, rect.width * 1.5),
                )
                available_height = max(4, page.rect.y1 - 12 - rect.y0)
                height = min(
                    available_height,
                    max(rect.height * 2.2, line_rect.height * 1.8, size * 2.2),
                )
                expanded = fitz.Rect(rect.x0, rect.y0, rect.x0 + width, rect.y0 + height)
                fontname = fallback_font
                if font_alias and font_buffer:
                    try:
                        page.insert_font(fontname=font_alias, fontbuffer=font_buffer)
                        fontname = font_alias
                    except Exception:
                        fontname = fallback_font

                if installed_font and installed_font.get("path"):
                    try:
                        page.insert_font(fontname="qinstalled", fontfile=installed_font["path"])
                        fontname = "qinstalled"
                    except Exception:
                        installed_font = None

                fitted = False
                trial_size = size
                if complex_shaping:
                    first_strong = next(
                        (unicodedata.bidirectional(char) for char in new_text
                         if unicodedata.bidirectional(char) in {"L", "R", "AL"}),
                        "L",
                    )
                    _insert_replacement_text(
                        page, expanded, new_text, fontname, trial_size, rgb,
                        rtl=first_strong in {"R", "AL"},
                    )
                    fitted = True
                while not fitted and trial_size >= 5.25:
                    spare = page.insert_textbox(
                        expanded, new_text, fontname=fontname,
                        fontsize=trial_size, color=rgb, align=0, overlay=True,
                    )
                    if spare >= 0:
                        fitted = True
                        break
                    trial_size = round(trial_size - 0.75, 2)

                if not fitted and fontname != fallback_font:
                    # A subset font may not contain all replacement glyphs.
                    trial_size = size
                    while trial_size >= 5.25:
                        spare = page.insert_textbox(
                            expanded, new_text, fontname=fallback_font,
                            fontsize=trial_size, color=rgb, align=0, overlay=True,
                        )
                        if spare >= 0:
                            fitted = True
                            break
                        trial_size = round(trial_size - 0.75, 2)
                if not fitted:
                    raise ValueError(
                        "Replacement text does not fit safely in the available page area. "
                        "Use shorter text or edit the source document."
                    )
                replacements += 1

        if not replacements:
            raise ValueError("The phrase was not found in selectable PDF text.")
        with atomic_output_path(destination) as temporary:
            doc.save(temporary, garbage=4, deflate=True, clean=True)

    with fitz.open(destination) as check:
        if not len(check):
            destination.unlink(missing_ok=True)
            raise RuntimeError("Edited PDF failed output verification.")
        if old_text.casefold() in "\n".join(page.get_text("text") for page in check).casefold():
            destination.unlink(missing_ok=True)
            raise RuntimeError("Original text remains searchable after replacement.")
    return {
        "path": destination,
        "replacements": replacements,
        "font_used": "embedded or installed" if any(plan[5] or plan[7] for plan in plans) else "built-in fallback",
        "font_warning": "The exact source font was unavailable; Quillora used a built-in substitute. Glyph appearance and spacing may differ." if any(not plan[5] and not plan[6] and not plan[7] for plan in plans) else "",
        "note": "Quillora checks embedded fonts first, then rescans installed local fonts, then uses a built-in substitute. Review glyph appearance, backgrounds, spacing and line wrapping.",
    }


def replace_embedded_image(source, output, image_xref, replacement_image):
    """Replace a PDF image resource, retaining its existing placement geometry.

    A shared image resource can appear multiple times; all uses of that xref
    are replaced. The source file is never overwritten.
    """
    source = validate_input_file(source, suffixes=(".pdf",))
    replacement = validate_input_file(replacement_image, suffixes=(".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp"))
    destination = validate_destination(source, output)
    try:
        xref = int(image_xref)
    except (TypeError, ValueError) as exc:
        raise ValueError("Image reference must be a positive PDF object number.") from exc
    if xref <= 0:
        raise ValueError("Image reference must be a positive PDF object number.")
    found = False
    with fitz.open(source) as doc:
        if doc.needs_pass:
            raise ValueError("Unlock the PDF before editing it.")
        for page in doc:
            if any(item[0] == xref for item in page.get_images(full=True)):
                page.replace_image(xref, filename=str(replacement))
                found = True
        if not found:
            raise ValueError("The selected image reference was not found in this PDF.")
        with atomic_output_path(destination) as temporary:
            doc.save(temporary, garbage=4, deflate=True)
    with fitz.open(destination) as check:
        if not len(check):
            destination.unlink(missing_ok=True)
            raise RuntimeError("Edited PDF failed output verification.")
    return {"path": destination, "image_xref": xref,
            "note": "Placement geometry is retained; aspect ratio and visual fit may change. Shared uses of this image resource are all replaced."}



def list_image_placements(source):
    """List each visible image placement, including repeated uses of one xref."""
    source = validate_input_file(source, suffixes=(".pdf",))
    placements = []
    with fitz.open(source) as doc:
        if doc.needs_pass:
            raise ValueError("Unlock the PDF before inspecting images.")
        for page_number, page in enumerate(doc):
            soft_masks = {
                int(image[0]): int(image[1])
                for image in (page.get_images(full=True) or [])
                if len(image) > 1 and int(image[1] or 0) > 0
            }
            for index, item in enumerate(page.get_image_info(xrefs=True)):
                rect = fitz.Rect(item.get("bbox", (0, 0, 0, 0))) & page.rect
                if rect.is_empty:
                    continue
                xref = int(item.get("xref", 0))
                placements.append({
                    "page": page_number + 1, "placement": index + 1,
                    "xref": xref,
                    "soft_mask_xref": soft_masks.get(xref, 0),
                    "has_soft_mask": xref in soft_masks,
                    "bbox": [round(value, 2) for value in rect],
                    "width": int(item.get("width", 0)),
                    "height": int(item.get("height", 0)),
                })
    return placements


def replace_image_placement(source, output, page_number, placement_index, replacement_image):
    """Replace one image draw occurrence and remove its old pixels from the output.

    Redaction removes the selected image painting operation from this page before
    the replacement is inserted. Other placements sharing the same image object
    remain intact. Unreferenced image objects are garbage-collected on save.
    The source PDF is never modified.
    """
    source = validate_input_file(source, suffixes=(".pdf",))
    replacement = validate_input_file(
        replacement_image, suffixes=(".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp")
    )
    destination = validate_destination(source, output)
    page_number, placement_index = int(page_number), int(placement_index)
    with fitz.open(source) as doc:
        if doc.needs_pass:
            raise ValueError("Unlock the PDF before editing it.")
        if not 0 <= page_number < len(doc):
            raise IndexError("Invalid PDF page number.")
        page = doc[page_number]
        placements = page.get_image_info(xrefs=True)
        if not 0 <= placement_index < len(placements):
            raise IndexError("Invalid image placement number.")
        selected_xref = int(placements[placement_index].get("xref", 0) or 0)
        selected = placements[placement_index]
        transform = selected.get("transform")
        if transform and len(transform) >= 4 and (
            abs(float(transform[1])) > 0.001 or abs(float(transform[2])) > 0.001
        ):
            raise ValueError(
                "This image is rotated or sheared. The current placement editor only "
                "supports axis-aligned images; use an image-aware PDF editor for this placement."
            )
        rect = fitz.Rect(selected.get("bbox", (0, 0, 0, 0))) & page.rect
        if rect.is_empty:
            raise ValueError("The selected image placement has no visible page area.")
        text_overlaps = []
        for block in page.get_text("dict").get("blocks", []):
            for line in block.get("lines", []):
                for span in line.get("spans", []):
                    span_rect = fitz.Rect(span.get("bbox", (0, 0, 0, 0)))
                    if not span_rect.is_empty and span_rect.intersects(rect):
                        text_overlaps.append(span.get("text", "")[:40])
        if text_overlaps:
            raise ValueError(
                "The selected image overlaps selectable text. Replacement was stopped "
                "to avoid covering or damaging that text."
            )
        drawing_overlaps = []
        for drawing in page.get_drawings():
            drawing_rect = fitz.Rect(drawing.get("rect", (0, 0, 0, 0)))
            if not drawing_rect.is_empty and drawing_rect.intersects(rect):
                drawing_overlaps.append(drawing_rect)
        if drawing_overlaps:
            raise ValueError(
                "The selected image overlaps vector artwork or drawing content. "
                "Replacement was stopped because that artwork cannot yet be reconstructed safely."
            )
        for annotation in page.annots() or []:
            if fitz.Rect(annotation.rect).intersects(rect):
                raise ValueError(
                    "The selected image overlaps a page annotation. Move or remove the annotation "
                    "before replacing this image."
                )
        overlaps = []
        for index, info in enumerate(placements):
            if index == placement_index:
                continue
            other = fitz.Rect(info.get("bbox", (0, 0, 0, 0))) & page.rect
            if not other.is_empty and other.intersects(rect):
                overlaps.append(index + 1)
        if overlaps:
            raise ValueError(
                "The selected image overlaps another image placement "
                + ", ".join(str(value) for value in overlaps)
                + ". Replacement was stopped to avoid removing neighbouring image content."
            )

        # Remove the selected image paint operation rather than drawing a cover
        # over it. This prevents the original pixels from remaining underneath.
        page.add_redact_annot(rect, fill=(1, 1, 1))
        page.apply_redactions(
            images=getattr(fitz, "PDF_REDACT_IMAGE_REMOVE", 2),
            graphics=0,
            text=0,
        )
        page = doc.reload_page(page)
        if selected_xref > 0:
            still_used = any(
                int(info.get("xref", 0) or 0) == selected_xref
                for other_page in doc
                for info in other_page.get_image_info(xrefs=True)
            )
            if not still_used:
                # Replace the now-unreferenced image object with a transparent
                # pixel so its original embedded bytes cannot be extracted.
                page.delete_image(selected_xref)
                page = doc.reload_page(page)
        page.insert_image(rect, filename=str(replacement), keep_proportion=True, overlay=True)
        with atomic_output_path(destination) as temporary:
            doc.save(temporary, garbage=4, deflate=True, clean=True)

    with fitz.open(destination) as check:
        if not len(check) or page_number >= len(check):
            destination.unlink(missing_ok=True)
            raise RuntimeError("Edited PDF failed output verification.")
        if not check[page_number].get_image_info(xrefs=True):
            destination.unlink(missing_ok=True)
            raise RuntimeError("Replacement image is missing from the saved output.")

    return {
        "path": destination, "page": page_number + 1,
        "placement": placement_index + 1, "bbox": tuple(rect),
        "note": (
            "The selected image occurrence was removed from the output page before "
            "the replacement was inserted. Other uses of a shared image remain. "
            "The original input PDF is preserved unchanged."
        ),
    }
