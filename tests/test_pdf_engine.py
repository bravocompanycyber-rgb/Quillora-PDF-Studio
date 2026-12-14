import pymupdf as fitz
import pytest

from core.pdf_engine import PDFEngine

def create_test_pdf(path, pages=1):
    document = fitz.open()

    for index in range(pages):
        page = document.new_page()
        page.insert_text(
            (72, 72),
            f"Quillora Test Document Page {index + 1}"
        )

    document.save(str(path))
    document.close()

def test_pdf_page_count(tmp_path):
    path = tmp_path / "test.pdf"
    create_test_pdf(path, 2)

    assert PDFEngine.page_count(path) == 2

def test_pdf_text_extraction(tmp_path):
    path = tmp_path / "test.pdf"
    create_test_pdf(path)

    text = PDFEngine.extract_text(path)

    assert "Quillora Test Document" in text

def test_pdf_render(tmp_path):
    path = tmp_path / "test.pdf"
    create_test_pdf(path)

    image = PDFEngine.render_page(path, 0)

    assert image.startswith(b"\x89PNG")

def test_pdf_split(tmp_path):
    path = tmp_path / "test.pdf"
    create_test_pdf(path, 3)

    output = tmp_path / "split"

    results = PDFEngine.split_pdf(path, output)

    assert len(results) == 3

def test_pdf_merge(tmp_path):
    first = tmp_path / "first.pdf"
    second = tmp_path / "second.pdf"
    output = tmp_path / "merged.pdf"

    create_test_pdf(first)
    create_test_pdf(second)

    PDFEngine.merge_pdfs([first, second], output)

    assert PDFEngine.page_count(output) == 2

def test_pdf_reorder(tmp_path):
    source = tmp_path / "source.pdf"
    output = tmp_path / "reordered.pdf"

    create_test_pdf(source, 3)

    PDFEngine.reorder_pages(source, output, [2, 0, 1])

    assert PDFEngine.page_count(output) == 3

def test_pdf_rotation(tmp_path):
    source = tmp_path / "source.pdf"
    output = tmp_path / "rotated.pdf"

    create_test_pdf(source)

    PDFEngine.rotate_page(source, output, 0, 90)

    with fitz.open(output) as document:
        assert document[0].rotation == 90

def test_invalid_reorder(tmp_path):
    source = tmp_path / "source.pdf"
    output = tmp_path / "output.pdf"

    create_test_pdf(source, 2)

    with pytest.raises(ValueError):
        PDFEngine.reorder_pages(source, output, [0, 0])