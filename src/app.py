"""Application entry point for the Smart Payroll Calculation System."""

import sys
import os

from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QFont

from src.models.database import init_database


def resource_path(relative_path):
    """Get absolute path to resource, works for dev and PyInstaller."""
    if getattr(sys, 'frozen', False):
        base_path = sys._MEIPASS
    else:
        base_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
    return os.path.join(base_path, relative_path)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("SmartPayroll")
    font = QFont("Microsoft YaHei", 10)
    app.setFont(font)

    qss_path = resource_path('src/resources/styles/main.qss')
    if os.path.exists(qss_path):
        with open(qss_path, 'r', encoding='utf-8') as f:
            app.setStyleSheet(f.read())

    init_database()
    from src.views.main_window import MainWindow
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
