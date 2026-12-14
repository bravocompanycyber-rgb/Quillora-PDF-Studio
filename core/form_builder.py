"""JSON-driven AcroForm builder with safe, declarative business rules."""
from __future__ import annotations

import json

import pymupdf as fitz

from core.form_rules import calculate_form_values, validate_form_values
from core.safe_io import atomic_output_path, validate_destination, validate_input_file


_RULES_ATTACHMENT = "quillora_form_rules.json"


def create_advanced_form(source, output, template):
    """Create several positioned fields and embed the validation/calculation rules.

    Template keys: fields, rules, calculations. Field rectangles use PDF points.
    No arbitrary JavaScript is stored or executed.
    """
    source = validate_input_file(source, suffixes=(".pdf",))
    destination = validate_destination(source, output)
    if isinstance(template, (str, bytes)):
        template = json.loads(template)
    if not isinstance(template, dict):
        raise ValueError("The form template must be a JSON object.")
    fields = template.get("fields") or []
    rules = template.get("rules") or []
    calculations = template.get("calculations") or []
    if not fields or len(fields) > 250:
        raise ValueError("A form template must contain 1–250 fields.")
    if not isinstance(rules, list) or not isinstance(calculations, list):
        raise ValueError("Rules and calculations must be JSON arrays.")
    # Validate regexes and numeric rule values before modifying the PDF.
    validate_form_values({}, rules)
    names = [str(item.get("name", "")).strip() for item in fields]
    if any(not name for name in names) or len(set(names)) != len(names):
        raise ValueError("Every form field needs a unique, non-empty name.")
    widget_types = {
        "text": fitz.PDF_WIDGET_TYPE_TEXT,
        "multiline": fitz.PDF_WIDGET_TYPE_TEXT,
        "checkbox": fitz.PDF_WIDGET_TYPE_CHECKBOX,
        "choice": fitz.PDF_WIDGET_TYPE_COMBOBOX,
        "listbox": fitz.PDF_WIDGET_TYPE_LISTBOX,
        "radio": fitz.PDF_WIDGET_TYPE_RADIOBUTTON,
    }
    with fitz.open(source) as doc:
        if doc.needs_pass:
            raise ValueError("Unlock the PDF before creating form fields.")
        for item in fields:
            kind = str(item.get("type", "text")).lower()
            if kind not in widget_types:
                raise ValueError(f"Unsupported field type: {kind}")
            page_number = int(item.get("page", 1))
            if not 1 <= page_number <= len(doc):
                raise ValueError(f"Page number out of range for field {item['name']}.")
            page = doc[page_number - 1]
            widget_name = str(item["name"]).strip()
            if kind == "radio":
                options = item.get("options") or []
                if not isinstance(options, list) or not 2 <= len(options) <= 20:
                    raise ValueError(f"Radio group {widget_name} needs 2–20 options.")
                values = [str(option.get("value", "")).strip() for option in options]
                if any(not value for value in values) or len(set(values)) != len(values):
                    raise ValueError(f"Radio group {widget_name} needs unique, non-empty option values.")
                selected = str(item.get("default", values[0]))
                if selected not in values:
                    raise ValueError(f"Default value for radio group {widget_name} must match an option.")
                for option, value in zip(options, values):
                    rect_values = option.get("rect")
                    if not isinstance(rect_values, list) or len(rect_values) != 4:
                        raise ValueError(f"Radio option {value} needs a four-number rect.")
                    option_rect = fitz.Rect(*[float(v) for v in rect_values])
                    if option_rect.is_empty or not page.rect.contains(option_rect):
                        raise ValueError(f"Radio option {value} must fit inside page {page_number}.")
                    radio = fitz.Widget()
                    radio.field_name = widget_name
                    radio.field_type = widget_types[kind]
                    radio.rect = option_rect
                    radio.field_label = str(option.get("label") or value)[:200]
                    # PyMuPDF 2.0+ creates the shared parent field and
                    # /Kids relationship when the same field name is reused.
                    # Supplying the export/on-state value is mandatory; do not
                    # manually set field_flags because that can interfere with
                    # the engine's radio-group construction.
                    radio.field_value = value
                    page.add_widget(radio)
                # All radio widgets share one logical field. Set the group value
                # via the parent /V entry and each kid's /AS appearance state so
                # exactly one option is selected after save/reload.
                page = doc.reload_page(page)
                radio_widgets = [
                    radio for radio in (page.widgets() or [])
                    if radio.field_name == widget_name
                ]
                if not radio_widgets:
                    raise RuntimeError(f"Radio group '{widget_name}' was not created.")
                parent_xref = radio_widgets[0].rb_parent
                if parent_xref is None:
                    raise RuntimeError(
                        f"Radio group '{widget_name}' is missing a shared parent field."
                    )
                selected_found = False
                for radio in radio_widgets:
                    on_state = radio.on_state()
                    if on_state is None:
                        raise RuntimeError(
                            f"Radio option in group '{widget_name}' has no on-state."
                        )
                    if str(on_state) == selected:
                        doc.xref_set_key(radio.xref, "AS", f"/{on_state}")
                        selected_found = True
                    else:
                        doc.xref_set_key(radio.xref, "AS", "/Off")
                if not selected_found:
                    raise RuntimeError(
                        f"Radio option '{selected}' was not created correctly."
                    )
                doc.xref_set_key(parent_xref, "V", f"/{selected}")
                continue

            rect_values = item.get("rect")
            if not isinstance(rect_values, list) or len(rect_values) != 4:
                raise ValueError(f"Field {item['name']} needs a four-number rect.")
            rect = fitz.Rect(*[float(v) for v in rect_values])
            if rect.is_empty or not page.rect.contains(rect):
                raise ValueError(f"Field rectangle for {item['name']} must fit inside page {page_number}.")
            widget = fitz.Widget()
            widget.field_name = widget_name
            widget.field_type = widget_types[kind]
            widget.rect = rect
            widget.field_label = str(item.get("label") or item["name"])[:200]
            flags = 0
            if item.get("required"):
                flags |= fitz.PDF_FIELD_IS_REQUIRED
            if item.get("read_only"):
                flags |= fitz.PDF_FIELD_IS_READ_ONLY
            if kind == "multiline":
                flags |= fitz.PDF_TX_FIELD_IS_MULTILINE
            if kind == "choice" and item.get("editable"):
                flags |= fitz.PDF_CH_FIELD_IS_EDIT
            if kind in {"choice", "listbox"}:
                choices = [str(value) for value in item.get("choices", [])]
                if len(choices) < 2 or len(choices) > 100 or len(set(choices)) != len(choices):
                    raise ValueError(f"{kind.title()} field {item['name']} needs 2–100 unique options.")
                widget.choice_values = choices
                widget.field_value = str(item.get("default", choices[0]))
                if widget.field_value not in choices:
                    raise ValueError(f"Default value for {item['name']} must be one of its choices.")
            elif kind == "checkbox":
                widget.field_value = "Off"
            else:
                widget.field_value = str(item.get("default", ""))[:4000]
                widget.text_fontsize = max(0, min(24, float(item.get("font_size", 10))))
                if item.get("max_length") is not None:
                    maximum = int(item["max_length"])
                    if not 1 <= maximum <= 4000:
                        raise ValueError(f"Maximum length for {item['name']} must be 1–4,000.")
                    widget.text_maxlen = maximum
            widget.field_flags = flags
            page.add_widget(widget)
        rules_payload = json.dumps(
            {"version": 1, "rules": rules, "calculations": calculations},
            ensure_ascii=False, separators=(",", ":"),
        ).encode("utf-8")
        doc.embfile_add(
            _RULES_ATTACHMENT, rules_payload,
            filename=_RULES_ATTACHMENT,
            desc="Quillora declarative form validation and calculation rules",
        )
        with atomic_output_path(destination) as temporary:
            doc.save(temporary, garbage=4, deflate=True)
    return {"path": destination, "field_count": len(fields),
            "rule_count": len(rules), "calculation_count": len(calculations),
            "note": "Rules are stored as data in the PDF. Quillora does not execute embedded PDF JavaScript."}


def read_form_rules(source):
    source = validate_input_file(source, suffixes=(".pdf",))
    with fitz.open(source) as doc:
        if _RULES_ATTACHMENT not in (doc.embfile_names() or []):
            return {"rules": [], "calculations": []}
        payload = json.loads(doc.embfile_get(_RULES_ATTACHMENT).decode("utf-8"))
    if payload.get("version") != 1:
        raise ValueError("This form rules version is not supported.")
    return {"rules": payload.get("rules", []), "calculations": payload.get("calculations", [])}


def validate_advanced_form(source, values):
    rules = read_form_rules(source)
    calculated = calculate_form_values(values, rules["calculations"])
    validation = validate_form_values(calculated, rules["rules"])
    return {
        "valid": validation["valid"],
        "values": calculated,
        "errors": validation["errors"],
        "rules_applied": len(rules["rules"]),
        "calculations_applied": len(rules["calculations"]),
    }


def fill_advanced_form(source, output, values):
    report = validate_advanced_form(source, values)
    if not report["valid"]:
        raise ValueError("Form validation failed: " + " ".join(report["errors"]))
    from core.smart_tools import SmartPDF
    result = SmartPDF.fill_form_fields(source, output, report["values"])
    return {"result": result, "validation": report}
