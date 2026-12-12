"""Practical page-content editing helpers with explicit layout safeguards."""
from __future__ import annotations

from pathlib import Path

import fitz

from core.safe_io import atomic_output_path, validate_destination, validate_input_file


def _standard_font(span):
    name = str((span or {}).get("font", "")).lower()
    bold = "bold" in name or "black" in name or "demi" in name
    italic = "italic" in name or "oblique" in name
    if "courier" in name or "mono" in name:
        return "hebi" if bold and italic else "hebo" if bold else "heit" if italic else "cour"
    return "hebi" if bold and italic else "hebo" if bold else "heit" if italic else "helv"


def replace_text_with_style(source, output, old_text, new_text):
    """Replace a phrase while retaining approximate original size, colour and style.

    PDF font embedding, kerning and complex text shaping are not guaranteed to
    survive a replacement. The output must be visually reviewed.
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
            spans = []
            for block in page.get_text("dict").get("blocks", []):
                for line in block.get("lines", []):
                    for span in line.get("spans", []):
                        rect = fitz.Rect(span["bbox"])
                        if any(rect.intersects(match) for match in matches):
                            spans.append(span)
            span = spans[0] if spans else {}
            size = max(6.0, min(72.0, float(span.get("size", 11))))
            colour = int(span.get("color", 0))
            rgb = (((colour >> 16) & 255) / 255, ((colour >> 8) & 255) / 255, (colour & 255) / 255)
            font = _standard_font(span)
            for rect in matches:
                page.add_redact_annot(rect, fill=(1, 1, 1))
            page.apply_redactions(images=0, graphics=0, text=0)
            page = doc.reload_page(page)
            for rect in matches:
                expanded = fitz.Rect(rect.x0, rect.y0, max(rect.x1, rect.x0 + 4), max(rect.y1, rect.y0 + size * 1.5))
                result = page.insert_textbox(
                    expanded, new_text, fontname=font, fontsize=size,
                    color=rgb, align=0, overlay=True,
                )
                if result < 0:
                    # A larger box prevents clipping; it may overlap nearby content.
                    expanded.x1 = min(page.rect.x1 - 8, expanded.x0 + max(rect.width * 1.8, 160))
                    expanded.y1 = min(page.rect.y1 - 8, expanded.y0 + size * 2.5)
                    page.insert_textbox(expanded, new_text, fontname=font,
                                        fontsize=size, color=rgb, align=0, overlay=True)
                replacements += 1
        if not replacements:
            raise ValueError("The phrase was not found in selectable PDF text.")
        with atomic_output_path(destination) as temporary:
            doc.save(temporary, garbage=4, deflate=True)
    return {"path": destination, "replacements": replacements,
            "note": "Original font embedding and exact line wrapping are not guaranteed. Inspect every edited page."}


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
            for index, item in enumerate(page.get_image_info(xrefs=True)):
                rect = fitz.Rect(item.get("bbox", (0, 0, 0, 0))) & page.rect
                if rect.is_empty:
                    continue
                placements.append({
                    "page": page_number + 1, "placement": index + 1,
                    "xref": int(item.get("xref", 0)),
                    "bbox": [round(value, 2) for value in rect],
                    "width": int(item.get("width", 0)),
                    "height": int(item.get("height", 0)),
                })
    return placements


def replace_image_placement(source, output, page_number, placement_index, replacement_image):
    """Visually replace one image placement without changing other uses of its xref.

    The replacement is an opaque visual cover and overlay. The original image
    bytes may remain recoverable from the PDF's object history; this is not a
    secure erasure operation.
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
        rect = fitz.Rect(placements[placement_index].get("bbox", (0, 0, 0, 0))) & page.rect
        if rect.is_empty:
            raise ValueError("The selected image placement has no visible page area.")
        page.draw_rect(rect, color=None, fill=(1, 1, 1), overlay=True)
        page.insert_image(rect, filename=str(replacement), keep_proportion=True, overlay=True)
        with atomic_output_path(destination) as temporary:
            doc.save(temporary, garbage=4, deflate=True)
    with fitz.open(destination) as check:
        if not len(check):
            destination.unlink(missing_ok=True)
            raise RuntimeError("Edited PDF failed output verification.")
    return {
        "path": destination, "page": page_number + 1,
        "placement": placement_index + 1, "bbox": tuple(rect),
        "note": "Only the selected visible placement is covered. The original image object may remain extractable; use a dedicated sanitization workflow before sharing sensitive files.",
    }
