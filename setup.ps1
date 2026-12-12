
# ================================================================
# QUILLORA PDF STUDIO
# BRAVO COMPANY
# Version: 1.0.0
# Windows 10 / Windows 11
# Python + PySide6 + PyMuPDF + Tesseract + SQLite
#
# SAFE INSTALLER:
# - Creates missing files.
# - Preserves existing non-empty files.
# - Never deletes project files.
# - Creates an isolated Python environment.
# - Installs dependencies.
# - Initializes SQLite.
# - Generates placeholder branding.
# - Runs automated tests.
# ================================================================

$ErrorActionPreference = "Stop"

$Project = $PSScriptRoot
Set-Location -LiteralPath $Project

function Write-ProjectFile {
    param(
        [string]$Path,
        [string]$Content
    )

    $Destination = Join-Path $Project $Path
    $Parent = Split-Path $Destination -Parent

    if (!(Test-Path $Parent)) {
        New-Item -ItemType Directory -Path $Parent -Force |
            Out-Null
    }

    if (Test-Path $Destination) {
        if ((Get-Item $Destination).Length -gt 0) {
            Write-Host "PRESERVED: $Path" -ForegroundColor Yellow
            return
        }
    }

    [System.IO.File]::WriteAllText(
        $Destination,
        $Content,
        [System.Text.UTF8Encoding]::new($false)
    )

    Write-Host "CREATED: $Path" -ForegroundColor Green
}

function Invoke-Python {
    param([string[]]$Arguments)

    & $script:VenvPython @Arguments

    if ($LASTEXITCODE -ne 0) {
        throw "Python command failed: $($Arguments -join ' ')"
    }
}

Write-Host ""
Write-Host "==================================================" -ForegroundColor Cyan
Write-Host "             QUILLORA PDF STUDIO" -ForegroundColor Cyan
Write-Host "                  BRAVO COMPANY" -ForegroundColor Cyan
Write-Host "==================================================" -ForegroundColor Cyan

# ================================================================
# DIRECTORY STRUCTURE
# ================================================================

$Directories = @(
    "assets",
    "assets\icons",
    "core",
    "ui",
    "data",
    "output",
    "logs",
    "tests",
    "docs",
    "scripts",
    "temp"
)

foreach ($Directory in $Directories) {
    New-Item -ItemType Directory `
        -Path (Join-Path $Project $Directory) `
        -Force | Out-Null
}

# ================================================================
# PACKAGE INITIALIZATION
# ================================================================

Write-ProjectFile "core\__init__.py" ""
Write-ProjectFile "ui\__init__.py" ""
Write-ProjectFile "tests\__init__.py" ""

# ================================================================
# DEPENDENCIES
# ================================================================

Write-ProjectFile "requirements.txt" @'
PySide6>=6.7,<7
PyMuPDF>=1.24
Pillow>=10.0
pytesseract>=0.3.10
pytest>=8.0
pyinstaller>=6.0
'@

Write-ProjectFile "requirements-dev.txt" @'
-r requirements.txt
pytest-cov>=5.0
'@

# ================================================================
# CONFIGURATION
# ================================================================

Write-ProjectFile "core\config.py" @'
from pathlib import Path

APP_NAME = "Quillora PDF Studio"
COMPANY = "Bravo Company"
VERSION = "1.0.0"

ROOT_DIR = Path(__file__).resolve().parent.parent

ASSETS_DIR = ROOT_DIR / "assets"
DATA_DIR = ROOT_DIR / "data"
OUTPUT_DIR = ROOT_DIR / "output"
LOG_DIR = ROOT_DIR / "logs"
TEMP_DIR = ROOT_DIR / "temp"

DATABASE_PATH = DATA_DIR / "quillora.db"
LOG_PATH = LOG_DIR / "quillora.log"

for directory in (
    ASSETS_DIR,
    DATA_DIR,
    OUTPUT_DIR,
    LOG_DIR,
    TEMP_DIR,
):
    directory.mkdir(parents=True, exist_ok=True)
'@

# ================================================================
# LOGGING
# ================================================================

Write-ProjectFile "core\logger.py" @'
import logging
from core.config import LOG_PATH

def get_logger(name="quillora"):
    logger = logging.getLogger(name)

    if not logger.handlers:
        logger.setLevel(logging.INFO)

        formatter = logging.Formatter(
            "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
        )

        handler = logging.FileHandler(
            LOG_PATH,
            encoding="utf-8"
        )

        handler.setFormatter(formatter)
        logger.addHandler(handler)

    return logger
'@

# ================================================================
# DATABASE
# ================================================================

Write-ProjectFile "core\database.py" @'
import sqlite3
from core.config import DATABASE_PATH

def get_connection():
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    return connection

def initialize_database():
    with get_connection() as connection:

        connection.execute("""
            CREATE TABLE IF NOT EXISTS documents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                filename TEXT NOT NULL,
                filepath TEXT NOT NULL,
                action TEXT NOT NULL DEFAULT 'opened',
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS processing_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                operation TEXT NOT NULL,
                source TEXT,
                destination TEXT,
                status TEXT DEFAULT 'completed',
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)

def record_document(filename, filepath, action="opened"):
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO documents(filename, filepath, action)
            VALUES (?, ?, ?)
            """,
            (filename, str(filepath), action)
        )

