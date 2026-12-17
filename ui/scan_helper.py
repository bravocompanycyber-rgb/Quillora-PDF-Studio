"""Import scanned images into a PDF (works with any scanner software)."""
from __future__ import annotations
from pathlib import Path
from PySide6.QtWidgets import QFileDialog, QMessageBox, QWidget
from core.pdf_engine import PDFEngine

def import_from_scanner_or_images(parent: QWidget, output_pdf=None):
    files, _ = QFileDialog.getOpenFileNames(
        parent,
        "Select scanned images (from your scanner software)",
        "",
        "Images (*.png *.jpg *.jpeg *.bmp *.tif *.tiff)",
        options=QFileDialog.Option(0),
    )
    if not files:
        return None
    if not output_pdf:
        output_pdf, _ = QFileDialog.getSaveFileName(
            parent, "Save scanned PDF as", "scan.pdf", "PDF (*.pdf)",
            options=QFileDialog.Option(0),
        )
        if not output_pdf:
            return None
        if not str(output_pdf).lower().endswith(".pdf"):
            output_pdf = str(output_pdf) + ".pdf"
    try:
        PDFEngine.images_to_pdf(files, output_pdf)
    except Exception as exc:
        QMessageBox.critical(parent, "Scan import failed", str(exc))
        return None
    QMessageBox.information(
        parent,
        "Scan imported",
        f"Created PDF from {len(files)} image(s):\n{output_pdf}\n\n"
        "Tip: Scan first with Windows Fax and Scan (or your scanner app), "
        "then select those image files here.",
    )
    return str(output_pdf)
