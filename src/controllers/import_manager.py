"""Excel bulk-import manager for employee records."""

from __future__ import annotations

import sqlite3

from src.models.employee_model import EmployeeModel


class ImportManager:
    """Orchestrates bulk import of employee records from an Excel file.

    Validation is performed on every row before any data is written.
    """

    # Column mapping: Excel column index -> DB column name
    _COLUMNS = [
        "emp_id",
        "emp_name",
        "dept_name",
        "position",
        "job_grade",
        "base_salary",
        "perf_base",
        "bank_account",
        "hire_date",
    ]

    def __init__(self, conn: sqlite3.Connection, active_emp_ids: set[str]) -> None:
        self._conn = conn
        self._active_emp_ids = active_emp_ids

    def import_employee_excel(self, filepath: str) -> list[str]:
        """Read an Excel file and import employee records.

        Parameters
        ----------
        filepath : str
            Path to an ``.xlsx`` file.  The first row is treated as a header
            and skipped.  Columns A-I map to emp_id, emp_name, dept_name,
            position, job_grade, base_salary, perf_base, bank_account,
            hire_date.

        Returns
        -------
        list[str]
            A list of error messages.  An empty list signals success.
        """
        errors: list[str] = []
        records: list[dict] = []
        row_num = 1  # 1-based; row 1 is the header

        try:
            import openpyxl  # lazy import so it is only required for this path
        except ImportError:
            return ["缺少 openpyxl 库，请执行 pip install openpyxl 安装。"]

        try:
            wb = openpyxl.load_workbook(filepath, read_only=True, data_only=True)
        except FileNotFoundError:
            return [f"文件不存在：{filepath}"]
        except Exception as exc:
            return [f"无法打开文件：{exc}"]

        try:
            ws = wb.active

            for row_cells in ws.iter_rows(min_row=2, values_only=True):
                row_num += 1

                # Ensure we have at least enough columns
                if not row_cells or all(c is None for c in row_cells):
                    continue  # skip completely empty rows

                # Pad short rows with None
                values = list(row_cells)
                while len(values) < len(self._COLUMNS):
                    values.append(None)

                emp_id = self._cell_to_str(values[0])
                emp_name = self._cell_to_str(values[1])

                # Validation
                if not emp_id:
                    errors.append(f"第{row_num}行：工号不能为空")
                if not emp_name:
                    errors.append(f"第{row_num}行：姓名不能为空")

                if not emp_id or not emp_name:
                    continue  # skip this row but keep collecting errors

                record: dict = {}
                for idx, col_name in enumerate(self._COLUMNS):
                    val = values[idx]
                    if val is None:
                        record[col_name] = None
                    elif idx in (5, 6):  # base_salary, perf_base — Decimal fields
                        record[col_name] = self._cell_to_str(val)
                    else:
                        record[col_name] = self._cell_to_str(val) if val is not None else None

                record["status"] = 1  # new imports default to active
                records.append(record)

            wb.close()

        except Exception as exc:
            errors.append(f"读取 Excel 文件时出错：{exc}")

        if errors:
            return errors

        if not records:
            return ["Excel 文件中没有有效的员工数据行。"]

        # All validation passed — do the batch insert
        try:
            model = EmployeeModel(self._conn)
            model.batch_insert(records)
        except Exception as exc:
            return [f"写入数据库时出错：{exc}"]

        return []

    @staticmethod
    def _cell_to_str(value) -> str:
        """Convert an openpyxl cell value to a trimmed string.

        Returns an empty string for ``None`` or blank cells.
        """
        if value is None:
            return ""
        s = str(value).strip()
        return s
