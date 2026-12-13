import pymupdf as fitz
import pytest

from core.annotations import add_highlight, add_note


def make_pdf(path):
    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text((72, 110), "Review this sentence carefully.")
    doc.save(path)
    doc.close()


def test_add_highlight_creates_copy_with_annotation(tmp_path):
    source, output = tmp_path / "source.pdf", tmp_path / "highlighted.pdf"
    make_pdf(source)
    result = add_highlight(source, output, 0, (70, 90, 260, 120))
    assert result == output
    with fitz.open(output) as doc:
        page = doc[0]
        annotations = list(page.annots())
        assert len(annotations) == 1
        assert annotations[0].type[1] == "Highlight"
    assert source.exists()


def test_add_note_creates_text_annotation(tmp_path):
    source, output = tmp_path / "source.pdf", tmp_path / "noted.pdf"
    make_pdf(source)
    add_note(source, output, 0, (80, 150), "Check this paragraph.")
    with fitz.open(output) as doc:
        page = doc[0]
        annotations = list(page.annots())
        assert len(annotations) == 1
        assert annotations[0].info["content"] == "Check this paragraph."


@pytest.mark.parametrize("page,rect", [(3, (1, 1, 10, 10)), (0, (-5, 1, 10, 10)), (0, (1, 1, 1, 1))])
def test_highlight_rejects_invalid_page_or_rectangle(tmp_path, page, rect):
    source, output = tmp_path / "source.pdf", tmp_path / "out.pdf"
    make_pdf(source)
    with pytest.raises((IndexError, ValueError)):
        add_highlight(source, output, page, rect)
    assert not output.exists()