def get_recent_documents(limit=20):
    with get_connection() as connection:
        return connection.execute(
            """
            SELECT * FROM documents
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,)
        ).fetchall()

def record_operation(operation, source=None, destination=None,
                     status="completed"):
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO processing_history
            (operation, source, destination, status)
            VALUES (?, ?, ?, ?)
            """,
            (operation, str(source or ""),
             str(destination or ""), status)
        )
'@

# ================================================================
# PDF ENGINE
# ================================================================

Write-ProjectFile "core\pdf_engine.py" @'
from pathlib import Path
import fitz

class PDFEngine:

    @staticmethod
    def open_pdf(path):
        return fitz.open(str(path))

    @staticmethod
    def page_count(path):
        with fitz.open(str(path)) as document:
            return len(document)

    @staticmethod
    def extract_text(path):
        with fitz.open(str(path)) as document:
            return "\n".join(
                page.get_text() for page in document
            )

    @staticmethod
    def render_page(path, page_number, zoom=1.5):
        with fitz.open(str(path)) as document:

            if not 0 <= page_number < len(document):
                raise IndexError("Invalid PDF page number.")

            page = document[page_number]

            pixmap = page.get_pixmap(
                matrix=fitz.Matrix(zoom, zoom),
                alpha=False
            )

            return pixmap.tobytes("png")

    @staticmethod
    def merge_pdfs(files, output):
        if len(files) < 2:
            raise ValueError("Select at least two PDF files.")

        result = fitz.open()

        try:
            for file in files:
                with fitz.open(str(file)) as source:
                    result.insert_pdf(source)

            result.save(str(output), garbage=3, deflate=True)
        finally:
            result.close()

    @staticmethod
    def split_pdf(source, output_directory):
        output_directory = Path(output_directory)
        output_directory.mkdir(parents=True, exist_ok=True)

        results = []

        with fitz.open(str(source)) as document:

            for index in range(len(document)):
                output = fitz.open()

                try:
                    output.insert_pdf(
                        document,
                        from_page=index,
                        to_page=index
                    )

                    destination = (
                        output_directory /
                        f"page_{index + 1}.pdf"
                    )

                    output.save(str(destination))
                    results.append(destination)

                finally:
                    output.close()

        return results

    @staticmethod
    def rotate_page(source, output, page_number, degrees=90):
        with fitz.open(str(source)) as document:

            if not 0 <= page_number < len(document):
                raise IndexError("Invalid PDF page number.")

            page = document[page_number]

            page.set_rotation(
                (page.rotation + degrees) % 360
            )

            document.save(str(output), garbage=3, deflate=True)

    @staticmethod
    def reorder_pages(source, output, page_order):
        with fitz.open(str(source)) as document:

            if sorted(page_order) != list(range(len(document))):
                raise ValueError(
                    "Page order must contain every page exactly once."
                )

            document.select(page_order)
            document.save(str(output), garbage=3, deflate=True)

    @staticmethod
    def compress_pdf(source, output):
        with fitz.open(str(source)) as document:
            document.save(
                str(output),
                garbage=4,
                deflate=True,
                deflate_images=True,
                deflate_fonts=True
            )

    @staticmethod
    def pdf_to_images(source, output_directory, dpi=150):
        output_directory = Path(output_directory)
        output_directory.mkdir(parents=True, exist_ok=True)

        results = []

        with fitz.open(str(source)) as document:

            for index, page in enumerate(document):

                pixmap = page.get_pixmap(
                    dpi=dpi,
                    alpha=False
                )

                destination = (
                    output_directory /
                    f"page_{index + 1}.png"
                )

                pixmap.save(str(destination))
                results.append(destination)

        return results

    @staticmethod
    def images_to_pdf(images, output):
        if not images:
            raise ValueError("No images selected.")

        document = fitz.open()

        try:
            for image in images:

                image_document = fitz.open(str(image))

                try:
                    pdf_bytes = image_document.convert_to_pdf()
                finally:
                    image_document.close()

                page_document = fitz.open(
                    "pdf",
                    pdf_bytes
                )

                try:
                    document.insert_pdf(page_document)
                finally:
                    page_document.close()

            document.save(str(output), garbage=3, deflate=True)

        finally:
            document.close()

    @staticmethod
    def protect_pdf(source, output, password):
        if not password:
            raise ValueError("Password cannot be empty.")

        with fitz.open(str(source)) as document:
            document.save(
                str(output),
                encryption=fitz.PDF_ENCRYPT_AES_256,
                owner_pw=password,
                user_pw=password
            )
'@

# ================================================================
# OCR ENGINE
# ================================================================

Write-ProjectFile "core\ocr_engine.py" @'
import io
from pathlib import Path

import fitz
import pytesseract
from PIL import Image

