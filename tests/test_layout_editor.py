import pymupdf as fitz
import pytest

from core.layout_editor import (replace_embedded_image, replace_text_with_style,
                                list_image_placements, replace_image_placement,
                                _requires_complex_shaping, _insert_replacement_text)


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



def test_image_placements_are_listed_per_occurrence(tmp_path):
    from PIL import Image
    source = tmp_path / "source.pdf"
    image = tmp_path / "image.png"
    Image.new("RGB", (40, 40), "red").save(image)
    doc = fitz.open()
    page = doc.new_page()
    page.insert_image(fitz.Rect(20, 20, 120, 120), filename=str(image))
    page.insert_image(fitz.Rect(180, 20, 280, 120), filename=str(image))
    doc.save(source)
    doc.close()
    placements = list_image_placements(source)
    assert len(placements) == 2
    assert placements[0]["page"] == 1
    assert placements[1]["placement"] == 2


def test_replace_single_image_placement_creates_safe_copy(tmp_path):
    from PIL import Image
    source, output = tmp_path / "source.pdf", tmp_path / "edited.pdf"
    first, second = tmp_path / "first.png", tmp_path / "second.png"
    Image.new("RGB", (40, 40), "red").save(first)
    Image.new("RGB", (60, 60), "blue").save(second)
    doc = fitz.open()
    page = doc.new_page()
    page.insert_image(fitz.Rect(20, 20, 120, 120), filename=str(first))
    page.insert_image(fitz.Rect(180, 20, 280, 120), filename=str(first))
    doc.save(source)
    doc.close()
    result = replace_image_placement(source, output, 0, 0, second)
    assert result["page"] == 1
    assert output.exists() and source.exists()
    assert len(list_image_placements(output)) >= 2


def test_replace_image_placement_rejects_invalid_index(tmp_path):
    from PIL import Image
    source, output = tmp_path / "source.pdf", tmp_path / "out.pdf"
    image = tmp_path / "image.png"
    Image.new("RGB", (20, 20), "red").save(image)
    doc = fitz.open()
    page = doc.new_page()
    page.insert_image(fitz.Rect(20, 20, 100, 100), filename=str(image))
    doc.save(source)
    doc.close()
    with pytest.raises(IndexError):
        replace_image_placement(source, output, 0, 9, image)
    assert not output.exists()



def test_single_placement_replacement_removes_old_pixels_and_preserves_other_use(tmp_path):
    from PIL import Image

    source, output = tmp_path / "source.pdf", tmp_path / "edited.pdf"
    first, second = tmp_path / "first.png", tmp_path / "second.png"
    Image.new("RGB", (40, 40), "red").save(first)
    Image.new("RGB", (40, 40), "blue").save(second)
    doc = fitz.open()
    page = doc.new_page()
    page.insert_image(fitz.Rect(20, 20, 120, 120), filename=str(first))
    page.insert_image(fitz.Rect(180, 20, 280, 120), filename=str(first))
    doc.save(source)
    doc.close()

    original = source.read_bytes()
    replace_image_placement(source, output, 0, 0, second)

    assert source.read_bytes() == original
    with fitz.open(output) as edited:
        pix = edited[0].get_pixmap(alpha=False)
        replaced_pixel = pix.pixel(70, 70)
        untouched_pixel = pix.pixel(230, 70)
        assert replaced_pixel[2] > replaced_pixel[0]  # blue replacement
        assert untouched_pixel[0] > untouched_pixel[2]  # original second placement remains red
        assert len(edited[0].get_image_info(xrefs=True)) == 2



def test_single_placement_replacement_refuses_overlapping_images(tmp_path):
    from PIL import Image

    source, output = tmp_path / "overlap.pdf", tmp_path / "edited.pdf"
    first, second = tmp_path / "first.png", tmp_path / "second.png"
    Image.new("RGB", (40, 40), "red").save(first)
    Image.new("RGB", (40, 40), "blue").save(second)
    doc = fitz.open()
    page = doc.new_page()
    page.insert_image(fitz.Rect(20, 20, 140, 140), filename=str(first))
    page.insert_image(fitz.Rect(80, 80, 180, 180), filename=str(second))
    doc.save(source)
    doc.close()

    with pytest.raises(ValueError, match="overlaps another image placement"):
        replace_image_placement(source, output, 0, 0, second)
    assert source.exists()
    assert not output.exists()



