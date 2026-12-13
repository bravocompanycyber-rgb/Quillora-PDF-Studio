import fitz
import pytest

from core.accessibility_editor import edit_structure_tree, inspect_structure_tree


def tagged_pdf(path):
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Tagged content")
    root = doc.get_new_xref()
    figure = doc.get_new_xref()
    heading = doc.get_new_xref()
    header = doc.get_new_xref()
    doc.update_object(root, "<< /Type /StructTreeRoot >>")
    doc.update_object(figure, f"<< /Type /StructElem /S /Figure /P {root} 0 R /K 0 >>")
    doc.update_object(heading, f"<< /Type /StructElem /S /H1 /P {root} 0 R /K 1 >>")
    doc.update_object(header, f"<< /Type /StructElem /S /TH /P {root} 0 R /K 2 >>")
    doc.xref_set_key(root, "K", f"[{figure} 0 R {heading} 0 R {header} 0 R]")
    doc.xref_set_key(doc.pdf_catalog(), "StructTreeRoot", f"{root} 0 R")
    doc.save(path)
    doc.close()
    return root, figure, heading, header


def test_explicit_structure_edits_preserve_tree_and_set_figure_alt(tmp_path):
    source, output = tmp_path / "source.pdf", tmp_path / "accessible.pdf"
    root, figure, heading, header = tagged_pdf(source)
    result = edit_structure_tree(source, output, [
        {"action": "set_alt", "xref": figure, "text": "A labelled process diagram"},
        {"action": "set_language", "xref": heading, "language": "en-KE"},
        {"action": "set_table_header_scope", "xref": header, "scope": "Column"},
        {"action": "reorder_children", "parent_xref": root,
         "ordered_xrefs": [heading, figure, header]},
    ])
    assert result["count"] == 4
    with fitz.open(output) as doc:
        assert doc.xref_get_key(figure, "Alt")[1] == "A labelled process diagram"
        assert doc.xref_get_key(heading, "Lang")[1] == "en-KE"
        assert "/Scope/Column" in doc.xref_get_key(header, "A")[1]
        assert [int(x) for x in __import__("re").findall(
            r"(\d+)\s+\d+\s+R", doc.xref_get_key(root, "K")[1]
        )] == [heading, figure, header]


def test_structure_editor_rejects_figure_alt_on_non_figure(tmp_path):
    source, output = tmp_path / "source.pdf", tmp_path / "out.pdf"
    _, _, heading, _ = tagged_pdf(source)
    with pytest.raises(ValueError, match="Figure"):
        edit_structure_tree(source, output, [
            {"action": "set_alt", "xref": heading, "text": "Not a figure"}
        ])
    assert not output.exists()


def test_structure_editor_refuses_unordered_or_partial_child_sequence(tmp_path):
    source, output = tmp_path / "source.pdf", tmp_path / "out.pdf"
    root, _, _, _ = tagged_pdf(source)
    with pytest.raises(ValueError, match="every direct child"):
        edit_structure_tree(source, output, [
            {"action": "reorder_children", "parent_xref": root, "ordered_xrefs": [1]}
        ])
    assert not output.exists()


def test_structure_editor_refuses_untagged_pdf(tmp_path):
    source, output = tmp_path / "plain.pdf", tmp_path / "out.pdf"
    doc = fitz.open()
    doc.new_page()
    doc.save(source)
    doc.close()
    with pytest.raises(ValueError, match="no semantic structure tree"):
        edit_structure_tree(source, output, [
            {"action": "set_language", "xref": 1, "language": "en"}
        ])


def test_table_header_ids_can_be_associated_with_data_cells(tmp_path):
    source, output = tmp_path / "table.pdf", tmp_path / "table-edited.pdf"
    root, _, _, header = tagged_pdf(source)
    expanded = tmp_path / "table-expanded.pdf"
    with fitz.open(source) as doc:
        cell = doc.get_new_xref()
        doc.update_object(cell, f"<< /Type /StructElem /S /TD /P {root} 0 R /K 3 >>")
        kind, current = doc.xref_get_key(root, "K")
        assert kind == "array"
        doc.xref_set_key(root, "K", current[:-1] + f" {cell} 0 R]")
        doc.save(expanded, garbage=0)
    expanded.replace(source)
    edit_structure_tree(source, output, [
        {"action": "set_table_header_id", "xref": header, "identifier": "col-name"},
        {"action": "set_table_cell_headers", "xref": cell, "header_ids": ["col-name"]},
    ])
    with fitz.open(output) as doc:
        assert doc.xref_get_key(header, "ID")[1] == "col-name"
        assert "col-name" in doc.xref_get_key(cell, "A")[1]