class OCREngine:

    @staticmethod
    def check_tesseract():
        try:
            pytesseract.get_tesseract_version()
            return True
        except Exception:
            return False

    @staticmethod
    def extract_image_text(image_path, language="eng"):
        with Image.open(image_path) as image:
            return pytesseract.image_to_string(
                image,
                lang=language
            )

    @staticmethod
    def create_searchable_pdf(
        source,
        output,
        language="eng",
        dpi=200
    ):
        source_document = fitz.open(str(source))
        result = fitz.open()

        try:
            for page in source_document:

                pixmap = page.get_pixmap(
                    dpi=dpi,
                    alpha=False
                )

                image = Image.open(
                    io.BytesIO(pixmap.tobytes("png"))
                )

                try:
                    pdf_bytes = pytesseract.image_to_pdf_or_hocr(
                        image,
                        extension="pdf",
                        lang=language
                    )
                finally:
                    image.close()

                ocr_document = fitz.open(
                    "pdf",
                    pdf_bytes
                )

                try:
                    result.insert_pdf(ocr_document)
                finally:
                    ocr_document.close()

            result.save(
                str(output),
                garbage=3,
                deflate=True
            )

        finally:
            result.close()
            source_document.close()
'@

# ================================================================
# ANNOTATIONS
# ================================================================

Write-ProjectFile "core\annotations.py" @'
import fitz

def add_highlight(source, output, page_number, rect):
    with fitz.open(str(source)) as document:

        page = document[page_number]

        annotation = page.add_highlight_annot(
            fitz.Rect(*rect)
        )

        annotation.update()
        document.save(str(output), garbage=3, deflate=True)

def add_note(source, output, page_number, position, text):
    with fitz.open(str(source)) as document:

        page = document[page_number]

        annotation = page.add_text_annot(
            fitz.Point(*position),
            text
        )

        annotation.update()
        document.save(str(output), garbage=3, deflate=True)
'@

# ================================================================
# MAIN WINDOW
# ================================================================

Write-ProjectFile "ui\main_window.py" @'
from pathlib import Path

from PySide6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout,
    QLabel, QPushButton, QFileDialog, QMessageBox,
    QListWidget, QStackedWidget, QScrollArea,
    QStatusBar, QFrame, QInputDialog
)

from PySide6.QtGui import QPixmap, QImage
from PySide6.QtCore import Qt

from core.pdf_engine import PDFEngine
from core.ocr_engine import OCREngine
from core.database import (
    record_document,
    get_recent_documents,
    record_operation
)
from core.config import APP_NAME, VERSION
from core.logger import get_logger

logger = get_logger()

STYLE = """
QMainWindow, QWidget {
    background: #101827;
    color: #E8EDF5;
    font-family: Segoe UI;
    font-size: 10pt;
}
QFrame#Sidebar {
    background: #111F35;
    border-right: 1px solid #263650;
}
QLabel#Brand {
    color: #FFFFFF;
    font-size: 23pt;
    font-weight: bold;
}
QLabel#Subtitle {
    color: #93A8C5;
    font-size: 9pt;
}
QPushButton {
    background: #1D304B;
    border: 1px solid #304766;
    border-radius: 7px;
    padding: 11px 14px;
    color: white;
    text-align: left;
}
QPushButton:hover {
    background: #28466C;
}
QPushButton#Primary {
    background: #2673D9;
    border: none;
    font-weight: bold;
}
QPushButton#Primary:hover {
    background: #3988F0;
}
QListWidget {
    background: #111F35;
    border: none;
    outline: none;
}
QListWidget::item {
    padding: 13px;
    border-radius: 5px;
}
QListWidget::item:selected {
    background: #28466C;
}
QScrollArea {
    border: none;
}
QStatusBar {
    background: #111F35;
    color: #93A8C5;
}
"""

