import pymupdf as fitz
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


def test_repair_rejects_empty_input(tmp_path):
    source, output = tmp_path / "empty.pdf", tmp_path / "out.pdf"
    source.write_bytes(b"")
    with pytest.raises(ValueError):
        SmartPDF.repair(source, output)
    assert not output.exists()


def test_visual_compare_writes_difference_image(tmp_path):
    first, second = tmp_path / "first.pdf", tmp_path / "second.pdf"
    make_pdf(first, ("Same text",))
    make_pdf(second, ("Different text",))
    output = tmp_path / "diffs"
    result = SmartPDF.visual_compare(first, second, output, dpi=72)
    assert result["compared_pages"] == 1
    assert result["changed_pages"] == 1
    assert (output / "visual_diff_page_0001.png").exists()


def test_visual_compare_identical_documents_has_no_diffs(tmp_path):
    first, second = tmp_path / "first.pdf", tmp_path / "second.pdf"
    make_pdf(first, ("Same text",))
    make_pdf(second, ("Same text",))
    result = SmartPDF.visual_compare(first, second, tmp_path / "diffs", dpi=72)
    assert result["changed_pages"] == 0


def test_lossy_image_compression_preserves_pdf_pages(tmp_path):
    from PIL import Image
    source, output = tmp_path / "image.pdf", tmp_path / "compressed.pdf"
    image_path = tmp_path / "large.jpg"
    Image.new("RGB", (1200, 900), (120, 150, 180)).save(image_path, "JPEG", quality=98)
    doc = fitz.open()
    page = doc.new_page()
    page.insert_image(fitz.Rect(40, 40, 550, 700), filename=str(image_path))
    doc.save(source)
    doc.close()
    result = SmartPDF.compress_images(source, output, quality=60, max_dimension=800)
    assert result["lossy"] is True
    assert result["images_processed"] >= 1
    with fitz.open(output) as check:
        assert len(check) == 1


def test_list_and_fill_text_form_field(tmp_path):
    source, blank, filled = tmp_path / "source.pdf", tmp_path / "blank.pdf", tmp_path / "filled.pdf"
    make_pdf(source, ("Form page",))
    SmartPDF.create_form_field(source, blank, 1, "full_name", "text", 72, 100, 250, 125)
    fields = SmartPDF.list_form_fields(blank)
    assert len(fields) == 1 and fields[0]["name"] == "full_name"
    result = SmartPDF.fill_form_fields(blank, filled, {"full_name": "Ada Lovelace"})
    assert result["updated_count"] == 1
    with fitz.open(filled) as doc:
        widget = list(doc[0].widgets())[0]
        assert widget.field_value == "Ada Lovelace"


def test_fill_form_rejects_unknown_field(tmp_path):
    source, output = tmp_path / "source.pdf", tmp_path / "out.pdf"
    make_pdf(source)
    with pytest.raises(ValueError, match="Unknown form"):
        SmartPDF.fill_form_fields(source, output, {"missing": "value"})
    assert not output.exists()


def test_diagnostics_report_runtime_and_database():
    from core.diagnostics import run_diagnostics
    report = run_diagnostics()
    names = {item["name"] for item in report["checks"]}
    assert "Python runtime" in names
    assert "Privacy-safe local storage" in names
    assert isinstance(report["healthy"], bool)


def test_environment_repair_preserves_existing_user_files():
    from core.diagnostics import repair_local_environment
    result = repair_local_environment()
    assert result["success"] is True
    assert "Existing user files were preserved." in result["message"]


def test_verapdf_validation_parses_compliance_report(tmp_path, monkeypatch):
    import subprocess
    from pathlib import Path
    source = tmp_path / "sample.pdf"
    make_pdf(source)
    monkeypatch.setattr("core.smart_tools.shutil.which", lambda name: "verapdf.exe")
    class Result:
        stdout = '<report><jobs><job><validationReport profileName="PDF/A-2b" isCompliant="true" statement="Compliant"/></job></jobs></report>'
        stderr = ""
        returncode = 0
    captured = {}
    def fake_run(*args, **kwargs):
        captured.update(kwargs)
        return Result()
    monkeypatch.setattr("core.smart_tools.subprocess.run", fake_run)
    result = SmartPDF.validate_conformance(source, "2b")
    assert result["compliant"] is True
    assert result["results"][0]["profile"] == "PDF/A-2b"
    assert "-Duser.home=" in captured["env"]["JAVA_TOOL_OPTIONS"]
    assert not Path(captured["env"]["APPDATA"]).exists()
    assert not Path(captured["env"]["LOCALAPPDATA"]).exists()


def test_verapdf_validation_requires_installed_cli(tmp_path, monkeypatch):
    source = tmp_path / "sample.pdf"
    make_pdf(source)
    monkeypatch.setattr("core.smart_tools.shutil.which", lambda name: None)
    with pytest.raises(FileNotFoundError, match="veraPDF"):
        SmartPDF.validate_conformance(source, "ua1")


