"""Watermarks, bookmarks, tables, stamps, form bulk fill, action chains."""
from __future__ import annotations
import csv, json, shutil, tempfile
from pathlib import Path
import fitz
from core.pdf_engine import PDFEngine
from core.smart_tools import SmartPDF
from core.advanced_pdf import AdvancedPDF
from core.feature_share import clean_for_email, safe_share_pack, protect_with_permissions
from core.feature_redaction import smart_redact_text

WATERMARK_PRESETS = {
    "Confidential": {"text": "CONFIDENTIAL", "font_size": 48, "rotate": 45},
    "Draft": {"text": "DRAFT", "font_size": 64, "rotate": 35},
    "Do not copy": {"text": "DO NOT COPY", "font_size": 42, "rotate": 40},
    "Sample": {"text": "SAMPLE", "font_size": 56, "rotate": 30},
    "Internal use only": {"text": "INTERNAL USE ONLY", "font_size": 36, "rotate": 45},
    "Final": {"text": "FINAL", "font_size": 52, "rotate": 0},
}

def apply_watermark(source, output, text, font_size=42, opacity=0.18, rotate=45, color=(0.55, 0.55, 0.55)):
    doc = fitz.open(source)
    try:
        for page in doc:
            r = page.rect
            box = fitz.Rect(r.x0 + 36, r.y0 + 36, r.x1 - 36, r.y1 - 36)
            page.insert_textbox(box, text, fontname="helv", fontsize=max(8, min(120, int(font_size))),
                                color=color, rotate=int(rotate) % 360, align=1, overlay=True)
        doc.save(output, garbage=4, deflate=True, clean=True)
    finally:
        doc.close()
    return Path(output)

def apply_watermark_preset(source, output, preset_name):
    preset = WATERMARK_PRESETS.get(preset_name)
    if not preset:
        raise ValueError(f"Unknown watermark preset: {preset_name}")
    return apply_watermark(source, output, **preset)

def get_outline(source):
    doc = fitz.open(source)
    try:
        return doc.get_toc(simple=True) or []
    finally:
        doc.close()

def set_outline(source, output, toc):
    doc = fitz.open(source)
    try:
        cleaned = []
        for item in toc:
            level, title, page = int(item[0]), str(item[1]).strip(), int(item[2])
            if level < 1 or not title or page < 1:
                raise ValueError(f"Invalid outline entry: {item}")
            cleaned.append([level, title, page])
        doc.set_toc(cleaned)
        doc.save(output, garbage=4, deflate=True)
    finally:
        doc.close()
    return Path(output)

def extract_tables_to_csv(source, output_csv, page=None):
    out = Path(output_csv)
    doc = fitz.open(source)
    rows_written = tables_found = 0
    try:
        pages = [page - 1] if page else range(doc.page_count)
        with out.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            for page_index in pages:
                page_obj = doc[page_index]
                finder = getattr(page_obj, "find_tables", None)
                if not callable(finder):
                    continue
                found = finder()
                tables = getattr(found, "tables", found) or []
                for table in tables:
                    tables_found += 1
                    try:
                        data = table.extract()
                    except Exception:
                        continue
                    writer.writerow([f"--- page {page_index + 1} table {tables_found} ---"])
                    for row in data or []:
                        writer.writerow([(c if c is not None else "") for c in row])
                        rows_written += 1
                    writer.writerow([])
    finally:
        doc.close()
    return {"output": str(out), "tables_found": tables_found, "rows_written": rows_written}

def apply_image_stamp(source, output, image_path, page=1, rect=None, every_page=False):
    img = Path(image_path)
    if not img.is_file():
        raise FileNotFoundError(f"Stamp image not found: {img}")
    doc = fitz.open(source)
    try:
        targets = range(doc.page_count) if every_page else [page - 1]
        for index in targets:
            page_obj = doc[index]
            box = page_obj.rect
            target = fitz.Rect(*rect) if rect and len(rect) == 4 else fitz.Rect(
                box.x1 - 140, box.y1 - 60, box.x1 - 20, box.y1 - 20)
            page_obj.insert_image(target, filename=str(img), keep_proportion=True, overlay=True)
        doc.save(output, garbage=4, deflate=True)
    finally:
        doc.close()
    return Path(output)

def fill_forms_from_jsonl_or_csv(template, data_path, output_folder, name_field=None):
    template, data_path, out_dir = Path(template), Path(data_path), Path(output_folder)
    out_dir.mkdir(parents=True, exist_ok=True)
    if data_path.suffix.lower() == ".csv":
        with data_path.open(newline="", encoding="utf-8-sig") as handle:
            records = list(csv.DictReader(handle))
    elif data_path.suffix.lower() in {".json", ".jsonl"}:
        text = data_path.read_text(encoding="utf-8")
        if data_path.suffix.lower() == ".jsonl":
            records = [json.loads(line) for line in text.splitlines() if line.strip()]
        else:
            payload = json.loads(text)
            records = list(payload["records"]) if isinstance(payload, dict) and "records" in payload else (
                payload if isinstance(payload, list) else [payload])
    else:
        raise ValueError("Data file must be .csv, .json or .jsonl")
    written = []
    for index, row in enumerate(records, start=1):
        label = str(row.get(name_field) or row.get("id") or index)
        safe = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in label)[:80]
        target = out_dir / f"{template.stem}_{safe}.pdf"
        SmartPDF.fill_form_fields(template, target, {str(k): ("" if v is None else str(v)) for k, v in row.items()})
        written.append(str(target))
    return {"outputs": written, "count": len(written)}

def run_action_chain(source, output, steps):
    final = Path(output)
    log = []
    with tempfile.TemporaryDirectory(prefix="quillora-chain-") as tmp:
        current = Path(source)
        for index, step in enumerate(steps):
            action = str(step.get("action", "")).lower().strip()
            next_path = Path(tmp) / f"step-{index}.pdf"
            if action in {"compress", "smart_compress"}:
                SmartPDF.compress(current, next_path, level=step.get("level", "balanced"))
            elif action in {"clean", "clean_for_email"}:
                clean_for_email(current, next_path)
            elif action == "watermark":
                if step.get("preset"):
                    apply_watermark_preset(current, next_path, step["preset"])
                else:
                    apply_watermark(current, next_path, step.get("text", "CONFIDENTIAL"),
                                   font_size=int(step.get("font_size", 42)))
            elif action == "redact":
                smart_redact_text(current, next_path, step.get("terms") or [])
            elif action == "protect":
                protect_with_permissions(current, next_path, user_password=str(step.get("password", "")),
                                         allow_print=bool(step.get("allow_print", True)),
                                         allow_copy=bool(step.get("allow_copy", False)),
                                         allow_modify=bool(step.get("allow_modify", False)))
            elif action == "safe_share":
                safe_share_pack(current, next_path)
            else:
                raise ValueError(f"Unsupported chain action: {action}")
            current = next_path
            log.append(action)
        shutil.copy2(current, final)
    return {"output": str(final), "steps": log}

def keep_pages(source, output, keep_1based):
    pages = sorted({int(p) for p in keep_1based})
    if not pages:
        raise ValueError("Select at least one page to keep.")
    AdvancedPDF.extract_pages(source, output, [p - 1 for p in pages])
    return Path(output)

def drop_pages(source, output, drop_1based):
    PDFEngine.delete_pages(source, output, [int(p) for p in drop_1based])
    return Path(output)
