from pathlib import Path

import fitz
import pytest

from core.pdf_engine import PDFEngine
from core.safe_io import atomic_output_path, validate_destination


def make_pdf(path: Path, pages: int = 2):
    doc = fitz.open()
    for number in range(pages):
        page = doc.new_page()
        page.insert_text((72, 72), f"Quillora test page {number + 1}")
    doc.save(path)
    doc.close()


def test_atomic_output_replaces_only_after_success(tmp_path):
    destination = tmp_path / "result.txt"
    destination.write_text("old", encoding="utf-8")
    with pytest.raises(RuntimeError):
        with atomic_output_path(destination) as temporary:
            temporary.write_text("partial", encoding="utf-8")
            raise RuntimeError("simulated failure")
    assert destination.read_text(encoding="utf-8") == "old"


def test_atomic_output_commits_success(tmp_path):
    destination = tmp_path / "result.txt"
    with atomic_output_path(destination) as temporary:
        temporary.write_text("complete", encoding="utf-8")
    assert destination.read_text(encoding="utf-8") == "complete"


def test_page_count_and_extract_text(tmp_path):
    source = tmp_path / "sample.pdf"
    make_pdf(source, 3)
    assert PDFEngine.page_count(source) == 3
    assert "Quillora test page 2" in PDFEngine.extract_text(source)


def test_rotate_creates_valid_pdf_and_preserves_source(tmp_path):
    source = tmp_path / "source.pdf"
    output = tmp_path / "rotated.pdf"
    make_pdf(source, 2)
    PDFEngine.rotate_page(source, output, 0)
    assert PDFEngine.page_count(source) == 2
    assert PDFEngine.page_count(output) == 2
    with fitz.open(output) as doc:
        assert doc[0].rotation == 90


def test_delete_pages_requires_remaining_page(tmp_path):
    source = tmp_path / "source.pdf"
    output = tmp_path / "deleted.pdf"
    make_pdf(source, 2)
    with pytest.raises(ValueError):
        PDFEngine.delete_pages(source, output, [0, 1])
    assert not output.exists()


def test_rejects_same_source_and_destination(tmp_path):
    source = tmp_path / "source.pdf"
    make_pdf(source)
    with pytest.raises(ValueError):
        validate_destination(source, source)


def test_rejects_invalid_page_number(tmp_path):
    source = tmp_path / "source.pdf"
    make_pdf(source)
    with pytest.raises(IndexError):
        PDFEngine.render_page(source, 20)
