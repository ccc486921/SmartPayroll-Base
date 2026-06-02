"""Dialog for displaying import validation errors."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QLabel,
    QListWidget,
    QVBoxLayout,
    QWidget,
)


class ImportErrorDialog(QDialog):
    """Modal dialog listing row-level import validation errors.

    Displays a scrollable list of error messages and an OK button.
    """

    def __init__(
        self, errors: list[str], parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("导入数据验证错误")
        self.setMinimumSize(480, 300)

        layout = QVBoxLayout(self)

        label = QLabel(f"以下 {len(errors)} 条数据存在错误，请修正后重新导入：")
        layout.addWidget(label)

        list_widget = QListWidget()
        for error in errors:
            list_widget.addItem(error)
        layout.addWidget(list_widget)

        button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok)
        button_box.accepted.connect(self.accept)
        layout.addWidget(button_box)
