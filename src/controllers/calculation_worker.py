"""Background worker thread for batch payroll calculation.

CalculationWorker runs PayrollEngine.calculate_all on a separate
QThread so the GUI stays responsive during lengthy batch runs.
"""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import QThread, Signal

from src.controllers.payroll_engine import PayrollEngine


class CalculationWorker(QThread):
    """Run payroll calculation in a background thread.

    Signals
    -------
    progress(current: int, total: int)
        Emitted after each employee is processed.
    finished(results: list[dict], success: bool)
        Emitted when the batch completes (or fails).
    error(message: str)
        Emitted on an unhandled exception.
    """

    progress = Signal(int, int)
    finished = Signal(list, bool)
    error = Signal(str)

    def __init__(
        self,
        month_id: str,
        policy: dict[str, Any],
        employees: list[dict[str, Any]],
        attendances: dict[str, dict[str, Any]],
        performances: dict[str, dict[str, Any]],
    ) -> None:
        super().__init__()
        self._month_id = month_id
        self._policy = policy
        self._employees = employees
        self._attendances = attendances
        self._performances = performances

    def run(self) -> None:
        """Execute the batch calculation (called automatically by QThread)."""
        try:
            engine = PayrollEngine()
            results = engine.calculate_all(
                month_id=self._month_id,
                policy=self._policy,
                employees=self._employees,
                attendances_dict=self._attendances,
                performances_dict=self._performances,
                progress_callback=self._on_progress,
            )
            self.finished.emit(results, True)
        except Exception as exc:
            self.error.emit(str(exc))
            self.finished.emit([], False)

    # ── internal callback ──────────────────────────────────────────

    def _on_progress(self, current: int, total: int) -> None:
        """Relay the engine's progress callback to the Qt signal."""
        self.progress.emit(current, total)
