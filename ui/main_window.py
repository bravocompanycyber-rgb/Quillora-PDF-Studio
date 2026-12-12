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