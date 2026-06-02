"""Tab 4 -- Historical payroll query and manual adjustment."""

from __future__ import annotations

from decimal import Decimal
from datetime import date

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
    QFileDialog,
)

from src.app_state import AppState
from src.controllers.export_manager import ExportManager
from src.models.database import get_connection
from src.models.payroll_model import PayrollModel
from src.utils.money import display_money, to_money
from src.views.dialogs.adjustment_dialog import AdjustmentDialog
from src.views.widgets.decimal_table import DecimalTableWidget

_HEADERS = [
    "算薪流水号",
    "月份",
    "工号",
    "姓名",
    "部门",
    "应发总额",
    "社保扣款",
    "公积金扣款",
    "个税",
    "一次性调整",
    "实发工资",
    "状态",
]

# Column keys matching the payroll query result
_COL_KEYS = [
    "id",
    "month_id",
    "emp_id",
    "emp_name",
    "dept_name",
    "total_gross_pay",
    "five_insurances_deduct",
    "housing_fund_deduct",
    "income_tax",
    "one_time_adjust",
    "net_pay",
    "is_archived",
]

# Columns that contain monetary values (0-based index in _COL_KEYS)
_MONEY_COLS: set[int] = {5, 6, 7, 8, 9, 10}


class TabHistory(QWidget):
    """Tab 4: Query historical payroll records and allow manual adjustments
    for non-archived rows.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._app_state = AppState.instance()
        self._current_month = self._app_state.current_month
        self._query_results: list[dict] = []
        self._build_ui()
        self._connect_signals()

    # ── UI construction ──────────────────────────────────────────────

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)

        # -- filter bar -------------------------------------------------
        filter_layout = QHBoxLayout()

        filter_layout.addWidget(QLabel("开始月份:"))
        self._edit_start = QLineEdit()
        self._edit_start.setPlaceholderText("YYYYMM")
        self._edit_start.setMaximumWidth(90)
        self._edit_start.setText(self._current_month)
        filter_layout.addWidget(self._edit_start)

        filter_layout.addWidget(QLabel("结束月份:"))
        self._edit_end = QLineEdit()
        self._edit_end.setPlaceholderText("YYYYMM")
        self._edit_end.setMaximumWidth(90)
        self._edit_end.setText(self._current_month)
        filter_layout.addWidget(self._edit_end)

        filter_layout.addWidget(QLabel("搜索员工:"))
        self._edit_search = QLineEdit()
        self._edit_search.setPlaceholderText("工号或姓名")
        self._edit_search.setMaximumWidth(140)
        filter_layout.addWidget(self._edit_search)

        filter_layout.addWidget(QLabel("状态:"))
        self._combo_status = QComboBox()
        self._combo_status.addItems(["全部", "已归档", "未归档"])
        filter_layout.addWidget(self._combo_status)

        self._btn_query = QPushButton("开始查询")
        self._btn_query.clicked.connect(self._on_query)
        filter_layout.addWidget(self._btn_query)

        self._btn_export_detail = QPushButton("批量导出明细")
        self._btn_export_detail.clicked.connect(self._on_export_detail)
        filter_layout.addWidget(self._btn_export_detail)

        self._btn_export_bank = QPushButton("生成网银代发")
        self._btn_export_bank.clicked.connect(self._on_export_bank)
        filter_layout.addWidget(self._btn_export_bank)

        self._btn_export_payslip = QPushButton("移动端工资条")
        self._btn_export_payslip.clicked.connect(self._on_export_payslip)
        filter_layout.addWidget(self._btn_export_payslip)

        filter_layout.addStretch()
        root.addLayout(filter_layout)

        # -- results table ----------------------------------------------
        self._table = DecimalTableWidget()
        self._table.set_headers(_HEADERS)
        self._table.setEditTriggers(
            DecimalTableWidget.EditTrigger.NoEditTriggers
        )
        self._table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Interactive
        )
        self._table.cellDoubleClicked.connect(self._on_row_double_clicked)
        root.addWidget(self._table, 1)

    def _connect_signals(self) -> None:
        self._app_state.current_month_changed.connect(self._on_month_changed)
        self._app_state.data_changed.connect(self._on_data_changed)

    # ── month change ──────────────────────────────────────────────────

    def _on_month_changed(self, month: str) -> None:
        self._current_month = month
        # Update filter inputs to the new current month
        if self._edit_start.text() == "" or self._edit_start.text() == self._current_month:
            self._edit_start.setText(month)
        if self._edit_end.text() == "":
            self._edit_end.setText(month)

    def _on_data_changed(self, table: str, _operation: str) -> None:
        if table == "t_payroll_result":
            self._on_query()

    # ── query ─────────────────────────────────────────────────────────

    def _get_conn(self):
        return get_connection(self._app_state.db_path)

    def _on_query(self) -> None:
        start_text = self._edit_start.text().strip()
        end_text = self._edit_end.text().strip()

        start_month = start_text if start_text else self._current_month
        end_month = end_text if end_text else self._current_month

        search_text = self._edit_search.text().strip()

        status_text = self._combo_status.currentText()
        if status_text == "已归档":
            status_filter: int | None = 1
        elif status_text == "未归档":
            status_filter = 0
        else:
            status_filter = None

        conn = self._get_conn()
        try:
            model = PayrollModel(conn)
            self._query_results = model.query(
                start_month, end_month, search_text, status_filter
            )
        finally:
            conn.close()

        self._populate_table(self._query_results)

    def _populate_table(self, results: list[dict]) -> None:
        self._table.clearContents()
        self._table.setRowCount(len(results))
        self._table.set_headers(_HEADERS)

        for row_idx, record in enumerate(results):
            for col_idx, key in enumerate(_COL_KEYS):
                val = record.get(key)
                if col_idx in _MONEY_COLS:
                    self._table.set_money_item(
                        row_idx, col_idx,
                        _d(val) if val is not None else Decimal("0"),
                    )
                elif col_idx == 11:  # is_archived
                    status_text = "已归档" if val == 1 else "未归档"
                    self._table.set_text_item(row_idx, col_idx, status_text)
                else:
                    self._table.set_text_item(
                        row_idx, col_idx,
                        str(val) if val is not None else "",
                    )

    # ── double-click: archive check or adjustment ────────────────────

    def _on_row_double_clicked(self, row: int, _col: int) -> None:
        if row >= len(self._query_results):
            return

        record = self._query_results[row]

        if record.get("is_archived") == 1:
            QMessageBox.warning(
                self,
                "已归档",
                "该月份薪资已确认归档，如需修改请先取消归档状态！",
            )
            return

        # Open adjustment dialog
        dlg = AdjustmentDialog(record, parent=self)
        if dlg.exec() == AdjustmentDialog.DialogCode.Accepted:
            new_net_pay, new_adjust = dlg.get_result()
            payroll_id = record.get("id", "")

            conn = self._get_conn()
            try:
                model = PayrollModel(conn)
                model.update_net_pay(
                    payroll_id,
                    float(new_net_pay),
                    float(new_adjust),
                )
            finally:
                conn.close()

            self._app_state.notify_data_changed("t_payroll_result", "update")
            QMessageBox.information(
                self, "调整成功", "实发金额已成功调整。"
            )
            self._on_query()

    # ── export slots ──────────────────────────────────────────────────

    def _on_export_detail(self) -> None:
        if not self._query_results:
            QMessageBox.warning(self, "提示", "请先查询数据后再导出")
            return
        start = self._edit_start.text().strip()
        end = self._edit_end.text().strip()
        filepath, _ = QFileDialog.getSaveFileName(
            self, "导出薪资明细", f"payroll_{start}_{end}.xlsx", "Excel 文件 (*.xlsx)")
        if not filepath:
            return
        conn = self._get_conn()
        try:
            ExportManager(conn).export_payroll_excel_from_records(
                filepath, self._query_results, f"{start}-{end}_薪资明细")
        except Exception as exc:
            QMessageBox.critical(self, "导出失败", f"导出时出错：{exc}")
            return
        finally:
            conn.close()
        QMessageBox.information(self, "导出成功", f"薪资明细已导出到：{filepath}")

    def _on_export_bank(self) -> None:
        if not self._query_results:
            QMessageBox.warning(self, "提示", "请先查询数据后再导出")
            return
        start = self._edit_start.text().strip()
        end = self._edit_end.text().strip()
        filepath, _ = QFileDialog.getSaveFileName(
            self, "导出银行代发", f"bank_{start}_{end}.txt", "文本文件 (*.txt)")
        if not filepath:
            return
        conn = self._get_conn()
        try:
            ExportManager(conn).export_bank_transfer_from_records(filepath, self._query_results)
        except Exception as exc:
            QMessageBox.critical(self, "导出失败", f"导出时出错：{exc}")
            return
        finally:
            conn.close()
        QMessageBox.information(self, "导出成功", f"银行代发文件已导出到：{filepath}")

    def _on_export_payslip(self) -> None:
        if not self._query_results:
            QMessageBox.warning(self, "提示", "请先查询数据后再导出")
            return
        start = self._edit_start.text().strip()
        end = self._edit_end.text().strip()
        filepath, _ = QFileDialog.getSaveFileName(
            self, "导出电子工资条", f"payslip_{start}_{end}.xlsx", "Excel 文件 (*.xlsx)")
        if not filepath:
            return
        conn = self._get_conn()
        try:
            ExportManager(conn).export_payroll_excel_from_records(
                filepath, self._query_results, f"{start}-{end}_电子工资条")
        except Exception as exc:
            QMessageBox.critical(self, "导出失败", f"导出时出错：{exc}")
            return
        finally:
            conn.close()
        QMessageBox.information(self, "导出成功", f"电子工资条已导出到：{filepath}")


# ── helpers ────────────────────────────────────────────────────────

def _d(val) -> Decimal:
    """Safely coerce a value to Decimal."""
    if isinstance(val, Decimal):
        return val
    if val is None:
        return Decimal("0")
    return Decimal(str(val))