class MainWindow(QMainWindow):

    def __init__(self):
        super().__init__()

        self.setWindowTitle(
            f"{APP_NAME} | Bravo Company"
        )

        self.resize(1450, 900)
        self.setMinimumSize(1050, 680)
        self.setStyleSheet(STYLE)

        self.current_pdf = None
        self.current_page = 0
        self.total_pages = 0

        self.build_interface()

        self.setStatusBar(QStatusBar())

        self.statusBar().showMessage(
            f"{APP_NAME} {VERSION} | Ready"
        )

    def build_interface(self):
        root = QWidget()

        main_layout = QHBoxLayout(root)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(245)

        side_layout = QVBoxLayout(sidebar)
        side_layout.setContentsMargins(18, 25, 18, 20)

        brand = QLabel("QUILLORA")
        brand.setObjectName("Brand")

        subtitle = QLabel(
            "PDF STUDIO | BRAVO COMPANY"
        )
        subtitle.setObjectName("Subtitle")

        side_layout.addWidget(brand)
        side_layout.addWidget(subtitle)
        side_layout.addSpacing(30)

        self.navigation = QListWidget()

        self.navigation.addItems([
            "Dashboard",
            "PDF Workspace",
            "OCR & Scanning",
            "PDF Conversion",
            "Batch Processing",
            "Document Security",
            "Annotations",
            "Settings"
        ])

        self.navigation.currentRowChanged.connect(
            self.change_page
        )

        side_layout.addWidget(self.navigation)
        side_layout.addStretch()

        footer = QLabel(
            "BRAVO COMPANY\nKnowledge through technology"
        )
        footer.setObjectName("Subtitle")

        side_layout.addWidget(footer)

        self.stack = QStackedWidget()

        self.create_dashboard()
        self.create_workspace()
        self.create_ocr_page()
        self.create_conversion_page()
        self.create_batch_page()
        self.create_security_page()
        self.create_annotations_page()
        self.create_settings_page()

        main_layout.addWidget(sidebar)
        main_layout.addWidget(self.stack, 1)

        self.setCentralWidget(root)
        self.navigation.setCurrentRow(0)

    def add_title(self, layout, title):
        label = QLabel(title)
        label.setStyleSheet(
            "font-size: 24pt; font-weight: bold;"
        )
        layout.addWidget(label)

    def add_action(self, layout, title, callback, primary=False):
        button = QPushButton(title)

        if primary:
            button.setObjectName("Primary")

        button.clicked.connect(callback)
        layout.addWidget(button)

    def create_dashboard(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(35, 30, 35, 30)

        self.add_title(layout, "Welcome to Quillora")

        layout.addWidget(QLabel(
            "Your professional document management workspace."
        ))

        layout.addSpacing(20)

        actions = [
            ("Open PDF", self.open_pdf),
            ("Merge PDF Files", self.merge_pdf),
            ("Split PDF", self.split_pdf),
            ("Extract PDF Text", self.extract_text),
            ("PDF to Images", self.convert_pdf_images),
            ("Images to PDF", self.images_to_pdf),
            ("Compress PDF", self.compress_pdf),
        ]

        for title, callback in actions:
            self.add_action(layout, title, callback, True)

        layout.addSpacing(15)
        layout.addWidget(QLabel("Recent Documents"))

        self.recent_list = QListWidget()
        layout.addWidget(self.recent_list)

        self.refresh_recent()

        layout.addStretch()
        self.stack.addWidget(page)

    def create_workspace(self):
        page = QWidget()
        layout = QVBoxLayout(page)

        self.add_title(layout, "PDF Workspace")

        toolbar = QHBoxLayout()

        for title, callback in [
            ("Open PDF", self.open_pdf),
            ("Previous", self.previous_page),
            ("Next", self.next_page),
            ("Rotate", self.rotate_current_page),
        ]:
            button = QPushButton(title)
            button.clicked.connect(callback)
            toolbar.addWidget(button)

        self.page_label = QLabel("No document open")
        toolbar.addWidget(self.page_label)

        self.preview = QLabel(
            "Open a PDF to start working."
        )

        self.preview.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        self.preview.setMinimumSize(600, 600)

        scroll = QScrollArea()
        scroll.setWidget(self.preview)
        scroll.setWidgetResizable(True)

        layout.addLayout(toolbar)
        layout.addWidget(scroll)

        self.stack.addWidget(page)

    def create_ocr_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)

        self.add_title(layout, "OCR & Scanning")

        self.ocr_status = QLabel(
            "Checking Tesseract..."
        )

        self.add_action(
            layout,
            "Create Searchable PDF",
            self.searchable_pdf,
            True
        )

        self.add_action(
            layout,
            "Extract Text from Image",
            self.image_ocr
        )

        layout.addWidget(self.ocr_status)
        layout.addStretch()

        self.stack.addWidget(page)

        available = OCREngine.check_tesseract()

        self.ocr_status.setText(
            "Tesseract OCR available"
            if available else
            "Tesseract not installed or not configured."
        )

    def create_conversion_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)

        self.add_title(layout, "PDF Conversion")

        self.add_action(
            layout, "PDF to Images",
            self.convert_pdf_images
        )

        self.add_action(
            layout, "Images to PDF",
            self.images_to_pdf
        )

        self.add_action(
            layout, "Extract PDF Text",
            self.extract_text
        )

        layout.addStretch()
        self.stack.addWidget(page)

    def create_batch_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)

        self.add_title(layout, "Batch Processing")

        self.add_action(
            layout,
            "Batch Convert PDFs to Images",
            self.batch_convert,
            True
        )

        self.add_action(
            layout,
            "Batch Compress PDFs",
            self.batch_compress
        )

        layout.addStretch()
        self.stack.addWidget(page)

    def create_security_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)

        self.add_title(layout, "Document Security")

        self.add_action(
            layout,
            "Protect PDF with Password",
            self.protect_pdf,
            True
        )

        layout.addStretch()
        self.stack.addWidget(page)

    def create_annotations_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)

        self.add_title(layout, "Annotations")

        layout.addWidget(QLabel(
            "Annotation engine initialized."
        ))

        layout.addWidget(QLabel(
            "Highlight and note editing tools are being developed."
        ))

        layout.addStretch()
        self.stack.addWidget(page)

    def create_settings_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)

        self.add_title(layout, "Application Settings")

        layout.addWidget(QLabel(f"Application: {APP_NAME}"))
        layout.addWidget(QLabel(f"Version: {VERSION}"))
        layout.addWidget(QLabel("Developer: Bravo Company"))
        layout.addWidget(QLabel("Processing: Local / Offline"))

        layout.addStretch()
        self.stack.addWidget(page)

    def change_page(self, index):
        if 0 <= index < self.stack.count():
            self.stack.setCurrentIndex(index)

    def report_error(self, error):
        logger.exception("Operation failed")

        QMessageBox.critical(
            self,
            "Quillora Error",
            str(error)
        )

    def execute(self, callback):
        try:
            result = callback()
            return result
        except Exception as error:
            self.report_error(error)
            return None

    def refresh_recent(self):
        if not hasattr(self, "recent_list"):
            return

        self.recent_list.clear()

        for row in get_recent_documents():
            self.recent_list.addItem(
                f"{row['filename']} | {row['action']}"
            )

    def open_pdf(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Open PDF", "",
            "PDF Documents (*.pdf)"
        )

        if not path:
            return

        def operation():
            self.total_pages = PDFEngine.page_count(path)
            self.current_pdf = Path(path)
            self.current_page = 0

            record_document(
                self.current_pdf.name,
                self.current_pdf,
                "opened"
            )

            self.display_page()
            self.refresh_recent()
            self.navigation.setCurrentRow(1)

        self.execute(operation)

    def display_page(self):
        if not self.current_pdf:
            return

        image_data = PDFEngine.render_page(
            self.current_pdf,
            self.current_page
        )

        image = QImage.fromData(image_data)

        if image.isNull():
            raise RuntimeError("Could not render PDF page.")

        pixmap = QPixmap.fromImage(image)

        self.preview.setPixmap(
            pixmap.scaled(
                950,
                1100,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation
            )
        )

        self.page_label.setText(
            f"Page {self.current_page + 1} / {self.total_pages}"
        )

    def previous_page(self):
        if self.current_pdf and self.current_page > 0:
            self.current_page -= 1
            self.execute(self.display_page)

    def next_page(self):
        if (
            self.current_pdf
            and self.current_page < self.total_pages - 1
        ):
            self.current_page += 1
            self.execute(self.display_page)

    def choose_pdf(self, title="Select PDF"):
        return QFileDialog.getOpenFileName(
            self, title, "", "PDF (*.pdf)"
        )[0]

    def choose_output(self, title="Save PDF"):
        return QFileDialog.getSaveFileName(
            self, title, "", "PDF (*.pdf)"
        )[0]

    def rotate_current_page(self):
        if not self.current_pdf:
            QMessageBox.information(
                self, "Rotate", "Open a PDF first."
            )
            return

        output = self.choose_output("Save Rotated PDF")

        if not output:
            return

        result = self.execute(
            lambda: PDFEngine.rotate_page(
                self.current_pdf,
                output,
                self.current_page
            )
        )

        if result is None:
            return

        QMessageBox.information(
            self, "Success", "Rotated PDF saved."
        )

    def merge_pdf(self):
        files, _ = QFileDialog.getOpenFileNames(
            self, "Select PDFs", "",
            "PDF Files (*.pdf)"
        )

        if len(files) < 2:
            return

        output = self.choose_output("Save Merged PDF")

        if output:
            result = self.execute(
                lambda: PDFEngine.merge_pdfs(files, output)
            )

            if result is None:
                return

            record_operation("merge", files, output)
            QMessageBox.information(
                self, "Success", "PDF files merged."
            )

    def split_pdf(self):
        source = self.choose_pdf()

        if not source:
            return

        folder = QFileDialog.getExistingDirectory(
            self, "Select Output Folder"
        )

        if folder:
            result = self.execute(
                lambda: PDFEngine.split_pdf(source, folder)
            )

            if result is not None:
                record_operation("split", source, folder)
                QMessageBox.information(
                    self, "Success",
                    f"Created {len(result)} PDF pages."
                )

    def extract_text(self):
        source = self.choose_pdf()

        if not source:
            return

        output, _ = QFileDialog.getSaveFileName(
            self, "Save Extracted Text", "",
            "Text Files (*.txt)"
        )

        if not output:
            return

        def operation():
            text = PDFEngine.extract_text(source)

            Path(output).write_text(
                text,
                encoding="utf-8"
            )

            record_operation("text extraction", source, output)

            QMessageBox.information(
                self, "Success", "Text extraction completed."
            )

        self.execute(operation)

    def convert_pdf_images(self):
        source = self.choose_pdf()

        if not source:
            return

        folder = QFileDialog.getExistingDirectory(
            self, "Output Folder"
        )

        if not folder:
            return

        result = self.execute(
            lambda: PDFEngine.pdf_to_images(source, folder)
        )

        if result is not None:
            record_operation("PDF to images", source, folder)

            QMessageBox.information(
                self, "Success",
                f"Created {len(result)} images."
            )

    def images_to_pdf(self):
        images, _ = QFileDialog.getOpenFileNames(
            self,
            "Select Images",
            "",
            "Images (*.png *.jpg *.jpeg *.bmp *.tiff)"
        )

        if not images:
            return

        output = self.choose_output("Save PDF")

        if not output:
            return

        result = self.execute(
            lambda: PDFEngine.images_to_pdf(images, output)
        )

        if result is not None:
            record_operation("images to PDF", images, output)

            QMessageBox.information(
                self, "Success", "PDF created successfully."
            )

    def compress_pdf(self):
        source = self.choose_pdf()

        if not source:
            return

        output = self.choose_output("Save Compressed PDF")

        if not output:
            return

        result = self.execute(
            lambda: PDFEngine.compress_pdf(source, output)
        )

        if result is not None:
            record_operation("compression", source, output)

            QMessageBox.information(
                self, "Success", "PDF compression completed."
            )

    def batch_convert(self):
        files, _ = QFileDialog.getOpenFileNames(
            self, "Select PDFs", "", "PDF (*.pdf)"
        )

        if not files:
            return

        folder = QFileDialog.getExistingDirectory(
            self, "Output Folder"
        )

        if not folder:
            return

        def operation():
            completed = 0

            for file in files:
                destination = (
                    Path(folder) / Path(file).stem
                )

                PDFEngine.pdf_to_images(
                    file, destination
                )

                completed += 1

            return completed

        completed = self.execute(operation)

        if completed is not None:
            record_operation("batch conversion", files, folder)

            QMessageBox.information(
                self, "Batch Processing",
                f"Processed {completed} documents."
            )

    def batch_compress(self):
        files, _ = QFileDialog.getOpenFileNames(
            self, "Select PDFs", "", "PDF (*.pdf)"
        )

        if not files:
            return

        folder = QFileDialog.getExistingDirectory(
            self, "Output Folder"
        )

        if not folder:
            return

        def operation():
            completed = 0

            for file in files:
                destination = (
                    Path(folder) / f"{Path(file).stem}_compressed.pdf"
                )

                PDFEngine.compress_pdf(file, destination)
                completed += 1

            return completed

        completed = self.execute(operation)

        if completed is not None:
            QMessageBox.information(
                self, "Batch Compression",
                f"Compressed {completed} documents."
            )

    def searchable_pdf(self):
        if not OCREngine.check_tesseract():
            QMessageBox.warning(
                self,
                "OCR unavailable",
                "Install Tesseract OCR before using this feature."
            )
            return

        source = self.choose_pdf("Select Scanned PDF")

        if not source:
            return

        output = self.choose_output("Save Searchable PDF")

        if not output:
            return

        result = self.execute(
            lambda: OCREngine.create_searchable_pdf(
                source, output
            )
        )

        if result is not None:
            record_operation("OCR", source, output)

            QMessageBox.information(
                self, "Success",
                "Searchable PDF created."
            )

    def image_ocr(self):
        source, _ = QFileDialog.getOpenFileName(
            self,
            "Select Image",
            "",
            "Images (*.png *.jpg *.jpeg *.bmp *.tiff)"
        )

        if not source:
            return

        if not OCREngine.check_tesseract():
            QMessageBox.warning(
                self, "OCR unavailable",
                "Tesseract OCR is not installed."
            )
            return

        def operation():
            text = OCREngine.extract_image_text(source)

            output, _ = QFileDialog.getSaveFileName(
                self, "Save OCR Text", "",
                "Text Files (*.txt)"
            )

            if output:
                Path(output).write_text(
                    text,
                    encoding="utf-8"
                )

        self.execute(operation)

    def protect_pdf(self):
        source = self.choose_pdf()

        if not source:
            return

        password, accepted = QInputDialog.getText(
            self,
            "PDF Security",
            "Enter document password:"
        )

        if not accepted or not password:
            return

        output = self.choose_output("Save Protected PDF")

        if not output:
            return

        result = self.execute(
            lambda: PDFEngine.protect_pdf(
                source, output, password
            )
        )

        if result is not None:
            record_operation("password protection", source, output)

            QMessageBox.information(
                self, "Security",
                "Protected PDF saved."
            )
