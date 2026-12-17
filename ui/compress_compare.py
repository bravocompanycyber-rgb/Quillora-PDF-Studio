"""Side-by-side before/after comparison for compression."""
from __future__ import annotations
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QVBoxLayout, QWidget
from core.pdf_engine import PDFEngine

class CompressCompareDialog(QDialog):
    def __init__(self, original, compressed, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Compression result — before / after")
        self.resize(960, 640)
        self.original = Path(original)
        self.compressed = Path(compressed)
        root = QVBoxLayout(self)
        before_size = self.original.stat().st_size
        after_size = self.compressed.stat().st_size
        saved = max(0, before_size - after_size)
        pct = (100.0 * saved / before_size) if before_size else 0
        summary = QLabel(
            f"Before: {before_size:,} bytes   →   After: {after_size:,} bytes   "
            f"({saved:,} bytes saved, {pct:.1f}%)"
        )
        summary.setWordWrap(True)
        summary.setStyleSheet("font-weight:700;padding:6px;")
        root.addWidget(summary)
        row = QHBoxLayout()
        row.addWidget(self._page_panel("BEFORE (original)", self.original), 1)
        row.addWidget(self._page_panel("AFTER (compressed)", self.compressed), 1)
        root.addLayout(row, 1)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok)
        buttons.accepted.connect(self.accept)
        root.addWidget(buttons)

    def _page_panel(self, title, path):
        box = QWidget()
        layout = QVBoxLayout(box)
        layout.addWidget(QLabel(title))
        label = QLabel()
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setMinimumHeight(420)
        label.setStyleSheet("background:#e8eef6;border:1px solid #8fa3bc;border-radius:8px;")
        try:
            png = PDFEngine.render_page(path, 0, zoom=1.0)
            image = QImage.fromData(png)
            if not image.isNull():
                pix = QPixmap.fromImage(image)
                label.setPixmap(pix.scaled(420, 540, Qt.AspectRatioMode.KeepAspectRatio,
                                           Qt.TransformationMode.SmoothTransformation))
        except Exception as exc:
            label.setText(str(exc))
        layout.addWidget(label, 1)
        return box
