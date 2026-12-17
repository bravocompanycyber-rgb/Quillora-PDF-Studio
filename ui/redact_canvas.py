"""Interactive page preview for manual redaction by highlighting."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QPoint, QRect, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QVBoxLayout, QMessageBox,
)

from core.pdf_engine import PDFEngine


class RedactCanvas(QLabel):
    """Page image that records drag rectangles in image pixel space."""

    region_added = Signal(list)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMinimumSize(400, 520)
        self.setStyleSheet(
            "background:#dfe6ef;border:1px solid #9aadc6;border-radius:8px;"
        )
        self._pixmap = QPixmap()
        self._origin = QPoint()
        self._current = QRect()
        self._drawing = False
        self._rects = []
        self.setMouseTracking(True)

    def set_page_image(self, png_bytes: bytes):
        image = QImage.fromData(png_bytes)
        self._pixmap = QPixmap.fromImage(image)
        self._rects.clear()
        self._current = QRect()
        self.setPixmap(self._pixmap)
        self.adjustSize()
        self.update()

    def clear_rects(self):
        self._rects.clear()
        self._current = QRect()
        self.update()
        self.setPixmap(self._pixmap)

    def mousePressEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton or self._pixmap.isNull():
            return
        self._drawing = True
        self._origin = event.position().toPoint()
        self._current = QRect(self._origin, self._origin)

    def mouseMoveEvent(self, event):
        if not self._drawing:
            return
        self._current = QRect(self._origin, event.position().toPoint()).normalized()
        self.update()

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton or not self._drawing:
            return
        self._drawing = False
        rect = QRect(self._origin, event.position().toPoint()).normalized()
        if rect.width() < 4 or rect.height() < 4:
            self._current = QRect()
            self.update()
            return
        mapped = self._map_to_image(rect)
        if mapped.width() >= 2 and mapped.height() >= 2:
            self._rects.append(mapped)
            self.region_added.emit([
                float(mapped.left()), float(mapped.top()),
                float(mapped.right()), float(mapped.bottom()),
            ])
        self._current = QRect()
        self.update()

    def _map_to_image(self, rect: QRect) -> QRect:
        if self._pixmap.isNull():
            return QRect()
        pw, ph = self._pixmap.width(), self._pixmap.height()
        x_off = max(0, (self.width() - pw) // 2)
        y_off = max(0, (self.height() - ph) // 2)
        left = max(0, min(pw - 1, rect.left() - x_off))
        top = max(0, min(ph - 1, rect.top() - y_off))
        right = max(0, min(pw, rect.right() - x_off))
        bottom = max(0, min(ph, rect.bottom() - y_off))
        return QRect(QPoint(left, top), QPoint(right, bottom)).normalized()

    def paintEvent(self, event):
        super().paintEvent(event)
        if self._pixmap.isNull():
            return
        painter = QPainter(self)
        pw, ph = self._pixmap.width(), self._pixmap.height()
        x_off = max(0, (self.width() - pw) // 2)
        y_off = max(0, (self.height() - ph) // 2)
        painter.setPen(QPen(QColor(180, 20, 20), 2))
        for r in self._rects:
            painter.fillRect(r.translated(x_off, y_off), QColor(20, 20, 20, 180))
            painter.drawRect(r.translated(x_off, y_off))
        if not self._current.isNull():
            painter.setBrush(QColor(40, 40, 40, 100))
            painter.drawRect(self._current)
        painter.end()


class VisualRedactDialog(QDialog):
    """Browse pages, drag to highlight areas, confirm permanent redaction."""

    def __init__(self, source, parent=None, start_page: int = 0):
        super().__init__(parent)
        self.setWindowTitle("Manual redaction — highlight areas to remove")
        self.resize(920, 720)
        self.setMinimumSize(640, 480)
        self.source = Path(source)
        self.page_count = PDFEngine.page_count(self.source)
        self.page_index = max(0, min(int(start_page), self.page_count - 1))
        self.zoom = 1.35
        self.regions = []
        self._img_size = (1, 1)
        self._page_size = (1.0, 1.0)

        root = QVBoxLayout(self)
        hint = QLabel(
            "Drag on the page to highlight areas for permanent redaction. "
            "Black boxes remove underlying content in the saved copy — keep your original."
        )
        hint.setWordWrap(True)
        hint.setStyleSheet("color:#44556c;padding:4px;")
        root.addWidget(hint)

        bar = QHBoxLayout()
        self.page_label = QLabel()
        prev = QPushButton("Previous")
        next_btn = QPushButton("Next")
        clear = QPushButton("Clear marks on this page")
        prev.clicked.connect(self.prev_page)
        next_btn.clicked.connect(self.next_page)
        clear.clicked.connect(self.clear_page_marks)
        bar.addWidget(prev)
        bar.addWidget(next_btn)
        bar.addWidget(clear)
        bar.addStretch()
        bar.addWidget(self.page_label)
        root.addLayout(bar)

        self.canvas = RedactCanvas()
        self.canvas.region_added.connect(self._on_region)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(scroll.Shape.StyledPanel)
        scroll.setStyleSheet(
            "QScrollArea{border:1px solid #8fa3bc;border-radius:8px;background:#e8eef6;}"
            "QScrollBar:vertical{width:14px;background:#d5deea;margin:0;border:1px solid #9aadc6;border-radius:6px;}"
            "QScrollBar::handle:vertical{background:#5b7aa3;min-height:32px;border-radius:5px;}"
            "QScrollBar:horizontal{height:14px;background:#d5deea;margin:0;border:1px solid #9aadc6;border-radius:6px;}"
            "QScrollBar::handle:horizontal{background:#5b7aa3;min-width:32px;border-radius:5px;}"
        )
        scroll.setWidget(self.canvas)
        root.addWidget(scroll, 1)

        self.status = QLabel("No regions marked yet.")
        self.status.setStyleSheet("color:#334155;")
        root.addWidget(self.status)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Apply permanent redaction")
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)
        self._load_page()

    def _load_page(self):
        png = PDFEngine.render_page(self.source, self.page_index, zoom=self.zoom)
        self.canvas.set_page_image(png)
        image = QImage.fromData(png)
        self._img_size = (max(1, image.width()), max(1, image.height()))
        try:
            import fitz
            doc = fitz.open(self.source)
            rect = doc[self.page_index].rect
            self._page_size = (float(rect.width), float(rect.height))
            doc.close()
        except Exception:
            self._page_size = (612.0, 792.0)
        self.page_label.setText(f"Page {self.page_index + 1} of {self.page_count}")
        self._refresh_status()

    def _on_region(self, img_rect: list):
        iw, ih = self._img_size
        pw, ph = self._page_size
        x0, y0, x1, y1 = img_rect
        scale_x = pw / iw
        scale_y = ph / ih
        pdf_rect = [x0 * scale_x, y0 * scale_y, x1 * scale_x, y1 * scale_y]
        self.regions.append({"page": self.page_index + 1, "rect": pdf_rect})
        self._refresh_status()

    def clear_page_marks(self):
        page_no = self.page_index + 1
        self.regions = [r for r in self.regions if r["page"] != page_no]
        self.canvas.clear_rects()
        self._refresh_status()

    def _refresh_status(self):
        n = len(self.regions)
        self.status.setText(
            f"{n} redaction region(s) marked across the document."
            if n else "No regions marked yet. Drag on the page to highlight."
        )

    def prev_page(self):
        if self.page_index > 0:
            self.page_index -= 1
            self._load_page()

    def next_page(self):
        if self.page_index < self.page_count - 1:
            self.page_index += 1
            self._load_page()

    def _accept(self):
        if not self.regions:
            QMessageBox.warning(self, "Nothing marked", "Highlight at least one area before applying.")
            return
        self.accept()

    def collected_regions(self):
        return list(self.regions)
