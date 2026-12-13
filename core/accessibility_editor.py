"""Explicit, conservative edits to an existing PDF structure tree.

This module edits existing semantic structure elements; it does not guess tags
from page geometry. That distinction is essential: visual layout alone cannot
reliably distinguish headings, table headers, reading order, or meaningful
figure descriptions.
"""
from __future__ import annotations

import re

import fitz

from core.safe_io import atomic_output_path, validate_destination, validate_input_file


_REF = re.compile(r"(\d+)\s+(\d+)\s+R")


def _refs(value: str) -> list[int]:
    matches = _REF.findall(str(value or ""))
    if any(int(generation) != 0 for _, generation in matches):
        raise ValueError("Non-zero PDF object generations are not supported by safe structure editing.")
    return [int(number) for number, _ in matches]


def _role(doc: fitz.Document, xref: int) -> str:
    kind, value = doc.xref_get_key(xref, "S")
    return str(value).lstrip("/") if kind == "name" else ""


def _require_element(doc: fitz.Document, xref) -> str:
    try:
        number = int(xref)
    except (TypeError, ValueError) as exc:
        raise ValueError("Structure element references must be positive PDF object numbers.") from exc
    if number <= 0 or number >= doc.xref_length():
        raise ValueError(f"Invalid structure element reference: {number}.")
    role = _role(doc, number)
    if not role:
        raise ValueError(f"PDF object {number} is not a tagged structure element.")
    return role


def _set_alt(doc: fitz.Document, xref: int, text: str) -> None:
    if _require_element(doc, xref) != "Figure":
        raise ValueError("Alternative text can only be assigned to an existing Figure element.")
    value = str(text).strip()
    if not value or len(value) > 2000:
        raise ValueError("Figure alternative text must contain 1–2,000 characters.")
    doc.xref_set_key(xref, "Alt", fitz.get_pdf_str(value))


def _set_actual_text(doc: fitz.Document, xref: int, text: str) -> None:
    _require_element(doc, xref)
    value = str(text).strip()
    if not value or len(value) > 4000:
        raise ValueError("Replacement accessible text must contain 1–4,000 characters.")
    doc.xref_set_key(xref, "ActualText", fitz.get_pdf_str(value))


def _set_language(doc: fitz.Document, xref: int, language: str) -> None:
    _require_element(doc, xref)
    value = str(language).strip()
    if not re.fullmatch(r"[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})*", value):
        raise ValueError("Enter a valid BCP 47 language tag, such as en-US.")
    doc.xref_set_key(xref, "Lang", fitz.get_pdf_str(value))


def _set_header_scope(doc: fitz.Document, xref: int, scope: str) -> None:
    if _require_element(doc, xref) != "TH":
        raise ValueError("Table header scope can only be set on a TH element.")
    normalized = str(scope).strip().capitalize()
    if normalized not in {"Row", "Column", "Both"}:
        raise ValueError("Table header scope must be Row, Column, or Both.")
    attr_type, _ = doc.xref_get_key(xref, "A")
    if attr_type == "dict":
        doc.xref_set_key(xref, "A/Scope", f"/{normalized}")
    else:
        doc.xref_set_key(xref, "A", f"<< /O /Table /Scope /{normalized} >>")


def _set_header_id(doc: fitz.Document, xref: int, identifier: str) -> None:
    if _require_element(doc, xref) != "TH":
        raise ValueError("Table header IDs can only be assigned to TH elements.")
    value = str(identifier).strip()
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_.:-]{0,63}", value):
        raise ValueError("Use a short, unique table header ID.")
    for candidate in range(1, doc.xref_length()):
        if candidate == int(xref) or _role(doc, candidate) != "TH":
            continue
        id_type, id_value = doc.xref_get_key(candidate, "ID")
        if id_type == "string" and str(id_value) == value:
            raise ValueError("Table header IDs must be unique within the document.")
    doc.xref_set_key(xref, "ID", fitz.get_pdf_str(value))