'@

# ================================================================
# MAIN ENTRY POINT
# ================================================================

Write-ProjectFile "main.py" @'
import sys

from PySide6.QtWidgets import QApplication, QMessageBox

from core.database import initialize_database
from core.logger import get_logger
from core.config import APP_NAME, COMPANY, ASSETS_DIR
from ui.main_window import MainWindow

logger = get_logger()

def main():
    initialize_database()

    app = QApplication(sys.argv)

    app.setApplicationName(APP_NAME)
    app.setOrganizationName(COMPANY)

    icon = ASSETS_DIR / "logo.ico"

    if icon.exists():
        from PySide6.QtGui import QIcon
        app.setWindowIcon(QIcon(str(icon)))

    window = MainWindow()
    window.show()

    logger.info("Application started.")

    return app.exec()

if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        logger.exception("Fatal application error")
        raise
'@

# ================================================================
# AUTOMATED TESTS
# ================================================================

Write-ProjectFile "tests\test_pdf_engine.py" @'
import fitz
import pytest

from core.pdf_engine import PDFEngine

def create_test_pdf(path, pages=1):
    document = fitz.open()

    for index in range(pages):
        page = document.new_page()
        page.insert_text(
            (72, 72),
            f"Quillora Test Document Page {index + 1}"
        )

    document.save(str(path))
    document.close()

