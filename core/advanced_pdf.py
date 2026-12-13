"""Advanced, local PDF operations with validated and atomic output files."""
from __future__ import annotations

from pathlib import Path
import pymupdf as fitz

from core.safe_io import atomic_output_path, validate_destination, validate_input_file


class AdvancedPDF:
    @staticmethod
    def _source(path):
        return validate_input_file(path, suffixes=(".pdf",))

    @staticmethod
    def _destination(source, output):
        return validate_destination(source, output)

    @staticmethod
    def extract_pages(source, output, page_indexes):
        source = AdvancedPDF._source(source)
        destination = AdvancedPDF._destination(source, output)
        indexes = [int(i) for i in page_indexes]
        with fitz.open(source) as doc:
            if doc.needs_pass:
                raise ValueError("This PDF is password protected.")
            if not indexes or len(indexes) != len(set(indexes)):
                raise ValueError("Choose unique page indexes.")
            if min(indexes) < 0 or max(indexes) >= len(doc):
                raise IndexError("A selected page is outside the document.")
            doc.select(indexes)
            with atomic_output_path(destination) as temp:
                doc.save(str(temp), garbage=4, deflate=True)
        return destination

    @staticmethod
    def insert_pages(source, insert_from, output, at_page):
        source = AdvancedPDF._source(source)
        insert_from = AdvancedPDF._source(insert_from)
        destination = AdvancedPDF._destination(source, output)
        if source == insert_from:
            raise ValueError("Choose a different PDF to insert.")
        with fitz.open(source) as doc, fitz.open(insert_from) as extra:
            if doc.needs_pass or extra.needs_pass:
                raise ValueError("Unlock password-protected PDFs before inserting pages.")
            if not 0 <= int(at_page) <= len(doc):
                raise IndexError("Insertion position is outside the document.")
            doc.insert_pdf(extra, start_at=int(at_page))
            with atomic_output_path(destination) as temp:
                doc.save(str(temp), garbage=4, deflate=True)
        return destination

    @staticmethod
    def crop_pages(source, output, crops):
        source = AdvancedPDF._source(source)
        destination = AdvancedPDF._destination(source, output)
        with fitz.open(source) as doc:
            if doc.needs_pass:
                raise ValueError("This PDF is password protected.")
            for raw_index, raw_rect in crops.items():
                index = int(raw_index)
                if not 0 <= index < len(doc):
                    raise IndexError(f"Invalid page index: {index}")
                rect = fitz.Rect(*raw_rect)
                bounds = doc[index].rect
                if rect.is_empty or not bounds.contains(rect):
                    raise ValueError(f"Crop rectangle for page {index + 1} is outside page bounds.")
                doc[index].set_cropbox(rect)
            with atomic_output_path(destination) as temp:
                doc.save(str(temp), garbage=4, deflate=True)
        return destination

    @staticmethod
    def add_watermark(source, output, text, font_size=30):
        source = AdvancedPDF._source(source)
        destination = AdvancedPDF._destination(source, output)
        if not text or len(text) > 200:
            raise ValueError("Watermark text must contain 1–200 characters.")
        if not 8 <= int(font_size) <= 96:
            raise ValueError("Watermark font size must be between 8 and 96.")
        with fitz.open(source) as doc:
            if doc.needs_pass:
                raise ValueError("This PDF is password protected.")
            for page in doc:
                rect = page.rect
                box = fitz.Rect(rect.width * .12, rect.height * .42,
                                rect.width * .88, rect.height * .58)
                page.insert_textbox(box, text, fontname="helv",
                                    fontsize=int(font_size),
                                    color=(0.78, 0.82, 0.88),
                                    align=1, overlay=True)
            with atomic_output_path(destination) as temp:
                doc.save(str(temp), garbage=4, deflate=True)
        return destination

    @staticmethod
    def add_page_numbers(source, output, start=1):
        source = AdvancedPDF._source(source)
        destination = AdvancedPDF._destination(source, output)
        with fitz.open(source) as doc:
            if doc.needs_pass:
                raise ValueError("This PDF is password protected.")
            for index, page in enumerate(doc):
                rect = page.rect
                page.insert_text((rect.width - 55, rect.height - 22),
                                 str(int(start) + index), fontsize=9,
                                 fontname="helv", color=(0.25, 0.3, 0.38))
            with atomic_output_path(destination) as temp:
                doc.save(str(temp), garbage=4, deflate=True)
        return destination

    @staticmethod
    def set_metadata(source, output, metadata):
        source = AdvancedPDF._source(source)
        destination = AdvancedPDF._destination(source, output)
        allowed = {"title", "author", "subject", "keywords", "creator",
                   "producer", "creationDate", "modDate", "trapped"}
        if set(metadata) - allowed:
            raise ValueError("Unsupported PDF metadata field.")
        with fitz.open(source) as doc:
            if doc.needs_pass:
                raise ValueError("This PDF is password protected.")
            current = doc.metadata or {}
            safe_metadata = {key: str(current.get(key) or "") for key in allowed}
            safe_metadata.update({key: str(value) for key, value in metadata.items()})
            doc.set_metadata(safe_metadata)
            with atomic_output_path(destination) as temp:
                doc.save(str(temp), garbage=4, deflate=True)
        return destination

    @staticmethod
    def get_metadata(source):
        source = AdvancedPDF._source(source)
        with fitz.open(source) as doc:
            if doc.needs_pass:
                raise ValueError("This PDF is password protected.")
            return dict(doc.metadata or {})

    @staticmethod
    def set_bookmarks(source, output, toc):
        source = AdvancedPDF._source(source)
        destination = AdvancedPDF._destination(source, output)
        with fitz.open(source) as doc:
            if doc.needs_pass:
                raise ValueError("This PDF is password protected.")
            if not toc:
                raise ValueError("At least one bookmark is required.")
            for entry in toc:
                if len(entry) < 3 or not 1 <= int(entry[2]) <= len(doc):
                    raise ValueError("Each bookmark must target a valid page.")
            doc.set_toc(toc)
            with atomic_output_path(destination) as temp:
                doc.save(str(temp), garbage=4, deflate=True)
        return destination

    @staticmethod
    def search_text(source, query):
        source = AdvancedPDF._source(source)
        if not query:
            raise ValueError("Enter text to search for.")
        matches = []
        with fitz.open(source) as doc:
            if doc.needs_pass:
                raise ValueError("This PDF is password protected.")
            for page_index, page in enumerate(doc):
                for rect in page.search_for(query):
                    matches.append({"page": page_index, "rect": tuple(rect)})
        return matches

    @staticmethod
    def redact_text(source, output, terms):
        """Permanently remove matching text and overlapping pixels/graphics."""
        source = AdvancedPDF._source(source)
        destination = AdvancedPDF._destination(source, output)
        needles = [str(term).strip() for term in terms if str(term).strip()]
        if not needles:
            raise ValueError("Provide at least one phrase to redact.")
        with fitz.open(source) as doc:
            if doc.needs_pass:
                raise ValueError("This PDF is password protected.")
            found = 0
            for page in doc:
                page_matches = 0
                for term in needles:
                    for rect in page.search_for(term):
                        page.add_redact_annot(rect, fill=(0, 0, 0))
                        found += 1
                        page_matches += 1
                if page_matches:
                    page.apply_redactions(images=2, graphics=1, text=0)
            if not found:
                raise ValueError("No matching text was found; no output was created.")
            with atomic_output_path(destination) as temp:
                doc.save(str(temp), garbage=4, deflate=True)
        return destination
