from __future__ import annotations

import itertools
import logging
import os
import json
import threading
from pathlib import Path

import qtawesome as qta
from PySide6.QtCore import Qt, QSize, QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtGui import QDesktopServices, QDragEnterEvent, QDropEvent, QIcon, QImage, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QLabel,
    QListWidget, QListWidgetItem, QMainWindow, QMessageBox, QProgressBar,
    QPushButton, QScrollArea, QSplitter, QStackedWidget, QStatusBar,
    QTextBrowser, QVBoxLayout, QWidget, QInputDialog, QLineEdit, QComboBox
)

from core.config import APP_NAME, VERSION
from core.bundled_tools import bundled_executable, bundled_fynepdf_cli
from core.advanced_pdf import AdvancedPDF
from core.database import initialize_database, get_recent_documents, record_document, record_operation
from core.ocr_engine import OCREngine
from core.pdf_engine import PDFEngine
from core.smart_tools import SmartPDF
from core.diagnostics import run_diagnostics, repair_local_environment
from core.signatures import sign_pdf as certificate_sign_pdf, verify_signatures
from core.standards import convert_to_pdfa, accessibility_preflight, remediate_pdfua_metadata, pdfa_conversion_capabilities
from core.font_manager import inspect_pdf_fonts
from core.accessibility_editor import inspect_structure_tree, edit_structure_tree
from core.layout_editor import replace_text_with_style, replace_embedded_image, list_image_placements, replace_image_placement
from core.annotations import add_highlight, add_note
from core.office_bridge import pdf_to_docx, office_to_pdf, office_to_pdfua, libreoffice_status
from core.form_builder import create_advanced_form, fill_advanced_form, validate_advanced_form
from core.workers import TaskRunner

log = logging.getLogger("quillora.ui")

STYLE = """
QMainWindow{background:#f3f6fb}
QWidget{font-family:'Segoe UI';font-size:10pt;color:#17263d}
QFrame#Sidebar{background:#101d32;border:0}
QLabel#Brand{color:#fff;font-size:18pt;font-weight:800;letter-spacing:0.5px;padding-right:4px}
QLabel#BrandSub{color:#91a8c7;font-size:8pt;letter-spacing:0.5px;padding-right:4px}
QLabel#PageTitle{font-size:20pt;font-weight:750;color:#14243b;padding-top:4px;padding-bottom:2px}
QLabel#Muted{color:#718198;padding-bottom:4px}
QPushButton{background:#fff;border:1px solid #dce5ef;border-radius:9px;padding:10px 13px;text-align:left}
QPushButton:hover{background:#edf4ff;border-color:#9bbbe7}
QPushButton#Primary{background:#2468d5;color:#fff;border:0;font-weight:700}
QPushButton#Primary:hover{background:#1958bd}
QPushButton#Nav{background:transparent;border:0;color:#c5d0e0;padding:12px;text-align:left}
QPushButton#Nav:hover{background:#1b2e4b;color:#fff}
QPushButton#Nav:checked{background:#24436b;color:#fff;border-left:3px solid #6ea5ff}
QFrame#Card{background:#fff;border:1px solid #e1e8f1;border-radius:13px}
QListWidget{background:#fff;border:1px solid #e1e8f1;border-radius:10px;padding:5px}
QListWidget::item{padding:8px;border-radius:7px}
QListWidget::item:selected{background:#e8f1ff;color:#163d76}
QTextBrowser{background:#fff;border:1px solid #e1e8f1;border-radius:10px;padding:12px}
QProgressBar{border:0;border-radius:4px;background:#e3eaf3;max-height:7px}
QProgressBar::chunk{background:#3479df;border-radius:4px}
QStatusBar{background:#fff;color:#6b7b91;border-top:1px solid #e2e9f2}
"""

