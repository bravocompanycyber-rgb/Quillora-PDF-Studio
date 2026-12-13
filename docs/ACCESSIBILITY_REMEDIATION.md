# Accessibility structure-tree remediation

Quillora's Security workspace now includes an **Edit semantic tag tree** action backed by `core.accessibility_editor.inspect_structure_tree` and `edit_structure_tree`. It lists the document structure root and existing semantic elements, then allows explicit edits to an existing tagged PDF. It does not infer semantics from coordinates or create a structure tree for an untagged PDF.

## Supported edits

- `set_alt`: assign alternative text to an existing `Figure` structure element.
- `set_actual_text`: provide replacement accessible text for an existing structure element.
- `set_language`: set a BCP 47 language tag on an existing structure element.
- `set_table_header_scope`: set `Row`, `Column`, or `Both` on an existing `TH`.
- `set_table_header_id`: assign an ID to an existing `TH`.
- `set_table_cell_headers`: associate an existing `TD` with one or more table header IDs.
- `reorder_children`: reorder every direct semantic child of a structure parent. Partial or ambiguous reorder requests are rejected.

Example:

```python
from core.accessibility_editor import edit_structure_tree

edit_structure_tree(
    "source-tagged.pdf",
    "remediated.pdf",
    [
        {"action": "set_alt", "xref": 42, "text": "Diagram showing the application workflow"},
        {"action": "set_table_header_id", "xref": 51, "identifier": "column-name"},
        {"action": "set_table_cell_headers", "xref": 56, "header_ids": ["column-name"]},
        {"action": "reorder_children", "parent_xref": 12, "ordered_xrefs": [20, 18, 24]},
    ],
)
```

The UI obtains object references from the source document's read-only structure inspector. Xrefs must not be reused after saving a rewritten file. The selected parent must contain a complete array of direct structure-element references for reading-order edits. Mixed MCID arrays and non-zero object generations are rejected rather than rewritten.

## Important limitations

This API edits an existing tree. It does not create missing `StructTreeRoot`, `ParentTree`, page marked-content IDs, MCID mappings, or semantic associations for an untagged PDF. It does not determine whether a heading is really a heading, whether a figure description is meaningful, or whether the chosen order makes sense to a screen-reader user. It cannot fix a malformed source tree safely.

For new documents, author semantic headings, lists, tables, links, form labels, language and image alternatives in the source application (for example, Word/Writer), export a tagged PDF, then remediate and validate it.

Run Quillora's veraPDF validation for the target PDF/UA profile and perform manual keyboard and screen-reader review. A passing automated validator does not establish that the document is understandable or that its reading order is correct.
