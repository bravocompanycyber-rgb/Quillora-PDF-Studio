import pymupdf as fitz
import pytest

from core.advanced_pdf import AdvancedPDF


def make_pdf(path, pages=2):
    doc = fitz.open()
    for index in range(pages):
        page = doc.new_page()
        page.insert_text((72, 72), f"Page {index + 1} confidential sample")
    doc.save(path)
    doc.close()


def test_extract_pages(tmp_path):
    src, out = tmp_path / "source.pdf", tmp_path / "extract.pdf"
    make_pdf(src, 3)
    AdvancedPDF.extract_pages(src, out, [2, 0])
    with fitz.open(out) as doc:
        assert len(doc) == 2
        assert "Page 3" in doc[0].get_text()


def test_add_watermark_and_page_numbers(tmp_path):
    src, out = tmp_path / "source.pdf", tmp_path / "marked.pdf"
    make_pdf(src)
    AdvancedPDF.add_watermark(src, out, "QUILLORA")
    with fitz.open(out) as doc:
        assert "QUILLORA" in doc[0].get_text()


def test_metadata_round_trip(tmp_path):
    src, out = tmp_path / "source.pdf", tmp_path / "metadata.pdf"
    make_pdf(src)
    AdvancedPDF.set_metadata(src, out, {"title": "Quillora Test"})
    assert AdvancedPDF.get_metadata(out)["title"] == "Quillora Test"


def test_redaction_removes_searchable_text(tmp_path):
    src, out = tmp_path / "source.pdf", tmp_path / "redacted.pdf"
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Public content SECRET-CODE")
    doc.save(src)
    doc.close()
    AdvancedPDF.redact_text(src, out, ["SECRET-CODE"])
    with fitz.open(out) as result:
        text = result[0].get_text()
        assert "Public content" in text
        assert "SECRET-CODE" not in text


def test_redaction_requires_match(tmp_path):
    src, out = tmp_path / "source.pdf", tmp_path / "redacted.pdf"
    make_pdf(src)
    with pytest.raises(ValueError):
        AdvancedPDF.redact_text(src, out, ["not present"])
    assert not out.exists()
