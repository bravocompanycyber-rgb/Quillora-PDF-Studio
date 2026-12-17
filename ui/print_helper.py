"""Interactive and silent print for PDFs."""
from __future__ import annotations
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPageSize, QPainter
from PySide6.QtPrintSupport import QPrintDialog, QPrinter
from PySide6.QtWidgets import QMessageBox, QWidget
from core.pdf_engine import PDFEngine

def print_pdf(parent: QWidget, source, silent: bool = False) -> bool:
    source = Path(source)
    if not source.is_file():
        QMessageBox.warning(parent, "Print", "Open a PDF first.")
        return False
    printer = QPrinter(QPrinter.PrinterMode.HighResolution)
    printer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    if not silent:
        dialog = QPrintDialog(printer, parent)
        if dialog.exec() != QPrintDialog.DialogCode.Accepted:
            return False
    try:
        count = PDFEngine.page_count(source)
        painter = QPainter(printer)
        for index in range(count):
            if index:
                printer.newPage()
            png = PDFEngine.render_page(source, index, zoom=2.0)
            image = QImage.fromData(png)
            if image.isNull():
                continue
            rect = painter.viewport()
            scaled = image.scaled(
                rect.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            x = (rect.width() - scaled.width()) // 2
            y = (rect.height() - scaled.height()) // 2
            painter.drawImage(x, y, scaled)
        painter.end()
    except Exception as exc:
        QMessageBox.critical(parent, "Print failed", str(exc))
        return False
    return True
