"""Tab 1 -- Employee master-data management."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from src.models.database import get_connection
from src.models.employee_model import EmployeeModel
from src.app_state import AppState
from src.utils.money import display_money, to_money
from src.views.widgets.decimal_table import DecimalTableWidget
from src.views.dialogs.employee_edit_dialog import EmployeeEditDialog
from src.views.dialogs.import_error_dialog import ImportErrorDialog
from src.controllers.import_manager import ImportManager

# Column order in the table -- must match the SELECT * from t_employee
_HEADERS = [
    "工号",
    "姓名",
    "部门",
    "岗位",
    "职级",
    "基本工资",
    "绩效基数",
    "银行卡号",
    "入职日期",
    "状态",
]

# Column keys in DB row order
_COL_KEYS = [
    "emp_id",
    "emp_name",
    "dept_name",
    "position",
    "job_grade",
    "base_salary",
    "perf_base",
    "bank_account",
    "hire_date",
    "status",
]


class TabEmployee(QWidget):
    """Employee archive management tab.

    Provides tools for viewing, adding, editing, importing, and exporting
    employee records.
    """

    data_changed = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._app_state = AppState.instance()
        self._build_ui()
        self._load_data()

    # ── UI construction ──────────────────────────────────────────────

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)

        # -- top button bar -------------------------------------------
        root.addLayout(self._make_button_bar())

        # -- middle table ---------------------------------------------
        self._table = DecimalTableWidget()
        self._table.set_headers(_HEADERS)
        self._table.setEditTriggers(
            DecimalTableWidget.EditTrigger.NoEditTriggers
        )
        self._table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Interactive
        )
        self._table.cellDoubleClicked.connect(self._on_row_double_clicked)
        root.addWidget(self._table)

        # -- bottom add form ------------------------------------------
        self._add_group = self._make_add_group()
        root.addWidget(self._add_group)

    def _make_button_bar(self) -> QHBoxLayout:
        layout = QHBoxLayout()

        btn_template = QPushButton("下载员工信息模板")
        btn_template.clicked.connect(self._on_download_template)
        layout.addWidget(btn_template)

        btn_import = QPushButton("批量导入员工Excel")
        btn_import.clicked.connect(self._on_import_excel)
        layout.addWidget(btn_import)

        btn_export = QPushButton("导出员工列表")
        btn_export.clicked.connect(self._on_export_excel)
        layout.addWidget(btn_export)

        layout.addStretch()
        return layout

    def _make_add_group(self) -> QGroupBox:
        group = QGroupBox("新增员工")
        layout = QVBoxLayout(group)

        # Row 1: 工号 + 姓名
        row1 = QHBoxLayout()
        self._add_emp_id = QLineEdit()
        self._add_emp_id.setPlaceholderText("工号 (*)")
        row1.addWidget(self._add_emp_id)
        self._add_emp_name = QLineEdit()
        self._add_emp_name.setPlaceholderText("姓名 (*)")
        row1.addWidget(self._add_emp_name)
        layout.addLayout(row1)

        # Row 2: 部门 + 岗位
        row2 = QHBoxLayout()
        self._add_dept = QLineEdit()
        self._add_dept.setPlaceholderText("部门")
        row2.addWidget(self._add_dept)
        self._add_position = QLineEdit()
        self._add_position.setPlaceholderText("岗位")
        row2.addWidget(self._add_position)
        layout.addLayout(row2)

        # Row 3: 职级 + 银行卡号
        row3 = QHBoxLayout()
        self._add_job_grade = QLineEdit()
        self._add_job_grade.setPlaceholderText("职级")
        row3.addWidget(self._add_job_grade)
        self._add_bank_account = QLineEdit()
        self._add_bank_account.setPlaceholderText("银行卡号")
        row3.addWidget(self._add_bank_account)
        layout.addLayout(row3)

        # Row 4: 基本工资 + 绩效基数
        row4 = QHBoxLayout()
        self._add_base_salary = QLineEdit()
        self._add_base_salary.setPlaceholderText("基本工资 (*)")
        row4.addWidget(self._add_base_salary)
        self._add_perf_base = QLineEdit()
        self._add_perf_base.setPlaceholderText("绩效基数")
        row4.addWidget(self._add_perf_base)
        layout.addLayout(row4)

        # Row 5: 入职日期 + Add button
        row5 = QHBoxLayout()
        self._add_hire_date = QLineEdit()
        self._add_hire_date.setPlaceholderText("入职日期 (如 2024-01-15)")
        row5.addWidget(self._add_hire_date)
        row5.addStretch()
        layout.addLayout(row5)

        btn_add = QPushButton("新增员工")
        btn_add.clicked.connect(self._on_add_employee)
        layout.addWidget(btn_add)

        return group

    # ── helpers ──────────────────────────────────────────────────────

    def _get_conn(self):
        """Get a fresh database connection."""
        return get_connection(self._app_state.db_path)

    def _get_model(self, conn):
        """Create an EmployeeModel for the given connection."""
        return EmployeeModel(conn)

    # ── data loading ─────────────────────────────────────────────────

    def _load_data(self) -> None:
        """Reload all employee rows from the database into the table."""
        self._table.clearContents()
        conn = self._get_conn()
        try:
            model = self._get_model(conn)
            rows = model.get_all()
        finally:
            conn.close()

        self._table.setRowCount(len(rows))

        for row_idx, record in enumerate(rows):
            for col_idx, key in enumerate(_COL_KEYS):
                val = record[key]
                if col_idx in (5, 6):  # base_salary, perf_base
                    if val is not None:
                        self._table.set_money_item(row_idx, col_idx, to_money(val))
                    else:
                        self._table.set_text_item(row_idx, col_idx, "0.00")
                elif col_idx == 9:  # status
                    status_text = "在职" if val == 1 else "离职"
                    self._table.set_text_item(row_idx, col_idx, status_text)
                else:
                    self._table.set_text_item(row_idx, col_idx, str(val) if val is not None else "")

    def _get_row_data(self, row: int) -> dict:
        """Extract the raw data dict from a table row using stored values."""
        data: dict = {}
        for col_idx, key in enumerate(_COL_KEYS):
            item = self._table.item(row, col_idx)
            if item is None:
                data[key] = ""
            elif col_idx in (5, 6):
                d = self._table.get_decimal(row, col_idx)
                data[key] = str(d) if d is not None else ""
            else:
                data[key] = item.text()
        return data

    # ── slot: add employee ───────────────────────────────────────────

    def _on_add_employee(self) -> None:
        """Validate the add form and insert a new employee record."""
        emp_id = self._add_emp_id.text().strip()
        emp_name = self._add_emp_name.text().strip()
        base_salary = self._add_base_salary.text().strip()
        perf_base = self._add_perf_base.text().strip()

        missing: list[str] = []
        if not emp_id:
            missing.append("工号")
        if not emp_name:
            missing.append("姓名")
        if not base_salary:
            missing.append("基本工资")

        if missing:
            QMessageBox.warning(
                self,
                "字段缺失",
                f"以下必填字段不能为空：{'、'.join(missing)}",
            )
            return

        # Try to parse the salary field as a number
        try:
            to_money(base_salary)
        except Exception:
            QMessageBox.warning(self, "格式错误", "基本工资必须是有效的数字。")
            return

        data = {
            "emp_id": emp_id,
            "emp_name": emp_name,
            "dept_name": self._add_dept.text().strip(),
            "position": self._add_position.text().strip(),
            "job_grade": self._add_job_grade.text().strip(),
            "base_salary": base_salary,
            "perf_base": perf_base if perf_base else "0",
            "bank_account": self._add_bank_account.text().strip(),
            "hire_date": self._add_hire_date.text().strip(),
            "status": 1,
        }

        conn = self._get_conn()
        try:
            model = self._get_model(conn)
            existing = model.get_by_id(emp_id)
            if existing:
                QMessageBox.warning(
                    self, "工号重复", f"工号 {emp_id} 已存在，请使用其他工号。"
                )
                return
            model.insert(data)
            self._app_state.notify_data_changed("t_employee", "insert")
        finally:
            conn.close()

        # Clear form
        self._add_emp_id.clear()
        self._add_emp_name.clear()
        self._add_dept.clear()
        self._add_position.clear()
        self._add_job_grade.clear()
        self._add_bank_account.clear()
        self._add_base_salary.clear()
        self._add_perf_base.clear()
        self._add_hire_date.clear()

        self._load_data()
        self.data_changed.emit()

    # ── slot: edit employee (double-click) ────────────────────────────

    def _on_row_double_clicked(self, row: int, _col: int) -> None:
        """Open the edit dialog for the double-clicked employee row."""
        emp_id_item = self._table.item(row, 0)
        if emp_id_item is None:
            return
        emp_id = emp_id_item.text().strip()
        if not emp_id:
            return

        data = self._get_row_data(row)

        dlg = EmployeeEditDialog(emp_id=emp_id, data=data, parent=self)
        if dlg.exec() == EmployeeEditDialog.DialogCode.Accepted:
            new_data = dlg.get_data()
            conn = self._get_conn()
            try:
                model = self._get_model(conn)
                # Convert money fields before update
                update_data: dict[str, Any] = dict(new_data)
                if update_data.get("base_salary"):
                    try:
                        update_data["base_salary"] = str(to_money(update_data["base_salary"]))
                    except Exception:
                        pass
                if update_data.get("perf_base"):
                    try:
                        update_data["perf_base"] = str(to_money(update_data["perf_base"]))
                    except Exception:
                        pass
                model.update(emp_id, update_data)
                self._app_state.notify_data_changed("t_employee", "update")
            finally:
                conn.close()
            self._load_data()
            self.data_changed.emit()

    # ── slot: download template ───────────────────────────────────────

    def _on_download_template(self) -> None:
        """Generate and save an employee import template Excel file."""
        filepath, _ = QFileDialog.getSaveFileName(
            self,
            "保存模板",
            "employee_template.xlsx",
            "Excel 文件 (*.xlsx)",
        )
        if not filepath:
            return

        try:
            import openpyxl
        except ImportError:
            QMessageBox.critical(
                self,
                "缺少依赖",
                "缺少 openpyxl 库，请执行 pip install openpyxl 安装。",
            )
            return

        try:
            wb = openpyxl.Workbook()
            ws = wb.active
            header = ["工号", "姓名", "部门", "岗位", "职级", "基本工资", "绩效基数", "银行卡号", "入职日期"]
            ws.append(header)
            wb.save(filepath)
            QMessageBox.information(self, "模板下载", f"模板已保存到：{filepath}")
        except Exception as exc:
            QMessageBox.critical(self, "错误", f"保存模板失败：{exc}")

    # ── slot: import Excel ────────────────────────────────────────────

    def _on_import_excel(self) -> None:
        """Open a file dialog, validate, and bulk-import employees."""
        filepath, _ = QFileDialog.getOpenFileName(
            self,
            "选择员工导入Excel",
            "",
            "Excel 文件 (*.xlsx *.xls)",
        )
        if not filepath:
            return

        conn = self._get_conn()
        try:
            model = self._get_model(conn)
            active_ids = model.get_active_emp_ids()
            manager = ImportManager(conn, active_ids)
            errors = manager.import_employee_excel(filepath)
        finally:
            conn.close()

        if errors:
            dlg = ImportErrorDialog(errors, parent=self)
            dlg.exec()
        else:
            self._app_state.notify_data_changed("t_employee", "batch")
            self._load_data()
            self.data_changed.emit()
            QMessageBox.information(
                self, "导入成功", "员工信息导入成功！"
            )

    # ── slot: export Excel ────────────────────────────────────────────

    def _on_export_excel(self) -> None:
        """Export the current table contents to an Excel file."""
        filepath, _ = QFileDialog.getSaveFileName(
            self,
            "导出员工列表",
            "employee_list.xlsx",
            "Excel 文件 (*.xlsx)",
        )
        if not filepath:
            return

        try:
            import openpyxl
        except ImportError:
            QMessageBox.critical(
                self,
                "缺少依赖",
                "缺少 openpyxl 库，请执行 pip install openpyxl 安装。",
            )
            return

        try:
            wb = openpyxl.Workbook()
            ws = wb.active

            # Header row (all except status)
            export_headers = _HEADERS[:9]
            ws.append(export_headers)

            # Data rows
            for row in range(self._table.rowCount()):
                row_data = []
                for col in range(9):
                    item = self._table.item(row, col)
                    row_data.append(item.text() if item else "")
                ws.append(row_data)

            wb.save(filepath)
            QMessageBox.information(
                self, "导出成功", f"员工列表已导出到：{filepath}"
            )
        except Exception as exc:
            QMessageBox.critical(self, "导出失败", f"导出时出错：{exc}")
