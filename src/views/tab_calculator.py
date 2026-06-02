"""Tab 3 -- One-click batch payroll calculation."""

from __future__ import annotations

from decimal import Decimal

from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QHBoxLayout,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from src.app_state import AppState
from src.controllers.calculation_worker import CalculationWorker
from src.models.attendance_model import AttendanceModel
from src.models.database import get_connection
from src.models.employee_model import EmployeeModel
from src.models.payroll_model import PayrollModel
from src.models.performance_model import PerformanceModel
from src.models.policy_model import PolicyModel
from src.views.widgets.decimal_table import DecimalTableWidget
from src.views.widgets.progress_dialog import ProgressDialog

RESULT_HEADERS = [
    "工号", "姓名", "应发基本工资", "绩效工资", "加班费",
    "应发总额", "社保扣款", "公积金扣款", "个税",
    "一次性调整", "手动增减", "备注", "实发工资", "缺失原因",
]

# Button stylesheet constants
_STYLE_RED = (
    "background-color: #e74c3c; color: white; font-size: 16px; "
    "padding: 16px 40px; font-weight: bold; border: none; border-radius: 4px; "
    "outline: none;"
)
_STYLE_GREEN = (
    "background-color: #27ae60; color: white; font-size: 16px; "
    "padding: 16px 40px; font-weight: bold; border: none; border-radius: 4px; "
    "outline: none;"
)


