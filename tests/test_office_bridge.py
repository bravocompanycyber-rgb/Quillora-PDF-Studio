import fitz
import pytest

from core.office_bridge import pdf_to_docx, office_to_pdf


def make_pdf(path):
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 90), "Quillora editable export test", fontsize=14)
    doc.save(path)
    doc.close()


def test_pdf_to_docx_reconstructs_text_and_keeps_source(tmp_path):
    source = tmp_path / "source.pdf"
    output = tmp_path / "editable.docx"
    make_pdf(source)
    original = source.read_bytes()
    result = pdf_to_docx(source, output)
    assert result["pages"] == 1
    assert result["text_blocks"] >= 1
    assert output.exists() and output.stat().st_size > 0
    assert source.read_bytes() == original
    from docx import Document
    document = Document(output)
    assert "Quillora editable export test" in "\n".join(p.text for p in document.paragraphs)


def test_office_conversion_reports_missing_libreoffice(tmp_path, monkeypatch):
    source = tmp_path / "sample.docx"
    source.write_bytes(b"not actually a docx")
    monkeypatch.setattr("core.office_bridge.libreoffice_status", lambda: None)
    with pytest.raises(FileNotFoundError, match="LibreOffice"):
        office_to_pdf(source, tmp_path / "sample.pdf")


def test_pdf_to_docx_rejects_wrong_output_extension(tmp_path):
    source = tmp_path / "source.pdf"
    make_pdf(source)
    with pytest.raises(ValueError, match="docx"):
        pdf_to_docx(source, tmp_path / "wrong.pdf")
