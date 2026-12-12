import io
from pathlib import Path

import fitz
import pytesseract
from PIL import Image

class OCREngine:

    @staticmethod
    def check_tesseract():
        try:
            pytesseract.get_tesseract_version()
            return True
        except Exception:
            return False

    @staticmethod
    def extract_image_text(image_path, language="eng"):
        with Image.open(image_path) as image:
            return pytesseract.image_to_string(
                image,
                lang=language
            )

    @staticmethod
    def create_searchable_pdf(
        source,
        output,
        language="eng",
        dpi=200
    ):
        source_document = fitz.open(str(source))
        result = fitz.open()

        try:
            for page in source_document:

                pixmap = page.get_pixmap(
                    dpi=dpi,
                    alpha=False
                )

                image = Image.open(
                    io.BytesIO(pixmap.tobytes("png"))
                )

                try:
                    pdf_bytes = pytesseract.image_to_pdf_or_hocr(
                        image,
                        extension="pdf",
                        lang=language
                    )
                finally:
                    image.close()

                ocr_document = fitz.open(
                    "pdf",
                    pdf_bytes
                )

                try:
                    result.insert_pdf(ocr_document)
                finally:
                    ocr_document.close()

            result.save(
                str(output),
                garbage=3,
                deflate=True
            )

        finally:
            result.close()
            source_document.close()