class TabCalculator(QWidget):
    """Tab 3: Batch payroll calculation with progress dialog.

    Calculates payroll for all active employees in the current month,
    displays results in a DecimalTableWidget, and allows archiving the
    results once verified.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._app_state = AppState.instance()
        self._worker: CalculationWorker | None = None
        self._results: list[dict] = []
        self._emp_name_map: dict[str, str] = {}
        self._emp_data: dict[str, dict] = {}
        self._attendances: dict[str, dict] = {}
        self._performances: dict[str, dict] = {}
        self._setup_ui()
        self._connect_signals()

    # ── UI construction ───────────────────────────────────────────────

    def _setup_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setSpacing(16)

        # -- calculate button (center, prominent) ----------------------
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        self._btn_calculate = QPushButton("开始自动试算薪资")
        self._btn_calculate.setStyleSheet(_STYLE_RED)
        self._btn_calculate.setMinimumHeight(48)
        self._btn_calculate.setMinimumWidth(300)
        self._btn_calculate.clicked.connect(self._on_calculate)
        btn_layout.addWidget(self._btn_calculate)
        btn_layout.addStretch()
        root.addLayout(btn_layout)

        # -- results table (initially hidden) --------------------------
        self._table = DecimalTableWidget()
        self._table.set_headers(RESULT_HEADERS)
        self._table.setVisible(False)
        root.addWidget(self._table, 1)

        # -- action buttons (bottom-right, initially hidden) -----------
        action_layout = QHBoxLayout()
        action_layout.addStretch()
        self._btn_clear = QPushButton("清除当前计算结果")
        self._btn_clear.clicked.connect(self._on_clear_results)
        self._btn_clear.setVisible(False)
        action_layout.addWidget(self._btn_clear)
        self._btn_archive = QPushButton("确认无误，归档锁定本月薪资")
        self._btn_archive.clicked.connect(self._on_archive)
        self._btn_archive.setVisible(False)
        action_layout.addWidget(self._btn_archive)
        root.addLayout(action_layout)

    def _connect_signals(self) -> None:
        self._app_state.current_month_changed.connect(
            self._on_month_changed
        )
        self._app_state.data_changed.connect(
            self._on_data_changed
        )

    # ── month change ──────────────────────────────────────────────────

    def _on_month_changed(self, month: str) -> None:
        """Update button label when the global month changes."""
        display = f"{month[:4]}年{month[4:]}月"
        self._btn_calculate.setText(f"开始自动试算 {display} 薪资")

    # ── data changed (cross-tab sync) ─────────────────────────────────

    def _on_data_changed(self, table: str, operation: str) -> None:
        """Auto-reset Tab 3 when attendance or performance data changes
        in Tab 2 (clear / re-import), so stale results are discarded."""
        if table in ("t_attendance", "t_performance"):
            if self._table.isVisible():
                self._reset_view()

    # ── calculation flow ──────────────────────────────────────────────

    def _on_calculate(self) -> None:
        """Start the batch payroll calculation in a background thread."""
        # Revert button to red while calculating
        self._set_button_style_default()

        month_id = self._app_state.current_month

        conn = get_connection()
        try:
            # 1. Gather data
            emp_model = EmployeeModel(conn)
            employees = emp_model.get_all_active()
            if not employees:
                QMessageBox.warning(self, "提示", "没有在职员工，无法计算")
                return

            att_model = AttendanceModel(conn)
            att_rows = att_model.get_by_month(month_id)
            attendances: dict[str, dict] = {
                row["emp_id"]: row for row in att_rows
            }

            perf_model = PerformanceModel(conn)
            perf_rows = perf_model.get_by_month(month_id)
            performances: dict[str, dict] = {
                row["emp_id"]: row for row in perf_rows
            }

            policy_model = PolicyModel(conn)
            policy = policy_model.get()
            if not policy:
                QMessageBox.warning(
                    self, "提示", "未找到策略配置，请先在 Tab 2 中配置社保比例"
                )
                return
        finally:
            conn.close()

        # 2. Build lookup maps (stored for _populate_table highlighting)
        self._emp_name_map = {
            emp["emp_id"]: emp.get("emp_name", emp["emp_id"])
            for emp in employees
        }
        self._emp_data = {
            emp["emp_id"]: emp for emp in employees
        }
        self._attendances = attendances
        self._performances = performances

        # 3. Create and start worker thread
        self._worker = CalculationWorker(
            month_id=month_id,
            policy=policy,
            employees=employees,
            attendances=attendances,
            performances=performances,
        )

        total = len(employees)
        dialog = ProgressDialog(total, self)

        self._worker.progress.connect(dialog.update_progress)

        def on_finished(results: list[dict], success: bool) -> None:
            dialog.hide()
            dialog.deleteLater()

            if not success:
                QMessageBox.critical(self, "错误", "薪资计算过程出错，请检查数据")
                return

            self._results = results
            self._populate_table(results)
            self._save_results(results)
            self._btn_archive.setVisible(True)
            self._btn_clear.setVisible(True)
            self._set_button_style_success()

        def on_error(message: str) -> None:
            dialog.hide()
            dialog.deleteLater()
            QMessageBox.critical(self, "计算错误", f"薪资计算失败:\n{message}")

        self._worker.finished.connect(on_finished)
        self._worker.error.connect(on_error)
        self._worker.start()

    # ── table population ──────────────────────────────────────────────

    def _populate_table(self, results: list[dict]) -> None:
        self._table.setRowCount(0)
        self._table.setRowCount(len(results))
        self._table.set_headers(RESULT_HEADERS)

        for row_idx, record in enumerate(results):
            emp_id = record["emp_id"]
            emp_name = self._emp_name_map.get(emp_id, emp_id)

            # -- determine missing data ---------------------------------
            missing_reasons = []
            emp_data = self._emp_data.get(emp_id, {})

            if emp_id not in self._attendances:
                missing_reasons.append("缺考勤数据")
            if emp_id not in self._performances:
                missing_reasons.append("缺绩效数据")
            if not emp_data.get("base_salary"):
                missing_reasons.append("缺基本工资")
            if not emp_data.get("perf_base"):
                missing_reasons.append("缺绩效基数")

            reason = "；".join(missing_reasons) if missing_reasons else ""

            # -- populate columns 0–12 ----------------------------------
            self._table.set_text_item(row_idx, 0, emp_id)
            self._table.set_text_item(row_idx, 1, emp_name)
            self._table.set_money_item(row_idx, 2, _d(record, "gross_base_pay"))
            self._table.set_money_item(row_idx, 3, _d(record, "gross_perf_pay"))
            self._table.set_money_item(row_idx, 4, _d(record, "gross_ot_pay"))
            self._table.set_money_item(row_idx, 5, _d(record, "total_gross_pay"))
            self._table.set_money_item(row_idx, 6, _d(record, "five_insurances_deduct"))
            self._table.set_money_item(row_idx, 7, _d(record, "housing_fund_deduct"))
            self._table.set_money_item(row_idx, 8, _d(record, "income_tax"))
            self._table.set_money_item(row_idx, 9, _d(record, "one_time_adjust"))
            self._table.set_money_item(row_idx, 10, _d(record, "manual_adjust"))
            self._table.set_text_item(row_idx, 11, str(record.get("manual_reason", "")))
            self._table.set_money_item(row_idx, 12, _d(record, "net_pay"))

            # -- missing reason column (13) ------------------------------
            self._table.set_text_item(row_idx, 13, reason)

            # -- highlight row if data missing ---------------------------
            if missing_reasons:
                for col in range(len(RESULT_HEADERS)):
                    item = self._table.item(row_idx, col)
                    if item:
                        item.setBackground(QColor(255, 255, 0, 100))

        self._table.setVisible(True)

    def _save_results(self, results: list[dict]) -> None:
        conn = get_connection()
        try:
            model = PayrollModel(conn)
            month_id = self._app_state.current_month
            model.delete_by_month(month_id)
            model.batch_insert(results)
            self._app_state.notify_data_changed("t_payroll_result", "batch")
        finally:
            conn.close()

    # ── clear results ────────────────────────────────────────────────

    def _on_clear_results(self) -> None:
        """Handle the "清除当前计算结果" button click."""
        reply = QMessageBox.question(
            self,
            "确认清除",
            "确定要清除当前计算结果吗？\n\n此操作将删除本月的所有计算结果。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        # Remove from database
        conn = get_connection()
        try:
            model = PayrollModel(conn)
            month_id = self._app_state.current_month
            model.delete_by_month(month_id)
        finally:
            conn.close()

        self._reset_view()

    # ── archive ───────────────────────────────────────────────────────

    def _on_archive(self) -> None:
        reply = QMessageBox.question(
            self,
            "确认归档",
            "归档后本月薪资数据将不可再修改。\n\n确定要归档吗？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        month_id = self._app_state.current_month
        conn = get_connection()
        try:
            # Backup database before archiving
            from src.models.database import backup_database
            backup_path = backup_database()
            model = PayrollModel(conn)
            model.archive_month(month_id)
            self._app_state.notify_data_changed("t_payroll_result", "update")
            QMessageBox.information(
                self, "成功",
                f"{month_id} 月薪资已归档锁定\n\n"
                f"数据库已备份到:\n{backup_path}"
            )
            self._btn_archive.setVisible(False)
            self._btn_clear.setVisible(False)
        finally:
            conn.close()

    # ── button style helpers ──────────────────────────────────────────

    def _set_button_style_default(self) -> None:
        """Revert the calculate button to the default red style."""
        month = self._app_state.current_month
        display = f"{month[:4]}年{month[4:]}月"
        self._btn_calculate.setText(f"开始自动试算 {display} 薪资")
        self._btn_calculate.setStyleSheet(_STYLE_RED)

    def _set_button_style_success(self) -> None:
        """Set the calculate button to the success green style."""
        self._btn_calculate.setText("再次试算刷新")
        self._btn_calculate.setStyleSheet(_STYLE_GREEN)

    # ── internal helpers ──────────────────────────────────────────────

    def _reset_view(self) -> None:
        """Hide results and action buttons, clear state, reset button."""
        self._table.setRowCount(0)
        self._table.setVisible(False)
        self._btn_archive.setVisible(False)
        self._btn_clear.setVisible(False)
        self._results = []
        self._set_button_style_default()


# ── helper ────────────────────────────────────────────────────────────

def _d(record: dict, key: str) -> Decimal:
    """Safely extract a Decimal from a result record, defaulting to 0."""
    val = record.get(key, Decimal("0"))
    if isinstance(val, Decimal):
        return val
    return Decimal(str(val)) if val else Decimal("0")
