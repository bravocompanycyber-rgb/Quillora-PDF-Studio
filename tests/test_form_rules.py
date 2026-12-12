import fitz
import pytest

from core.form_rules import calculate_form_values, validate_form_values


def test_form_validation_required_pattern_and_numeric_bounds():
    result = validate_form_values(
        {"email": "bad", "age": "15"},
        [
            {"field": "email", "required": True, "pattern": r"[^@]+@[^@]+\\.[^@]+"},
            {"field": "age", "minimum": 18},
        ],
    )
    assert not result["valid"]
    assert len(result["errors"]) == 2


def test_form_calculations_are_safe_and_decimal_accurate():
    result = calculate_form_values(
        {"a": "0.1", "b": "0.2"},
        [{"target": "total", "fields": ["a", "b"], "operation": "sum"}],
    )
    assert result["total"] == "0.3"


def test_form_calculation_rejects_division_by_zero():
    with pytest.raises(ValueError, match="Division by zero"):
        calculate_form_values(
            {"a": "5", "b": "0"},
            [{"target": "ratio", "fields": ["a", "b"], "operation": "divide"}],
        )


def test_accessibility_preflight_is_not_compliance_claim(tmp_path):
    from core.standards import accessibility_preflight
    path = tmp_path / "simple.pdf"
    doc = fitz.open()
    doc.new_page()
    doc.save(path)
    doc.close()
    report = accessibility_preflight(path)
    assert report["automated_compliance_claim"] is False
    assert any("title" in item["issue"].lower() for item in report["findings"])


def test_pdfua_metadata_remediation_sets_title_and_catalog_language(tmp_path):
    from core.standards import remediate_pdfua_metadata
    source, output = tmp_path / "source.pdf", tmp_path / "remediated.pdf"
    doc = fitz.open()
    doc.new_page()
    doc.save(source)
    doc.close()
    result = remediate_pdfua_metadata(source, output, "Accessible document", "en-US")
    assert result["title"] == "Accessible document"
    with fitz.open(output) as check:
        assert check.metadata["title"] == "Accessible document"
        assert check.xref_get_key(check.pdf_catalog(), "Lang") == ("string", "(en-US)")


def test_pdfua_metadata_rejects_invalid_language_tag(tmp_path):
    from core.standards import remediate_pdfua_metadata
    source, output = tmp_path / "source.pdf", tmp_path / "out.pdf"
    doc = fitz.open()
    doc.new_page()
    doc.save(source)
    doc.close()
    with pytest.raises(ValueError, match="BCP 47"):
        remediate_pdfua_metadata(source, output, "Title", "not a language")
