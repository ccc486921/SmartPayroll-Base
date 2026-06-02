"""Progress dialog shown during batch payroll calculation."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QLabel,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class ProgressDialog(QDialog):
    """Modal progress dialog with label, bar, and cancel button.

    The cancel button simply hides the dialog; actual cancellation of
    the running calculation is not supported at this time.
    """

    def __init__(self, total: int, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("正在计算薪资...")
        self.setMinimumWidth(420)
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        self._label = QLabel(f"正在处理: 0 / {total}")
        self._label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._label)

        self._progress_bar = QProgressBar()
        self._progress_bar.setRange(0, total)
        self._progress_bar.setValue(0)
        layout.addWidget(self._progress_bar)

        cancel_btn = QPushButton("取消")
        cancel_btn.clicked.connect(self.hide)
        layout.addWidget(cancel_btn, alignment=Qt.AlignmentFlag.AlignCenter)

    def update_progress(self, current: int, total: int) -> None:
        """Update the label text and progress bar value."""
        self._label.setText(f"正在处理: {current} / {total}")
        self._progress_bar.setValue(current)
