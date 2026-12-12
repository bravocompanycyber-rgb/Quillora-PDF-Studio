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



def test_pdfua_export_requests_tagged_writer_pdf_and_validates(tmp_path, monkeypatch):
    from docx import Document
    from types import SimpleNamespace
    import core.office_bridge as bridge
    from core.smart_tools import SmartPDF

    source = tmp_path / "accessible.docx"
    document = Document()
    document.add_heading("Accessible heading", level=1)
    document.add_paragraph("Meaningful body text.")
    document.save(source)
    monkeypatch.setattr(bridge, "libreoffice_status", lambda: "soffice.exe")
    captured = {}
    def fake_run(command, **kwargs):
        captured["command"] = command
        output_dir = command[command.index("--outdir") + 1]
        pdf = fitz.open()
        pdf.new_page()
        pdf.save(str(__import__("pathlib").Path(output_dir) / "accessible.pdf"))
        pdf.close()
        return SimpleNamespace(returncode=0, stderr="", stdout="")
    monkeypatch.setattr(bridge.subprocess, "run", fake_run)
    monkeypatch.setattr(SmartPDF, "validate_conformance", staticmethod(lambda *a, **k: {"compliant": True}))
    result = bridge.office_to_pdfua(source, tmp_path / "tagged.pdf")
    export_arg = captured["command"][captured["command"].index("--convert-to") + 1]
    assert "UseTaggedPDF" in export_arg and "PDFUACompliance" in export_arg
    assert result["pdfua_requested"] is True
    assert result["veraPDF"]["compliant"] is True


def test_pdfua_export_rejects_spreadsheet_source(tmp_path, monkeypatch):
    import core.office_bridge as bridge
    source = tmp_path / "sample.xlsx"
    source.write_bytes(b"placeholder")
    monkeypatch.setattr(bridge, "libreoffice_status", lambda: "soffice")
    with pytest.raises(ValueError, match="Writer"):
        bridge.office_to_pdfua(source, tmp_path / "sample.pdf")
