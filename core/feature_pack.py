"""Quillora high-value workflows (re-exports)."""
from core.feature_redaction import smart_redact_text, redact_regions
from core.feature_share import clean_for_email, safe_share_pack, protect_with_permissions
from core.feature_extras import (
    WATERMARK_PRESETS, apply_watermark, apply_watermark_preset,
    get_outline, set_outline, extract_tables_to_csv, apply_image_stamp,
    fill_forms_from_jsonl_or_csv, run_action_chain, keep_pages, drop_pages,
)

__all__ = [
    "smart_redact_text", "redact_regions", "clean_for_email", "safe_share_pack",
    "protect_with_permissions", "WATERMARK_PRESETS", "apply_watermark",
    "apply_watermark_preset", "get_outline", "set_outline", "extract_tables_to_csv",
    "apply_image_stamp", "fill_forms_from_jsonl_or_csv", "run_action_chain",
    "keep_pages", "drop_pages",
]