def test_pdf_page_count(tmp_path):
    path = tmp_path / "test.pdf"
    create_test_pdf(path, 2)

    assert PDFEngine.page_count(path) == 2

def test_pdf_text_extraction(tmp_path):
    path = tmp_path / "test.pdf"
    create_test_pdf(path)

    text = PDFEngine.extract_text(path)

    assert "Quillora Test Document" in text

def test_pdf_render(tmp_path):
    path = tmp_path / "test.pdf"
    create_test_pdf(path)

    image = PDFEngine.render_page(path, 0)

    assert image.startswith(b"\x89PNG")

def test_pdf_split(tmp_path):
    path = tmp_path / "test.pdf"
    create_test_pdf(path, 3)

    output = tmp_path / "split"

    results = PDFEngine.split_pdf(path, output)

    assert len(results) == 3

def test_pdf_merge(tmp_path):
    first = tmp_path / "first.pdf"
    second = tmp_path / "second.pdf"
    output = tmp_path / "merged.pdf"

    create_test_pdf(first)
    create_test_pdf(second)

    PDFEngine.merge_pdfs([first, second], output)

    assert PDFEngine.page_count(output) == 2

def test_pdf_reorder(tmp_path):
    source = tmp_path / "source.pdf"
    output = tmp_path / "reordered.pdf"

    create_test_pdf(source, 3)

    PDFEngine.reorder_pages(source, output, [2, 0, 1])

    assert PDFEngine.page_count(output) == 3

