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


def test_all_sections_are_scrollable_and_cards_keep_readable_height(app):
    from PySide6.QtWidgets import QScrollArea

    window = MainWindow()
    assert window.stack.count() == 7
    for index in range(window.stack.count()):
        page = window.stack.widget(index)
        assert isinstance(page, QScrollArea)
        assert page.widgetResizable()
        assert page.verticalScrollBarPolicy() == page.verticalScrollBarPolicy().ScrollBarAsNeeded
    window.show_page(2)
    assert window.stack.currentWidget().widget().minimumSizeHint().height() > 0
    window.close()
