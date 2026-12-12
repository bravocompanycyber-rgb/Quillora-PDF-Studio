import fitz
import pytest

from core.layout_editor import replace_embedded_image, replace_text_with_style


def make_pdf(path, text="Original title"):
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 90), text, fontsize=18, color=(0.1, 0.2, 0.3))
    doc.save(path)
    doc.close()


def test_style_aware_text_replacement_writes_copy(tmp_path):
    source, output = tmp_path / "source.pdf", tmp_path / "edited.pdf"
    make_pdf(source)
    original = source.read_bytes()
    result = replace_text_with_style(source, output, "Original title", "New title")
    assert result["replacements"] == 1
    assert source.read_bytes() == original
    with fitz.open(output) as doc:
        assert "New title" in doc[0].get_text()


def test_style_aware_text_replacement_rejects_missing_phrase(tmp_path):
    source, output = tmp_path / "source.pdf", tmp_path / "edited.pdf"
    make_pdf(source)
    with pytest.raises(ValueError, match="not found"):
        replace_text_with_style(source, output, "missing", "replacement")
    assert not output.exists()


def test_replace_embedded_image_keeps_page_count(tmp_path):
    from PIL import Image
    source, output = tmp_path / "source.pdf", tmp_path / "edited.pdf"
    first, second = tmp_path / "first.png", tmp_path / "second.png"
    Image.new("RGB", (40, 40), "red").save(first)
    Image.new("RGB", (60, 60), "blue").save(second)
    doc = fitz.open()
    page = doc.new_page()
    page.insert_image(fitz.Rect(50, 50, 250, 250), filename=str(first))
    doc.save(source)
    doc.close()
    with fitz.open(source) as doc:
        xref = doc[0].get_images(full=True)[0][0]
    result = replace_embedded_image(source, output, xref, second)
    assert result["image_xref"] == xref
    with fitz.open(output) as doc:
        assert len(doc) == 1