def _set_cell_headers(doc: fitz.Document, xref: int, header_ids) -> None:
    if _require_element(doc, xref) != "TD":
        raise ValueError("Header associations can only be assigned to TD data cells.")
    if not isinstance(header_ids, list) or not header_ids or len(header_ids) > 32:
        raise ValueError("Choose 1–32 associated table header IDs.")
    normalized = []
    for item in header_ids:
        value = str(item).strip()
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_.:-]{0,63}", value):
            raise ValueError("Each table header ID must be a valid short identifier.")
        if value not in normalized:
            normalized.append(value)
    available_ids = set()
    for candidate in range(1, doc.xref_length()):
        if _role(doc, candidate) != "TH":
            continue
        id_type, id_value = doc.xref_get_key(candidate, "ID")
        if id_type == "string":
            available_ids.add(str(id_value))
    missing = [value for value in normalized if value not in available_ids]
    if missing:
        raise ValueError("Unknown table header ID(s): " + ", ".join(missing))
    pdf_values = " ".join(fitz.get_pdf_str(value) for value in normalized)
    doc.xref_set_key(xref, "A/Headers", "[" + pdf_values + "]")


def _reorder_direct_children(doc: fitz.Document, parent_xref, ordered_xrefs) -> None:
    parent = int(parent_xref)
    if parent <= 0 or parent >= doc.xref_length():
        raise ValueError("Invalid structure parent reference.")
    parent_role = _role(doc, parent)
    type_kind, type_value = doc.xref_get_key(parent, "Type")
    if not parent_role and not (type_kind == "name" and str(type_value).lstrip("/") == "StructTreeRoot"):
        raise ValueError("Reading order can only be changed on a StructTreeRoot or semantic structure element.")
    kind, value = doc.xref_get_key(parent, "K")
    if kind != "array":
        raise ValueError("Reading-order edits require a parent with an array of direct structure children.")
    remainder = _REF.sub("", str(value)).strip().strip("[]").strip()
    if remainder:
        raise ValueError("Reading-order edits are limited to arrays containing only direct structure-element references; mixed MCID content is preserved untouched.")
    current = _refs(value)
    requested = [int(item) for item in ordered_xrefs]
    if not current or len(current) != len(set(current)):
        raise ValueError("The selected structure parent has no unambiguous direct child sequence.")
    if len(requested) != len(current) or set(requested) != set(current):
        raise ValueError("Reading-order sequence must contain every direct child exactly once.")
    if any(not _role(doc, child) for child in requested):
        raise ValueError("Reading order may only reorder direct semantic structure elements.")
    doc.xref_set_key(parent, "K", "[" + " ".join(f"{item} 0 R" for item in requested) + "]")


