"""Entry point for the Git Config Application."""
from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from ui import MainWindow

APP_ICON_PATH = Path(__file__).resolve().parent / "assets" / "app_icon.png"


def _app_icon() -> QIcon:
    if APP_ICON_PATH.exists():
        return QIcon(str(APP_ICON_PATH))
    return QIcon()


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Git Config Application")
    app.setApplicationDisplayName("Git Config")
    app.setOrganizationName("git-config-application")
    app.setDesktopFileName("git-config-application")

    icon = _app_icon()
    if not icon.isNull():
        app.setWindowIcon(icon)

    window = MainWindow()
    if not icon.isNull():
        window.setWindowIcon(icon)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
