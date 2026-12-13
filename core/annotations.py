"""PDF annotations written to safe output copies."""
from pathlib import Path
import pymupdf as fitz

from core.safe_io import atomic_output_path, validate_destination, validate_input_file


def _open_source(source):
    return validate_input_file(source, suffixes=(".pdf",))


def add_highlight(source, output, page_number, rect):
    source = _open_source(source)
    destination = validate_destination(source, output)
    with fitz.open(source) as document:
        if document.needs_pass:
            raise ValueError("This PDF is password protected.")
        if not 0 <= int(page_number) < len(document):
            raise IndexError("Invalid PDF page number.")
        page = document[int(page_number)]
        area = fitz.Rect(*rect)
        if area.is_empty or not page.rect.contains(area):
            raise ValueError("Highlight rectangle is outside the page.")
        annotation = page.add_highlight_annot(area)
        annotation.update()
        with atomic_output_path(destination) as temporary:
            document.save(str(temporary), garbage=4, deflate=True)
    return destination


def add_note(source, output, page_number, position, text):
    source = _open_source(source)
    destination = validate_destination(source, output)
    if not text or len(text) > 10000:
        raise ValueError("Note text must contain 1–10,000 characters.")
    with fitz.open(source) as document:
        if document.needs_pass:
            raise ValueError("This PDF is password protected.")
        if not 0 <= int(page_number) < len(document):
            raise IndexError("Invalid PDF page number.")
        point = fitz.Point(*position)
        if not document[int(page_number)].rect.contains(point):
            raise ValueError("Note position is outside the page.")
        annotation = document[int(page_number)].add_text_annot(point, text)
        annotation.update()
        with atomic_output_path(destination) as temporary:
            document.save(str(temporary), garbage=4, deflate=True)
    return destination
