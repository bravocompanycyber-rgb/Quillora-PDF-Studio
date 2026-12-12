import fitz
import pytest

from core.form_builder import create_advanced_form, read_form_rules, validate_advanced_form


def make_pdf(path):
    doc = fitz.open()
    doc.new_page()
    doc.save(path)
    doc.close()


def template():
    return {
        "fields": [
            {"name": "name", "type": "text", "page": 1, "rect": [50, 50, 250, 75]},
            {"name": "age", "type": "text", "page": 1, "rect": [50, 90, 150, 115]},
            {"name": "status", "type": "choice", "page": 1, "rect": [50, 130, 250, 155],
             "choices": ["Pending", "Approved"], "default": "Pending"},
        ],
        "rules": [
            {"field": "name", "required": True, "min_length": 2},
            {"field": "age", "required": True, "minimum": 18},
            {"field": "status", "choices": ["Pending", "Approved"]},
            {"field": "total", "minimum": 1},
        ],
        "calculations": [
            {"target": "total", "fields": ["age"], "operation": "sum"}
        ],
    }


def test_advanced_form_builder_creates_fields_and_embeds_rules(tmp_path):
    source, output = tmp_path / "source.pdf", tmp_path / "form.pdf"
    make_pdf(source)
    result = create_advanced_form(source, output, template())
    assert result["field_count"] == 3
    assert len(read_form_rules(output)["rules"]) == 4
    with fitz.open(output) as doc:
        assert len(list(doc[0].widgets())) == 3


def test_advanced_form_validation_applies_calculations(tmp_path):
    source, output = tmp_path / "source.pdf", tmp_path / "form.pdf"
    make_pdf(source)
    create_advanced_form(source, output, template())
    report = validate_advanced_form(output, {"name": "Ada", "age": "24", "status": "Approved"})
    assert report["valid"] is True
    assert report["values"]["total"] == "24"


def test_advanced_form_validation_rejects_invalid_values(tmp_path):
    source, output = tmp_path / "source.pdf", tmp_path / "form.pdf"
    make_pdf(source)
    create_advanced_form(source, output, template())
    report = validate_advanced_form(output, {"name": "", "age": "12", "status": "Unknown"})
    assert report["valid"] is False
    assert len(report["errors"]) >= 2


def test_advanced_form_rejects_duplicate_names(tmp_path):
    source, output = tmp_path / "source.pdf", tmp_path / "form.pdf"
    make_pdf(source)
    data = {"fields": [
        {"name": "x", "type": "text", "page": 1, "rect": [1, 1, 30, 30]},
        {"name": "x", "type": "text", "page": 1, "rect": [40, 1, 70, 30]},
    ]}
    with pytest.raises(ValueError, match="unique"):
        create_advanced_form(source, output, data)
