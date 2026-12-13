import pymupdf as fitz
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
        assert check.xref_get_key(check.pdf_catalog(), "Lang") == ("string", "en-US")


def test_pdfua_metadata_rejects_invalid_language_tag(tmp_path):
    from core.standards import remediate_pdfua_metadata
    source, output = tmp_path / "source.pdf", tmp_path / "out.pdf"
    doc = fitz.open()
    doc.new_page()
    doc.save(source)
    doc.close()
    with pytest.raises(ValueError, match="BCP 47"):
        remediate_pdfua_metadata(source, output, "Title", "not a language")



def make_tagged_table_pdf(path, include_header=True):
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Example data table")
    root = doc.get_new_xref()
    table = doc.get_new_xref()
    row = doc.get_new_xref()
    cell = doc.get_new_xref()
    figure = doc.get_new_xref()
    children = [f"{row} 0 R"]
    if include_header:
        header = doc.get_new_xref()
        doc.update_object(header, "<< /Type /StructElem /S /TH >>")
        children.append(f"{header} 0 R")
    doc.update_object(cell, "<< /Type /StructElem /S /TD >>")
    children.append(f"{cell} 0 R")
    doc.update_object(row, "<< /Type /StructElem /S /TR /K [" + " ".join(children[1:]) + "] >>")
    doc.update_object(table, f"<< /Type /StructElem /S /Table /K [{row} 0 R] >>")
    doc.update_object(figure, "<< /Type /StructElem /S /Figure >>")
    doc.update_object(root, f"<< /Type /StructTreeRoot /K [{table} 0 R {figure} 0 R] >>")
    doc.xref_set_key(doc.pdf_catalog(), "StructTreeRoot", f"{root} 0 R")
    doc.save(path)
    doc.close()


def test_accessibility_preflight_reports_table_header_semantics_and_figure_alt(tmp_path):
    from core.standards import accessibility_preflight

    path = tmp_path / "tagged-table.pdf"
    make_tagged_table_pdf(path, include_header=True)
    report = accessibility_preflight(path)

    assert report["structure_tags"]["Table"] == 1
    assert report["structure_tags"]["TH"] == 1
    assert report["structure_tags"]["TD"] == 1
    assert any("semantic table" in item["issue"].lower() for item in report["findings"])
    assert any("figure element" in item["issue"].lower() for item in report["findings"])


def test_accessibility_preflight_flags_tables_without_header_cells(tmp_path):
    from core.standards import accessibility_preflight

    path = tmp_path / "missing-header.pdf"
    make_tagged_table_pdf(path, include_header=False)
    report = accessibility_preflight(path)

    assert any("no th header cells" in item["issue"].lower() for item in report["findings"])



def test_form_rules_reject_nested_quantifier_regexes():
    with pytest.raises(ValueError, match="unsafe"):
        validate_form_values(
            {}, [{"field": "code", "pattern": r"(a+)+$"}]
        )


def test_form_rules_compile_patterns_even_before_values_are_entered():
    with pytest.raises(ValueError, match="invalid"):
        validate_form_values(
            {}, [{"field": "code", "pattern": "["}]
        )


def test_form_calculations_reject_non_finite_values():
    with pytest.raises(ValueError, match="Invalid numeric input"):
        calculate_form_values(
            {"amount": "NaN"},
            [{"target": "total", "fields": ["amount"], "operation": "sum"}],
        )