def test_pdf_rotation(tmp_path):
    source = tmp_path / "source.pdf"
    output = tmp_path / "rotated.pdf"

    create_test_pdf(source)

    PDFEngine.rotate_page(source, output, 0, 90)

    with fitz.open(output) as document:
        assert document[0].rotation == 90

def test_invalid_reorder(tmp_path):
    source = tmp_path / "source.pdf"
    output = tmp_path / "output.pdf"

    create_test_pdf(source, 2)

    with pytest.raises(ValueError):
        PDFEngine.reorder_pages(source, output, [0, 0])
'@

Write-ProjectFile "tests\test_database.py" @'
import sqlite3

def test_sqlite_available():
    connection = sqlite3.connect(":memory:")

    connection.execute(
        "CREATE TABLE documents (id INTEGER PRIMARY KEY, name TEXT)"
    )

    connection.execute(
        "INSERT INTO documents(name) VALUES (?)",
        ("Quillora",)
    )

    result = connection.execute(
        "SELECT name FROM documents"
    ).fetchone()

    assert result[0] == "Quillora"

    connection.close()
'@

Write-ProjectFile "tests\conftest.py" @'
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
'@

# ================================================================
# DOCUMENTATION
# ================================================================

Write-ProjectFile "README.md" @'
# QUILLORA PDF STUDIO

Bravo Company desktop PDF and OCR application.

Version: 1.0.0

## Technology

- Python
- PySide6
- PyMuPDF
- Tesseract OCR
- Pillow
- SQLite
- PyInstaller

## Requirements

Windows 10 or Windows 11.
Python 3.10 or newer.

Python 3.11 or 3.12 recommended.

## Launch

.venv\Scripts\python.exe main.py

## Tests

.venv\Scripts\python.exe -m pytest tests -v

## Build

.venv\Scripts\pyinstaller.exe Quillora.spec

## OCR

Install Tesseract OCR separately.
The OCR engine uses the local Tesseract executable.

## Data

Database: data/quillora.db
Logs: logs/quillora.log
Output: output/

Document processing is local.
'@

# ================================================================
# PYINSTALLER
# ================================================================

Write-ProjectFile "Quillora.spec" @'
# -*- mode: python ; coding: utf-8 -*-

from PyInstaller.utils.hooks import collect_all

pyside = collect_all("PySide6")
fitz_data = collect_all("fitz")
pytess = collect_all("pytesseract")

datas = (
    pyside[0] +
    fitz_data[0] +
    pytess[0] +
    [("assets", "assets")]
)

binaries = (
    pyside[1] +
    fitz_data[1] +
    pytess[1]
)

hiddenimports = (
    pyside[2] +
    fitz_data[2] +
    pytess[2]
)

a = Analysis(
    ["main.py"],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Quillora PDF Studio",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon="assets/logo.ico"
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="Quillora PDF Studio"
)
'@

# ================================================================
# PYTHON DETECTION
# ================================================================

Write-Host "`n[1/7] Checking Python..." -ForegroundColor Cyan

$PyLauncher = Get-Command py -ErrorAction SilentlyContinue

