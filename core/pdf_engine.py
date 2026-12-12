from pathlib import Path
import fitz

class PDFEngine:

    @staticmethod
    def open_pdf(path):
        return fitz.open(str(path))

    @staticmethod
    def page_count(path):
        with fitz.open(str(path)) as document:
            return len(document)

    @staticmethod
    def extract_text(path):
        with fitz.open(str(path)) as document:
            return "\n".join(
                page.get_text() for page in document
            )

    @staticmethod
    def render_page(path, page_number, zoom=1.5):
        with fitz.open(str(path)) as document:

            if not 0 <= page_number < len(document):
                raise IndexError("Invalid PDF page number.")

            page = document[page_number]

            pixmap = page.get_pixmap(
                matrix=fitz.Matrix(zoom, zoom),
                alpha=False
            )

            return pixmap.tobytes("png")

    @staticmethod
    def merge_pdfs(files, output):
        if len(files) < 2:
            raise ValueError("Select at least two PDF files.")

        result = fitz.open()

        try:
            for file in files:
                with fitz.open(str(file)) as source:
                    result.insert_pdf(source)

            result.save(str(output), garbage=3, deflate=True)
        finally:
            result.close()

    @staticmethod
    def split_pdf(source, output_directory):
        output_directory = Path(output_directory)
        output_directory.mkdir(parents=True, exist_ok=True)

        results = []

        with fitz.open(str(source)) as document:

            for index in range(len(document)):
                output = fitz.open()

                try:
                    output.insert_pdf(
                        document,
                        from_page=index,
                        to_page=index
                    )

                    destination = (
                        output_directory /
                        f"page_{index + 1}.pdf"
                    )

                    output.save(str(destination))
                    results.append(destination)

                finally:
                    output.close()

        return results

    @staticmethod
    def rotate_page(source, output, page_number, degrees=90):
        with fitz.open(str(source)) as document:

            if not 0 <= page_number < len(document):
                raise IndexError("Invalid PDF page number.")

            page = document[page_number]

            page.set_rotation(
                (page.rotation + degrees) % 360
            )

            document.save(str(output), garbage=3, deflate=True)

    @staticmethod
    def reorder_pages(source, output, page_order):
        with fitz.open(str(source)) as document:

            if sorted(page_order) != list(range(len(document))):
                raise ValueError(
                    "Page order must contain every page exactly once."
                )

            document.select(page_order)
            document.save(str(output), garbage=3, deflate=True)

    @staticmethod
    def compress_pdf(source, output):
        with fitz.open(str(source)) as document:
            document.save(
                str(output),
                garbage=4,
                deflate=True,
                deflate_images=True,
                deflate_fonts=True
            )

    @staticmethod
    def pdf_to_images(source, output_directory, dpi=150):
        output_directory = Path(output_directory)
        output_directory.mkdir(parents=True, exist_ok=True)

        results = []

        with fitz.open(str(source)) as document:

            for index, page in enumerate(document):

                pixmap = page.get_pixmap(
                    dpi=dpi,
                    alpha=False
                )

                destination = (
                    output_directory /
                    f"page_{index + 1}.png"
                )

                pixmap.save(str(destination))
                results.append(destination)

        return results

    @staticmethod
    def images_to_pdf(images, output):
        if not images:
            raise ValueError("No images selected.")

        document = fitz.open()

        try:
            for image in images:

                image_document = fitz.open(str(image))

                try:
                    pdf_bytes = image_document.convert_to_pdf()
                finally:
                    image_document.close()

                page_document = fitz.open(
                    "pdf",
                    pdf_bytes
                )

                try:
                    document.insert_pdf(page_document)
                finally:
                    page_document.close()

            document.save(str(output), garbage=3, deflate=True)

        finally:
            document.close()

    @staticmethod
    def protect_pdf(source, output, password):
        if not password:
            raise ValueError("Password cannot be empty.")

        with fitz.open(str(source)) as document:
            document.save(
                str(output),
                encryption=fitz.PDF_ENCRYPT_AES_256,
                owner_pw=password,
                user_pw=password
            )