"""Global application state management.

Provides a singleton QObject that holds shared state (current month, db path)
and emits signals when state changes so that views can react accordingly.
"""

from __future__ import annotations

from datetime import date

from PySide6.QtCore import QObject, Signal

from src.models.database import get_db_path


class AppState(QObject):
    """Singleton application state holder.

    Emits signals so that views and controllers can stay in sync without
    tight coupling:

    - ``current_month_changed(str)`` -- emitted when the active payroll month
      is switched (payload is the new YYYYMM string).
    - ``data_changed(str, str)`` -- emitted after any CRUD operation on a
      model; payload is (table_name, operation), e.g.
      ``("t_employee", "insert")``.
    """

    current_month_changed = Signal(str)
    data_changed = Signal(str, str)

    _instance: AppState | None = None

    def __init__(self, parent: QObject | None = None) -> None:
        """Private constructor -- use ``AppState.instance()`` instead."""
        super().__init__(parent)
        self._current_month: str = date.today().strftime("%Y%m")
        self._db_path: str = get_db_path()

    @classmethod
    def instance(cls) -> AppState:
        """Return the singleton ``AppState``, creating it on first access."""
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    # ── properties ──────────────────────────────────────────────────

    @property
    def current_month(self) -> str:
        """The active payroll month as a YYYYMM string."""
        return self._current_month

    @current_month.setter
    def current_month(self, value: str) -> None:
        if value != self._current_month:
            self._current_month = value
            self.current_month_changed.emit(value)

    @property
    def db_path(self) -> str:
        """Path to the SQLite database file currently in use."""
        return self._db_path

    @db_path.setter
    def db_path(self, value: str) -> None:
        self._db_path = value

    # ── helpers ─────────────────────────────────────────────────────

    def notify_data_changed(self, table: str, operation: str) -> None:
        """Emit ``data_changed`` so that views can refresh their data.

        Parameters
        ----------
        table : str
            The logical table name, e.g. ``"t_employee"``.
        operation : str
            One of ``"insert"``, ``"update"``, ``"delete"``, ``"batch"``.
        """
        self.data_changed.emit(table, operation)
