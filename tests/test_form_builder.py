import pymupdf as fitz
import pytest

from core.form_builder import create_advanced_form, read_form_rules, validate_advanced_form, fill_advanced_form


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



def test_advanced_form_builder_supports_multiline_and_listbox_fields(tmp_path):
    source, output = tmp_path / "source.pdf", tmp_path / "extended-form.pdf"
    make_pdf(source)
    data = {
        "fields": [
            {
                "name": "comments", "type": "multiline", "page": 1,
                "rect": [40, 40, 300, 120], "required": True,
                "max_length": 500, "font_size": 10,
            },
            {
                "name": "department", "type": "listbox", "page": 1,
                "rect": [40, 140, 240, 230],
                "choices": ["Admissions", "Finance", "ICT"],
                "default": "Finance", "read_only": True,
            },
        ],
        "rules": [{"field": "comments", "required": True}],
    }
    result = create_advanced_form(source, output, data)
    assert result["field_count"] == 2
    with fitz.open(output) as doc:
        widgets = {widget.field_name: widget for widget in doc[0].widgets()}
        assert widgets["comments"].field_type == fitz.PDF_WIDGET_TYPE_TEXT
        assert widgets["comments"].field_flags & fitz.PDF_TX_FIELD_IS_MULTILINE
        assert widgets["comments"].text_maxlen == 500
        assert widgets["department"].field_type == fitz.PDF_WIDGET_TYPE_LISTBOX
        assert widgets["department"].choice_values == ["Admissions", "Finance", "ICT"]
        assert widgets["department"].field_flags & fitz.PDF_FIELD_IS_READ_ONLY


def test_advanced_form_builder_rejects_duplicate_choice_options(tmp_path):
    source, output = tmp_path / "source.pdf", tmp_path / "form.pdf"
    make_pdf(source)
    data = {
        "fields": [{
            "name": "department", "type": "listbox", "page": 1,
            "rect": [40, 40, 240, 120], "choices": ["Finance", "Finance"],
        }]
    }
    with pytest.raises(ValueError, match="unique options"):
        create_advanced_form(source, output, data)
    assert not output.exists()


def test_advanced_form_builder_creates_radio_button_group(tmp_path):
    source, output = tmp_path / "source.pdf", tmp_path / "radio-form.pdf"
    make_pdf(source)
    data = {
        "fields": [{
            "name": "study_mode", "type": "radio", "page": 1,
            "default": "Online",
            "options": [
                {"value": "Campus", "label": "On campus", "rect": [40, 40, 60, 60]},
                {"value": "Online", "label": "Online learning", "rect": [80, 40, 100, 60]},
            ],
        }]
    }
    result = create_advanced_form(source, output, data)
    assert result["field_count"] == 1
    with fitz.open(output) as doc:
        page = doc[0]
        widgets = [w for w in page.widgets() if w.field_name == "study_mode"]
        assert len(widgets) == 2
        assert all(w.field_type == fitz.PDF_WIDGET_TYPE_RADIOBUTTON for w in widgets)
        # PyMuPDF 2.0+ must create a standards-compliant shared radio parent.
        assert all(w.rb_parent is not None for w in widgets)
        # field_value is the export name when selected, otherwise "Off".
        # bool("Off") is True, so selection must be compared explicitly.
        selected = [
            w for w in widgets
            if str(w.field_value) not in {"Off", "None", ""} and w.field_value is not False
        ]
        assert len(selected) == 1
        assert str(selected[0].field_value) == "Online"
        # Keep page alive; Widget.on_state() needs the page/document refs.
        assert str(selected[0].on_state()) == "Online"


def test_advanced_form_can_fill_and_verify_radio_group(tmp_path):
    source, form, output = (
        tmp_path / "source.pdf", tmp_path / "form.pdf", tmp_path / "filled.pdf"
    )
    make_pdf(source)
    template_data = {
        "fields": [{
            "name": "study_mode", "type": "radio", "page": 1,
            "default": "Campus",
            "options": [
                {"value": "Campus", "rect": [40, 40, 60, 60]},
                {"value": "Online", "rect": [80, 40, 100, 60]},
            ],
        }],
        "rules": [{"field": "study_mode", "required": True, "choices": ["Campus", "Online"]}],
    }
    create_advanced_form(source, form, template_data)
    result = fill_advanced_form(form, output, {"study_mode": "Online"})
    assert result["validation"]["valid"] is True
    with fitz.open(output) as doc:
        radio_widgets = [w for w in doc[0].widgets() if w.field_name == "study_mode"]
        assert len(radio_widgets) == 2
        assert any(str(w.field_value) == "Online" for w in radio_widgets)


def test_advanced_form_rejects_invalid_radio_option(tmp_path):
    source, form, output = (
        tmp_path / "source.pdf", tmp_path / "form.pdf", tmp_path / "filled.pdf"
    )
    make_pdf(source)
    create_advanced_form(source, form, {
        "fields": [{
            "name": "study_mode", "type": "radio", "page": 1,
            "options": [
                {"value": "Campus", "rect": [40, 40, 60, 60]},
                {"value": "Online", "rect": [80, 40, 100, 60]},
            ],
        }]
    })
    with pytest.raises(ValueError, match="not an allowed radio option"):
        from core.smart_tools import SmartPDF
        SmartPDF.fill_form_fields(form, output, {"study_mode": "Hybrid"})
    assert not output.exists()