def test_verapdf_batch_launcher_uses_windows_shell_command(tmp_path, monkeypatch):
    import subprocess
    source = tmp_path / "sample.pdf"
    make_pdf(source)
    monkeypatch.setattr("core.smart_tools.shutil.which", lambda name: "C:/Tools/verapdf.bat")
    monkeypatch.setattr("core.smart_tools.os.name", "nt")
    captured = {}
    class Result:
        stdout = '<report><jobs><job><validationReport profileName="PDF/A-2b" isCompliant="true"/></job></jobs></report>'
        stderr = ""
        returncode = 0
    def fake_run(command, **kwargs):
        captured["command"] = command
        captured.update(kwargs)
        return Result()
    monkeypatch.setattr("core.smart_tools.subprocess.run", fake_run)
    result = SmartPDF.validate_conformance(source, "2b")
    assert result["compliant"] is True
    assert captured["shell"] is True
    assert isinstance(captured["command"], str)
    assert "verapdf.bat" in captured["command"]



def test_smart_compression_never_returns_a_larger_file_than_source(tmp_path):
    source, output = tmp_path / "source.pdf", tmp_path / "smart.pdf"
    make_pdf(source, ("A short page", "Another short page"))
    original = source.read_bytes()

    result = SmartPDF.smart_compress(source, output, level="balanced", allow_lossy=True)

    assert output.exists()
    assert result["after_bytes"] <= result["before_bytes"]
    assert source.read_bytes() == original
    assert result["selected_profile"] in {"original", "lossless", "lossy-q85-d2400", "lossy-q75-d1800", "lossy-q65-d1400"}
    with fitz.open(output) as check:
        assert len(check) == 2



def test_form_creation_rejects_duplicate_names(tmp_path):
    source, first, second = tmp_path / "source.pdf", tmp_path / "first.pdf", tmp_path / "second.pdf"
    make_pdf(source)
    SmartPDF.create_form_field(source, first, 1, "email", "text", 72, 100, 250, 125, "Email")
    with pytest.raises(ValueError, match="already exists"):
        SmartPDF.create_form_field(first, second, 1, "email", "text", 72, 140, 250, 165, "Email again")
    assert not second.exists()


def test_checkbox_fill_rejects_ambiguous_values(tmp_path):
    source, blank, filled = tmp_path / "source.pdf", tmp_path / "blank.pdf", tmp_path / "filled.pdf"
    make_pdf(source)
    SmartPDF.create_form_field(source, blank, 1, "consent", "checkbox", 72, 100, 95, 123)
    with pytest.raises(ValueError, match="clear checked/unchecked"):
        SmartPDF.fill_form_fields(blank, filled, {"consent": "maybe"})
    assert not filled.exists()


def test_text_form_fill_enforces_field_maximum_length(tmp_path):
    source, blank, filled = tmp_path / "source.pdf", tmp_path / "blank.pdf", tmp_path / "filled.pdf"
    make_pdf(source)
    SmartPDF.create_form_field(source, blank, 1, "short", "text", 72, 100, 250, 125)
    with fitz.open(blank) as doc:
        page = doc[0]
        widget = next(page.widgets())
        # MaxLen lives on the field dictionary (parent), not only the widget annot.
        parent = widget.rb_parent or widget.xref
        parent_key = doc.xref_get_key(widget.xref, "Parent")
        if parent_key[0] == "xref":
            parent = int(parent_key[1].split()[0])
        doc.xref_set_key(parent, "MaxLen", "4")
        doc.save(tmp_path / "limited.pdf")
    with fitz.open(tmp_path / "limited.pdf") as check:
        widget = next(check[0].widgets())
        assert int(widget.text_maxlen or 0) == 4
    with pytest.raises(ValueError, match="character field limit"):
        SmartPDF.fill_form_fields(tmp_path / "limited.pdf", filled, {"short": "12345"})
    assert not filled.exists()



def test_repair_uses_ghostscript_fallback_when_primary_parser_fails(tmp_path, monkeypatch):
    from pathlib import Path
    from types import SimpleNamespace
    import core.smart_tools as smart_tools

    source, output = tmp_path / "damaged.pdf", tmp_path / "recovered.pdf"
    source.write_bytes(b"%PDF-1.7\\ncorrupt content")
    original = source.read_bytes()
    real_open = fitz.open

    def guarded_open(path=None, *args, **kwargs):
        if path is not None and Path(path) == source:
            raise RuntimeError("primary parser cannot recover this file")
        return real_open(path, *args, **kwargs)

    def fake_ghostscript(command, **kwargs):
        target = Path(next(arg.split("=", 1)[1] for arg in command if arg.startswith("-sOutputFile=")))
        rebuilt = real_open()
        rebuilt.new_page()
        rebuilt.save(target)
        rebuilt.close()
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(fitz, "open", guarded_open)
    monkeypatch.setattr(smart_tools.shutil, "which", lambda name: "gswin64c.exe" if name == "gswin64c" else None)
    monkeypatch.setattr(smart_tools.subprocess, "run", fake_ghostscript)

    assert SmartPDF.repair(source, output) == output
    assert source.read_bytes() == original
    with real_open(output) as recovered:
        assert len(recovered) == 1
