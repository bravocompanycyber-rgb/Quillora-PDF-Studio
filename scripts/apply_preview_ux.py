#!/usr/bin/env python3
"""Apply visible scrollbars, require_pdf helper, and highlight redaction to main_window."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
path = ROOT / "ui" / "main_window.py"
text = path.read_text(encoding="utf-8")
original = text

old_style_end = 'QStatusBar{background:#fff;color:#6b7b91;border-top:1px solid #e2e9f2}\n"""'
new_style_end = (
    'QStatusBar{background:#fff;color:#6b7b91;border-top:1px solid #e2e9f2}\n'
    'QScrollArea{border:1px solid #b7c6d9;border-radius:8px;background:#eef3f9}\n'
    'QScrollBar:vertical{width:14px;background:#d8e0eb;margin:2px;border:1px solid #9aadc6;border-radius:6px;}\n'
    'QScrollBar::handle:vertical{background:#5b7aa3;min-height:36px;border-radius:5px;border:1px solid #3f5f86;}\n'
    'QScrollBar::handle:vertical:hover{background:#4a6b96;}\n'
    'QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{height:0;}\n'
    'QScrollBar:horizontal{height:14px;background:#d8e0eb;margin:2px;border:1px solid #9aadc6;border-radius:6px;}\n'
    'QScrollBar::handle:horizontal{background:#5b7aa3;min-width:36px;border-radius:5px;border:1px solid #3f5f86;}\n'
    'QScrollBar::handle:horizontal:hover{background:#4a6b96;}\n'
    'QScrollBar::add-line:horizontal,QScrollBar::sub-line:horizontal{width:0;}\n'
    '"""'
)
if "QScrollBar:vertical" not in text and old_style_end in text:
    text = text.replace(old_style_end, new_style_end, 1)

text = text.replace(
    "scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)",
    "scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)",
)

if "def require_pdf" not in text:
    helper = (
        "\n    def require_pdf(self, title=\"Select PDF\"):\n"
        "        \"\"\"Use the document already open in the workspace, or ask the user to pick one.\"\"\"\n"
        "        if self.current_pdf and Path(self.current_pdf).is_file():\n"
        "            return str(self.current_pdf)\n"
        "        path = self.choose_pdf(title)\n"
        "        if path:\n"
        "            self.open_pdf(path)\n"
        "        return path or None\n"
    )
    anchor = 'def choose_folder(self, title="Choose output folder"):'
    idx = text.find(anchor)
    if idx >= 0:
        next_def = text.find("\n    def ", idx + 10)
        text = text[:next_def] + helper + text[next_def:]

# Legacy phrase redaction opens visual highlighter instead
if "Enter phrases to permanently remove" in text:
    start = text.find("    def redact_text(self):")
    if start >= 0:
        end = text.find("\n    def ", start + 10)
        text = text[:start] + (
            "    def redact_text(self):\n"
            "        \"\"\"Open the visual highlight redactor (preferred over phrase search).\"\"\"\n"
            "        self.manual_redact_ui()\n"
        ) + text[end:]

text = text.replace(
    '("fa6s.user-secret", "Redact text", "Permanently remove matching searchable text.", self.redact_text)',
    '("fa6s.user-secret", "Highlight redaction", "Open the page preview and drag to black out areas permanently.", self.redact_text)',
)

if text == original:
    print("Preview UX already applied.")
else:
    path.write_text(text, encoding="utf-8")
    print(f"Updated {path}")
