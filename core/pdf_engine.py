"""Validated PDF operations with atomic output replacement."""
from __future__ import annotations

from pathlib import Path
import pymupdf as fitz

from core.safe_io import atomic_output_path, validate_destination, validate_input_file


class PDFEngine:
    @staticmethod
    def _pdf(path: str | Path) -> Path:
        return validate_input_file(path, suffixes=(".pdf",))

    @staticmethod
    def open_pdf(path):
        return fitz.open(str(PDFEngine._pdf(path)))

    @staticmethod
    def page_count(path):
        with fitz.open(str(PDFEngine._pdf(path))) as document:
            return len(document)

    @staticmethod
    def extract_text(path):
        with fitz.open(str(PDFEngine._pdf(path))) as document:
            if document.needs_pass:
                raise ValueError("This PDF is password protected.")
            return "\n".join(page.get_text() for page in document)

    @staticmethod
    def render_page(path, page_number, zoom=1.5):
        if not 0.25 <= float(zoom) <= 5.0:
            raise ValueError("Zoom must be between 0.25 and 5.0.")
        with fitz.open(str(PDFEngine._pdf(path))) as document:
            if document.needs_pass:
                raise ValueError("This PDF is password protected.")
            if not 0 <= int(page_number) < len(document):
                raise IndexError("Invalid PDF page number.")
            pix = document[int(page_number)].get_pixmap(
                matrix=fitz.Matrix(zoom, zoom), alpha=False
            )
            return pix.tobytes("png")

    @staticmethod
    def merge_pdfs(files, output):
        if len(files) < 2:
            raise ValueError("Select at least two PDF files.")
        sources = [PDFEngine._pdf(file) for file in files]
        destination = Path(output).expanduser().resolve()
        destination.parent.mkdir(parents=True, exist_ok=True)
        if destination in sources:
            raise ValueError("The output cannot replace an input PDF.")
        result = fitz.open()
        try:
            for source_path in sources:
                with fitz.open(str(source_path)) as source:
                    if source.needs_pass:
                        raise ValueError(f"Password-protected PDF requires a password: {source_path.name}")
                    result.insert_pdf(source)
            with atomic_output_path(destination) as temporary:
                result.save(str(temporary), garbage=3, deflate=True)
        finally:
            result.close()
        return destination

    @staticmethod
    def split_pdf(source, output_directory):
        source = PDFEngine._pdf(source)
        folder = Path(output_directory).expanduser().resolve()
        folder.mkdir(parents=True, exist_ok=True)
        results = []
        with fitz.open(str(source)) as document:
            if document.needs_pass:
                raise ValueError("This PDF is password protected.")
            for index in range(len(document)):
                page_doc = fitz.open()
                try:
                    page_doc.insert_pdf(document, from_page=index, to_page=index)
                    destination = folder / f"{source.stem}_page_{index + 1:04d}.pdf"
                    with atomic_output_path(destination) as temporary:
                        page_doc.save(str(temporary), garbage=3, deflate=True)
                    results.append(destination)
                finally:
                    page_doc.close()
        return results

    @staticmethod
    def rotate_page(source, output, page_number, degrees=90):
        source = PDFEngine._pdf(source)
        destination = validate_destination(source, output)
        if int(degrees) % 90:
            raise ValueError("Rotation must be a multiple of 90 degrees.")
        with fitz.open(str(source)) as document:
            if document.needs_pass:
                raise ValueError("This PDF is password protected.")
            if not 0 <= int(page_number) < len(document):
                raise IndexError("Invalid PDF page number.")
            page = document[int(page_number)]
            page.set_rotation((page.rotation + int(degrees)) % 360)
            with atomic_output_path(destination) as temporary:
                document.save(str(temporary), garbage=3, deflate=True)
        return destination

    @staticmethod
    def reorder_pages(source, output, page_order):
        source = PDFEngine._pdf(source)
        destination = validate_destination(source, output)
        with fitz.open(str(source)) as document:
            if sorted(page_order) != list(range(len(document))):
                raise ValueError("Page order must contain every page exactly once.")
            document.select(page_order)
            with atomic_output_path(destination) as temporary:
                document.save(str(temporary), garbage=3, deflate=True)
        return destination

    @staticmethod
    def delete_pages(source, output, page_numbers):
        source = PDFEngine._pdf(source)
        destination = validate_destination(source, output)
        indexes = sorted({int(index) for index in page_numbers})
        with fitz.open(str(source)) as document:
            if not indexes or indexes[0] < 0 or indexes[-1] >= len(document):
                raise ValueError("Select one or more valid page indexes.")
            if len(indexes) == len(document):
                raise ValueError("A PDF must retain at least one page.")
            for index in reversed(indexes):
                document.delete_page(index)
            with atomic_output_path(destination) as temporary:
                document.save(str(temporary), garbage=3, deflate=True)
        return destination

    @staticmethod
    def compress_pdf(source, output):
        source = PDFEngine._pdf(source)
        destination = validate_destination(source, output)
        with fitz.open(str(source)) as document:
            if document.needs_pass:
                raise ValueError("This PDF is password protected.")
            with atomic_output_path(destination) as temporary:
                document.save(
                    str(temporary), garbage=4, deflate=True,
                    deflate_images=True, deflate_fonts=True
                )
        return destination

    @staticmethod
    def pdf_to_images(source, output_directory, dpi=150):
        source = PDFEngine._pdf(source)
        if not 72 <= int(dpi) <= 600:
            raise ValueError("Image export DPI must be between 72 and 600.")
        folder = Path(output_directory).expanduser().resolve()
        folder.mkdir(parents=True, exist_ok=True)
        results = []
        with fitz.open(str(source)) as document:
            if document.needs_pass:
                raise ValueError("This PDF is password protected.")
            for index, page in enumerate(document):
                pix = page.get_pixmap(dpi=int(dpi), alpha=False)
                destination = folder / f"{source.stem}_page_{index + 1:04d}.png"
                with atomic_output_path(destination) as temporary:
                    pix.save(str(temporary))
                results.append(destination)
        return results

    @staticmethod
    def images_to_pdf(images, output):
        if not images:
            raise ValueError("No images selected.")
        image_paths = [
            validate_input_file(p, suffixes=(".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff"))
            for p in images
        ]
        destination = Path(output).expanduser().resolve()
        destination.parent.mkdir(parents=True, exist_ok=True)
        if destination in image_paths:
            raise ValueError("The output cannot replace an input image.")
        document = fitz.open()
        try:
            for image_path in image_paths:
                with fitz.open(str(image_path)) as image_document:
                    pdf_bytes = image_document.convert_to_pdf()
                with fitz.open("pdf", pdf_bytes) as page_document:
                    document.insert_pdf(page_document)
            with atomic_output_path(destination) as temporary:
                document.save(str(temporary), garbage=3, deflate=True)
        finally:
            document.close()
        return destination

    @staticmethod
    def protect_pdf(source, output, password):
        source = PDFEngine._pdf(source)
        destination = validate_destination(source, output)
        if not password or len(password) < 4:
            raise ValueError("Choose a password containing at least 4 characters.")
        with fitz.open(str(source)) as document:
            if document.needs_pass:
                raise ValueError("This PDF is already password protected.")
            with atomic_output_path(destination) as temporary:
                document.save(
                    str(temporary), encryption=fitz.PDF_ENCRYPT_AES_256,
                    owner_pw=password, user_pw=password,
                    garbage=3, deflate=True
                )
        return destination
