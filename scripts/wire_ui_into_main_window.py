#!/usr/bin/env python3
"""Apply feature-pack UI wiring into ui/main_window.py (idempotent)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
path = ROOT / "ui" / "main_window.py"
text = path.read_text(encoding="utf-8")
original = text

if "FeatureActionsMixin" not in text:
    text = text.replace(
        "from core.workers import TaskRunner",
        "from core.workers import TaskRunner\nfrom ui.feature_actions import FeatureActionsMixin",
        1,
    )
    text = text.replace(
        "class MainWindow(QMainWindow):",
        "class MainWindow(FeatureActionsMixin, QMainWindow):",
        1,
    )

old_folder = (
    'def choose_folder(self, title="Choose output folder"):\n'
    "        return QFileDialog.getExistingDirectory(self, title)"
)
new_folder = (
    'def choose_folder(self, title="Choose output folder"):\n'
    '        # Prefer "folder" in user-facing titles (not "directory").\n'
    '        safe_title = title.replace("directory", "folder").replace("Directory", "Folder")\n'
    "        return QFileDialog.getExistingDirectory(self, safe_title)"
)
if old_folder in text:
    text = text.replace(old_folder, new_folder, 1)

needle = (
    '("fa6s.pen-to-square", "Fill PDF form", '
    '"Inspect and fill existing AcroForm fields in a new copy.", self.fill_pdf_form)'
)
insert_cards = """("fa6s.eraser", "Smart redaction", "Permanently remove phrases from searchable text (cannot be undone in the output).", self.smart_redact_ui),
            ("fa6s.square", "Manual redaction", "Enter page rectangles to permanently black out content.", self.manual_redact_ui),
            ("fa6s.broom", "Clean for email", "Compress and strip all document metadata from a shareable copy.", self.clean_for_email_ui),
            ("fa6s.shield-heart", "Safe share pack", "Strip metadata and compress for a final shared PDF.", self.safe_share_ui),
            ("fa6s.bookmark", "Bookmarks editor", "View and rewrite the PDF outline (bookmarks).", self.bookmarks_editor_ui),
            ("fa6s.stamp", "Watermark presets", "Apply Confidential, Draft, Sample and other presets.", self.watermark_preset_ui),
            ("fa6s.lock", "Password & permissions", "Encrypt with print/copy/modify permissions.", self.protect_permissions_ui),
            ("fa6s.table", "Extract tables", "Export detected tables to CSV.", self.extract_tables_ui),
            ("fa6s.certificate", "Image stamp", "Stamp a PNG/JPEG onto pages (signature or approved mark).", self.stamp_image_ui),
            ("fa6s.file-csv", "Fill forms from CSV/JSON", "Generate one filled PDF per data row.", self.fill_forms_bulk_ui),
            ("fa6s.link", "Action chain", "Optional multi-step recipe: compress, watermark, clean.", self.action_chain_ui),
            ("fa6s.list-check", "Keep selected pages", "Preview every page, tick what to keep, save a new PDF.", self.keep_pages_ui),
            ("fa6s.trash-can", "Drop selected pages", "Preview every page, tick what to remove, save a new PDF.", self.drop_pages_ui),
            ("fa6s.pen-to-square", "Fill PDF form", "Inspect and fill existing AcroForm fields in a new copy.", self.fill_pdf_form)"""
if "self.smart_redact_ui" not in text:
    if needle not in text:
        raise SystemExit("Could not find Fill PDF form card to extend the tools grid.")
    text = text.replace(needle, insert_cards, 1)

init_anchor = 'self.statusBar().showMessage(f"{APP_NAME} {VERSION}  •  Local processing")'
init_extra = (
    'self.statusBar().showMessage(f"{APP_NAME} {VERSION}  •  Local processing")\n'
    "        self._dark_mode = False\n"
    "        self._undo_cache = []\n"
    "        self._install_shortcuts()"
)
if "_install_shortcuts()" not in text:
    if init_anchor not in text:
        raise SystemExit("Could not find statusBar init anchor.")
    text = text.replace(init_anchor, init_extra, 1)

old_d = (
    'self.dashboard_card(grid, 2, 0, "fa6s.stethoscope", "System self-check", '
    '"Detect missing dependencies and repair app-owned folders safely.", self.system_self_check)'
)
new_d = (
    'self.dashboard_card(grid, 2, 0, "fa6s.broom", "Clean for email", '
    '"Compress and strip metadata for sharing.", self.clean_for_email_ui)\n'
    '        self.dashboard_card(grid, 2, 1, "fa6s.eraser", "Smart redaction", '
    '"Permanently remove sensitive phrases.", self.smart_redact_ui)\n'
    '        self.dashboard_card(grid, 3, 0, "fa6s.stethoscope", "System self-check", '
    '"Detect missing dependencies and repair app-owned folders safely.", self.system_self_check)'
)
if "self.clean_for_email_ui)" not in text and old_d in text:
    text = text.replace(old_d, new_d, 1)

if text == original:
    print("UI wiring already applied.")
else:
    path.write_text(text, encoding="utf-8")
    print(f"Updated {path}")
