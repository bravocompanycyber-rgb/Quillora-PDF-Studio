"""Checkbox page picker with thumbnails for split/delete/extract workflows."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QListWidget,
    QListWidgetItem, QPushButton, QVBoxLayout, QWidget,
)

from core.pdf_engine import PDFEngine


class PagePickerDialog(QDialog):
    """Show every page with a checkbox. Returns 1-based page numbers."""

    def __init__(self, source, parent=None, title="Select pages", mode="keep"):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(720, 560)
        self.setMinimumSize(520, 400)
        self.source = Path(source)
        self.mode = mode
        self._checks = []

        layout = QVBoxLayout(self)
        hint = QLabel(
            "Tick the pages to keep." if mode == "keep"
            else "Tick the pages to remove from the saved copy."
        )
        hint.setWordWrap(True)
        layout.addWidget(hint)

        toolbar = QHBoxLayout()
        select_all = QPushButton("Select all")
        select_none = QPushButton("Select none")
        invert = QPushButton("Invert")
        select_all.clicked.connect(lambda: self._set_all(True))
        select_none.clicked.connect(lambda: self._set_all(False))
        invert.clicked.connect(self._invert)
        toolbar.addWidget(select_all)
        toolbar.addWidget(select_none)
        toolbar.addWidget(invert)
        toolbar.addStretch()
        layout.addLayout(toolbar)

        self.list = QListWidget()
        self.list.setIconSize(QSize(90, 120))
        self.list.setSpacing(6)
        layout.addWidget(self.list, 1)

        self.preview = QLabel("Select a page to preview")
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview.setMinimumHeight(220)
        self.preview.setStyleSheet("background:#e9eef5;border:1px solid #dce5ef;border-radius:10px;")
        layout.addWidget(self.preview)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self.list.currentRowChanged.connect(self._show_preview)
        self._populate()

    def _populate(self):
        count = PDFEngine.page_count(self.source)
        for index in range(count):
            row = QWidget()
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(4, 2, 4, 2)
            check = QCheckBox(f"Page {index + 1}")
            check.setChecked(self.mode == "keep")
            self._checks.append(check)
            row_layout.addWidget(check)
            row_layout.addStretch()
            item = QListWidgetItem()
            item.setSizeHint(row.sizeHint())
            item.setData(Qt.ItemDataRole.UserRole, index)
            self.list.addItem(item)
            self.list.setItemWidget(item, row)
            try:
                png = PDFEngine.render_page(self.source, index, zoom=0.35)
                image = QImage.fromData(png)
                if not image.isNull():
                    item.setIcon(QPixmap.fromImage(image))
            except Exception:
                pass
        if count:
            self.list.setCurrentRow(0)

    def _set_all(self, value: bool):
        for check in self._checks:
            check.setChecked(value)

    def _invert(self):
        for check in self._checks:
            check.setChecked(not check.isChecked())

    def _show_preview(self, row: int):
        if row < 0:
            return
        try:
            png = PDFEngine.render_page(self.source, row, zoom=1.1)
            image = QImage.fromData(png)
            if image.isNull():
                return
            pix = QPixmap.fromImage(image)
            self.preview.setPixmap(
                pix.scaled(self.preview.size(), Qt.AspectRatioMode.KeepAspectRatio,
                           Qt.TransformationMode.SmoothTransformation)
            )
        except Exception as exc:
            self.preview.setText(str(exc))

    def selected_pages_1based(self):
        return [index + 1 for index, check in enumerate(self._checks) if check.isChecked()]
