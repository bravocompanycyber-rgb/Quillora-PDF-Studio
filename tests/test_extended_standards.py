from types import SimpleNamespace
import sys

import pymupdf as fitz
import pytest

from core.extended_standards import convert_extended_pdfa


def make_pdf(path):
    doc = fitz.open()
    doc.new_page()
    doc.save(path)
    doc.close()


def test_extended_conversion_requires_installed_engine(tmp_path, monkeypatch):
    import core.extended_standards as module
    source = tmp_path / "source.pdf"
    make_pdf(source)
    monkeypatch.setattr(module, "extended_standards_available", lambda: False)
    with pytest.raises(FileNotFoundError, match="optional pdftopdfa"):
        convert_extended_pdfa(source, tmp_path / "out.pdf", "2a")


def test_extended_conversion_requires_pdfua_compatible_profile(tmp_path):
    source = tmp_path / "source.pdf"
    make_pdf(source)
    with pytest.raises(ValueError, match="requires a PDF/A-2a"):
        convert_extended_pdfa(source, tmp_path / "out.pdf", "2u", pdfua=True)


def test_extended_conversion_only_reports_validated_produced_output(tmp_path, monkeypatch):
    import core.extended_standards as module
    source, output = tmp_path / "source.pdf", tmp_path / "converted.pdf"
    make_pdf(source)

    def fake_convert(**kwargs):
        kwargs["output_path"].write_bytes(b"%PDF-1.7 converted")
        return SimpleNamespace(
            success=True, target_produced=True, validation_failed=False,
            review_required=True, pdfua_status="passed", warnings=[],
        )

    monkeypatch.setattr(module, "extended_standards_available", lambda: True)
    monkeypatch.setitem(sys.modules, "pdftopdfa", SimpleNamespace(convert_to_pdfa=fake_convert))
    result = convert_extended_pdfa(
        source, output, "2a", pdfua=True,
        document_title="Test document", document_language="en-KE",
    )
    assert result["conformant"] is True
    assert result["review_required"] is True
    assert result["pdfua_requested"] is True
    assert output.read_bytes().startswith(b"%PDF")


def test_extended_conversion_withholds_failed_candidate(tmp_path, monkeypatch):
    import core.extended_standards as module
    source, output = tmp_path / "source.pdf", tmp_path / "candidate.pdf"
    make_pdf(source)

    def fake_convert(**kwargs):
        kwargs["output_path"].write_bytes(b"%PDF-1.7 rejected")
        return SimpleNamespace(
            success=True, target_produced=False, validation_failed=True,
            review_required=False, pdfua_status="failed",
            warnings=["veraPDF rejected candidate"],
        )

    monkeypatch.setattr(module, "extended_standards_available", lambda: True)
    monkeypatch.setitem(sys.modules, "pdftopdfa", SimpleNamespace(convert_to_pdfa=fake_convert))
    with pytest.raises(RuntimeError, match="did not produce a validated target"):
        convert_extended_pdfa(source, output, "2a", pdfua=True)
    assert not output.exists()
