"""Dialog for creating / editing a single employee record."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLineEdit,
    QMessageBox,
    QVBoxLayout,
)


class EmployeeEditDialog(QDialog):
    """Modal dialog with a QFormLayout for employee fields.

    If *emp_id* is ``None`` the dialog operates in "create" mode
    (emp_id field editable); otherwise the emp_id field is read-only.
    """

    def __init__(
        self,
        emp_id: str | None = None,
        data: dict | None = None,
        parent: QDialog | None = None,
    ) -> None:
        super().__init__(parent)
        self._is_edit = emp_id is not None
        self.setWindowTitle("编辑员工" if self._is_edit else "新增员工")
        self.resize(420, 420)
        self._fields: dict[str, QLineEdit] = {}
        self._build_ui(data or {})

    # ── UI construction ──────────────────────────────────────────────

    def _build_ui(self, data: dict) -> None:
        layout = QVBoxLayout(self)

        form = QFormLayout()
        self._create_field(form, "工号 (*)", "emp_id", data, readonly=self._is_edit)
        self._create_field(form, "姓名 (*)", "emp_name", data)
        self._create_field(form, "部门", "dept_name", data)
        self._create_field(form, "岗位", "position", data)
        self._create_field(form, "职级", "job_grade", data)
        self._create_field(form, "基本工资 (*)", "base_salary", data)
        self._create_field(form, "绩效基数", "perf_base", data)
        self._create_field(form, "银行卡号", "bank_account", data)
        self._create_field(form, "入职日期", "hire_date", data)
        layout.addLayout(form)

        # OK / Cancel buttons
        self._button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        self._button_box.accepted.connect(self.validate_and_accept)
        self._button_box.rejected.connect(self.reject)
        layout.addWidget(self._button_box)

    def _create_field(
        self,
        form: QFormLayout,
        label: str,
        key: str,
        data: dict,
        readonly: bool = False,
    ) -> None:
        """Create a labelled QLineEdit and store it in ``self._fields``."""
        edit = QLineEdit()
        val = data.get(key)
        if val is not None:
            # Display Decimal as string, or empty string for None
            if val == "":  # preserve empty string explicitly
                edit.setText("")
            else:
                edit.setText(str(val) if val is not None else "")
        if readonly:
            edit.setReadOnly(True)
        self._fields[key] = edit
        form.addRow(label, edit)

    # ── validation & data access ─────────────────────────────────────

    def validate_and_accept(self) -> None:
        """Check required fields, then accept the dialog."""
        missing: list[str] = []

        emp_id = self._fields["emp_id"].text().strip()
        emp_name = self._fields["emp_name"].text().strip()
        base_salary = self._fields["base_salary"].text().strip()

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

        self.accept()

    def get_data(self) -> dict[str, str]:
        """Return all form values as a dict keyed by column name.

        Values are the plain text from each QLineEdit (trimmed).
        """
        return {key: field.text().strip() for key, field in self._fields.items()}
