import sys

from PySide6.QtWidgets import QApplication, QMessageBox

from core.database import initialize_database
from core.logger import get_logger
from core.config import APP_NAME, COMPANY, ASSETS_DIR
from ui.main_window import MainWindow

logger = get_logger()

def main():
    initialize_database()

    app = QApplication(sys.argv)

    app.setApplicationName(APP_NAME)
    app.setOrganizationName(COMPANY)

    icon = ASSETS_DIR / "logo.ico"

    if icon.exists():
        from PySide6.QtGui import QIcon
        app.setWindowIcon(QIcon(str(icon)))

    window = MainWindow()
    window.show()

    logger.info("Application started.")

    return app.exec()

if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        logger.exception("Fatal application error")
        raise