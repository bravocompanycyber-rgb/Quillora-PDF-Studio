"""Permanent text and region redaction."""
from __future__ import annotations
from pathlib import Path
import fitz

def redact_regions(source, output, regions, fill=(0, 0, 0)):
    src, out = Path(source), Path(output)
    if not regions:
        raise ValueError("No redaction regions were provided.")
    doc = fitz.open(src)
    applied = 0
    try:
        for item in regions:
            page_no = int(item["page"])
            if page_no < 1 or page_no > doc.page_count:
                raise ValueError(f"Page {page_no} is out of range (1–{doc.page_count}).")
            x0, y0, x1, y1 = (float(v) for v in item["rect"])
            if x1 <= x0 or y1 <= y0:
                raise ValueError("Each redaction rectangle must have positive width and height.")
            doc[page_no - 1].add_redact_annot(fitz.Rect(x0, y0, x1, y1), fill=fill)
            applied += 1
        for page in doc:
            page.apply_redactions(images=fitz.PDF_REDACT_IMAGE_PIXELS)
        doc.save(out, garbage=4, deflate=True, clean=True)
    finally:
        doc.close()
    return {"output": str(out), "regions_applied": applied}

def smart_redact_text(source, output, terms, whole_words=False):
    phrases = [t.strip() for t in terms if t and str(t).strip()]
    if not phrases:
        raise ValueError("Provide at least one phrase to redact.")
    doc = fitz.open(source)
    hits = 0
    try:
        for page in doc:
            for phrase in phrases:
                for rect in page.search_for(phrase):
                    page.add_redact_annot(rect, fill=(0, 0, 0))
                    hits += 1
            page.apply_redactions(images=fitz.PDF_REDACT_IMAGE_PIXELS)
        doc.save(output, garbage=4, deflate=True, clean=True)
    finally:
        doc.close()
    return {"output": str(output), "matches_redacted": hits, "phrases": phrases}
