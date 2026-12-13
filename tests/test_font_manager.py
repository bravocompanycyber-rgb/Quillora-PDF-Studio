import pymupdf as fitz

from core.font_manager import inspect_pdf_fonts, resolve_installed_font


def test_font_inspection_reports_pdf_font_names_and_rescans(tmp_path):
    source = tmp_path / "fonts.pdf"
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 80), "A searchable font sample", fontname="helv", fontsize=12)
    doc.save(source)
    doc.close()

    report = inspect_pdf_fonts(source)
    assert report["rescan_performed"] is True
    assert report["font_files_scanned"] >= 0
    assert report["fonts"]
    assert all(item["pdf_font"] and item["status"] in {"embedded", "installed", "missing"} for item in report["fonts"])


def test_font_resolution_returns_none_for_unknown_font():
    assert resolve_installed_font("DefinitelyNotARealFontFamily_Quillora_12345") is None
