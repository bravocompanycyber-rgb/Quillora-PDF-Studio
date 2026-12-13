"""Quillora PDF Studio application entry point."""
import sys
import json
import logging

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QMessageBox

from core.config import APP_NAME, COMPANY, ASSETS_DIR
from core.database import initialize_database
from core.logger import get_logger
from core.bundled_tools import configure_bundled_tools

# Resolve bundled native utilities before the UI imports their adapters.
configure_bundled_tools()

logger = get_logger()


def main():
    if "--self-test" in sys.argv:
        try:
            from ui.main_window import MainWindow as _MainWindow  # verify UI imports in the packaged runtime
            from core.diagnostics import run_diagnostics
            report = run_diagnostics()
            print(json.dumps(report, ensure_ascii=False, indent=2))
            return 0 if report["healthy"] else 1
        except Exception as exc:
            print(json.dumps({"healthy": False, "error": f"{type(exc).__name__}: {exc}"}))
            return 1

    from ui.main_window import MainWindow
    # Use Qt-managed file dialogs instead of Windows shell dialogs to avoid
    # adding opened documents to the operating-system Recent Items list.
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_DontUseNativeDialogs, True)
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName(COMPANY)
    app.setStyle("Fusion")
    icon_path = ASSETS_DIR / "logo.ico"
    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))

    try:
        initialize_database()
        window = MainWindow()
        window.show()
        logger.info("Quillora %s started.", "1.1.0")
        return app.exec()
    except Exception as exc:
        logger.exception("Application startup failed")
        QMessageBox.critical(None, "Quillora could not start", str(exc))
        return 1


if __name__ == "__main__":
    sys.exit(main())
