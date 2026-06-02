"""Month selector combo box widget.

Provides a labelled QComboBox that lists months from (current_year - 1)
through (current_year + 1), defaulting to the current month.  Selection
changes emit ``month_changed(str)`` with a YYYYMM string payload.
"""

from __future__ import annotations

from datetime import date

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QWidget


class MonthComboBox(QWidget):
    """A labelled combo box for selecting a payroll month.

    Display format is ``YYYY年MM月`` (e.g. ``2026年05月``);
    the underlying data is ``YYYYMM`` (e.g. ``202605``).
    """

    month_changed = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._setup_ui()
        self._populate_months()

    # ── UI setup ────────────────────────────────────────────────────

    def _setup_ui(self) -> None:
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        label = QLabel("当前月份:")
        self._combo = QComboBox()

        layout.addWidget(label)
        layout.addWidget(self._combo)
        layout.addStretch()

    # ── population ──────────────────────────────────────────────────

    def _populate_months(self) -> None:
        today = date.today()
        current_year = today.year
        current_month = today.month

        target_index = 0

        for year in range(current_year - 1, 2100):
            for month in range(1, 13):
                display = f"{year}年{month:02d}月"
                data = f"{year}{month:02d}"
                self._combo.addItem(display, data)
                if year == current_year and month == current_month:
                    target_index = self._combo.count() - 1

        self._combo.setCurrentIndex(target_index)
        self._combo.currentIndexChanged.connect(self._on_selection_changed)

    # ── slots / properties ──────────────────────────────────────────

    def _on_selection_changed(self, _index: int) -> None:
        self.month_changed.emit(self._combo.currentData())

    @property
    def current_month(self) -> str:
        """The YYYYMM string of the currently selected month."""
        return self._combo.currentData()