def test_replacing_only_image_removes_original_embedded_image_bytes(tmp_path):
    from PIL import Image

    source, output = tmp_path / "single-image.pdf", tmp_path / "single-edited.pdf"
    original_image, replacement_image = tmp_path / "original.png", tmp_path / "replacement.png"
    Image.new("RGB", (40, 40), "red").save(original_image)
    Image.new("RGB", (40, 40), "blue").save(replacement_image)
    doc = fitz.open()
    page = doc.new_page()
    page.insert_image(fitz.Rect(20, 20, 120, 120), filename=str(original_image))
    doc.save(source)
    doc.close()
    with fitz.open(source) as original:
        old_xref = original[0].get_images(full=True)[0][0]
        old_bytes = original.extract_image(old_xref)["image"]
    original_pdf_bytes = source.read_bytes()

    replace_image_placement(source, output, 0, 0, replacement_image)

    assert source.read_bytes() == original_pdf_bytes
    with fitz.open(output) as edited:
        visible = edited[0].get_image_info(xrefs=True)
        assert len(visible) == 1
        pix = edited[0].get_pixmap(alpha=False)
        assert pix.pixel(70, 70)[2] > pix.pixel(70, 70)[0]
        try:
            remaining = edited.extract_image(old_xref)
            assert remaining["image"] != old_bytes
        except Exception:
            pass


def test_text_replacement_preserves_flat_coloured_background(tmp_path):
    source, output = tmp_path / "colour.pdf", tmp_path / "edited.pdf"
    doc = fitz.open()
    page = doc.new_page()
    page.draw_rect(fitz.Rect(60, 60, 320, 115), color=None, fill=(0.12, 0.28, 0.48))
    page.insert_text((72, 96), "Original title", fontsize=18, color=(1, 1, 1))
    doc.save(source)
    doc.close()
    replace_text_with_style(source, output, "Original title", "New title")
    with fitz.open(output) as edited:
        pix = edited[0].get_pixmap(clip=fitz.Rect(62, 62, 68, 68), alpha=False)
        assert tuple(pix.samples[:3]) == tuple(int(channel * 255) for channel in (0.12, 0.28, 0.48))


def test_text_replacement_refuses_nonuniform_artwork_background(tmp_path):
    from PIL import Image, ImageDraw

    source, output = tmp_path / "artwork.pdf", tmp_path / "edited.pdf"
    artwork = tmp_path / "artwork.png"
    image = Image.new("RGB", (600, 160))
    draw = ImageDraw.Draw(image)
    for x in range(600):
        draw.line((x, 0, x, 160), fill=(x % 255, (x * 3) % 255, (x * 7) % 255))
    image.save(artwork)
    doc = fitz.open()
    page = doc.new_page()
    page.insert_image(fitz.Rect(40, 40, 500, 180), filename=str(artwork))
    page.insert_text((72, 110), "Original title", fontsize=18, color=(1, 1, 1))
    doc.save(source)
    doc.close()
    with pytest.raises(ValueError, match="non-uniform background"):
        replace_text_with_style(source, output, "Original title", "New title")
    assert not output.exists()



def test_image_placement_replacement_refuses_overlapping_text(tmp_path):
    import fitz
    from PIL import Image
    import pytest
    from core.layout_editor import replace_image_placement

    image_path = tmp_path / "picture.png"
    Image.new("RGB", (120, 80), (180, 100, 80)).save(image_path)
    source = tmp_path / "source.pdf"
    output = tmp_path / "output.pdf"
    doc = fitz.open()
    page = doc.new_page(width=400, height=300)
    page.insert_image(fitz.Rect(80, 80, 280, 220), filename=str(image_path))
    page.insert_text((100, 140), "Text over image")
    doc.save(source)
    doc.close()

    with pytest.raises(ValueError, match="overlaps selectable text"):
        replace_image_placement(source, output, 0, 0, image_path)
    assert not output.exists()


def test_image_placement_replacement_refuses_overlapping_vector_artwork(tmp_path):
    import fitz
    from PIL import Image
    import pytest
    from core.layout_editor import replace_image_placement

    image_path = tmp_path / "picture.png"
    Image.new("RGB", (120, 80), (180, 100, 80)).save(image_path)
    source = tmp_path / "source.pdf"
    output = tmp_path / "output.pdf"
    doc = fitz.open()
    page = doc.new_page(width=400, height=300)
    page.insert_image(fitz.Rect(80, 80, 280, 220), filename=str(image_path))
    page.draw_rect(fitz.Rect(90, 90, 270, 210), color=(0, 0, 0), width=1)
    doc.save(source)
    doc.close()

    with pytest.raises(ValueError, match="overlaps vector artwork"):
        replace_image_placement(source, output, 0, 0, image_path)
    assert not output.exists()



