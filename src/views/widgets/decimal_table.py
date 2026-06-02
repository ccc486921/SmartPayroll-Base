"""A QTableWidget subclass with convenience methods for Decimal and text storage."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHeaderView, QTableWidget, QTableWidgetItem

from src.utils.money import display_money


class DecimalTableWidget(QTableWidget):
    """QTableWidget pre-configured with alternating row colours, row-select
    behaviour, and a stretched last section.  Provides helper methods for
    storing / retrieving Decimal and text values.
    """

    def __init__(self, parent: Any | None = None) -> None:
        super().__init__(parent)
        self.setAlternatingRowColors(True)
        self.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.horizontalHeader().setStretchLastSection(True)

    # ── header helpers ───────────────────────────────────────────────

    def set_headers(self, headers: list[str]) -> None:
        """Set column count and horizontal header labels."""
        self.setColumnCount(len(headers))
        self.setHorizontalHeaderLabels(headers)

    # ── cell setters ─────────────────────────────────────────────────

    def set_money_item(self, row: int, col: int, value: Decimal) -> None:
        """Store *value* in UserRole and display via ``display_money()``.

        The item is right-aligned.
        """
        item = QTableWidgetItem()
        item.setData(Qt.ItemDataRole.DisplayRole, display_money(value))
        item.setData(Qt.ItemDataRole.UserRole, value)
        item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.setItem(row, col, item)

    def set_text_item(self, row: int, col: int, text: str) -> None:
        """Store *text* in a regular table widget item."""
        item = QTableWidgetItem(text)
        self.setItem(row, col, item)

    # ── cell getters ─────────────────────────────────────────────────

    def get_decimal(self, row: int, col: int) -> Decimal | None:
        """Return the Decimal stored in UserRole, or ``None``."""
        item = self.item(row, col)
        if item is None:
            return None
        data = item.data(Qt.ItemDataRole.UserRole)
        if isinstance(data, Decimal):
            return data
        return None
