"""UI actions for Quillora feature pack (wired into MainWindow)."""
from __future__ import annotations

from PySide6.QtWidgets import QFileDialog, QInputDialog, QLineEdit, QMessageBox

from core.feature_pack import (
    WATERMARK_PRESETS, apply_watermark_preset,
    smart_redact_text, redact_regions, clean_for_email, safe_share_pack,
    protect_with_permissions, get_outline, set_outline,
    extract_tables_to_csv, apply_image_stamp, fill_forms_from_jsonl_or_csv,
    run_action_chain, keep_pages, drop_pages,
)
from ui.page_picker import PagePickerDialog


class FeatureActionsMixin:
    # ----- Premium UX helpers -------------------------------------------------
    def _install_shortcuts(self):
        from PySide6.QtGui import QShortcut, QKeySequence
        QShortcut(QKeySequence("Ctrl+O"), self, activated=self.open_pdf)
        QShortcut(QKeySequence("Ctrl+S"), self, activated=self.save_reordered)
        QShortcut(QKeySequence("Ctrl+1"), self, activated=lambda: self.show_page(0))
        QShortcut(QKeySequence("Ctrl+2"), self, activated=lambda: self.show_page(1))
        QShortcut(QKeySequence("Ctrl+3"), self, activated=lambda: self.show_page(2))
        QShortcut(QKeySequence("Ctrl+D"), self, activated=self.toggle_dark_mode)
        QShortcut(QKeySequence("Ctrl+Shift+C"), self, activated=self.compress_pdf)
        QShortcut(QKeySequence("Ctrl+Shift+E"), self, activated=self.clean_for_email_ui)

    def toggle_dark_mode(self):
        self._dark_mode = not getattr(self, "_dark_mode", False)
        if not hasattr(self, "_light_stylesheet"):
            self._light_stylesheet = self.styleSheet()
        if self._dark_mode:
            self.setStyleSheet("""
QMainWindow{background:#121820}
QWidget{font-family:'Segoe UI';font-size:10pt;color:#e6edf7}
QFrame#Sidebar{background:#0b1220;border:0}
QLabel#Brand{color:#fff;font-size:18pt;font-weight:800;letter-spacing:0.5px;padding-right:4px}
QLabel#BrandSub{color:#91a8c7;font-size:8pt;letter-spacing:0.5px;padding-right:4px}
QLabel#PageTitle{font-size:20pt;font-weight:750;color:#eef3fb;padding-top:4px;padding-bottom:2px}
QLabel#Muted{color:#9aa8bc;padding-bottom:4px}
QPushButton{background:#1a2433;border:1px solid #2c3a4f;border-radius:9px;padding:10px 13px;text-align:left;color:#e6edf7}
QPushButton:hover{background:#243247;border-color:#4d6f9c}
QPushButton#Primary{background:#2f6fed;color:#fff;border:0;font-weight:700}
QPushButton#Primary:hover{background:#2558c7}
QPushButton#Nav{background:transparent;border:0;color:#c5d0e0;padding:12px;text-align:left}
QPushButton#Nav:hover{background:#162338;color:#fff}
QPushButton#Nav:checked{background:#1d3354;color:#fff;border-left:3px solid #6ea5ff}
QFrame#Card{background:#172232;border:1px solid #2a3b52;border-radius:13px}
QListWidget{background:#172232;border:1px solid #2a3b52;border-radius:10px;padding:5px;color:#e6edf7}
QListWidget::item:selected{background:#243b5c;color:#dce9ff}
QTextBrowser{background:#172232;border:1px solid #2a3b52;border-radius:10px;padding:12px;color:#e6edf7}
QProgressBar{border:0;border-radius:4px;background:#243247;max-height:7px}
QProgressBar::chunk{background:#3d7cf0;border-radius:4px}
QStatusBar{background:#0f1622;color:#9aa8bc;border-top:1px solid #243247}
""")
            self.statusBar().showMessage("Dark mode on  ·  Ctrl+D to toggle", 4000)
        else:
            self.setStyleSheet(getattr(self, "_light_stylesheet", ""))
            self.statusBar().showMessage("Light mode on  ·  Ctrl+D to toggle", 4000)

    def smart_redact_ui(self):
        source = self.choose_pdf("Select PDF for smart redaction")
        if not source:
            return
        terms, ok = QInputDialog.getText(self, "Smart redaction",
            "Phrases to permanently remove (separate with | ):")
        if not ok or not terms.strip():
            return
        confirm = QMessageBox.warning(
            self, "Confirm permanent redaction",
            "Matching searchable text will be permanently removed in the output. "
            "This cannot be undone in that file. Keep your original.",
            QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel)
        if confirm != QMessageBox.StandardButton.Ok:
            return
        output = self.save_pdf("Save redacted PDF")
        if not output:
            return
        phrases = [p.strip() for p in terms.split("|") if p.strip()]
        self.run_job(lambda: smart_redact_text(source, output, phrases),
                     lambda r: self.done(f"Redacted {r['matches_redacted']} match(es)", r["output"]),
                     "Applying smart redaction")

    def manual_redact_ui(self):
        source = self.choose_pdf("Select PDF for manual redaction")
        if not source:
            return
        spec, ok = QInputDialog.getMultiLineText(
            self, "Manual redaction regions",
            "One region per line: page,x0,y0,x1,y1\n"
            "Coordinates are PDF points from the top-left of the page.\n"
            "Example:\n1,72,72,300,120\n2,100,400,400,460")
        if not ok or not spec.strip():
            return
        regions = []
        try:
            for line in spec.splitlines():
                line = line.strip()
                if not line:
                    continue
                page, x0, y0, x1, y1 = [p.strip() for p in line.split(",")]
                regions.append({"page": int(page), "rect": [float(x0), float(y0), float(x1), float(y1)]})
        except Exception:
            QMessageBox.warning(self, "Invalid regions", "Use lines like: 1,72,72,300,120")
            return
        confirm = QMessageBox.warning(
            self, "Confirm permanent redaction",
            f"Permanently redact {len(regions)} region(s) in a new copy?",
            QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel)
        if confirm != QMessageBox.StandardButton.Ok:
            return
        output = self.save_pdf("Save redacted PDF")
        if not output:
            return
        self.run_job(lambda: redact_regions(source, output, regions),
                     lambda r: self.done(f"Applied {r['regions_applied']} redaction(s)", r["output"]),
                     "Applying manual redactions")

    def clean_for_email_ui(self):
        source = self.choose_pdf("Select PDF to clean for email")
        if not source:
            return
        output = self.save_pdf("Save cleaned PDF")
        if not output:
            return
        def show(result):
            mb = max(0, int(result.get("saved_bytes", 0)))
            QMessageBox.information(
                self, "Clean for email",
                f"Saved: {result['output']}\n"
                f"Size: {result['bytes_before']:,} → {result['bytes_after']:,} bytes "
                f"({mb:,} saved)\n"
                f"Document metadata stripped from the output copy.")
        self.run_job(lambda: clean_for_email(source, output), show, "Cleaning PDF for email")

    def safe_share_ui(self):
        source = self.choose_pdf("Select PDF for safe share pack")
        if not source:
            return
        output = self.save_pdf("Save safe-share PDF")
        if not output:
            return
        self.run_job(lambda: safe_share_pack(source, output),
                     lambda r: self.done("Safe share pack ready", r["output"]),
                     "Building safe share pack")

    def watermark_preset_ui(self):
        source = self.choose_pdf("Select PDF for watermark")
        if not source:
            return
        names = list(WATERMARK_PRESETS.keys())
        name, ok = QInputDialog.getItem(self, "Watermark preset", "Preset:", names, 0, False)
        if not ok:
            return
        output = self.save_pdf("Save watermarked PDF")
        if not output:
            return
        self.run_job(lambda: apply_watermark_preset(source, output, name),
                     lambda path: self.done(f"Watermark applied: {name}", path),
                     "Applying watermark preset")

    def protect_permissions_ui(self):
        source = self.choose_pdf("Select PDF to encrypt")
        if not source:
            return
        password, ok = QInputDialog.getText(
            self, "User password", "Password (min 4 characters):", QLineEdit.EchoMode.Password)
        if not ok or len(password) < 4:
            QMessageBox.warning(self, "Password", "Password must be at least 4 characters.")
            return
        owner, ok = QInputDialog.getText(
            self, "Owner password (optional)", "Owner password (blank = auto):", QLineEdit.EchoMode.Password)
        if not ok:
            return
        allow_print = QMessageBox.question(
            self, "Print permission", "Allow printing?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes
        allow_copy = QMessageBox.question(
            self, "Copy permission", "Allow copy/extract text?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes
        allow_modify = QMessageBox.question(
            self, "Modify permission", "Allow modifications?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes
        output = self.save_pdf("Save encrypted PDF")
        if not output:
            return
        self.run_job(
            lambda: protect_with_permissions(
                source, output, password,
                owner_password=owner or None,
                allow_print=allow_print,
                allow_copy=allow_copy,
                allow_modify=allow_modify,
                allow_annotate=False,
            ),
            lambda path: self.done("Encrypted PDF saved", path),
            "Encrypting PDF")

    def bookmarks_editor_ui(self):
        source = self.choose_pdf("Select PDF to edit bookmarks")
        if not source:
            return
        try:
            toc = get_outline(source)
        except Exception as exc:
            QMessageBox.critical(self, "Bookmarks", str(exc))
            return
        current = "\n".join(f"{lvl}|{title}|{page}" for lvl, title, page in toc) if toc else "1|Chapter 1|1"
        text, ok = QInputDialog.getMultiLineText(
            self, "Bookmarks / outline editor",
            "One bookmark per line: level|title|page\nExample:\n1|Introduction|1\n2|Overview|3",
            current)
        if not ok:
            return
        entries = []
        try:
            for line in text.splitlines():
                line = line.strip()
                if not line:
                    continue
                level, title, page = [p.strip() for p in line.split("|", 2)]
                entries.append([int(level), title, int(page)])
        except Exception:
            QMessageBox.warning(self, "Invalid outline", "Use lines like: 1|Introduction|1")
            return
        output = self.save_pdf("Save PDF with bookmarks")
        if not output:
            return
        self.run_job(lambda: set_outline(source, output, entries),
                     lambda path: self.done("Bookmarks saved", path),
                     "Writing outline")

    def extract_tables_ui(self):
        source = self.choose_pdf("Select PDF for table extraction")
        if not source:
            return
        path = QFileDialog.getSaveFileName(self, "Save tables as CSV", "", "CSV (*.csv)")[0]
        if not path:
            return
        if not path.lower().endswith(".csv"):
            path += ".csv"
        self.run_job(lambda: extract_tables_to_csv(source, path),
                     lambda r: self.done(
                         f"Tables: {r['tables_found']}, rows: {r['rows_written']}", r["output"]),
                     "Extracting tables")

    def stamp_image_ui(self):
        source = self.choose_pdf("Select PDF to stamp")
        if not source:
            return
        image = QFileDialog.getOpenFileName(
            self, "Select stamp image", "", "Images (*.png *.jpg *.jpeg *.webp)")[0]
        if not image:
            return
        every = QMessageBox.question(
            self, "Stamp placement", "Apply stamp on every page?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes
        output = self.save_pdf("Save stamped PDF")
        if not output:
            return
        self.run_job(lambda: apply_image_stamp(source, output, image, page=1, every_page=every),
                     lambda path: self.done("Stamp applied", path),
                     "Applying stamp")

    def fill_forms_bulk_ui(self):
        template = self.choose_pdf("Select fillable PDF template")
        if not template:
            return
        data = QFileDialog.getOpenFileName(
            self, "Select CSV or JSON data", "", "Data (*.csv *.json *.jsonl)")[0]
        if not data:
            return
        folder = self.choose_folder("Choose output folder for filled PDFs")
        if not folder:
            return
        self.run_job(lambda: fill_forms_from_jsonl_or_csv(template, data, folder),
                     lambda r: self.done(f"Created {r['count']} filled PDF(s)", folder),
                     "Filling forms from data")

    def action_chain_ui(self):
        source = self.choose_pdf("Select PDF for action chain")
        if not source:
            return
        recipe, ok = QInputDialog.getItem(
            self, "Action chain", "Recipe:",
            [
                "Compress → Clean for email",
                "Watermark Confidential → Clean for email",
                "Compress → Watermark Draft → Clean for email",
                "Safe share pack",
            ], 0, False)
        if not ok:
            return
        output = self.save_pdf("Save chain output")
        if not output:
            return
        if recipe.startswith("Compress → Clean"):
            steps = [{"action": "compress"}, {"action": "clean"}]
        elif recipe.startswith("Watermark Confidential"):
            steps = [{"action": "watermark", "preset": "Confidential"}, {"action": "clean"}]
        elif recipe.startswith("Compress → Watermark"):
            steps = [{"action": "compress"}, {"action": "watermark", "preset": "Draft"}, {"action": "clean"}]
        else:
            steps = [{"action": "safe_share"}]
        self.run_job(lambda: run_action_chain(source, output, steps),
                     lambda r: self.done(f"Chain done: {' → '.join(r['steps'])}", r["output"]),
                     "Running action chain")

    def keep_pages_ui(self):
        source = self.choose_pdf("Select PDF")
        if not source:
            return
        dialog = PagePickerDialog(source, self, title="Keep selected pages", mode="keep")
        if dialog.exec() != dialog.DialogCode.Accepted:
            return
        pages = dialog.selected_pages_1based()
        if not pages:
            QMessageBox.warning(self, "No pages selected", "Tick at least one page to keep.")
            return
        output = self.save_pdf("Save PDF with selected pages")
        if not output:
            return
        self.run_job(lambda: keep_pages(source, output, pages),
                     lambda path: self.done(f"Kept {len(pages)} page(s)", path),
                     "Building PDF from selected pages")

    def drop_pages_ui(self):
        source = self.choose_pdf("Select PDF")
        if not source:
            return
        dialog = PagePickerDialog(source, self, title="Drop selected pages", mode="drop")
        if dialog.exec() != dialog.DialogCode.Accepted:
            return
        pages = dialog.selected_pages_1based()
        if not pages:
            QMessageBox.warning(self, "No pages selected", "Tick at least one page to remove.")
            return
        output = self.save_pdf("Save PDF without selected pages")
        if not output:
            return
        self.run_job(lambda: drop_pages(source, output, pages),
                     lambda path: self.done(f"Removed {len(pages)} page(s)", path),
                     "Removing selected pages")
