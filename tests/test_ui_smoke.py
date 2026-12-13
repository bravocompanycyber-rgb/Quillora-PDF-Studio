import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

from ui.main_window import MainWindow


@pytest.fixture(scope="module")
def app():
    instance = QApplication.instance() or QApplication([])
    yield instance


def test_main_window_constructs_and_has_all_sections(app):
    window = MainWindow()
    assert window.stack.count() == 7
    assert window.minimumWidth() >= 700  # adapts to small displays
    window.show_page(6)
    assert window.stack.currentIndex() == 6
    window.close()
