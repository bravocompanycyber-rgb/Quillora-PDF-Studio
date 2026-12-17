#!/usr/bin/env python3
"""Apply product UX patches to ui/main_window.py (idempotent)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
path = ROOT / "ui" / "main_window.py"
text = path.read_text(encoding="utf-8")
original = text

if "QCheckBox" not in text.split("class MainWindow")[0]:
    text = text.replace(
        "from PySide6.QtWidgets import (",
        "from PySide6.QtWidgets import (\n    QCheckBox, QComboBox, QLineEdit, QListWidget,",
        1,
    )
if "QSize" not in text.split("class MainWindow")[0]:
    text = text.replace("from PySide6.QtCore import", "from PySide6.QtCore import QSize,", 1)

if '"Settings"' not in text:
    nav_start = text.find("items = [")
    if nav_start > 0:
        nav_end = text.find("]", nav_start) + 1
        text = (
            text[:nav_start]
            + """items = [
            ("fa6s.house", "Overview"),
            ("fa6s.file-lines", "PDF Workspace"),
            ("fa6s.screwdriver-wrench", "PDF Tools"),
            ("fa6s.camera", "OCR & Scanning"),
            ("fa6s.layer-group", "Batch Center"),
            ("fa6s.shield-halved", "Security"),
            ("fa6s.gear", "Settings"),
            ("fa6s.circle-question", "Help & About"),
        ]"""
            + text[nav_end:]
        )

if "self._settings_page()" not in text:
    text = text.replace("self._help()", "self._settings_page()\n        self._help()", 1)

for old, new in [
    (
        'names = ["Overview", "PDF Workspace", "PDF Tools", "OCR & Scanning", "Batch Center", "Security", "Help & FAQ"]',
        'names = ["Overview", "PDF Workspace", "PDF Tools", "OCR & Scanning", "Batch Center", "Security", "Settings", "Help & About"]',
    ),
    (
        'names = ["Overview", "PDF Workspace", "PDF Tools", "OCR & Scanning", "Batch Center", "Security", "Help & About"]',
        'names = ["Overview", "PDF Workspace", "PDF Tools", "OCR & Scanning", "Batch Center", "Security", "Settings", "Help & About"]',
    ),
]:
    text = text.replace(old, new)

if "def _start_dir" not in text:
    block = '''
    def _start_dir(self) -> str:
        try:
            from core.app_settings import load_settings
            s = load_settings()
            for key in ("last_folder", "start_folder"):
                folder = (s.get(key) or "").strip()
                if folder and Path(folder).is_dir():
                    return folder
        except Exception:
            pass
        return str(Path.home())

    def _remember_folder(self, path):
        if not path:
            return
        try:
            from core.app_settings import set_value
            p = Path(path)
            folder = str(p.parent if p.suffix else p)
            if Path(folder).is_dir():
                set_value("last_folder", folder)
        except Exception:
            pass

    def choose_pdf(self, title="Select PDF"):
        path, _ = QFileDialog.getOpenFileName(
            self, title, self._start_dir(), "PDF files (*.pdf);;All files (*.*)",
            options=QFileDialog.Option(0),
        )
        self._remember_folder(path)
        return path

    def save_pdf(self, title="Save PDF"):
        path, _ = QFileDialog.getSaveFileName(
            self, title, self._start_dir(), "PDF files (*.pdf);;All files (*.*)",
            options=QFileDialog.Option(0),
        )
        if path and not path.lower().endswith(".pdf"):
            path += ".pdf"
        self._remember_folder(path)
        return path

    def choose_folder(self, title="Choose output folder"):
        safe_title = title.replace("directory", "folder").replace("Directory", "Folder")
        path = QFileDialog.getExistingDirectory(
            self, safe_title, self._start_dir(), options=QFileDialog.Option(0),
        )
        self._remember_folder(path)
        return path

'''
    start = text.find("    def choose_pdf(self")
    if start >= 0:
        end = text.find("    def require_pdf", start)
        if end < 0:
            end = text.find("    def open_pdf", start)
        text = text[:start] + block + text[end:]
    else:
        start = text.find("    def open_pdf")
        text = text[:start] + block + text[start:]

if "def _settings_page" not in text:
    settings = '''
    def _settings_page(self):
        from core.app_settings import load_settings, save_settings
        p = QWidget()
        l = QVBoxLayout(p)
        l.addWidget(self.heading("Settings", "Simple preferences. Click Save when done."))
        s = load_settings()
        l.addWidget(QLabel("Page thumbnail size"))
        self.setting_thumb = QComboBox()
        for label, val in [("Small icons", "small"), ("Medium icons", "medium"), ("Large icons", "large"), ("Grid (4 across)", "grid")]:
            self.setting_thumb.addItem(label, val)
        self.setting_thumb.setCurrentIndex(max(0, self.setting_thumb.findData(s.get("thumbnail_mode", "medium"))))
        self.setting_thumb.setMaximumWidth(280)
        l.addWidget(self.setting_thumb)
        l.addWidget(QLabel("Default folder for Open / Save (blank = last used)"))
        folder_row = QHBoxLayout()
        self.setting_folder = QLineEdit(s.get("start_folder") or "")
        browse = QPushButton("Browse…")
        browse.clicked.connect(lambda: self.setting_folder.setText(self.choose_folder("Choose default folder") or self.setting_folder.text()))
        folder_row.addWidget(self.setting_folder, 1)
        folder_row.addWidget(browse)
        l.addLayout(folder_row)
        self.setting_confirm = QCheckBox("Ask before permanent / destructive actions (recommended)")
        self.setting_confirm.setChecked(bool(s.get("confirm_destructive", True)))
        l.addWidget(self.setting_confirm)
        l.addWidget(QLabel("Default compression level"))
        self.setting_compress = QComboBox()
        for label, val in [("Fast", "fast"), ("Balanced", "balanced"), ("Maximum", "max")]:
            self.setting_compress.addItem(label, val)
        self.setting_compress.setCurrentIndex(max(0, self.setting_compress.findData(s.get("default_compress_level", "balanced"))))
        self.setting_compress.setMaximumWidth(280)
        l.addWidget(self.setting_compress)
        save_btn = QPushButton("  Save settings")
        save_btn.setObjectName("Primary")
        def save_now():
            data = load_settings()
            data["thumbnail_mode"] = self.setting_thumb.currentData()
            data["start_folder"] = self.setting_folder.text().strip()
            data["confirm_destructive"] = self.setting_confirm.isChecked()
            data["default_compress_level"] = self.setting_compress.currentData()
            save_settings(data)
            self.apply_thumbnail_mode(data["thumbnail_mode"])
            QMessageBox.information(self, "Settings saved", "Your preferences were saved.")
        save_btn.clicked.connect(save_now)
        l.addWidget(save_btn, 0, Qt.AlignmentFlag.AlignLeft)
        tip = QLabel("File windows use normal Windows Explorer (Quick Access, This PC, drives).")
        tip.setWordWrap(True)
        tip.setObjectName("Muted")
        l.addWidget(tip)
        l.addStretch()
        self.add_scroll_page(p)

    def apply_thumbnail_mode(self, mode: str = "medium"):
        if not hasattr(self, "page_list"):
            return
        sizes = {"small": 48, "medium": 90, "large": 140, "grid": 110}
        side = sizes.get(mode, 90)
        self.page_list.setIconSize(QSize(side, int(side * 1.3)))
        if mode == "grid":
            self.page_list.setViewMode(QListWidget.ViewMode.IconMode)
            self.page_list.setResizeMode(QListWidget.ResizeMode.Adjust)
            self.page_list.setMovement(QListWidget.Movement.Static)
            self.page_list.setSpacing(10)
            self.page_list.setGridSize(QSize(side + 36, int(side * 1.3) + 36))
        else:
            self.page_list.setViewMode(QListWidget.ViewMode.ListMode)
            self.page_list.setSpacing(4)

    def print_open_pdf(self):
        source = self.require_pdf("Select PDF to print")
        if not source:
            return
        from ui.print_helper import print_pdf
        if print_pdf(self, source, silent=False):
            self.statusBar().showMessage("Sent to printer.", 5000)

    def print_silent_ui(self):
        source = self.require_pdf("Select PDF to print")
        if not source:
            return
        from ui.print_helper import print_pdf
        if print_pdf(self, source, silent=True):
            self.statusBar().showMessage("Silent print sent to default printer.", 5000)

    def import_scan_ui(self):
        from ui.scan_helper import import_from_scanner_or_images
        path = import_from_scanner_or_images(self)
        if path:
            self.open_pdf(path)

'''
    sp = text.find("    def show_page(self, index):")
    text = text[:sp] + settings + text[sp:]

if "Page view:" not in text:
    split_idx = text.find("split = QSplitter")
    if split_idx > 0:
        toolbar = '''
        view_row = QHBoxLayout()
        view_row.addWidget(QLabel("Page view:"))
        for label, mode in [("Small", "small"), ("Medium", "medium"), ("Large", "large"), ("Grid 4x", "grid")]:
            b = QPushButton(label)
            b.setMaximumWidth(90)
            b.clicked.connect(lambda checked=False, m=mode: self.apply_thumbnail_mode(m))
            view_row.addWidget(b)
        view_row.addStretch()
        btn_print = QPushButton("Print")
        btn_print.clicked.connect(self.print_open_pdf)
        btn_scan = QPushButton("Import scan")
        btn_scan.clicked.connect(self.import_scan_ui)
        btn_redact = QPushButton("Highlight redact")
        btn_redact.setObjectName("Primary")
        btn_redact.clicked.connect(self.manual_redact_ui)
        view_row.addWidget(btn_print)
        view_row.addWidget(btn_scan)
        view_row.addWidget(btn_redact)
        l.addLayout(view_row)

'''
        text = text[:split_idx] + toolbar + text[split_idx:]

if "Publisher: Bravo Company" not in text:
    text = text.replace(
        '        link = QPushButton("  Open GitHub project")',
        '''        about = QLabel(
            f"<b>{APP_NAME}</b> version {VERSION}<br>"
            "Publisher: Bravo Company<br>"
            "Processing is local — your documents stay on this computer."
        )
        about.setWordWrap(True)
        about.setStyleSheet("padding:10px;background:#eef4fb;border:1px solid #c9d7ea;border-radius:10px;")
        l.addWidget(about)
        link = QPushButton("  Open GitHub project")''',
        1,
    )

if "CompressCompareDialog" not in text and "def compress_pdf(self):" in text:
    start = text.find("    def compress_pdf(self):")
    end = text.find("\n    def ", start + 10)
    text = (
        text[:start]
        + '''    def compress_pdf(self):
        source = self.require_pdf("Select PDF to compress")
        if not source:
            return
        output = self.save_pdf("Save compressed PDF")
        if not output:
            return
        def after(result):
            self.done("Compressed PDF saved", result)
            try:
                from ui.compress_compare import CompressCompareDialog
                CompressCompareDialog(source, output, self).exec()
            except Exception:
                pass
        self.run_job(lambda: PDFEngine.compress_pdf(source, output), after, "Compressing PDF")
'''
        + text[end:]
    )

if text == original:
    print("Product UX already applied.")
else:
    path.write_text(text, encoding="utf-8")
    print(f"Updated {path}")
