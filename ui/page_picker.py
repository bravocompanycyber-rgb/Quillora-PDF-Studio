"""iLovePDF-style page grid: large thumbnails, checkmarks, rows of 4."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QImage, QPixmap, QFont
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QDialogButtonBox, QFrame, QGridLayout, QHBoxLayout,
    QLabel, QPushButton, QScrollArea, QSizePolicy, QVBoxLayout, QWidget,
)

from core.pdf_engine import PDFEngine


class PageCard(QFrame):
    toggled = Signal(int, bool)

    def __init__(self, page_index: int, parent=None):
        super().__init__(parent)
        self.page_index = page_index
        self.setObjectName("PageCard")
        self.setStyleSheet(
            "QFrame#PageCard{background:#fff;border:2px solid #d5deea;border-radius:12px;}"
            "QFrame#PageCard[selected='true']{border:2px solid #2f6fed;background:#f3f7ff;}"
        )
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumSize(160, 220)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 8)
        layout.setSpacing(6)
        top = QHBoxLayout()
        self.check = QCheckBox()
        self.check.setChecked(True)
        self.check.stateChanged.connect(self._on_check)
        top.addWidget(self.check)
        top.addStretch()
        layout.addLayout(top)
        self.thumb = QLabel()
        self.thumb.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.thumb.setMinimumHeight(160)
        self.thumb.setStyleSheet("background:#eef2f7;border-radius:8px;border:1px solid #c9d6e8;")
        layout.addWidget(self.thumb, 1)
        num = QLabel(str(page_index + 1))
        num.setAlignment(Qt.AlignmentFlag.AlignCenter)
        font = QFont()
        font.setPointSize(11)
        font.setBold(True)
        num.setFont(font)
        num.setStyleSheet("color:#334155;")
        layout.addWidget(num)
        self._set_selected(True)

    def set_thumbnail(self, png_bytes: bytes):
        image = QImage.fromData(png_bytes)
        if image.isNull():
            self.thumb.setText(f"Page {self.page_index + 1}")
            return
        pix = QPixmap.fromImage(image)
        self.thumb.setPixmap(
            pix.scaled(140, 180, Qt.AspectRatioMode.KeepAspectRatio,
                       Qt.TransformationMode.SmoothTransformation)
        )

    def is_selected(self) -> bool:
        return self.check.isChecked()

    def set_selected(self, value: bool):
        self.check.setChecked(value)

    def _on_check(self, state):
        selected = state == Qt.CheckState.Checked.value or state == 2
        self._set_selected(selected)
        self.toggled.emit(self.page_index, selected)

    def _set_selected(self, selected: bool):
        self.setProperty("selected", "true" if selected else "false")
        self.style().unpolish(self)
        self.style().polish(self)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.check.setChecked(not self.check.isChecked())
        super().mousePressEvent(event)


class PagePickerDialog(QDialog):
    def __init__(self, source, parent=None, title="Select pages", mode="keep"):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(900, 640)
        self.setMinimumSize(640, 480)
        self.source = Path(source)
        self.mode = mode
        self.cards = []

        root = QVBoxLayout(self)
        hint = QLabel(
            "Click a page (or its checkbox) to select it. Selected pages show a blue border."
            if mode == "keep"
            else "Click pages you want to REMOVE from the saved copy."
        )
        hint.setWordWrap(True)
        hint.setStyleSheet("color:#44556c;padding:4px;")
        root.addWidget(hint)

        bar = QHBoxLayout()
        for label, slot in [
            ("Select all", lambda: self._set_all(True)),
            ("Select none", lambda: self._set_all(False)),
            ("Invert", self._invert),
        ]:
            b = QPushButton(label)
            b.clicked.connect(slot)
            bar.addWidget(b)
        bar.addStretch()
        self.count_label = QLabel()
        bar.addWidget(self.count_label)
        root.addLayout(bar)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet(
            "QScrollArea{border:1px solid #b7c6d9;border-radius:10px;background:#f4f7fb;}"
            "QScrollBar:vertical{width:14px;background:#d8e0eb;border:1px solid #9aadc6;border-radius:6px;}"
            "QScrollBar::handle:vertical{background:#5b7aa3;min-height:36px;border-radius:5px;}"
        )
        holder = QWidget()
        self.grid = QGridLayout(holder)
        self.grid.setContentsMargins(16, 16, 16, 16)
        self.grid.setHorizontalSpacing(14)
        self.grid.setVerticalSpacing(14)
        scroll.setWidget(holder)
        root.addWidget(scroll, 1)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        ok = buttons.button(QDialogButtonBox.StandardButton.Ok)
        ok.setText("Continue with selected pages")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)
        self._populate()

    def _populate(self):
        count = PDFEngine.page_count(self.source)
        cols = 4
        default_selected = self.mode == "keep"
        for index in range(count):
            card = PageCard(index)
            card.set_selected(default_selected)
            card.toggled.connect(lambda *_: self._refresh_count())
            row, col = divmod(index, cols)
            self.grid.addWidget(card, row, col)
            self.cards.append(card)
            try:
                png = PDFEngine.render_page(self.source, index, zoom=0.55)
                card.set_thumbnail(png)
            except Exception:
                pass
        self._refresh_count()

    def _set_all(self, value: bool):
        for card in self.cards:
            card.set_selected(value)
        self._refresh_count()

    def _invert(self):
        for card in self.cards:
            card.set_selected(not card.is_selected())
        self._refresh_count()

    def _refresh_count(self):
        n = sum(1 for c in self.cards if c.is_selected())
        self.count_label.setText(f"{n} of {len(self.cards)} page(s) selected")

    def selected_pages_1based(self):
        return [c.page_index + 1 for c in self.cards if c.is_selected()]