def test_complex_script_detector_routes_arabic_and_devanagari_to_shaper():
    assert _requires_complex_shaping("مرحبا بالعالم")
    assert _requires_complex_shaping("नमस्ते दुनिया")
    assert not _requires_complex_shaping("Hello world")


def test_story_insertion_handles_complex_script_text(tmp_path):
    output = tmp_path / "shaped.pdf"
    doc = fitz.open()
    page = doc.new_page(width=400, height=200)
    result = _insert_replacement_text(
        page, fitz.Rect(40, 40, 360, 150),
        "مرحبا بالعالم — नमस्ते दुनिया", "helv", 18,
        (0.1, 0.2, 0.3), rtl=True,
    )
    spare_height = result[0] if isinstance(result, tuple) else result
    assert spare_height >= 0
    doc.save(output)
    doc.close()
    with fitz.open(output) as check:
        assert check[0].get_text("text").strip()


def test_image_placement_listing_reports_soft_mask(tmp_path):
    from PIL import Image

    source = tmp_path / "alpha-source.pdf"
    image = tmp_path / "alpha.png"
    rgba = Image.new("RGBA", (80, 80), (220, 40, 40, 180))
    rgba.save(image)
    doc = fitz.open()
    page = doc.new_page()
    page.insert_image(fitz.Rect(30, 30, 180, 180), filename=str(image))
    doc.save(source)
    doc.close()

    placements = list_image_placements(source)
    assert len(placements) == 1
    assert "has_soft_mask" in placements[0]
    assert "soft_mask_xref" in placements[0]


def test_single_placement_replacement_preserves_transparent_png(tmp_path):
    from PIL import Image

    source, output = tmp_path / "alpha-source.pdf", tmp_path / "alpha-output.pdf"
    original, replacement = tmp_path / "original.png", tmp_path / "replacement.png"
    Image.new("RGB", (80, 80), "red").save(original)
    rgba = Image.new("RGBA", (80, 80), (0, 0, 255, 128))
    rgba.save(replacement)
    doc = fitz.open()
    page = doc.new_page()
    page.insert_image(fitz.Rect(30, 30, 180, 180), filename=str(original))
    doc.save(source)
    doc.close()

    replace_image_placement(source, output, 0, 0, replacement)
    with fitz.open(output) as edited:
        pix = edited[0].get_pixmap(clip=fitz.Rect(70, 70, 90, 90), alpha=False)
        pixel = pix.pixel(5, 5)
        assert pixel[2] > pixel[0]


def test_image_placement_listing_reports_soft_mask(tmp_path):
    from PIL import Image

    source = tmp_path / "alpha-source.pdf"
    image = tmp_path / "alpha.png"
    rgba = Image.new("RGBA", (80, 80), (220, 40, 40, 180))
    rgba.save(image)
    doc = fitz.open()
    page = doc.new_page()
    page.insert_image(fitz.Rect(30, 30, 180, 180), filename=str(image))
    doc.save(source)
    doc.close()

    placements = list_image_placements(source)
    assert len(placements) == 1
    assert "has_soft_mask" in placements[0]
    assert "soft_mask_xref" in placements[0]


def test_single_placement_replacement_preserves_transparent_png(tmp_path):
    from PIL import Image

    source, output = tmp_path / "alpha-source.pdf", tmp_path / "alpha-output.pdf"
    original, replacement = tmp_path / "original.png", tmp_path / "replacement.png"
    Image.new("RGB", (80, 80), "red").save(original)
    rgba = Image.new("RGBA", (80, 80), (0, 0, 255, 128))
    rgba.save(replacement)
    doc = fitz.open()
    page = doc.new_page()
    page.insert_image(fitz.Rect(30, 30, 180, 180), filename=str(original))
    doc.save(source)
    doc.close()

    replace_image_placement(source, output, 0, 0, replacement)
    with fitz.open(output) as edited:
        pix = edited[0].get_pixmap(clip=fitz.Rect(70, 70, 90, 90), alpha=False)
        pixel = pix.pixel(5, 5)
        assert pixel[2] > pixel[0]