class ActionCard(QFrame):
    def __init__(self, icon_name, title, description, callback):
        super().__init__()
        self.setObjectName("Card")
        self.setMinimumHeight(154)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 14, 15, 14)
        layout.setSpacing(7)
        icon = QLabel()
        icon.setFixedSize(27, 27)
        icon.setPixmap(qta.icon(icon_name, color="#2868c7").pixmap(25, 25))
        heading = QLabel(title)
        heading.setWordWrap(True)
        heading.setStyleSheet("font-size:12pt;font-weight:700;color:#172b46")
        detail = QLabel(description)
        detail.setObjectName("Muted")
        detail.setWordWrap(True)
        detail.setMinimumHeight(34)
        action = QPushButton("Open tool  ›")
        action.setObjectName("Primary")
        action.setMinimumHeight(36)
        action.clicked.connect(callback)
        layout.addWidget(icon)
        layout.addWidget(heading)
        layout.addWidget(detail, 1)
        layout.addWidget(action)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} | Bravo Company")
        screen = QGuiApplication.primaryScreen()
        available = screen.availableGeometry() if screen else None
        screen_width = available.width() if available else 1366
        screen_height = available.height() if available else 768
        min_width = min(980, max(720, screen_width - 40))
        min_height = min(650, max(500, screen_height - 60))
        self.setMinimumSize(min_width, min_height)
        self.resize(min(1450, max(min_width, int(screen_width * 0.88))),
                    min(900, max(min_height, int(screen_height * 0.88))))
        self.setStyleSheet(STYLE)
        self.setAcceptDrops(True)
        initialize_database()
        self.current_pdf = None
        self.current_page = 0
        self.total_pages = 0
        self._thumbnail_loaded = set()
        self._thumbnail_pending = set()
        self._ids = itertools.count(1)
        self._callbacks = {}
        # Keep background work conservative on low-core machines.
        cpu_count = os.cpu_count() or 2
        worker_count = max(1, min(4, cpu_count // 2))
        self.runner = TaskRunner(self, max_threads=worker_count)
        self.runner.job_started.connect(lambda _: self.progress.show())
        self.runner.job_succeeded.connect(self._job_success)
        self.runner.job_failed.connect(self._job_error)
        self.runner.job_finished.connect(self._job_finished)
        self._build()
        self.show_page(0)
        self.refresh_recent()
        self.statusBar().showMessage(f"{APP_NAME} {VERSION}  •  Local processing")

    def _build(self):
        root = QWidget()
        shell = QHBoxLayout(root)
        shell.setContentsMargins(0, 0, 0, 0)
        shell.setSpacing(0)

        side = QFrame()
        side.setObjectName("Sidebar")
        side.setFixedWidth(250)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(16, 22, 12, 18)
        brand = QLabel("QUILLORA")
        brand.setObjectName("Brand")
        brand.setWordWrap(True)
        brand.setMinimumHeight(32)
        sub = QLabel("PDF STUDIO / BRAVO COMPANY")
        sub.setObjectName("BrandSub")
        sub.setWordWrap(True)
        sub.setMinimumHeight(34)
        sl.addWidget(brand)
        sl.addWidget(sub)
        sl.addSpacing(20)
        self.nav = []
        nav = [
            ("fa6s.house", "Overview"), ("fa6s.file-pdf", "PDF Workspace"),
            ("fa6s.screwdriver-wrench", "PDF Tools"), ("fa6s.camera", "OCR & Scanning"),
            ("fa6s.layer-group", "Batch Center"), ("fa6s.shield-halved", "Security"),
            ("fa6s.circle-question", "Help & FAQ")
        ]
        for i, (ico, label) in enumerate(nav):
            b = QPushButton("  " + label)
            b.setObjectName("Nav")
            b.setCheckable(True)
            b.setIcon(qta.icon(ico, color="#c5d0e0"))
            b.setIconSize(QSize(18, 18))
            b.clicked.connect(lambda checked=False, ix=i: self.show_page(ix))
            sl.addWidget(b)
            self.nav.append(b)
        sl.addStretch()
        privacy = QLabel("PRIVATE BY DESIGN\nYour documents stay on this computer.")
        privacy.setStyleSheet("color:#91a8c7;font-size:8pt;padding:10px")
        privacy.setWordWrap(True)
        sl.addWidget(privacy)

        content = QWidget()
        cl = QVBoxLayout(content)
        cl.setContentsMargins(28, 24, 28, 18)
        top = QHBoxLayout()
        self.crumb = QLabel("Overview")
        self.crumb.setStyleSheet("color:#718198;font-weight:600")
        top.addWidget(self.crumb)
        top.addStretch()
        open_btn = QPushButton("  Open PDF")
        open_btn.setObjectName("Primary")
        open_btn.setIcon(qta.icon("fa6s.folder-open", color="#fff"))
        open_btn.clicked.connect(self.open_pdf)
        top.addWidget(open_btn)
        cl.addLayout(top)
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.hide()
        cl.addWidget(self.progress)
        self.stack = QStackedWidget()
        self._dashboard()
        self._workspace()
        self._tools()
        self._ocr()
        self._batch()
        self._security()
        self._help()
        cl.addWidget(self.stack, 1)
        shell.addWidget(side)
        shell.addWidget(content, 1)
        self.setCentralWidget(root)
        self.setStatusBar(QStatusBar())
        self._batch_cancel_event = None
        self.cancel_batch_button = QPushButton("Cancel batch")
        self.cancel_batch_button.setEnabled(False)
        self.cancel_batch_button.clicked.connect(self.cancel_batch)
        self.statusBar().addPermanentWidget(self.cancel_batch_button)

    def add_scroll_page(self, page):
        """Add a vertically scrollable page so content is never squeezed to the window height."""
        # Outer padding prevents title glyphs from being clipped by the scroll viewport.
        if page.layout() is not None:
            margins = page.layout().contentsMargins()
            page.layout().setContentsMargins(
                max(margins.left(), 4),
                max(margins.top(), 8),
                max(margins.right(), 4),
                max(margins.bottom(), 12),
            )
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll.setWidget(page)
        self.stack.addWidget(scroll)

    def heading(self, title, subtitle):
        w = QWidget()
        l = QVBoxLayout(w)
        l.setContentsMargins(0, 6, 0, 12)
        l.setSpacing(4)
        h = QLabel(title)
        h.setObjectName("PageTitle")
        h.setWordWrap(True)
        h.setMinimumHeight(36)
        s = QLabel(subtitle)
        s.setObjectName("Muted")
        s.setWordWrap(True)
        s.setMinimumHeight(22)
        l.addWidget(h)
        l.addWidget(s)
        return w

    def dashboard_card(self, grid, row, col, icon, title, desc, fn):
        grid.addWidget(ActionCard(icon, title, desc, fn), row, col)

    def _dashboard(self):
        p = QWidget()
        l = QVBoxLayout(p)
        l.addWidget(self.heading("Your documents, under control",
                                 "A focused workspace for reading, organizing, converting and protecting PDFs."))
        hero = QFrame()
        hero.setObjectName("Card")
        hl = QHBoxLayout(hero)
        welcome = QVBoxLayout()
        title = QLabel("Welcome to Quillora PDF Studio")
        title.setStyleSheet("font-size:18pt;font-weight:750;color:#14243b")
        welcome.addWidget(title)
        welcome.addWidget(QLabel("Work locally. Process confidently. Keep control of your documents."))
        launch = QPushButton("  Open a document")
        launch.setObjectName("Primary")
        launch.setIcon(qta.icon("fa6s.file-circle-plus", color="#fff"))
        launch.clicked.connect(self.open_pdf)
        welcome.addWidget(launch, 0, Qt.AlignmentFlag.AlignLeft)
        hl.addLayout(welcome, 1)
        badge = QLabel("LOCAL\nFIRST")
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        badge.setStyleSheet("background:#eaf2ff;color:#235eb4;font-size:15pt;font-weight:800;border-radius:14px;padding:18px")
        hl.addWidget(badge)
        l.addWidget(hero)
        l.addWidget(QLabel("Quick actions"))
        grid = QGridLayout()
        grid.setSpacing(12)
        self.dashboard_card(grid, 0, 0, "fa6s.object-group", "Merge PDFs", "Combine PDF documents.", self.merge_pdf)
        self.dashboard_card(grid, 0, 1, "fa6s.scissors", "Split PDF", "Export each page separately.", self.split_pdf)
        self.dashboard_card(grid, 1, 0, "fa6s.file-zipper", "Compress PDF", "Optimize PDF structure and streams.", self.compress_pdf)
        self.dashboard_card(grid, 1, 1, "fa6s.images", "PDF to images", "Export pages as PNG files.", self.convert_pdf_images)
        self.dashboard_card(grid, 2, 0, "fa6s.stethoscope", "System self-check", "Detect missing dependencies and repair app-owned folders safely.", self.system_self_check)
        l.addLayout(grid)
        l.addWidget(QLabel("Recent documents are not stored on this device"))
        self.recent = QListWidget()
        self.recent.setMaximumHeight(145)
        self.recent.itemDoubleClicked.connect(lambda item: self.open_pdf(item.data(Qt.ItemDataRole.UserRole)))
        l.addWidget(self.recent)
        l.addStretch()
        self.add_scroll_page(p)

    def _workspace(self):
        p = QWidget()
        l = QVBoxLayout(p)
        l.addWidget(self.heading("PDF Workspace", "Navigate pages, preview documents and save organized copies."))
        bar = QHBoxLayout()
        for label, icon, fn in [
            ("Previous", "fa6s.chevron-left", self.previous_page),
            ("Next", "fa6s.chevron-right", self.next_page),
            ("Rotate 90°", "fa6s.rotate-right", self.rotate_current_page),
            ("Save reordered copy", "fa6s.floppy-disk", self.save_reordered),
            ("Delete selected", "fa6s.trash-can", self.delete_selected_pages)
        ]:
            b = QPushButton(label)
            b.setIcon(qta.icon(icon, color="#2868c7"))
            b.clicked.connect(fn)
            bar.addWidget(b)
        bar.addStretch()
        self.page_info = QLabel("No document open")
        self.page_info.setObjectName("Muted")
        bar.addWidget(self.page_info)
        l.addLayout(bar)
        split = QSplitter(Qt.Orientation.Horizontal)
        self.page_list = QListWidget()
        self.page_list.setMinimumWidth(170)
        self.page_list.setMaximumWidth(230)
        self.page_list.setViewMode(QListWidget.ViewMode.IconMode)
        self.page_list.setIconSize(QSize(100, 130))
        self.page_list.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.page_list.setMovement(QListWidget.Movement.Snap)
        self.page_list.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.page_list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.page_list.currentRowChanged.connect(self._select_page)
        split.addWidget(self.page_list)
        self.preview = QLabel("Open a PDF to see its pages here.")
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview.setMinimumSize(450, 520)
        self.preview.setStyleSheet("background:#e9eef5;border:1px solid #dce5ef;border-radius:12px;color:#728198")
        scroll = QScrollArea()
        scroll.setWidget(self.preview)
        scroll.setWidgetResizable(True)
        split.addWidget(scroll)
        split.setStretchFactor(1, 1)
        l.addWidget(split, 1)
        self.add_scroll_page(p)

    def _tools(self):
        p = QWidget()
        l = QVBoxLayout(p)
        l.addWidget(self.heading("PDF Tools", "Everyday document operations, processed on your computer."))
        grid = QGridLayout()
        cards = [
            ("fa6s.object-group", "Merge PDFs", "Combine several PDFs.", self.merge_pdf),
            ("fa6s.scissors", "Split PDF", "Export every page separately.", self.split_pdf),
            ("fa6s.file-zipper", "Compress PDF", "Optimize PDF structure.", self.compress_pdf),
            ("fa6s.images", "PDF to images", "Render each page to PNG.", self.convert_pdf_images),
            ("fa6s.file-pdf", "Images to PDF", "Create PDF from image files.", self.images_to_pdf),
            ("fa6s.file-lines", "Extract text", "Save selectable text as TXT.", self.extract_text),
            ("fa6s.trash-can", "Delete pages", "Remove selected pages from a copy.", self.delete_selected_pages),
            ("fa6s.rotate-right", "Rotate page", "Save a rotated copy.", self.rotate_current_page),
            ("fa6s.stamp", "Add watermark", "Place a visible text watermark on every page.", self.add_watermark),
            ("fa6s.list-ol", "Page numbering", "Add page numbers to a new PDF copy.", self.add_page_numbers),
            ("fa6s.user-secret", "Redact text", "Permanently remove matching searchable text.", self.redact_text),
            ("fa6s.file-export", "Extract page range", "Create a PDF from selected page numbers.", self.extract_pages),
            ("fa6s.file-import", "Insert another PDF", "Insert pages from another PDF.", self.insert_pages),
            ("fa6s.circle-info", "View metadata", "Inspect the PDF document properties.", self.view_metadata),
            ("fa6s.stethoscope", "Document health check", "Detect common issues, scans, size and form fields.", self.inspect_document),
            ("fa6s.screwdriver-wrench", "Repair PDF copy", "Rebuild and verify a separate copy; preserve the original.", self.repair_pdf),
            ("fa6s.file-zipper", "Smart compression", "Choose a lossless optimization level and compare file sizes.", self.smart_compress),
            ("fa6s.code-compare", "Compare documents", "Find page-by-page selectable-text changes.", self.compare_documents),
            ("fa6s.images", "Visual comparison", "Render both PDFs and save difference images.", self.visual_compare_documents),
            ("fa6s.file-zipper", "Image compression", "Downsample and recompress embedded images; review quality.", self.compress_pdf_images),
            ("fa6s.file-word", "PDF to editable DOCX", "Reconstruct editable text and images in a Word document.", self.export_pdf_to_docx),
            ("fa6s.file-pdf", "Office to PDF", "Convert Word, Excel, PowerPoint and OpenDocument files using LibreOffice.", self.convert_office_to_pdf),
            ("fa6s.highlighter", "Highlight area", "Add a review highlight to a page region.", self.highlight_pdf_area),
            ("fa6s.note-sticky", "Add note", "Attach a reviewer note to a page.", self.add_pdf_note),
            ("fa6s.pen-to-square", "Replace text", "Retain approximate original text style; inspect edited layout.", self.replace_pdf_text),
            ("fa6s.font", "Inspect PDF fonts", "Show exact font names, embedded status, missing fonts and local fallback suggestions.", self.inspect_pdf_fonts_ui),
            ("fa6s.image", "Replace image placement", "Visually replace one image occurrence without changing other placements.", self.replace_pdf_image),
            ("fa6s.rectangle-list", "Create form field", "Add a basic fillable text, checkbox or choice field.", self.create_form_field),
            ("fa6s.list-check", "Advanced form builder", "Create multiple fields from a JSON layout and embed validation rules.", self.create_advanced_form_ui),
            ("fa6s.list-check", "Validate and fill form", "Apply required, format, range, choice and calculation rules before saving.", self.fill_advanced_form_ui),
            ("fa6s.pen-to-square", "Fill PDF form", "Inspect and fill existing AcroForm fields in a new copy.", self.fill_pdf_form)
        ]
        for i, (ico, title, desc, fn) in enumerate(cards):
            grid.addWidget(ActionCard(ico, title, desc, fn), i // 3, i % 3)
        l.addLayout(grid)
        l.addStretch()
        self.add_scroll_page(p)

    def _ocr(self):
        p = QWidget()
        l = QVBoxLayout(p)
        l.addWidget(self.heading("OCR & Scanning", "Turn scanned pages and images into searchable text."))
        self.ocr_status = QLabel()
        self.ocr_status.setWordWrap(True)
        self.ocr_status.setObjectName("Muted")
        l.addWidget(self.ocr_status)
        l.addWidget(QLabel("Recognition language"))
        self.language = QComboBox()
        self.language.setMaximumWidth(250)
        self.language.addItem("English (eng)", "eng")
        l.addWidget(self.language)
        b = QPushButton("  Create searchable PDF")
        b.setObjectName("Primary")
        b.setIcon(qta.icon("fa6s.magnifying-glass", color="#fff"))
        b.clicked.connect(self.searchable_pdf)
        l.addWidget(b, 0, Qt.AlignmentFlag.AlignLeft)
        b2 = QPushButton("  Extract text from image")
        b2.setIcon(qta.icon("fa6s.image", color="#2868c7"))
        b2.clicked.connect(self.image_ocr)
        l.addWidget(b2, 0, Qt.AlignmentFlag.AlignLeft)
        l.addStretch()
        self.add_scroll_page(p)
        self.refresh_ocr()

    def _batch(self):
        p = QWidget()
        l = QVBoxLayout(p)
        l.addWidget(self.heading("Batch Center", "Process groups of files and keep originals unchanged."))
        l.addWidget(ActionCard("fa6s.images", "Batch PDF to PNG", "Render each PDF into a separate folder.", self.batch_convert))
        l.addWidget(ActionCard("fa6s.file-zipper", "Batch compression", "Choose the smallest verified output for each PDF.", self.batch_compress))
        l.addWidget(ActionCard("fa6s.file-circle-check", "Batch PDF recovery", "Repair a group of PDFs without modifying their originals.", self.batch_repair_pdfs))
        l.addWidget(ActionCard("fa6s.file-pen", "Batch form filling", "Apply one validated JSON field set to multiple PDF forms.", self.batch_fill_forms))
        l.addStretch()
        self.add_scroll_page(p)

    def _security(self):
        p = QWidget()
        l = QVBoxLayout(p)
        l.addWidget(self.heading("Document Security", "Protect local PDF copies with encryption."))
        l.addWidget(ActionCard("fa6s.lock", "Password-protect PDF", "Apply AES-256 encryption to a new output copy.", self.protect_pdf))
        l.addWidget(ActionCard("fa6s.file-signature", "Certificate digital signature", "Sign a PDF with a PKCS#12 certificate.", self.certificate_sign_document))
        l.addWidget(ActionCard("fa6s.shield-halved", "Verify signatures", "Inspect signature integrity and certificate trust.", self.verify_document_signatures))
        l.addWidget(ActionCard("fa6s.file-circle-check", "Convert to PDF/A", "Use Ghostscript and an ICC profile; validate with veraPDF.", self.convert_pdfa))
        l.addWidget(ActionCard("fa6s.universal-access", "PDF/UA accessibility preflight", "Find common accessibility issues and remediation actions.", self.pdfua_preflight))
        l.addWidget(ActionCard("fa6s.file-circle-check", "Fix PDF accessibility metadata", "Set document title and catalog language in a separate copy.", self.remediate_pdfua_metadata_ui))
        l.addWidget(ActionCard("fa6s.universal-access", "Edit semantic tag tree", "Inspect existing tags; set Figure alt text, ActualText, language, table headers and safe reading order.", self.edit_pdf_structure_tree))
        l.addWidget(ActionCard("fa6s.universal-access", "Create tagged PDF/UA from Word", "Export a semantically structured Word document with LibreOffice tagged-PDF options.", self.create_pdfua_from_office))
        l.addWidget(ActionCard("fa6s.file-circle-check", "Validate PDF/A or PDF/UA", "Run veraPDF conformance checks when the validator is installed.", self.validate_pdf_standard))
        note = QLabel("Keep passwords and private certificates secure. Signature integrity and certificate trust are reported separately. PDF/UA requires semantic tagging, reading-order checks and human review; an automated preflight is not a compliance certificate.")
        note.setObjectName("Muted")
        note.setWordWrap(True)
        l.addWidget(note)
        l.addStretch()
        self.add_scroll_page(p)

    def _help(self):
        p = QWidget()
        l = QVBoxLayout(p)
        l.addWidget(self.heading("Help & FAQ", "Setup, OCR, troubleshooting and feature boundaries."))
        browser = QTextBrowser()
        browser.setOpenExternalLinks(True)
        path = Path(__file__).resolve().parents[1] / "docs" / "FAQ.md"
        if path.exists():
            try:
                import markdown
                browser.setHtml(markdown.markdown(path.read_text(encoding="utf-8"), extensions=["tables", "fenced_code"]))
            except Exception:
                browser.setPlainText(path.read_text(encoding="utf-8"))
        else:
            browser.setPlainText("Run setup.bat for first-time installation. Use start.bat to launch.")
        l.addWidget(browser, 1)
        link = QPushButton("  Open GitHub project")
        link.setIcon(qta.icon("fa6b.github", color="#2868c7"))
        link.clicked.connect(lambda: QDesktopServices.openUrl(QUrl("https://github.com/bravocompanycyber-rgb/Quillora-PDF-Studio")))
        l.addWidget(link, 0, Qt.AlignmentFlag.AlignLeft)
        self.add_scroll_page(p)

    def show_page(self, index):
        if 0 <= index < self.stack.count():
            self.stack.setCurrentIndex(index)
            names = ["Overview", "PDF Workspace", "PDF Tools", "OCR & Scanning", "Batch Center", "Security", "Help & FAQ"]
            self.crumb.setText(names[index])
            for i, button in enumerate(self.nav):
                button.setChecked(i == index)

    def run_job(self, function, callback=None, label="Processing"):
        job = f"task-{next(self._ids)}"
        self._callbacks[job] = callback
        self.statusBar().showMessage(label + "…")
        try:
            self.runner.submit(job, function)
        except Exception as exc:
            self._callbacks.pop(job, None)
            QMessageBox.critical(self, "Could not start task", str(exc))

    def _job_success(self, job, result):
        callback = self._callbacks.pop(job, None)
        if callback:
            try:
                callback(result)
            except Exception as exc:
                log.exception("Task completion handler failed")
                QMessageBox.critical(self, "Quillora", str(exc))
        self.statusBar().showMessage("Operation completed.", 5000)

    def _job_error(self, job, error, detail):
        self._callbacks.pop(job, None)
        log.error("Background task failed: %s\n%s", error, detail)
        QMessageBox.critical(self, "Operation failed", error)
        self.statusBar().showMessage("Failed. Quillora does not save document-processing logs.", 8000)

    def _job_finished(self, job):
        if not self.runner.active_job_ids():
            self.progress.hide()
            self.cancel_batch_button.setEnabled(False)
            self._batch_cancel_event = None

    def cancel_batch(self):
        if self._batch_cancel_event is not None:
            self._batch_cancel_event.set()
            self.statusBar().showMessage("Cancellation requested; finishing the current file safely.", 5000)

    def done(self, title, result):
        QMessageBox.information(self, title, str(result))

    def choose_pdf(self, title="Select PDF"):
        return QFileDialog.getOpenFileName(self, title, "", "PDF (*.pdf)")[0]

    def save_pdf(self, title="Save PDF"):
        path = QFileDialog.getSaveFileName(self, title, "", "PDF (*.pdf)")[0]
        if path and not path.lower().endswith(".pdf"):
            path += ".pdf"
        return path

    def choose_folder(self, title="Choose output folder"):
        return QFileDialog.getExistingDirectory(self, title)

    def _thumbnail_key(self, source, index):
        stat = Path(source).stat()
        return (str(Path(source).resolve()), stat.st_mtime_ns, stat.st_size, int(index))

    def open_pdf(self, path=None):
        path = path or self.choose_pdf("Open PDF")
        if not path:
            return
        source = Path(path)
        try:
            count = PDFEngine.page_count(source)
        except Exception as exc:
            QMessageBox.critical(self, "Cannot open PDF", str(exc))
            return
        if count < 1:
            QMessageBox.warning(self, "Empty PDF", "This PDF contains no pages.")
            return
        self.current_pdf, self.total_pages, self.current_page = source, count, 0
        self._thumbnail_loaded.clear()
        self._thumbnail_pending.clear()
        record_document(source.name, source, "opened")
        self.page_list.clear()
        for index in range(count):
            item = QListWidgetItem(f"Page {index + 1}")
            item.setData(Qt.ItemDataRole.UserRole, index)
            self.page_list.addItem(item)
        self.page_info.setText(f"{count} pages • {source.name}")
        self.show_page(1)
        self.refresh_recent()
        self.load_thumbnails(source, count)
        self.page_list.setCurrentRow(0)
        self.render_current()

    def load_thumbnails(self, source, count):
        # Render a small initial window. Remaining thumbnails are generated only
        # when a page is selected, avoiding a large memory spike on long PDFs.
        indexes = list(range(min(count, 16)))
        keys = []
        for index in indexes:
            try:
                key = self._thumbnail_key(source, index)
            except OSError:
                continue
            if key not in self._thumbnail_loaded and key not in self._thumbnail_pending:
                keys.append((index, key))
                self._thumbnail_pending.add(key)
        if not keys:
            return

        def build():
            rendered = []
            for index, key in keys:
                try:
                    rendered.append((index, key, PDFEngine.render_page(source, index, zoom=0.20), None))
                except Exception as exc:
                    rendered.append((index, key, None, str(exc)))
            return rendered

        def ready(rendered):
            for index, key, data, error in rendered:
                self._thumbnail_pending.discard(key)
                if error or data is None:
                    continue
                if self.current_pdf != source or index >= self.page_list.count():
                    continue
                try:
                    if self._thumbnail_key(source, index) != key:
                        continue
                except OSError:
                    continue
                img = QImage.fromData(data)
                if not img.isNull():
                    self.page_list.item(index).setIcon(QIcon(QPixmap.fromImage(img)))
                    self._thumbnail_loaded.add(key)
            if count > len(indexes):
                self.statusBar().showMessage(
                    f"Thumbnails for the first {len(indexes)} pages are ready; others load when selected.",
                    7000,
                )
        self.run_job(build, ready, "Creating initial page thumbnails")

    def load_thumbnail(self, source, index):
        try:
            key = self._thumbnail_key(source, index)
        except OSError:
            return
        if key in self._thumbnail_loaded or key in self._thumbnail_pending:
            return
        self._thumbnail_pending.add(key)

        def build():
            try:
                return PDFEngine.render_page(source, index, zoom=0.20), None
            except Exception as exc:
                return None, str(exc)

        def ready(result):
            self._thumbnail_pending.discard(key)
            data, error = result
            if error or data is None or self.current_pdf != source:
                return
            try:
                if self._thumbnail_key(source, index) != key:
                    return
            except OSError:
                return
            if not 0 <= index < self.page_list.count():
                return
            image = QImage.fromData(data)
            if not image.isNull():
                self.page_list.item(index).setIcon(QIcon(QPixmap.fromImage(image)))
                self._thumbnail_loaded.add(key)
        self.run_job(build, ready, f"Rendering thumbnail for page {index + 1}")

    def render_current(self):
        if not self.current_pdf:
            return
        source, index = self.current_pdf, self.current_page
        def ready(data):
            if self.current_pdf != source or self.current_page != index:
                return
            img = QImage.fromData(data)
            if img.isNull():
                raise RuntimeError("Could not decode rendered page.")
            self.preview.setPixmap(QPixmap.fromImage(img).scaled(
                1100, 1300, Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation
            ))
            self.page_info.setText(f"Page {index + 1} of {self.total_pages} • {source.name}")
        self.run_job(lambda: PDFEngine.render_page(source, index, 1.35), ready, "Rendering page")

    def _select_page(self, row):
        if row >= 0 and self.current_pdf:
            self.current_page = self.page_list.item(row).data(Qt.ItemDataRole.UserRole)
            self.load_thumbnail(self.current_pdf, self.current_page)
            self.render_current()

    def previous_page(self):
        if self.current_pdf and self.current_page > 0:
            self.page_list.setCurrentRow(self.current_page - 1)

    def next_page(self):
        if self.current_pdf and self.current_page + 1 < self.total_pages:
            self.page_list.setCurrentRow(self.current_page + 1)

    def require_document(self):
        if not self.current_pdf:
            QMessageBox.information(self, "Open a PDF", "Open a PDF document first.")
            return False
        return True

    def rotate_current_page(self):
        if not self.require_document():
            return
        output = self.save_pdf("Save rotated copy")
        if output:
            source, index = self.current_pdf, self.current_page
            self.run_job(lambda: PDFEngine.rotate_page(source, output, index, 90),
                         lambda result: self.done("Rotated PDF saved", result), "Rotating page")

    def save_reordered(self):
        if not self.require_document():
            return
        order = [self.page_list.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.page_list.count())]
        output = self.save_pdf("Save reordered copy")
        if output:
            source = self.current_pdf
            self.run_job(lambda: PDFEngine.reorder_pages(source, output, order),
                         lambda result: self.done("Reordered PDF saved", result), "Saving page order")

    def delete_selected_pages(self):
        if not self.require_document():
            return
        selected = sorted({item.data(Qt.ItemDataRole.UserRole) for item in self.page_list.selectedItems()})
        if not selected:
            QMessageBox.information(self, "Select pages", "Select one or more page thumbnails first.")
            return
        output = self.save_pdf("Save copy without selected pages")
        if output:
            source = self.current_pdf
            self.run_job(lambda: PDFEngine.delete_pages(source, output, selected),
                         lambda result: self.done("Pages removed", result), "Removing pages")

    def merge_pdf(self):
        files = QFileDialog.getOpenFileNames(self, "Select PDFs to merge", "", "PDF (*.pdf)")[0]
        if len(files) < 2:
            return
        output = self.save_pdf("Save merged PDF")
        if output:
            self.run_job(lambda: PDFEngine.merge_pdfs(files, output),
                         lambda result: self.done("Merge complete", result), "Merging PDFs")

    def split_pdf(self):
        source = self.choose_pdf()
        folder = self.choose_folder() if source else ""
        if source and folder:
            self.run_job(lambda: PDFEngine.split_pdf(source, folder),
                         lambda results: self.done("Split complete", f"Created {len(results)} PDFs in {folder}"),
                         "Splitting PDF")

    def compress_pdf(self):
        source = self.choose_pdf()
        output = self.save_pdf("Save optimized PDF") if source else ""
        if source and output:
            self.run_job(lambda: PDFEngine.compress_pdf(source, output),
                         lambda result: self.done("Compression complete", result), "Compressing PDF")

    def convert_pdf_images(self):
        source = self.choose_pdf()
        folder = self.choose_folder("Choose image output folder") if source else ""
        if source and folder:
            self.run_job(lambda: PDFEngine.pdf_to_images(source, folder),
                         lambda results: self.done("Export complete", f"Created {len(results)} PNG images."),
                         "Rendering PDF pages")

    def images_to_pdf(self):
        images = QFileDialog.getOpenFileNames(self, "Select images", "", "Images (*.png *.jpg *.jpeg *.bmp *.tif *.tiff)")[0]
        output = self.save_pdf("Save image PDF") if images else ""
        if images and output:
            self.run_job(lambda: PDFEngine.images_to_pdf(images, output),
                         lambda result: self.done("PDF created", result), "Creating PDF")

    def extract_text(self):
        source = self.choose_pdf("Select PDF for text extraction")
        output = QFileDialog.getSaveFileName(self, "Save extracted text", "", "Text (*.txt)")[0] if source else ""
        if source and output:
            def extract():
                Path(output).write_text(PDFEngine.extract_text(source), encoding="utf-8")
                return output
            self.run_job(extract, lambda result: self.done("Text extracted", result), "Extracting text")


    def validate_pdf_standard(self):
        source = self.choose_pdf("Select PDF to validate")
        if not source:
            return
        profiles = ["1a", "1b", "2a", "2b", "2u", "3a", "3b", "3u", "4", "4e", "4f", "ua1", "ua2"]
        profile, ok = QInputDialog.getItem(
            self, "Conformance validation", "Validation profile:", profiles, 3, False
        )
        if not ok:
            return
        def show(result):
            lines = [
                f"File: {result['file']}",
                f"Profile: {result['profile']}",
                "Result: " + ("COMPLIANT" if result["compliant"] else "NOT COMPLIANT"),
                "", result["note"],
            ]
            for item in result["results"]:
                lines.append(f"{item['profile']}: {item['statement']}")
            QMessageBox.information(self, "Conformance validation", "\n".join(lines)[:12000])
        self.run_job(lambda: SmartPDF.validate_conformance(source, profile), show,
                     "Validating PDF conformance")

    def protect_pdf(self):
        source = self.choose_pdf("Select PDF to protect")
        if not source:
            return
        password, accepted = QInputDialog.getText(self, "PDF encryption", "Password (minimum 4 characters):", QLineEdit.EchoMode.Password)
        if not accepted:
            return
        output = self.save_pdf("Save encrypted PDF")
        if output:
            self.run_job(lambda: PDFEngine.protect_pdf(source, output, password),
                         lambda result: self.done("Protected PDF saved", result), "Encrypting PDF")

    def refresh_ocr(self):
        if OCREngine.check_tesseract():
            langs = OCREngine.available_languages()
            self.ocr_status.setText("Tesseract is ready. Installed languages: " + ", ".join(langs[:15]))
            self.language.clear()
            for lang in langs:
                self.language.addItem(lang, lang)
        else:
            self.ocr_status.setText("The bundled OCR engine is unavailable. Run Quillora's system self-check or reinstall the portable application. Other PDF tools remain available.")

    def searchable_pdf(self):
        source = self.choose_pdf("Select scanned PDF")
        output = self.save_pdf("Save searchable PDF") if source else ""
        lang = self.language.currentData() or "eng"
        if source and output:
            self.run_job(lambda: OCREngine.create_searchable_pdf(source, output, lang),
                         lambda result: self.done("Searchable PDF created", result), "Running OCR")

    def image_ocr(self):
        source = QFileDialog.getOpenFileName(self, "Select image", "", "Images (*.png *.jpg *.jpeg *.bmp *.tif *.tiff)")[0]
        output = QFileDialog.getSaveFileName(self, "Save OCR text", "", "Text (*.txt)")[0] if source else ""
        lang = self.language.currentData() or "eng"
        if source and output:
            def work():
                Path(output).write_text(OCREngine.extract_image_text(source, lang), encoding="utf-8")
                return output
            self.run_job(work, lambda result: self.done("OCR complete", result), "Recognizing image")

    def batch_convert(self):
        files = QFileDialog.getOpenFileNames(self, "Select PDFs", "", "PDF (*.pdf)")[0]
        folder = self.choose_folder("Batch output folder") if files else ""
        if not files or not folder:
            return
        cancel_event = threading.Event()
        self._batch_cancel_event = cancel_event
        self.cancel_batch_button.setEnabled(True)
        def work():
            good, bad = [], []
            for file in files:
                if cancel_event.is_set():
                    break
                try:
                    base = Path(folder) / Path(file).stem
                    target = base
                    suffix = 2
                    while target.exists():
                        target = Path(f"{base}_{suffix}")
                        suffix += 1
                    result = PDFEngine.pdf_to_images(file, target)
                    good.append((file, len(result)))
                except Exception as exc:
                    bad.append((file, str(exc)))
            return good, bad, cancel_event.is_set()
        def report(result):
            good, bad, cancelled = result
            self.cancel_batch_button.setEnabled(False)
            self._batch_cancel_event = None
            state = "cancelled" if cancelled else "partial" if bad else "completed"
            record_operation("batch PDF to images", files, folder, state)
            QMessageBox.information(self, "Batch results",
                f"Successful: {len(good)}\nFailed: {len(bad)}\nCancelled: {cancelled}\n\n" +
                "\n".join(f"{Path(p).name}: {e}" for p, e in bad[:8]))
        self.run_job(work, report, "Batch converting")

    def batch_compress(self):
        files = QFileDialog.getOpenFileNames(self, "Select PDFs", "", "PDF (*.pdf)")[0]
        folder = self.choose_folder("Batch output folder") if files else ""
        if not files or not folder:
            return
        level, accepted = QInputDialog.getItem(
            self, "Batch smart compression", "Optimization level:",
            ["balanced", "maximum", "fast"], 0, False
        )
        if not accepted:
            return
        mode, accepted = QInputDialog.getItem(
            self, "Batch image handling", "Image optimization:",
            ["Lossless only", "Allow lossy image reduction"], 0, False
        )
        if not accepted:
            return
        allow_lossy = mode.startswith("Allow")
        cancel_event = threading.Event()
        self._batch_cancel_event = cancel_event
        self.cancel_batch_button.setEnabled(True)

        def work():
            good, bad = [], []
            for file in files:
                if cancel_event.is_set():
                    break
                try:
                    dest = Path(folder) / f"{Path(file).stem}_compressed.pdf"
                    suffix = 2
                    while dest.exists():
                        dest = Path(folder) / f"{Path(file).stem}_compressed_{suffix}.pdf"
                        suffix += 1
                    result = SmartPDF.smart_compress(
                        file, dest, level=level, allow_lossy=allow_lossy
                    )
                    good.append((str(dest), result["saved_bytes"], result["lossy"]))
                except Exception as exc:
                    bad.append((file, str(exc)))
            return good, bad, cancel_event.is_set()

        def report(result):
            good, bad, cancelled = result
            self.cancel_batch_button.setEnabled(False)
            self._batch_cancel_event = None
            state = "cancelled" if cancelled else "partial" if bad else "completed"
            record_operation("batch smart compression", files, folder, state)
            total_saved = sum(item[1] for item in good)
            lossy_count = sum(1 for item in good if item[2])
            lines = [
                f"Successful: {len(good)}",
                f"Failed: {len(bad)}",
                f"Cancelled: {cancelled}",
                f"Total space saved: {total_saved:,} bytes",
                f"Files using lossy image reduction: {lossy_count}",
                "",
            ]
            lines.extend(f"{Path(path).name}: saved {saved:,} bytes" for path, saved, _ in good[:12])
            lines.extend(f"{Path(path).name}: {error}" for path, error in bad[:8])
            QMessageBox.information(self, "Batch smart compression results", "\n".join(lines))
        self.run_job(work, report, "Batch smart compression")

    def batch_repair_pdfs(self):
        files = QFileDialog.getOpenFileNames(self, "Select PDFs to repair", "", "PDF (*.pdf)")[0]
        folder = self.choose_folder("Batch recovery output folder") if files else ""
        if not files or not folder:
            return
        cancel_event = threading.Event()
        self._batch_cancel_event = cancel_event
        self.cancel_batch_button.setEnabled(True)

        def work():
            good, bad = [], []
            for file in files:
                if cancel_event.is_set():
                    break
                try:
                    dest = Path(folder) / f"{Path(file).stem}_recovered.pdf"
                    suffix = 2
                    while dest.exists():
                        dest = Path(folder) / f"{Path(file).stem}_recovered_{suffix}.pdf"
                        suffix += 1
                    SmartPDF.repair(file, dest)
                    good.append(str(dest))
                except Exception as exc:
                    bad.append((file, str(exc)))
            return good, bad, cancel_event.is_set()

        def report(result):
            good, bad, cancelled = result
            self.cancel_batch_button.setEnabled(False)
            self._batch_cancel_event = None
            record_operation("batch PDF recovery", files, folder, "cancelled" if cancelled else "completed")
            lines = [f"Recovered: {len(good)}", f"Failed: {len(bad)}", f"Cancelled: {cancelled}", ""]
            lines.extend(Path(path).name for path in good[:15])
            lines.extend(f"{Path(path).name}: {error}" for path, error in bad[:10])
            QMessageBox.information(self, "Batch recovery report", "\n".join(lines))
        self.run_job(work, report, "Batch PDF recovery")

    def batch_fill_forms(self):
        files = QFileDialog.getOpenFileNames(self, "Select PDF forms", "", "PDF (*.pdf)")[0]
        if not files:
            return
        values_path = QFileDialog.getOpenFileName(
            self, "Select JSON values file", "", "JSON (*.json)"
        )[0]
        if not values_path:
            return
        try:
            values = json.loads(Path(values_path).read_text(encoding="utf-8"))
            if not isinstance(values, dict) or not values:
                raise ValueError("The JSON file must contain a non-empty object of field names and values.")
        except Exception as exc:
            QMessageBox.warning(self, "Invalid form values", str(exc))
            return
        folder = self.choose_folder("Batch filled-form output folder")
        if not folder:
            return
        cancel_event = threading.Event()
        self._batch_cancel_event = cancel_event
        self.cancel_batch_button.setEnabled(True)

        def work():
            good, bad = [], []
            for file in files:
                if cancel_event.is_set():
                    break
                try:
                    dest = Path(folder) / f"{Path(file).stem}_filled.pdf"
                    suffix = 2
                    while dest.exists():
                        dest = Path(folder) / f"{Path(file).stem}_filled_{suffix}.pdf"
                        suffix += 1
                    result = SmartPDF.fill_form_fields(file, dest, values)
                    good.append((str(dest), result["updated_count"]))
                except Exception as exc:
                    bad.append((file, str(exc)))
            return good, bad, cancel_event.is_set()

        def report(result):
            good, bad, cancelled = result
            self.cancel_batch_button.setEnabled(False)
            self._batch_cancel_event = None
            record_operation("batch form filling", files, folder, "cancelled" if cancelled else "completed")
            lines = [f"Filled: {len(good)}", f"Failed: {len(bad)}", f"Cancelled: {cancelled}", ""]
            lines.extend(f"{Path(path).name}: {count} field(s)" for path, count in good[:15])
            lines.extend(f"{Path(path).name}: {error}" for path, error in bad[:10])
            QMessageBox.information(self, "Batch form-filling report", "\n".join(lines))
        self.run_job(work, report, "Batch form filling")

    def system_self_check(self):
        def show(report):
            lines = ["Overall status: " + ("HEALTHY" if report["healthy"] else "ATTENTION REQUIRED"), ""]
            for item in report["checks"]:
                status = "OK" if item["ok"] else ("OPTIONAL" if item["optional"] else "FAILED")
                lines.append(f"[{status}] {item['name']}: {item['detail']}")
            message = "\n".join(lines)
            if report["failed_count"]:
                answer = QMessageBox.warning(
                    self, "Quillora system check",
                    message + "\n\nRepair app-owned folders and database?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.Yes
                )
                if answer == QMessageBox.StandardButton.Yes:
                    def repaired(result):
                        QMessageBox.information(self, "Local repair", result["message"])
                        self.run_job(run_diagnostics, show, "Verifying repaired environment")
                    self.run_job(repair_local_environment, repaired, "Repairing local environment")
                    return
            QMessageBox.information(self, "Quillora system check", message[:12000])
        self.run_job(run_diagnostics, show, "Checking application environment")

    def inspect_document(self):
        source = self.choose_pdf("Select PDF to inspect")
        if not source:
            return
        def show(report):
            lines = [
                f"File: {report['file']}",
                f"Size: {report['size_bytes']:,} bytes",
                f"Pages: {report['pages']}",
                f"Images: {report['image_count']}",
                f"Selectable text: {report['text_characters']:,} characters",
                f"Form fields: {report['form_fields']}",
                f"Health: {report['health']}",
            ]
            if report["warnings"]:
                lines.extend(["", "Findings:"] + [f"• {item}" for item in report["warnings"]])
            QMessageBox.information(self, "Document health report", "\n".join(lines))
        self.run_job(lambda: SmartPDF.inspect(source), show, "Inspecting document")

    def repair_pdf(self):
        source = self.choose_pdf("Select PDF to repair")
        output = self.save_pdf("Save repaired copy") if source else ""
        if source and output:
            self.run_job(lambda: SmartPDF.repair(source, output),
                         lambda result: self.done("Verified repair copy created", result),
                         "Repairing and verifying PDF")

    def smart_compress(self):
        source = self.choose_pdf("Select PDF to compress")
        if not source:
            return
        level, ok = QInputDialog.getItem(
            self, "Smart compression", "Structural optimization:",
            ["balanced", "maximum", "fast"], 0, False
        )
        if not ok:
            return
        mode, ok = QInputDialog.getItem(
            self, "Image optimization", "How should images be handled?",
            ["Lossless only", "Smart size reduction (may reduce image quality)"], 0, False
        )
        if not ok:
            return
        allow_lossy = mode.startswith("Smart")
        output = self.save_pdf("Save optimized PDF copy")
        if not output:
            return
        def show(result):
            message = (
                f"Original: {result['before_bytes']:,} bytes\n"
                f"Output: {result['after_bytes']:,} bytes\n"
                f"Reduction: {result['reduction_percent']:.2f}%\n"
                f"Selected: {result['selected_profile']}\n"
                f"Lossy image changes: {'Yes' if result['lossy'] else 'No'}\n\n"
                f"{result['message']}"
            )
            QMessageBox.information(self, "Smart compression report", message)
            self.refresh_recent()
        self.run_job(
            lambda: SmartPDF.smart_compress(source, output, level, allow_lossy),
            show, "Finding the smallest verified PDF output"
        )

    def compare_documents(self):
        first = self.choose_pdf("Select first PDF")
        second = self.choose_pdf("Select second PDF") if first else ""
        if not first or not second:
            return
        def show(result):
            lines = [
                f"First document: {result['first_pages']} pages",
                f"Second document: {result['second_pages']} pages",
                f"Pages with differences: {result['changed_pages']}", "",
            ]
            for item in result["changes"][:30]:
                lines.append(f"--- Page {item['page']} ({item['status']}) ---")
                lines.extend(item["diff"][:24])
                lines.append("")
            lines.extend(["", "Comparison scope: " + result["method"], result["limitation"]])
            QMessageBox.information(self, "PDF comparison", "\n".join(lines)[:12000])
        self.run_job(lambda: SmartPDF.compare(first, second), show,
                     "Comparing document text")


    def compress_pdf_images(self):
        source = self.choose_pdf("Select PDF for image compression")
        if not source:
            return
        quality, ok = QInputDialog.getInt(self, "Image compression", "JPEG quality (35–95):", 75, 35, 95)
        if not ok:
            return
        dimension, ok = QInputDialog.getInt(self, "Image compression", "Maximum image dimension:", 2000, 500, 10000, 100)
        if not ok:
            return
        confirm = QMessageBox.warning(
            self, "Lossy image compression",
            "This may reduce image clarity. The original PDF remains untouched. Review the output.",
            QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel
        )
        if confirm != QMessageBox.StandardButton.Ok:
            return
        output = self.save_pdf("Save image-optimized PDF")
        if not output:
            return
        def show(result):
            QMessageBox.information(self, "Image compression report",
                f"Images optimized: {result['images_processed']}\n"
                f"Images skipped: {result['images_skipped']}\n"
                f"Original: {result['before_bytes']:,} bytes\n"
                f"Output: {result['after_bytes']:,} bytes\n"
                f"Reduction: {result['reduction_percent']:.2f}%\n\n{result['message']}")
        self.run_job(lambda: SmartPDF.compress_images(source, output, quality, dimension),
                     show, "Optimizing embedded images")

    def visual_compare_documents(self):
        first = self.choose_pdf("Select original PDF")
        second = self.choose_pdf("Select revised PDF") if first else ""
        folder = self.choose_folder("Choose visual difference output folder") if second else ""
        if not first or not second or not folder:
            return
        def show(result):
            lines = [
                f"First document: {result['first_pages']} pages",
                f"Second document: {result['second_pages']} pages",
                f"Pages compared: {result['compared_pages']}",
                f"Pages with visual differences: {result['changed_pages']}",
                "", result["method"], result["limitation"],
                "", f"Difference images: {result['output_directory']}",
            ]
            for item in result["changes"][:40]:
                lines.append(f"Page {item['page']}: {item['status']} ({item['changed_percent']:.3f}% changed)")
            QMessageBox.information(self, "Visual comparison report", "\n".join(lines)[:12000])
        self.run_job(lambda: SmartPDF.visual_compare(first, second, folder),
                     show, "Rendering and comparing PDF pages")

    def inspect_pdf_fonts_ui(self):
        source = self.choose_pdf("Inspect fonts in PDF")
        if not source:
            return

        def show(report):
            lines = [
                f"Font files scanned: {report['font_files_scanned']}",
                "Local fonts are rescanned each time this report is opened.",
                "",
            ]
            for item in report["fonts"]:
                pages = ", ".join(map(str, item["pages"][:30])) or "unknown"
                lines.extend([
                    f"PDF font: {item['pdf_font']}",
                    f"Pages: {pages}",
                    f"Status: {item['status'].upper()}",
                ])
                if item["status"] == "missing":
                    lines.append("WARNING: Exact font is not embedded and was not found locally.")
                    if item.get("fallback"):
                        lines.append(
                            f"Closest local candidate: {item['fallback']['family']} "
                            f"({item['fallback']['path']})"
                        )
                    else:
                        lines.append("No close local substitute was detected.")
                elif item["status"] == "installed":
                    lines.append("Exact family detected locally; replacement can use its installed font file.")
                else:
                    lines.append("Embedded font resource detected in the PDF.")
                lines.append("")
            if not report["fonts"]:
                lines.append("No searchable text fonts were detected.")
            text = "\\n".join(lines)
            box = QMessageBox(self)
            box.setWindowTitle("PDF font inventory")
            box.setText(text[:14000])
            box.setDetailedText(text)
            box.setStandardButtons(QMessageBox.StandardButton.Ok)
            box.exec()

        self.run_job(lambda: inspect_pdf_fonts(source), show, "Inspecting embedded and installed fonts")

    def replace_pdf_text(self):
        source = self.choose_pdf("Select PDF to edit")
        if not source:
            return
        old, ok = QInputDialog.getText(self, "Replace searchable text", "Find exact phrase:")
        if not ok or not old.strip():
            return
        new, ok = QInputDialog.getText(self, "Replace searchable text", "Replacement text:")
        if not ok:
            return
        font_report = inspect_pdf_fonts(source)
        missing = [item for item in font_report["fonts"] if item["status"] == "missing"]
        if missing:
            summary = "\\n".join(
                f"• {item['pdf_font']} (pages {', '.join(map(str, item['pages'][:8]))})"
                for item in missing[:12]
            )
            answer = QMessageBox.warning(
                self, "Missing PDF fonts detected",
                "These exact fonts are neither embedded in the PDF nor installed on this computer:\\n\\n"
                + summary
                + "\\n\\nQuillora will rescan installed fonts and try the closest local match. "
                  "If no usable match exists, it will use a built-in substitute. Text appearance may change. "
                  "Install the exact licensed font and retry for best fidelity.",
                QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Cancel,
            )
            if answer != QMessageBox.StandardButton.Ok:
                return
        confirm = QMessageBox.warning(
            self, "Review layout",
            "Quillora attempts to reuse an embedded font and approximate the original style. "
            "It reconstructs only uniform backgrounds and refuses textured or non-uniform artwork. "
            "Shaping, kerning and line wrapping may change. The source remains untouched; inspect the output.",
            QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel
        )
        if confirm != QMessageBox.StandardButton.Ok:
            return
        output = self.save_pdf("Save edited copy")
        if output:
            self.run_job(lambda: replace_text_with_style(source, output, old, new),
                         lambda result: self.done("Edited copy created — inspect layout", result),
                         "Replacing searchable text")

    def create_form_field(self):
        source = self.choose_pdf("Select PDF for a new form field")
        if not source:
            return
        page, ok = QInputDialog.getInt(self, "Create form field", "Page number:", 1, 1, 100000)
        if not ok:
            return
        name, ok = QInputDialog.getText(self, "Create form field", "Field name (unique):")
        if not ok or not name.strip():
            return
        kind, ok = QInputDialog.getItem(
            self, "Create form field", "Field type:",
            ["text", "checkbox", "choice"], 0, False
        )
        if not ok:
            return
        coords, ok = QInputDialog.getText(
            self, "Field position (PDF points)",
            "Rectangle x0,y0,x1,y1 (example: 72,100,260,126):",
            text="72,100,260,126"
        )
        if not ok:
            return
        try:
            values = [float(part.strip()) for part in coords.split(",")]
            if len(values) != 4:
                raise ValueError
        except ValueError:
            QMessageBox.warning(self, "Invalid rectangle", "Enter four comma-separated numbers.")
            return
        output = self.save_pdf("Save fillable form PDF")
        if output:
            self.run_job(
                lambda: SmartPDF.create_form_field(
                    source, output, page, name, kind, *values, label=name
                ),
                lambda result: self.done("Form field added", result),
                "Creating fillable form field"
            )


    def create_advanced_form_ui(self):
        source = self.choose_pdf("Select PDF form background")
        if not source:
            return
        template_path = QFileDialog.getOpenFileName(self, "Select Quillora form template", "", "JSON template (*.json)")[0]
        if not template_path:
            return
        output = self.save_pdf("Save advanced fillable form")
        if not output:
            return
        def build():
            template = json.loads(Path(template_path).read_text(encoding="utf-8"))
            return create_advanced_form(source, output, template)
        self.run_job(build, lambda result: self.done("Advanced form created", result),
                     "Building advanced PDF form")

    def fill_advanced_form_ui(self):
        source = self.choose_pdf("Select Quillora advanced form")
        if not source:
            return
        values_path = QFileDialog.getOpenFileName(self, "Select form values JSON", "", "JSON values (*.json)")[0]
        if not values_path:
            return
        output = self.save_pdf("Save validated and filled form")
        if not output:
            return
        def fill():
            values = json.loads(Path(values_path).read_text(encoding="utf-8"))
            return fill_advanced_form(source, output, values)
        def show(result):
            report = result["validation"]
            QMessageBox.information(
                self, "Advanced form saved",
                f"Validation: {'PASS' if report['valid'] else 'FAIL'}\n"
                f"Rules applied: {report['rules_applied']}\n"
                f"Calculations applied: {report['calculations_applied']}\n"
                f"Output: {result['result']}\n\n"
                "The form uses safe declarative rules; embedded PDF JavaScript is not executed."
            )
        self.run_job(fill, show, "Validating and filling form")

    def fill_pdf_form(self):
        source = self.choose_pdf("Select PDF form to fill")
        if not source:
            return
        def choose_field(fields):
            if not fields:
                QMessageBox.information(self, "No form fields", "This PDF has no interactive AcroForm fields.")
                return
            labels = [f"Page {f['page']} · {f['name']} · {f['type']} · current: {f['value'][:40]}" for f in fields]
            selected, ok = QInputDialog.getItem(self, "Fill PDF form", "Choose a field:", labels, 0, False)
            if not ok:
                return
            field = fields[labels.index(selected)]
            if field["type"].lower() == "checkbox":
                value, accepted = QInputDialog.getItem(self, "Checkbox value", field["name"], ["Checked", "Unchecked"], 0, False)
                value = value == "Checked"
            elif field["type"].lower() in ("combo", "combobox", "list", "listbox"):
                options = field["choices"]
                if not options:
                    QMessageBox.warning(self, "No choices", "This choice field has no available options.")
                    return
                value, accepted = QInputDialog.getItem(self, "Choose value", field["name"], options, 0, False)
            else:
                value, accepted = QInputDialog.getText(self, "Enter field value", field["name"], text=field["value"])
            if not accepted:
                return
            output = self.save_pdf("Save filled form copy")
            if output:
                self.run_job(lambda: SmartPDF.fill_form_fields(source, output, {field["name"]: value}),
                    lambda result: self.done("Form field updated", result), "Filling PDF form")
        self.run_job(lambda: SmartPDF.list_form_fields(source), choose_field, "Inspecting form fields")

    def certificate_sign_document(self):
        source = self.choose_pdf("Select PDF to digitally sign")
        if not source:
            return
        pfx = QFileDialog.getOpenFileName(self, "Select signing certificate", "", "PKCS#12 certificate (*.pfx *.p12)")[0]
        if not pfx:
            return
        password, accepted = QInputDialog.getText(self, "Certificate password", "PFX/P12 password:", QLineEdit.EchoMode.Password)
        if not accepted:
            return
        reason, accepted = QInputDialog.getText(self, "Signature details", "Reason for signing (optional):")
        if not accepted:
            return
        location, accepted = QInputDialog.getText(self, "Signature details", "Signing location (optional):")
        if not accepted:
            return
        timestamp_url, accepted = QInputDialog.getText(
            self, "Trusted timestamp (optional)",
            "RFC 3161 TSA HTTPS URL. This contacts the named external service; leave blank for offline signing:",
        )
        if not accepted:
            return
        output = self.save_pdf("Save digitally signed PDF")
        if output:
            self.run_job(
                lambda: certificate_sign_pdf(
                    source, output, pfx, password, reason=reason or None,
                    location=location or None, timestamp_url=timestamp_url or None,
                ),
                lambda result: self.done("Certificate signature created", result),
                "Signing PDF with certificate",
            )

    def verify_document_signatures(self):
        source = self.choose_pdf("Select PDF to verify")
        if not source:
            return
        roots = QFileDialog.getOpenFileNames(self, "Optional trusted CA certificates", "", "Certificates (*.pem *.der *.crt *.cer)")[0]
        def show(report):
            lines = [f"File: {report['file']}", f"Signatures: {report['signature_count']}", report["note"], ""]
            for item in report["signatures"]:
                lines.extend([f"{item['field_name']}:",
                    f"  Integrity: {'PASS' if item['intact'] else 'FAIL'}",
                    f"  Cryptographic validity: {'PASS' if item['cryptographically_valid'] else 'FAIL'}",
                    f"  Certificate trusted: {'YES' if item['trusted'] else 'NOT ESTABLISHED'}",
                    f"  RFC 3161 timestamp: {'PRESENT' if item.get('timestamp_present') else 'NOT PRESENT'}",
                    f"  Timestamp integrity: {item.get('timestamp_intact') if item.get('timestamp_present') else 'N/A'}",
                    f"  Timestamp valid: {item.get('timestamp_valid') if item.get('timestamp_present') else 'N/A'}",
                    f"  Timestamp trusted: {item.get('timestamp_trusted') if item.get('timestamp_present') else 'N/A'}",
                    f"  Timestamp details: {item.get('timestamp_summary', '')}",
                    f"  Details: {item['summary']}", ""])
            if not report["signatures"]:
                lines.append("No embedded digital signatures were found.")
            QMessageBox.information(self, "Signature verification", "\n".join(lines)[:12000])
        self.run_job(lambda: verify_signatures(source, roots), show, "Verifying PDF signatures")

    def convert_pdfa(self):
        source = self.choose_pdf("Select PDF to convert to PDF/A")
        if not source:
            return

        capabilities = pdfa_conversion_capabilities()
        profiles = capabilities["conversion_profiles"]
        if not profiles:
            QMessageBox.warning(
                self, "PDF/A conversion unavailable",
                "No supported PDF/A converter is installed. The base package supports "
                "PDF/A-1b/2b/3b when a compatible converter is bundled."
            )
            return

        profile, accepted = QInputDialog.getItem(
            self, "PDF/A conversion", "Target profile:", profiles, 0, False
        )
        if not accepted:
            return

        pdfua = False
        if profile in {"2a", "3a"}:
            pdfua = QMessageBox.question(
                self, "PDF/UA-1 accessibility",
                "Also request PDF/UA-1 dual conformance? Quillora will validate both "
                "profiles, but automatically inferred semantics still require human review.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.Yes,
            ) == QMessageBox.StandardButton.Yes

        # The A/U engine supplies its own ICC/font pipeline. Only the legacy
        # Ghostscript B-level fallback requires a user-selected ICC profile.
        icc = None
        if profile in {"1b", "2b", "3b"} and not bundled_fynepdf_cli():
            icc = bundled_executable("ghostscript", "iccprofiles", "default_rgb.icc")
            if icc:
                use_default = QMessageBox.question(
                    self, "PDF/A colour profile",
                    "Use Quillora's bundled sRGB ICC profile?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.Yes,
                ) == QMessageBox.StandardButton.Yes
                if not use_default:
                    icc = QFileDialog.getOpenFileName(
                        self, "Select RGB ICC colour profile", "",
                        "ICC profiles (*.icc *.icm)"
                    )[0]
            else:
                icc = QFileDialog.getOpenFileName(
                    self, "Select RGB ICC colour profile", "",
                    "ICC profiles (*.icc *.icm)"
                )[0]
            if not icc:
                return

        output = self.save_pdf("Save PDF/A copy")
        if not output:
            return

        def show(result):
            warnings = result.get("warnings") or []
            details = "\n".join(str(item) for item in warnings[:12])
            QMessageBox.information(
                self, "PDF/A conversion",
                f"Created: {result['path']}\nTarget: {result['profile']}\n"
                f"PDF/UA-1 requested: {result.get('pdfua_requested', False)}\n"
                f"Conformance verified: {result.get('conformant', False)}\n"
                f"Author review required: {result.get('review_required', False)}\n\n"
                f"{result.get('message', '')}\n{details}"
            )

        self.run_job(
            lambda: convert_to_pdfa(
                source, output, icc, profile, pdfua=pdfua,
            ),
            show, "Converting PDF to archival format",
        )

    def remediate_pdfua_metadata_ui(self):
        source = self.choose_pdf("Select PDF for metadata remediation")
        if not source:
            return
        title, accepted = QInputDialog.getText(self, "Accessibility metadata", "Meaningful document title:")
        if not accepted or not title.strip():
            return
        language, accepted = QInputDialog.getText(self, "Accessibility metadata", "Primary language (BCP 47, e.g. en-US or sw-KE):")
        if not accepted or not language.strip():
            return
        output = self.save_pdf("Save metadata-remediated PDF")
        if not output:
            return
        def show(result):
            QMessageBox.information(
                self, "Metadata updated",
                f"Output: {result['path']}\nTitle: {result['title']}\nLanguage: {result['language']}\n\n"
                "This only fixes document title and language metadata. It does not create semantic tags or prove PDF/UA conformance. "
                "Run accessibility preflight and complete the remaining checklist."
            )
        self.run_job(lambda: remediate_pdfua_metadata(source, output, title, language),
                     show, "Remediating PDF accessibility metadata")

    def pdfua_preflight(self):
        source = self.choose_pdf("Select PDF for accessibility preflight")
        if not source:
            return
        def show(report):
            lines = [f"File: {report['file']}", "Automated compliance claim: NO"]
            if report.get("structure_tags"):
                counts = ", ".join(
                    f"{tag}: {count}" for tag, count in sorted(report["structure_tags"].items())
                )
                lines.append("Semantic structure tags: " + counts)
            else:
                lines.append("Semantic structure tags: none detected")
            lines.extend(["", report["note"], ""])
            for item in report["findings"]:
                lines.append(f"[{item['severity'].upper()}] {item['issue']}")
                lines.append("  Action: " + item["action"])
            if not report["findings"]:
                lines.append("No basic preflight issues were detected. Semantic tagging and reading order still need human review.")
            QMessageBox.information(self, "PDF/UA accessibility preflight", "\n".join(lines)[:12000])
        self.run_job(lambda: accessibility_preflight(source), show, "Checking PDF accessibility")

    def edit_pdf_structure_tree(self):
        source = self.choose_pdf("Select tagged PDF for semantic remediation")
        if not source:
            return

        def inspect():
            return inspect_structure_tree(source)

        def choose_action(elements):
            if not elements:
                QMessageBox.information(
                    self, "No semantic structure",
                    "No existing semantic structure elements were found. This editor deliberately does not invent tags or marked-content mappings. Start with a properly structured source document, such as Word/Writer, then export a tagged PDF."
                )
                return
            labels = [
                f"{'  ' * min(item['depth'], 8)}{item['role']} · object {item['xref']}"
                + (f" · {item['alt'][:45]}" if item.get("alt") else "")
                for item in elements
            ]
            selected, accepted = QInputDialog.getItem(
                self, "Semantic structure tree", "Select a structure element:", labels, 0, False
            )
            if not accepted:
                return
            element = elements[labels.index(selected)]
            actions = (["Reorder all direct children"] if element.get("is_root") else
                       ["Set Figure alternative text", "Set accessible replacement text (ActualText)",
                        "Set language", "Set table-header scope", "Set table-header ID",
                        "Associate data cell with header IDs", "Reorder all direct children"])
            action, accepted = QInputDialog.getItem(
                self, "Structure remediation", f"{element['role']} · object {element['xref']}",
                actions, 0, False
            )
            if not accepted:
                return
            edit = None
            if action == "Set Figure alternative text":
                value, ok = QInputDialog.getMultiLineText(self, "Figure alternative text", "Describe the meaningful image:")
                if ok and value.strip():
                    edit = {"action": "set_alt", "xref": element["xref"], "text": value}
            elif action == "Set accessible replacement text (ActualText)":
                value, ok = QInputDialog.getMultiLineText(self, "Accessible replacement text", "Text exposed to assistive technology:")
                if ok and value.strip():
                    edit = {"action": "set_actual_text", "xref": element["xref"], "text": value}
            elif action == "Set language":
                value, ok = QInputDialog.getText(self, "Structure language", "BCP 47 language (e.g. en-US):", text="en-US")
                if ok and value.strip():
                    edit = {"action": "set_language", "xref": element["xref"], "language": value}
            elif action == "Set table-header scope":
                value, ok = QInputDialog.getItem(self, "Table header scope", "Scope:", ["Row", "Column", "Both"], 0, False)
                if ok:
                    edit = {"action": "set_table_header_scope", "xref": element["xref"], "scope": value}
            elif action == "Set table-header ID":
                value, ok = QInputDialog.getText(self, "Table header ID", "Unique ID (e.g. col-name):")
                if ok and value.strip():
                    edit = {"action": "set_table_header_id", "xref": element["xref"], "identifier": value}
            elif action == "Associate data cell with header IDs":
                value, ok = QInputDialog.getText(self, "Table cell headers", "Header IDs separated by commas:")
                if ok and value.strip():
                    edit = {"action": "set_table_cell_headers", "xref": element["xref"],
                            "header_ids": [part.strip() for part in value.split(",") if part.strip()]}
            elif action == "Reorder all direct children":
                children = element.get("children", [])
                if not children:
                    QMessageBox.information(self, "No direct children", "This structure element has no reorderable direct semantic children.")
                    return
                current = ",".join(str(value) for value in children)
                value, ok = QInputDialog.getText(
                    self, "Reading order", "Enter every direct child object number exactly once, comma-separated:",
                    text=current
                )
                if ok and value.strip():
                    try:
                        order = [int(part.strip()) for part in value.split(",")]
                    except ValueError:
                        QMessageBox.warning(self, "Invalid order", "Use comma-separated PDF object numbers.")
                        return
                    edit = {"action": "reorder_children", "parent_xref": element["xref"],
                            "ordered_xrefs": order}
            if not edit:
                return
            output = self.save_pdf("Save accessibility-remediated copy")
            if not output:
                return
            self.run_job(
                lambda: edit_structure_tree(source, output, [edit]),
                lambda result: QMessageBox.information(
                    self, "Accessibility edit saved",
                    f"Output: {result['path']}\nApplied edits: {len(result['applied'])}\n\n"
                    "This is a targeted structure-tree edit, not proof of PDF/UA conformance. "
                    "Run veraPDF and review reading order with a screen reader."
                ),
                "Updating semantic PDF structure"
            )

        self.run_job(inspect, choose_action, "Inspecting semantic structure tree")

    def replace_pdf_image(self):
        source = self.choose_pdf("Select PDF containing image to replace")
        if not source:
            return
        try:
            placements = list_image_placements(source)
        except Exception as exc:
            QMessageBox.critical(self, "Image inspection failed", str(exc))
            return
        if not placements:
            QMessageBox.information(self, "No images", "No visible embedded image placements were found.")
            return
        labels = [
            f"Page {item['page']} · Placement {item['placement']} · "
            f"{item['width']}×{item['height']} px · {item['bbox']}"
            for item in placements
        ]
        selected, accepted = QInputDialog.getItem(
            self, "Select image placement", "Image occurrence to replace:", labels, 0, False
        )
        if not accepted:
            return
        replacement = QFileDialog.getOpenFileName(
            self, "Select replacement image", "",
            "Images (*.png *.jpg *.jpeg *.tif *.tiff *.bmp)"
        )[0]
        if not replacement:
            return
        item = placements[labels.index(selected)]
        output = self.save_pdf("Save image-edited PDF")
        if output:
            self.run_job(
                lambda: replace_image_placement(
                    source, output, item["page"] - 1, item["placement"] - 1, replacement
                ),
                lambda result: self.done("Image placement replaced", result),
                "Replacing image placement"
            )

    def add_watermark(self):
        source = self.choose_pdf("Select PDF to watermark")
        if not source:
            return
        text, ok = QInputDialog.getText(self, "Watermark", "Watermark text:")
        if not ok or not text.strip():
            return
        output = self.save_pdf("Save watermarked PDF")
        if output:
            self.run_job(lambda: AdvancedPDF.add_watermark(source, output, text.strip()),
                         lambda result: self.done("Watermark added", result), "Adding watermark")

    def add_page_numbers(self):
        source = self.choose_pdf("Select PDF to number")
        if not source:
            return
        output = self.save_pdf("Save numbered PDF")
        if output:
            self.run_job(lambda: AdvancedPDF.add_page_numbers(source, output),
                         lambda result: self.done("Page numbers added", result), "Adding page numbers")

    def redact_text(self):
        source = self.choose_pdf("Select PDF for redaction")
        if not source:
            return
        terms, ok = QInputDialog.getText(self, "Permanent redaction",
            "Enter phrases to permanently remove (separate multiple phrases with |):")
        if not ok or not terms.strip():
            return
        confirm = QMessageBox.warning(self, "Confirm permanent redaction",
            "This removes matching searchable text and overlapping page content in the output copy. "
            "It cannot be undone in that output. Keep the original and inspect the result.",
            QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel)
        if confirm != QMessageBox.StandardButton.Ok:
            return
        output = self.save_pdf("Save redacted PDF")
        if output:
            phrases = [part.strip() for part in terms.split("|") if part.strip()]
            self.run_job(lambda: AdvancedPDF.redact_text(source, output, phrases),
                         lambda result: self.done("Redacted PDF saved — inspect it before sharing", result),
                         "Applying permanent redactions")

    def extract_pages(self):
        source = self.choose_pdf("Select source PDF")
        if not source:
            return
        spec, ok = QInputDialog.getText(self, "Extract pages",
            "Page numbers (1-based), e.g. 1,3-5:")
        if not ok or not spec.strip():
            return
        try:
            selected = []
            for part in spec.split(","):
                part = part.strip()
                if "-" in part:
                    first, last = (int(v.strip()) for v in part.split("-", 1))
                    if first < 1 or last < first:
                        raise ValueError
                    selected.extend(range(first - 1, last))
                else:
                    value = int(part)
                    if value < 1:
                        raise ValueError
                    selected.append(value - 1)
            if len(selected) != len(set(selected)):
                raise ValueError
        except ValueError:
            QMessageBox.warning(self, "Invalid page range", "Use a range such as 1,3-5 without duplicates.")
            return
        output = self.save_pdf("Save extracted pages")
        if output:
            self.run_job(lambda: AdvancedPDF.extract_pages(source, output, selected),
                         lambda result: self.done("Pages extracted", result), "Extracting selected pages")

    def insert_pages(self):
        source = self.choose_pdf("Select destination PDF")
        extra = self.choose_pdf("Select PDF to insert") if source else ""
        if not source or not extra:
            return
        position, ok = QInputDialog.getInt(self, "Insert pages",
            "Insert before page number (1 means first page):", 1, 1, 100000)
        if not ok:
            return
        output = self.save_pdf("Save PDF with inserted pages")
        if output:
            self.run_job(lambda: AdvancedPDF.insert_pages(source, extra, output, position - 1),
                         lambda result: self.done("Pages inserted", result), "Inserting pages")

    def view_metadata(self):
        source = self.choose_pdf("Select PDF")
        if not source:
            return
        def show(metadata):
            lines = [f"{key}: {value}" for key, value in metadata.items() if value]
            QMessageBox.information(self, "PDF metadata", "\n".join(lines) or "No metadata is stored in this PDF.")
        self.run_job(lambda: AdvancedPDF.get_metadata(source), show, "Reading metadata")

    def create_pdfua_from_office(self):
        source, _ = QFileDialog.getOpenFileName(
            self, "Select accessible Word document", "",
            "Writer documents (*.docx *.doc *.odt *.rtf)"
        )
        if not source:
            return
        if not libreoffice_status():
            QMessageBox.information(
                self, "LibreOffice required",
                "Install LibreOffice and ensure soffice.exe is available on PATH."
            )
            return
        QMessageBox.information(
            self, "Prepare the source document",
            "Use real heading styles, set the document language, provide meaningful image "
            "alternative text, and check table headers and reading order in Word/Writer. "
            "This export requests tagged PDF/UA; it cannot infer missing semantics."
        )
        output, _ = QFileDialog.getSaveFileName(
            self, "Save tagged PDF candidate", str(Path(source).with_suffix(".pdf")), "PDF (*.pdf)"
        )
        if output:
            if not output.lower().endswith(".pdf"):
                output += ".pdf"
            self.run_job(
                lambda: office_to_pdfua(source, output),
                lambda result: self.done("Tagged PDF/UA candidate exported", result),
                "Creating tagged PDF/UA"
            )

    def export_pdf_to_docx(self):
        source = self.choose_pdf("Select PDF to export to Word")
        if not source:
            return
        output, _ = QFileDialog.getSaveFileName(
            self, "Save editable Word document",
            str(Path(source).with_suffix(".docx")), "Word document (*.docx)"
        )
        if output:
            if not output.lower().endswith(".docx"):
                output += ".docx"
            self.run_job(
                lambda: pdf_to_docx(source, output),
                lambda result: self.done("Editable DOCX created", result),
                "Exporting PDF to Word"
            )

    def convert_office_to_pdf(self):
        source, _ = QFileDialog.getOpenFileName(
            self, "Select Office document", "",
            "Office documents (*.docx *.doc *.odt *.rtf *.pptx *.ppt *.xlsx *.xls *.ods)"
        )
        if not source:
            return
        if not libreoffice_status():
            QMessageBox.information(
                self, "LibreOffice required",
                "Install LibreOffice and ensure soffice.exe is available on PATH. "
                "Quillora will then convert Office files locally."
            )
            return
        output, _ = QFileDialog.getSaveFileName(
            self, "Save PDF", str(Path(source).with_suffix(".pdf")), "PDF (*.pdf)"
        )
        if output:
            if not output.lower().endswith(".pdf"):
                output += ".pdf"
            self.run_job(
                lambda: office_to_pdf(source, output),
                lambda result: self.done("Office document converted", result),
                "Converting Office document"
            )

    def highlight_pdf_area(self):
        source = self.choose_pdf("Select PDF to annotate")
        if not source:
            return
        page, ok = QInputDialog.getInt(self, "Highlight area", "Page number (1-based):", 1, 1, 100000)
        if not ok:
            return
        coords, ok = QInputDialog.getText(
            self, "Highlight area", "Rectangle as x0,y0,x1,y1 in PDF points:"
        )
        if not ok:
            return
        try:
            rect = tuple(float(value.strip()) for value in coords.split(","))
            if len(rect) != 4:
                raise ValueError
        except ValueError:
            QMessageBox.warning(self, "Invalid rectangle", "Enter four comma-separated numbers, e.g. 72,100,240,130.")
            return
        output = self.save_pdf("Save highlighted PDF")
        if output:
            self.run_job(
                lambda: add_highlight(source, output, page - 1, rect),
                lambda result: self.done("Highlight added", {"path": str(result)}),
                "Adding highlight"
            )

    def add_pdf_note(self):
        source = self.choose_pdf("Select PDF to annotate")
        if not source:
            return
        page, ok = QInputDialog.getInt(self, "Add note", "Page number (1-based):", 1, 1, 100000)
        if not ok:
            return
        coords, ok = QInputDialog.getText(
            self, "Add note", "Position as x,y in PDF points:"
        )
        if not ok:
            return
        try:
            point = tuple(float(value.strip()) for value in coords.split(","))
            if len(point) != 2:
                raise ValueError
        except ValueError:
            QMessageBox.warning(self, "Invalid position", "Enter two comma-separated numbers, e.g. 72,100.")
            return
        note, ok = QInputDialog.getMultiLineText(self, "Add note", "Reviewer note:")
        if not ok or not note.strip():
            return
        output = self.save_pdf("Save annotated PDF")
        if output:
            self.run_job(
                lambda: add_note(source, output, page - 1, point, note),
                lambda result: self.done("Note added", {"path": str(result)}),
                "Adding note"
            )

    def refresh_recent(self):
        if not hasattr(self, "recent"):
            return
        self.recent.clear()
        for row in get_recent_documents(15):
            item = QListWidgetItem(f"{row['filename']}  •  {row['action']}")
            item.setData(Qt.ItemDataRole.UserRole, row["filepath"])
            self.recent.addItem(item)

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event: QDropEvent):
        for url in event.mimeData().urls():
            path = url.toLocalFile()
            if path.lower().endswith(".pdf"):
                self.open_pdf(path)
                event.acceptProposedAction()
                return
        event.ignore()

    def closeEvent(self, event):
        if self.runner.active_job_ids():
            choice = QMessageBox.question(
                self, "Operations running",
                "Wait for document operations to finish before closing?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.Yes
            )
            if choice == QMessageBox.StandardButton.No:
                event.ignore()
                return
            self.runner.wait_for_done(-1)
        event.accept()