if ($PyLauncher) {
    & py -3 --version

    if ($LASTEXITCODE -ne 0) {
        throw "Python 3 is unavailable through the Python launcher."
    }

    $PythonExecutable = "py"
    $PythonArguments = @("-3")

}
else {
    $PythonCommand = Get-Command python -ErrorAction SilentlyContinue

    if (!$PythonCommand) {
        throw "Python not found. Install Python 3.11 or 3.12 and enable Add Python to PATH."
    }

    python --version

    if ($LASTEXITCODE -ne 0) {
        throw "Python could not be executed."
    }

    $PythonExecutable = "python"
    $PythonArguments = @()
}

# ================================================================
# VIRTUAL ENVIRONMENT
# ================================================================

Write-Host "`n[2/7] Preparing virtual environment..." -ForegroundColor Cyan

$VenvPython = Join-Path $Project ".venv\Scripts\python.exe"

if (!(Test-Path $VenvPython)) {

    & $PythonExecutable @PythonArguments -m venv .venv

    if ($LASTEXITCODE -ne 0) {
        throw "Virtual environment creation failed."
    }
}

if (!(Test-Path $VenvPython)) {
    throw "Virtual environment Python executable is missing."
}

# ================================================================
# INSTALL DEPENDENCIES
# ================================================================

Write-Host "`n[3/7] Installing dependencies..." -ForegroundColor Cyan

Invoke-Python @(
    "-m", "pip", "install", "--upgrade", "pip"
)

Invoke-Python @(
    "-m", "pip", "install", "-r", "requirements.txt"
)

# ================================================================
# PLACEHOLDER LOGO
# ================================================================

Write-Host "`n[4/7] Preparing branding..." -ForegroundColor Cyan

$LogoGenerator = @'
from PIL import Image, ImageDraw, ImageFont
from pathlib import Path

assets = Path("assets")
assets.mkdir(exist_ok=True)

png = assets / "logo.png"
ico = assets / "logo.ico"

if not png.exists() or png.stat().st_size == 0:
    image = Image.new(
        "RGBA",
        (512, 512),
        (16, 30, 50, 255)
    )

    draw = ImageDraw.Draw(image)

    draw.rounded_rectangle(
        (35, 35, 477, 477),
        radius=90,
        fill=(28, 65, 110, 255),
        outline=(70, 150, 245, 255),
        width=12
    )

    try:
        font = ImageFont.truetype("arial.ttf", 280)
    except OSError:
        font = ImageFont.load_default()

    bbox = draw.textbbox((0, 0), "Q", font=font)

    x = (512 - (bbox[2] - bbox[0])) / 2 - bbox[0]
    y = (512 - (bbox[3] - bbox[1])) / 2 - bbox[1]

    draw.text(
        (x, y),
        "Q",
        font=font,
        fill=(255, 255, 255, 255)
    )

    image.save(png)
    print("Created logo.png")

if not ico.exists() or ico.stat().st_size == 0:
    image = Image.open(png).convert("RGBA")

    image.save(
        ico,
        format="ICO",
        sizes=[
            (256, 256),
            (128, 128),
            (64, 64),
            (48, 48),
            (32, 32),
            (16, 16)
        ]
    )

    print("Created logo.ico")
'@

$LogoGenerator | & $VenvPython -

if ($LASTEXITCODE -ne 0) {
    throw "Logo generation failed."
}

# ================================================================
# DATABASE
# ================================================================

Write-Host "`n[5/7] Initializing database..." -ForegroundColor Cyan

Invoke-Python @(
    "-c",
    "from core.database import initialize_database; initialize_database(); print('SQLite initialized successfully.')"
)

# ================================================================
# AUTOMATED TESTS
# ================================================================

Write-Host "`n[6/7] Running automated tests..." -ForegroundColor Cyan

Invoke-Python @(
    "-m", "pytest", "tests", "-v"
)

# ================================================================
# FINAL IMPORT CHECK
# ================================================================

Write-Host "`n[7/7] Verifying application modules..." -ForegroundColor Cyan

Invoke-Python @(
    "-c",
    "import PySide6, fitz, PIL, pytesseract; from core.pdf_engine import PDFEngine; from ui.main_window import MainWindow; print('All application modules imported successfully.')"
)

# ================================================================
# COMPLETE
# ================================================================

Write-Host ""
Write-Host "==================================================" -ForegroundColor Green
Write-Host "       QUILLORA PDF STUDIO READY" -ForegroundColor Green
Write-Host "             BRAVO COMPANY" -ForegroundColor Green
Write-Host "==================================================" -ForegroundColor Green

Write-Host ""
Write-Host "PROJECT: $Project"
Write-Host ""
Write-Host "LAUNCH:"
Write-Host ".venv\Scripts\python.exe main.py" -ForegroundColor Yellow

Write-Host ""
Write-Host "TEST:"
Write-Host ".venv\Scripts\python.exe -m pytest tests -v" -ForegroundColor Yellow

Write-Host ""
Write-Host "BUILD:"
Write-Host ".venv\Scripts\pyinstaller.exe Quillora.spec" -ForegroundColor Yellow

Write-Host ""
Write-Host "SETUP COMPLETED SUCCESSFULLY." -ForegroundColor Green