def test_structure_inspector_exposes_roles_and_direct_children_in_reading_order(tmp_path):
    source = tmp_path / "tagged.pdf"
    root, figure, heading, header = tagged_pdf(source)
    elements = inspect_structure_tree(source)
    assert [item["xref"] for item in elements] == [root, figure, heading, header]
    assert [item["role"] for item in elements] == ["Structure tree root", "Figure", "H1", "TH"]
    assert elements[0]["is_root"] is True
    assert elements[0]["children"] == [figure, heading, header]
    assert elements[1]["parent_xref"] == root
    assert elements[1]["children"] == []


def test_structure_inspector_returns_empty_for_untagged_pdf(tmp_path):
    source = tmp_path / "plain.pdf"
    doc = fitz.open()
    doc.new_page()
    doc.save(source)
    doc.close()
    assert inspect_structure_tree(source) == []



def test_table_scope_edit_preserves_existing_header_attributes(tmp_path):
    source, output = tmp_path / "table.pdf", tmp_path / "table-out.pdf"
    root, _, _, header = tagged_pdf(source)
    with fitz.open(source) as doc:
        doc.xref_set_key(header, "A", "<< /O /Table /Headers [(row-1)] >>")
        cell = doc.get_new_xref()
        doc.update_object(cell, f"<< /Type /StructElem /S /TD /P {root} 0 R /K 3 >>")
        kind, current = doc.xref_get_key(root, "K")
        doc.xref_set_key(root, "K", current[:-1] + f" {cell} 0 R]")
        doc.save(tmp_path / "expanded.pdf", garbage=0)
    (tmp_path / "expanded.pdf").replace(source)
    edit_structure_tree(source, output, [
        {"action": "set_table_header_id", "xref": header, "identifier": "col-name"},
        {"action": "set_table_cell_headers", "xref": cell, "header_ids": ["col-name"]},
        {"action": "set_table_header_scope", "xref": header, "scope": "Column"},
    ])
    with fitz.open(output) as doc:
        assert "col-name" in doc.xref_get_key(cell, "A")[1]
        header_attributes = doc.xref_get_key(header, "A")[1]
        assert "/Scope/Column" in header_attributes
        assert "row-1" in header_attributes


def test_table_cell_rejects_unknown_header_id(tmp_path):
    source, output = tmp_path / "table.pdf", tmp_path / "out.pdf"
    root, _, _, _ = tagged_pdf(source)
    with fitz.open(source) as doc:
        cell = doc.get_new_xref()
        doc.update_object(cell, f"<< /Type /StructElem /S /TD /P {root} 0 R /K 3 >>")
        kind, current = doc.xref_get_key(root, "K")
        doc.xref_set_key(root, "K", current[:-1] + f" {cell} 0 R]")
        doc.save(tmp_path / "expanded.pdf", garbage=0)
    (tmp_path / "expanded.pdf").replace(source)
    with pytest.raises(ValueError, match="Unknown table header ID"):
        edit_structure_tree(source, output, [
            {"action": "set_table_cell_headers", "xref": cell, "header_ids": ["missing"]}
        ])
    assert not output.exists()


def test_duplicate_table_header_ids_are_rejected(tmp_path):
    source, output = tmp_path / "table.pdf", tmp_path / "out.pdf"
    root, _, _, header = tagged_pdf(source)
    with fitz.open(source) as doc:
        second_header = doc.get_new_xref()
        doc.update_object(second_header, f"<< /Type /StructElem /S /TH /P {root} 0 R /K 4 >>")
        kind, current = doc.xref_get_key(root, "K")
        doc.xref_set_key(root, "K", current[:-1] + f" {second_header} 0 R]")
        doc.save(tmp_path / "expanded.pdf", garbage=0)
    (tmp_path / "expanded.pdf").replace(source)
    with pytest.raises(ValueError, match="unique"):
        edit_structure_tree(source, output, [
            {"action": "set_table_header_id", "xref": header, "identifier": "col-name"},
            {"action": "set_table_header_id", "xref": second_header, "identifier": "col-name"},
        ])
    assert not output.exists()