def edit_structure_tree(source, output, edits):
    """Apply explicit semantic edits to an already-tagged PDF and verify output.

    Supported operations:
      set_alt: {action, xref, text} for Figure
      set_actual_text: {action, xref, text} for any existing structure element
      set_language: {action, xref, language} for an existing structure element
      set_table_header_scope: {action, xref, scope} for TH
      set_table_header_id: {action, xref, identifier} for TH
      set_table_cell_headers: {action, xref, header_ids} for TD
      reorder_children: {action, parent_xref, ordered_xrefs}

    This does not create missing tags or infer semantics. It also cannot repair
    marked-content MCIDs, ParentTree mappings, or page-content reading order
    where the source PDF's structure tree is absent or malformed.
    """
    source = validate_input_file(source, suffixes=(".pdf",))
    destination = validate_destination(source, output)
    if not isinstance(edits, list) or not edits or len(edits) > 500:
        raise ValueError("Provide 1–500 explicit structure-tree edits.")
    applied = []
    with fitz.open(source) as doc:
        if doc.needs_pass:
            raise ValueError("Unlock the PDF before accessibility remediation.")
        catalog = doc.pdf_catalog()
        tree_type, _ = doc.xref_get_key(catalog, "StructTreeRoot")
        if tree_type in {"null", "none"}:
            raise ValueError("This PDF has no semantic structure tree. Tagging must start from an accessible source document.")
        for edit in edits:
            if not isinstance(edit, dict):
                raise ValueError("Each structure-tree edit must be an object.")
            action = str(edit.get("action", "")).strip()
            if action == "set_alt":
                _set_alt(doc, int(edit["xref"]), edit.get("text", ""))
            elif action == "set_actual_text":
                _set_actual_text(doc, int(edit["xref"]), edit.get("text", ""))
            elif action == "set_language":
                _set_language(doc, int(edit["xref"]), edit.get("language", ""))
            elif action == "set_table_header_scope":
                _set_header_scope(doc, int(edit["xref"]), edit.get("scope", ""))
            elif action == "set_table_header_id":
                _set_header_id(doc, int(edit["xref"]), edit.get("identifier", ""))
            elif action == "set_table_cell_headers":
                _set_cell_headers(doc, int(edit["xref"]), edit.get("header_ids", []))
            elif action == "reorder_children":
                _reorder_direct_children(doc, edit["parent_xref"], edit["ordered_xrefs"])
            else:
                raise ValueError(f"Unsupported structure-tree action: {action!r}.")
            applied.append(action)
        with atomic_output_path(destination) as temporary:
            doc.save(temporary, garbage=4, deflate=True, clean=False)
    with fitz.open(destination) as check:
        if check.needs_pass or len(check) == 0:
            destination.unlink(missing_ok=True)
            raise RuntimeError("Accessibility-edited PDF failed structural verification.")
        if check.xref_get_key(check.pdf_catalog(), "StructTreeRoot")[0] in {"null", "none"}:
            destination.unlink(missing_ok=True)
            raise RuntimeError("Accessibility-edited PDF lost its semantic structure tree.")
    return {
        "path": destination,
        "applied": applied,
        "count": len(applied),
        "note": "Edits preserve the existing structure tree. Validate with veraPDF and a screen reader; this operation does not infer or create missing semantic tags.",
    }

def inspect_structure_tree(source):
    """Return a bounded, read-only view of existing semantic structure elements.

    Indirect structure references are traversed recursively. Marked-content IDs
    are intentionally not represented as structure objects and are never
    modified by the inspector.
    """
    source = validate_input_file(source, suffixes=(".pdf",))
    elements = []
    with fitz.open(source) as doc:
        if doc.needs_pass:
            raise ValueError("Unlock the PDF before inspecting its semantic structure.")
        catalog = doc.pdf_catalog()
        kind, root_value = doc.xref_get_key(catalog, "StructTreeRoot")
        if kind in {"null", "none"}:
            return elements
        root_refs = _refs(root_value)
        if kind == "xref":
            root_refs = _refs(root_value)
        if not root_refs:
            return elements
        root = root_refs[0]
        kind, kids = doc.xref_get_key(root, "K")
        root_children = _refs(kids)
        elements.append({
            "xref": root, "parent_xref": None, "role": "Structure tree root",
            "depth": 0, "children": root_children, "alt": "",
            "actual_text": "", "language": "", "is_root": True,
        })
        pending = [(xref, root, 1) for xref in reversed(root_children)]
        visited = set()
        while pending and len(elements) < 5000:
            xref, parent, depth = pending.pop()
            if xref in visited or xref <= 0 or xref >= doc.xref_length():
                continue
            visited.add(xref)
            role = _role(doc, xref)
            if not role:
                continue
            child_kind, child_value = doc.xref_get_key(xref, "K")
            children = _refs(child_value) if child_kind in {"array", "xref"} else []
            alt_kind, alt_value = doc.xref_get_key(xref, "Alt")
            actual_kind, actual_value = doc.xref_get_key(xref, "ActualText")
            lang_kind, lang_value = doc.xref_get_key(xref, "Lang")
            item = {
                "xref": xref, "parent_xref": parent, "role": role,
                "depth": depth, "children": children,
                "alt": str(alt_value) if alt_kind not in {"null", "none"} else "",
                "actual_text": str(actual_value) if actual_kind not in {"null", "none"} else "",
                "language": str(lang_value) if lang_kind not in {"null", "none"} else "",
            }
            elements.append(item)
            for child in reversed(children):
                pending.append((child, xref, depth + 1))
    return elements
