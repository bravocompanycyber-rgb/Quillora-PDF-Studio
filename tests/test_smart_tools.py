import fitz
import pytest

from core.smart_tools import SmartPDF


def make_pdf(path, lines=("Alpha", "Beta")):
    doc = fitz.open()
    for line in lines:
        page = doc.new_page()
        page.insert_text((72, 72), line)
    doc.save(path)
    doc.close()


def test_inspect_reports_document_health(tmp_path):
    source = tmp_path / "source.pdf"
    make_pdf(source)
    report = SmartPDF.inspect(source)
    assert report["pages"] == 2
    assert report["text_characters"] > 0
    assert report["health"] == "healthy"


def test_repair_writes_verified_copy_and_preserves_source(tmp_path):
    source, output = tmp_path / "source.pdf", tmp_path / "repaired.pdf"
    make_pdf(source)
    original = source.read_bytes()
    assert SmartPDF.repair(source, output) == output
    assert source.read_bytes() == original
    with fitz.open(output) as doc:
        assert len(doc) == 2


@pytest.mark.parametrize("level", ["fast", "balanced", "maximum"])
def test_compression_profiles_produce_valid_pdf(tmp_path, level):
    source, output = tmp_path / "source.pdf", tmp_path / f"{level}.pdf"
    make_pdf(source)
    result = SmartPDF.compress(source, output, level)
    assert result["path"] == output
    with fitz.open(output) as doc:
        assert len(doc) == 2


def test_compare_reports_text_changes(tmp_path):
    first, second = tmp_path / "first.pdf", tmp_path / "second.pdf"
    make_pdf(first, ("Same", "Old text"))
    make_pdf(second, ("Same", "New text", "Extra page"))
    result = SmartPDF.compare(first, second)
    assert result["changed_pages"] == 2
    assert result["changes"][0]["status"] == "changed"
    assert result["changes"][1]["status"] == "added"


def test_replace_searchable_text_in_copy(tmp_path):
    source, output = tmp_path / "source.pdf", tmp_path / "edited.pdf"
    make_pdf(source, ("Original phrase",))
    SmartPDF.replace_text(source, output, "Original phrase", "Replacement")
    with fitz.open(output) as doc:
        text = doc[0].get_text()
        assert "Replacement" in text
        assert "Original phrase" not in text


def test_create_text_form_field(tmp_path):
    source, output = tmp_path / "source.pdf", tmp_path / "form.pdf"
    make_pdf(source, ("Form page",))
    SmartPDF.create_form_field(source, output, 1, "full_name", "text",
                               72, 100, 250, 125, "Full name")
    with fitz.open(output) as doc:
        widgets = list(doc[0].widgets() or [])
        assert len(widgets) == 1
        assert widgets[0].field_name == "full_name"


def test_repair_rejects_empty_page_document(tmp_path):
    source, output = tmp_path / "empty.pdf", tmp_path / "out.pdf"
    doc = fitz.open()
    doc.save(source)
    doc.close()
    with pytest.raises(ValueError):
        SmartPDF.repair(source, output)
    assert not output.exists()
