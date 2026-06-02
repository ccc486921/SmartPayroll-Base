"""Export payroll results to Excel and bank-transfer text files."""

from __future__ import annotations

import codecs
import sqlite3
from decimal import Decimal

from src.models.payroll_model import PayrollModel
from src.utils.money import display_money


class ExportManager:
    """Handles exporting payroll results in various formats.

    Parameters
    ----------
    conn : sqlite3.Connection
        An open database connection used for all queries.
    """

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    # ── Excel export helpers ─────────────────────────────────────────

    def _get_payroll_data(self, month_id: str) -> list[dict]:
        """Retrieve payroll rows for *month_id* enriched with employee info."""
        model = PayrollModel(self._conn)
        return model.get_by_month(month_id)

    def _write_payroll_excel(
        self, wb, month_id: str, sheet_title: str
    ) -> None:
        """Populate an openpyxl Workbook with payroll data.

        Parameters
        ----------
        wb :
            An ``openpyxl.Workbook`` instance.
        month_id : str
            The YYYYMM month to export.
        sheet_title : str
            Name for the active worksheet.
        """
        ws = wb.active
        ws.title = sheet_title

        headers = [
            "工号",
            "姓名",
            "部门",
            "应发基本工资",
            "绩效工资",
            "加班费",
            "应发总额",
            "社保扣款",
            "公积金扣款",
            "个税",
            "一次性调整",
            "实发工资",
        ]
        ws.append(headers)

        rows = self._get_payroll_data(month_id)
        for record in rows:
            ws.append([
                record.get("emp_id", ""),
                record.get("emp_name", ""),
                record.get("dept_name", ""),
                _float(record, "gross_base_pay"),
                _float(record, "gross_perf_pay"),
                _float(record, "gross_ot_pay"),
                _float(record, "total_gross_pay"),
                _float(record, "five_insurances_deduct"),
                _float(record, "housing_fund_deduct"),
                _float(record, "income_tax"),
                _float(record, "one_time_adjust"),
                _float(record, "net_pay"),
            ])

    # ── public API ───────────────────────────────────────────────────

    def export_payroll_excel(self, filepath: str, month_id: str) -> None:
        """Export full payroll details for a month to an Excel (.xlsx) file.

        Parameters
        ----------
        filepath : str
            Destination file path.
        month_id : str
            The YYYYMM month to export.
        """
        import openpyxl

        wb = openpyxl.Workbook()
        self._write_payroll_excel(wb, month_id, f"{month_id}_薪资明细")
        wb.save(filepath)

    def export_bank_transfer(self, filepath: str, month_id: str) -> None:
        """Export a tab-separated bank-transfer file with UTF-8 BOM.

        Columns: 银行卡号, 实发金额

        Parameters
        ----------
        filepath : str
            Destination file path (typically ``.txt`` or ``.csv``).
        month_id : str
            The YYYYMM month to export.
        """
        rows = self._get_payroll_data(month_id)

        lines: list[str] = []
        lines.append("银行卡号\t实发金额")

        for record in rows:
            bank = record.get("bank_account", "")
            net = _float(record, "net_pay")
            lines.append(f"{bank}\t{net:.2f}")

        # Write with UTF-8 BOM so that Excel recognises the encoding
        with open(filepath, "wb") as fh:
            fh.write(codecs.BOM_UTF8)
            fh.write("\n".join(lines).encode("utf-8"))

    def export_payslip_excel(self, filepath: str, month_id: str) -> None:
        """Export e-payslip details to an Excel file for employee distribution.

        Same columns as ``export_payroll_excel`` but formatted for
        individual employee viewing.

        Parameters
        ----------
        filepath : str
            Destination file path.
        month_id : str
            The YYYYMM month to export.
        """
        import openpyxl

        wb = openpyxl.Workbook()
        self._write_payroll_excel(wb, month_id, f"{month_id}_电子工资条")
        wb.save(filepath)

    # ── record-based export API (for Tab 4 query results) ───────────

    def export_payroll_excel_from_records(self, filepath: str, records: list[dict], sheet_title: str = "薪资明细") -> None:
        import openpyxl
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = sheet_title
        headers = ["工号", "姓名", "部门", "月份", "应发基本工资", "绩效工资", "加班费", "应发总额", "社保扣款", "公积金扣款", "个税", "一次性调整", "实发工资"]
        ws.append(headers)
        for record in records:
            ws.append([
                record.get("emp_id", ""), record.get("emp_name", ""), record.get("dept_name", ""),
                record.get("month_id", ""),
                _float(record, "gross_base_pay"), _float(record, "gross_perf_pay"),
                _float(record, "gross_ot_pay"), _float(record, "total_gross_pay"),
                _float(record, "five_insurances_deduct"), _float(record, "housing_fund_deduct"),
                _float(record, "income_tax"), _float(record, "one_time_adjust"), _float(record, "net_pay"),
            ])
        wb.save(filepath)

    def export_bank_transfer_from_records(self, filepath: str, records: list[dict]) -> None:
        import codecs
        lines = ["银行卡号\t实发金额"]
        for record in records:
            bank = record.get("bank_account", "")
            net = _float(record, "net_pay")
            lines.append(f"{bank}\t{net:.2f}")
        with open(filepath, "wb") as fh:
            fh.write(codecs.BOM_UTF8)
            fh.write("\n".join(lines).encode("utf-8"))


# ── helpers ────────────────────────────────────────────────────────

def _float(record: dict, key: str) -> float:
    """Safely extract a value from *record* and return it as a float.

    This is safe for Excel export because the conversion happens AFTER
    all calculations are complete and only for final-format output.
    """
    val = record.get(key)
    if val is None:
        return 0.0
    if isinstance(val, Decimal):
        return float(val)
    if isinstance(val, float):
        return val
    try:
        return float(str(val))
    except (ValueError, TypeError):
        return 0.0
