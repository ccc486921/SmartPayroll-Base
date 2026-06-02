"""Tab 2 -- Monthly data import (attendance / performance) and policy config."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from openpyxl import Workbook, load_workbook

from src.app_state import AppState
from src.models.attendance_model import AttendanceModel
from src.models.database import get_connection
from src.models.employee_model import EmployeeModel
from src.models.performance_model import PerformanceModel
from src.models.policy_model import PolicyModel
from src.views.dialogs.import_error_dialog import ImportErrorDialog

# ── Excel header definitions ──────────────────────────────────────────
ATTENDANCE_HEADERS = [
    "工号", "姓名", "当月应出勤天数", "实际出勤天数",
    "病假天数", "事假天数", "旷工天数", "加班小时数",
]

PERFORMANCE_HEADERS = [
    "工号", "姓名", "绩效得分", "一次性特殊奖金", "一次性特殊扣款",
]

# ── Preview table column headers ──────────────────────────────────────
ATTENDANCE_TABLE_HEADERS = [
    "月份", "工号", "姓名", "应出勤天数", "实际出勤",
    "病假", "事假", "旷工", "加班小时",
]

PERFORMANCE_TABLE_HEADERS = [
    "月份", "工号", "姓名", "绩效得分", "一次性奖金", "一次性扣款",
]


# ── Helper: populate a QComboBox with YYYY年MM月 items ─────────────────
def _populate_month_combo(combo: QComboBox) -> None:
    """Fill *combo* with month entries from (this_year - 1) through 2099,
    selecting the current month by default.  Data is YYYYMM strings."""
    today = date.today()
    current_year = today.year

    target_index = 0
    for year in range(current_year - 1, 2100):
        for month in range(1, 13):
            display = f"{year}年{month:02d}月"
            data = f"{year}{month:02d}"
            combo.addItem(display, data)
            if year == today.year and month == today.month:
                target_index = combo.count() - 1
    combo.setCurrentIndex(target_index)


def _months_in_range(from_month: str, to_month: str) -> list[str]:
    """Return all YYYYMM strings between *from_month* and *to_month* inclusive."""
    result: list[str] = []
    y1, m1 = int(from_month[:4]), int(from_month[4:])
    y2, m2 = int(to_month[:4]), int(to_month[4:])
    yr, mo = y1, m1
    while (yr, mo) <= (y2, m2):
        result.append(f"{yr}{mo:02d}")
        mo += 1
        if mo > 12:
            mo = 1
            yr += 1
    return result


# ── Original _populate_month_combo kept above (with extended range) ────
# The function below is the old version — replaced by the one above.
    """Fill *combo* with month entries from (this_year - 1) through (this_year + 1),
    selecting the current month by default.  Data is YYYYMM strings."""
class TabMonthlyData(QWidget):
    """Tab 2: Import monthly attendance / performance data and configure
    social-insurance / housing-fund policy rates.

    Emits ``data_changed`` whenever attendance or performance data is
    successfully imported so that other views can refresh themselves.
    """

    data_changed = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._app_state = AppState.instance()
        self._setup_ui()
        # Refresh preview tables whenever the global payroll month changes.
        self._app_state.current_month_changed.connect(self._on_global_month_changed)

    # ── Global month change handler ────────────────────────────────────

    def _on_global_month_changed(self, new_month: str) -> None:
        """Refresh both preview tables when the global month selector changes.
        Also snap the 'from' combos to the new month."""
        idx = self._att_from_combo.findData(new_month)
        if idx >= 0:
            self._att_from_combo.setCurrentIndex(idx)
        idx = self._perf_from_combo.findData(new_month)
        if idx >= 0:
            self._perf_from_combo.setCurrentIndex(idx)
        self._refresh_attendance_table()
        self._refresh_performance_table()

    # ── UI construction ───────────────────────────────────────────────

    def _setup_ui(self) -> None:
        root = QHBoxLayout(self)

        # -- left panel: data import --
        left = QVBoxLayout()
        left.addWidget(self._build_attendance_group())
        left.addWidget(self._build_performance_group())
        left.addStretch()

        # -- right panel: policy config --
        right = QVBoxLayout()
        right.addWidget(self._build_policy_group())
        right.addStretch()

        root.addLayout(left, 2)
        root.addLayout(right, 1)

    # ── Attendance group ──────────────────────────────────────────────

    def _build_attendance_group(self) -> QGroupBox:
        group = QGroupBox("考勤数据导入")
        layout = QVBoxLayout(group)

        # -- action buttons --
        btn_download = QPushButton("下载考勤模板")
        btn_download.clicked.connect(self._on_download_attendance_template)
        layout.addWidget(btn_download)

        btn_import = QPushButton("导入当月考勤Excel")
        btn_import.clicked.connect(self._on_import_attendance)
        layout.addWidget(btn_import)

        # -- preview table --
        self._attendance_table = QTableWidget(0, len(ATTENDANCE_TABLE_HEADERS))
        self._attendance_table.setHorizontalHeaderLabels(ATTENDANCE_TABLE_HEADERS)
        self._attendance_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._attendance_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._attendance_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Interactive,
        )
        self._attendance_table.verticalHeader().setVisible(False)
        layout.addWidget(self._attendance_table)

        # -- query row: month range + query + delete --
        query_row = QHBoxLayout()
        query_row.addWidget(QLabel("查询月份:"))
        self._att_from_combo = QComboBox()
        _populate_month_combo(self._att_from_combo)
        query_row.addWidget(self._att_from_combo)
        query_row.addWidget(QLabel("至"))
        self._att_to_combo = QComboBox()
        _populate_month_combo(self._att_to_combo)
        # Default "to" to current month (already set by _populate_month_combo)
        query_row.addWidget(self._att_to_combo)

        btn_query_att = QPushButton("查询")
        btn_query_att.clicked.connect(self._refresh_attendance_table)
        query_row.addWidget(btn_query_att)

        self._btn_delete_att = QPushButton("删除这些记录")
        self._btn_delete_att.setStyleSheet(
            "QPushButton { background-color: #e74c3c; color: white; border: none; "
            "padding: 6px 12px; border-radius: 3px; font-weight: bold; }"
            "QPushButton:hover { background-color: #c0392b; }"
        )
        self._btn_delete_att.clicked.connect(self._on_delete_attendance)
        query_row.addWidget(self._btn_delete_att)
        query_row.addStretch()
        layout.addLayout(query_row)

        # -- initial load --
        self._refresh_attendance_table()

        return group

    def _refresh_attendance_table(self) -> None:
        """Query attendance records for the selected month range and fill the table."""
        from_month = self._att_from_combo.currentData()
        to_month = self._att_to_combo.currentData()

        conn = get_connection()
        try:
            # Get all months in range that actually have data
            existing = conn.execute(
                "SELECT DISTINCT month_id FROM t_attendance "
                "WHERE month_id BETWEEN ? AND ? ORDER BY month_id",
                (from_month, to_month),
            ).fetchall()
            existing_months = {r["month_id"] for r in existing}

            # Collect missing months for notification
            all_months = _months_in_range(from_month, to_month)
            missing = [m for m in all_months if m not in existing_months]

            if missing:
                missing_str = "、".join(
                    f"{m[:4]}年{m[4:]}月" for m in missing
                )
                QMessageBox.information(
                    self, "查询结果",
                    f"{missing_str} 无考勤记录",
                )

            rows = conn.execute(
                "SELECT a.month_id, a.emp_id, e.emp_name, a.std_days, a.act_days, "
                "a.sick_leave, a.compassionate_leave, a.absent_days, a.ot_hours "
                "FROM t_attendance a "
                "JOIN t_employee e ON a.emp_id = e.emp_id "
                "WHERE a.month_id BETWEEN ? AND ? "
                "ORDER BY a.month_id, a.emp_id",
                (from_month, to_month),
            ).fetchall()
        finally:
            conn.close()

        self._attendance_table.setRowCount(0)
        for row in rows:
            row_idx = self._attendance_table.rowCount()
            self._attendance_table.insertRow(row_idx)
            for col, value in enumerate(row):
                if col == 0 and value:
                    display = f"{str(value)[:4]}年{str(value)[4:]}月"
                else:
                    display = str(value) if value is not None else ""
                item = QTableWidgetItem(display)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self._attendance_table.setItem(row_idx, col, item)

    def _on_delete_attendance(self) -> None:
        """Delete attendance records in the selected month range."""
        from_month = self._att_from_combo.currentData()
        to_month = self._att_to_combo.currentData()
        from_display = self._att_from_combo.currentText()
        to_display = self._att_to_combo.currentText()

        reply = QMessageBox.warning(
            self,
            "⚠ 确认删除",
            f"确定要删除 {from_display} 至 {to_display} 的全部考勤记录吗？\n\n"
            f"此操作不可恢复！",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        conn = get_connection()
        try:
            conn.execute(
                "DELETE FROM t_attendance WHERE month_id BETWEEN ? AND ?",
                (from_month, to_month),
            )
            conn.commit()
        finally:
            conn.close()

        self._app_state.notify_data_changed("t_attendance", "batch")
        self.data_changed.emit()
        self._refresh_attendance_table()
        QMessageBox.information(
            self, "成功",
            f"已删除 {from_display} 至 {to_display} 的考勤记录"
        )

    def _on_download_attendance_template(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self,
            "保存考勤模板",
            "attendance_template.xlsx",
            "Excel文件 (*.xlsx)",
        )
        if not path:
            return

        wb = Workbook()
        ws = wb.active
        ws.append(ATTENDANCE_HEADERS)
        wb.save(path)
        QMessageBox.information(self, "成功", f"模板已保存到:\n{path}")

    def _on_import_attendance(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "导入当月考勤Excel",
            "",
            "Excel文件 (*.xlsx)",
        )
        if not path:
            return

        month_id = self._app_state.current_month
        conn = get_connection()
        try:
            emp_model = EmployeeModel(conn)
            active_ids = emp_model.get_active_emp_ids()

            wb = load_workbook(path, read_only=True)
            ws = wb.active
            rows = list(ws.iter_rows(min_row=2, values_only=True))

            errors: list[str] = []
            records: list[dict] = []

            for i, row in enumerate(rows, start=2):
                if not row or not row[0]:
                    continue

                emp_id = str(row[0]).strip()
                if emp_id not in active_ids:
                    errors.append(
                        f"第{i}行: 工号 '{emp_id}' 不存在或非在职状态"
                    )
                    continue

                records.append({
                    "month_id": month_id,
                    "emp_id": emp_id,
                    "std_days": Decimal(str(row[2] if row[2] is not None else "21.75")),
                    "act_days": Decimal(str(row[3] if row[3] is not None else 0)),
                    "sick_leave": Decimal(str(row[4] if row[4] is not None else 0)),
                    "compassionate_leave": Decimal(str(row[5] if row[5] is not None else 0)),
                    "absent_days": Decimal(str(row[6] if row[6] is not None else 0)),
                    "ot_hours": Decimal(str(row[7] if row[7] is not None else 0)),
                })

            wb.close()

            if errors:
                ImportErrorDialog(errors, self).exec()

            if records:
                att_model = AttendanceModel(conn)
                att_model.delete_by_month(month_id)
                att_model.batch_insert(records)
                self._app_state.notify_data_changed("t_attendance", "batch")
                self.data_changed.emit()
                # Refresh the preview table after import.
                self._refresh_attendance_table()
                QMessageBox.information(
                    self, "成功", f"成功导入 {len(records)} 条考勤记录"
                )
            elif not errors:
                QMessageBox.warning(self, "提示", "Excel 中没有有效数据")
        finally:
            conn.close()

    # ── Performance group ─────────────────────────────────────────────

    def _build_performance_group(self) -> QGroupBox:
        group = QGroupBox("绩效数据导入")
        layout = QVBoxLayout(group)

        # -- action buttons --
        btn_download = QPushButton("下载绩效模板")
        btn_download.clicked.connect(self._on_download_performance_template)
        layout.addWidget(btn_download)

        btn_import = QPushButton("导入当月绩效Excel")
        btn_import.clicked.connect(self._on_import_performance)
        layout.addWidget(btn_import)

        # -- preview table --
        self._performance_table = QTableWidget(0, len(PERFORMANCE_TABLE_HEADERS))
        self._performance_table.setHorizontalHeaderLabels(PERFORMANCE_TABLE_HEADERS)
        self._performance_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._performance_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._performance_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Interactive,
        )
        self._performance_table.verticalHeader().setVisible(False)
        layout.addWidget(self._performance_table)

        # -- query row: month range + query + delete --
        query_row = QHBoxLayout()
        query_row.addWidget(QLabel("查询月份:"))
        self._perf_from_combo = QComboBox()
        _populate_month_combo(self._perf_from_combo)
        query_row.addWidget(self._perf_from_combo)
        query_row.addWidget(QLabel("至"))
        self._perf_to_combo = QComboBox()
        _populate_month_combo(self._perf_to_combo)
        query_row.addWidget(self._perf_to_combo)

        btn_query_perf = QPushButton("查询")
        btn_query_perf.clicked.connect(self._refresh_performance_table)
        query_row.addWidget(btn_query_perf)

        self._btn_delete_perf = QPushButton("删除这些记录")
        self._btn_delete_perf.setStyleSheet(
            "QPushButton { background-color: #e74c3c; color: white; border: none; "
            "padding: 6px 12px; border-radius: 3px; font-weight: bold; }"
            "QPushButton:hover { background-color: #c0392b; }"
        )
        self._btn_delete_perf.clicked.connect(self._on_delete_performance)
        query_row.addWidget(self._btn_delete_perf)
        query_row.addStretch()
        layout.addLayout(query_row)

        # -- initial load --
        self._refresh_performance_table()

        return group

    def _refresh_performance_table(self) -> None:
        """Query performance records for the selected month range and fill the table."""
        from_month = self._perf_from_combo.currentData()
        to_month = self._perf_to_combo.currentData()

        conn = get_connection()
        try:
            existing = conn.execute(
                "SELECT DISTINCT month_id FROM t_performance "
                "WHERE month_id BETWEEN ? AND ? ORDER BY month_id",
                (from_month, to_month),
            ).fetchall()
            existing_months = {r["month_id"] for r in existing}

            all_months = _months_in_range(from_month, to_month)
            missing = [m for m in all_months if m not in existing_months]

            if missing:
                missing_str = "、".join(
                    f"{m[:4]}年{m[4:]}月" for m in missing
                )
                QMessageBox.information(
                    self, "查询结果",
                    f"{missing_str} 无绩效记录",
                )

            rows = conn.execute(
                "SELECT p.month_id, p.emp_id, e.emp_name, p.perf_score, "
                "p.one_time_bonus, p.one_time_deduction "
                "FROM t_performance p "
                "JOIN t_employee e ON p.emp_id = e.emp_id "
                "WHERE p.month_id BETWEEN ? AND ? "
                "ORDER BY p.month_id, p.emp_id",
                (from_month, to_month),
            ).fetchall()
        finally:
            conn.close()

        self._performance_table.setRowCount(0)
        for row in rows:
            row_idx = self._performance_table.rowCount()
            self._performance_table.insertRow(row_idx)
            for col, value in enumerate(row):
                if col == 0 and value:
                    display = f"{str(value)[:4]}年{str(value)[4:]}月"
                else:
                    display = str(value) if value is not None else ""
                item = QTableWidgetItem(display)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self._performance_table.setItem(row_idx, col, item)

    def _on_delete_performance(self) -> None:
        """Delete performance records in the selected month range."""
        from_month = self._perf_from_combo.currentData()
        to_month = self._perf_to_combo.currentData()
        from_display = self._perf_from_combo.currentText()
        to_display = self._perf_to_combo.currentText()

        reply = QMessageBox.warning(
            self,
            "⚠ 确认删除",
            f"确定要删除 {from_display} 至 {to_display} 的全部绩效记录吗？\n\n"
            f"此操作不可恢复！",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        conn = get_connection()
        try:
            conn.execute(
                "DELETE FROM t_performance WHERE month_id BETWEEN ? AND ?",
                (from_month, to_month),
            )
            conn.commit()
        finally:
            conn.close()

        self._app_state.notify_data_changed("t_performance", "batch")
        self.data_changed.emit()
        self._refresh_performance_table()
        QMessageBox.information(
            self, "成功",
            f"已删除 {from_display} 至 {to_display} 的绩效记录"
        )

    def _on_download_performance_template(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self,
            "保存绩效模板",
            "performance_template.xlsx",
            "Excel文件 (*.xlsx)",
        )
        if not path:
            return

        wb = Workbook()
        ws = wb.active
        ws.append(PERFORMANCE_HEADERS)
        wb.save(path)
        QMessageBox.information(self, "成功", f"模板已保存到:\n{path}")

    def _on_import_performance(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "导入当月绩效Excel",
            "",
            "Excel文件 (*.xlsx)",
        )
        if not path:
            return

        month_id = self._app_state.current_month
        conn = get_connection()
        try:
            emp_model = EmployeeModel(conn)
            active_ids = emp_model.get_active_emp_ids()

            wb = load_workbook(path, read_only=True)
            ws = wb.active
            rows = list(ws.iter_rows(min_row=2, values_only=True))

            errors: list[str] = []
            records: list[dict] = []

            for i, row in enumerate(rows, start=2):
                if not row or not row[0]:
                    continue

                emp_id = str(row[0]).strip()

                if emp_id not in active_ids:
                    errors.append(
                        f"第{i}行: 工号 '{emp_id}' 不存在或非在职状态"
                    )
                    continue

                perf_score = row[2] if row[2] is not None else 100
                try:
                    perf_score_val = float(perf_score)
                except (ValueError, TypeError):
                    errors.append(
                        f"第{i}行: 绩效得分 '{perf_score}' 不是有效数字"
                    )
                    continue

                if perf_score_val < 0:
                    errors.append(
                        f"第{i}行: 绩效得分 {perf_score_val} 不能为负数"
                    )
                    continue

                records.append({
                    "month_id": month_id,
                    "emp_id": emp_id,
                    "perf_score": Decimal(str(perf_score_val)),
                    "one_time_bonus": Decimal(str(row[3] if row[3] is not None else 0)),
                    "one_time_deduction": Decimal(str(row[4] if row[4] is not None else 0)),
                })

            wb.close()

            if errors:
                ImportErrorDialog(errors, self).exec()

            if records:
                perf_model = PerformanceModel(conn)
                perf_model.delete_by_month(month_id)
                perf_model.batch_insert(records)
                self._app_state.notify_data_changed("t_performance", "batch")
                self.data_changed.emit()
                # Refresh the preview table after import.
                self._refresh_performance_table()
                QMessageBox.information(
                    self, "成功", f"成功导入 {len(records)} 条绩效记录"
                )
            elif not errors:
                QMessageBox.warning(self, "提示", "Excel 中没有有效数据")
        finally:
            conn.close()

    # ── Policy config group ───────────────────────────────────────────

    def _build_policy_group(self) -> QGroupBox:
        group = QGroupBox("社保公积金比例配置")
        layout = QVBoxLayout(group)

        form = QFormLayout()

        self._spin_pension = QDoubleSpinBox()
        self._spin_pension.setRange(0.00, 0.20)
        self._spin_pension.setSingleStep(0.001)
        self._spin_pension.setDecimals(3)
        self._spin_pension.setValue(0.08)
        form.addRow("个人养老保险比例:", self._spin_pension)

        self._spin_medical = QDoubleSpinBox()
        self._spin_medical.setRange(0.00, 0.20)
        self._spin_medical.setSingleStep(0.001)
        self._spin_medical.setDecimals(3)
        self._spin_medical.setValue(0.02)
        form.addRow("个人医疗保险比例:", self._spin_medical)

        self._spin_unemployment = QDoubleSpinBox()
        self._spin_unemployment.setRange(0.00, 0.20)
        self._spin_unemployment.setSingleStep(0.001)
        self._spin_unemployment.setDecimals(3)
        self._spin_unemployment.setValue(0.005)
        form.addRow("个人失业保险比例:", self._spin_unemployment)

        self._spin_housing = QDoubleSpinBox()
        self._spin_housing.setRange(0.00, 0.20)
        self._spin_housing.setSingleStep(0.001)
        self._spin_housing.setDecimals(3)
        self._spin_housing.setValue(0.07)
        form.addRow("个人公积金比例:", self._spin_housing)

        self._spin_tax_threshold = QSpinBox()
        self._spin_tax_threshold.setRange(0, 99999)
        self._spin_tax_threshold.setSingleStep(100)
        self._spin_tax_threshold.setValue(5000)
        form.addRow("个税起征点:", self._spin_tax_threshold)

        layout.addLayout(form)

        btn_load = QPushButton("加载当前比例")
        btn_load.clicked.connect(self._on_load_policy)
        layout.addWidget(btn_load)

        btn_save = QPushButton("保存当前比例规则")
        btn_save.clicked.connect(self._on_save_policy)
        layout.addWidget(btn_save)

        return group

    def _on_load_policy(self) -> None:
        conn = get_connection()
        try:
            model = PolicyModel(conn)
            policy = model.get()
            if policy:
                self._spin_pension.setValue(
                    float(policy.get("pension_rate", "0.08"))
                )
                self._spin_medical.setValue(
                    float(policy.get("medical_rate", "0.02"))
                )
                self._spin_unemployment.setValue(
                    float(policy.get("unemployment_rate", "0.005"))
                )
                self._spin_housing.setValue(
                    float(policy.get("housing_fund_rate", "0.07"))
                )
                self._spin_tax_threshold.setValue(
                    int(float(policy.get("tax_threshold", "5000")))
                )
                QMessageBox.information(self, "成功", "已加载当前比例配置")
            else:
                QMessageBox.warning(self, "提示", "未找到策略配置记录")
        finally:
            conn.close()

    def _on_save_policy(self) -> None:
        conn = get_connection()
        try:
            model = PolicyModel(conn)
            model.update({
                "pension_rate": Decimal(str(self._spin_pension.value())),
                "medical_rate": Decimal(str(self._spin_medical.value())),
                "unemployment_rate": Decimal(str(self._spin_unemployment.value())),
                "housing_fund_rate": Decimal(str(self._spin_housing.value())),
                "tax_threshold": Decimal(str(self._spin_tax_threshold.value())),
            })
            self._app_state.notify_data_changed("t_policy_config", "update")
            QMessageBox.information(self, "成功", "策略配置已保存")
        finally:
            conn.close()
