"""Local Tesseract OCR with validation and atomic searchable-PDF output."""
from __future__ import annotations

import io
from pathlib import Path

import pymupdf as fitz
import pytesseract
from PIL import Image

from core.safe_io import atomic_output_path, validate_destination, validate_input_file
from core.bundled_tools import bundled_executable


class OCREngine:
    @staticmethod
    def check_tesseract():
        bundled = bundled_executable('tesseract', 'tesseract.exe')
        if bundled:
            pytesseract.pytesseract.tesseract_cmd = bundled
        try:
            pytesseract.get_tesseract_version()
            return True
        except Exception:
            return False

    @staticmethod
    def available_languages():
        if not OCREngine.check_tesseract():
            return []
        try:
            return sorted(pytesseract.get_languages(config=""))
        except Exception:
            return []

    @staticmethod
    def _validate_language(language):
        if language not in OCREngine.available_languages():
            raise ValueError(
                f"OCR language '{language}' is not installed in Tesseract."
            )

    @staticmethod
    def extract_image_text(image_path, language="eng"):
        source = validate_input_file(
            image_path, suffixes=(".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff")
        )
        OCREngine._validate_language(language)
        with Image.open(source) as image:
            image.verify()
        with Image.open(source) as image:
            return pytesseract.image_to_string(image, lang=language)

    @staticmethod
    def create_searchable_pdf(source, output, language="eng", dpi=200):
        source = validate_input_file(source, suffixes=(".pdf",))
        destination = validate_destination(source, output)
        if not 100 <= int(dpi) <= 400:
            raise ValueError("OCR resolution must be between 100 and 400 DPI.")
        OCREngine._validate_language(language)

        result = fitz.open()
        try:
            with fitz.open(str(source)) as source_document:
                if source_document.needs_pass:
                    raise ValueError("This PDF is password protected.")
                if len(source_document) == 0:
                    raise ValueError("The PDF contains no pages.")
                for page in source_document:
                    pixmap = page.get_pixmap(dpi=int(dpi), alpha=False)
                    with Image.open(io.BytesIO(pixmap.tobytes("png"))) as image:
                        pdf_bytes = pytesseract.image_to_pdf_or_hocr(
                            image, extension="pdf", lang=language
                        )
                    with fitz.open("pdf", pdf_bytes) as ocr_document:
                        result.insert_pdf(ocr_document)

            with atomic_output_path(destination) as temporary:
                result.save(str(temporary), garbage=3, deflate=True)
        finally:
            result.close()
        return destination
