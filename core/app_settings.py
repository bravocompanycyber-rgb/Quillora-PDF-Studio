"""Persistent application preferences for Quillora."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

def _settings_path() -> Path:
    base = Path.home() / ".quillora"
    base.mkdir(parents=True, exist_ok=True)
    return base / "settings.json"

DEFAULTS: dict[str, Any] = {
    "theme": "light",
    "thumbnail_mode": "medium",
    "grid_columns": 4,
    "start_folder": "",
    "last_folder": "",
    "confirm_destructive": True,
    "show_scrollbars": True,
    "default_compress_level": "balanced",
}

def load_settings() -> dict[str, Any]:
    path = _settings_path()
    data = dict(DEFAULTS)
    if path.is_file():
        try:
            loaded = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                data.update({k: loaded[k] for k in DEFAULTS if k in loaded})
        except Exception:
            pass
    return data

def save_settings(data: dict[str, Any]) -> None:
    merged = dict(DEFAULTS)
    merged.update(data)
    path = _settings_path()
    path.write_text(json.dumps(merged, indent=2), encoding="utf-8")

def get(key: str, default=None):
    return load_settings().get(key, DEFAULTS.get(key, default))

def set_value(key: str, value: Any) -> None:
    data = load_settings()
    data[key] = value
    save_settings(data)
