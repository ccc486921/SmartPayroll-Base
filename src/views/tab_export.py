"""Tab 5 -- Batch export of payroll results."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFileDialog,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from src.app_state import AppState
from src.controllers.export_manager import ExportManager
from src.models.database import get_connection


class TabExport(QWidget):
    """Tab 5: Export payroll results in three formats.

    - Full payroll detail Excel
    - Bank transfer text file (tab-separated with UTF-8 BOM)
    - E-payslip Excel for employee distribution
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._app_state = AppState.instance()
        self._build_ui()

    # ── UI construction ──────────────────────────────────────────────

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setSpacing(24)
        root.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # Button 1: Full payroll Excel
        btn_payroll = QPushButton("批量导出当前月度全量薪资明细表 (Excel)")
        btn_payroll.setMinimumHeight(60)
        btn_payroll.setMinimumWidth(420)
        btn_payroll.clicked.connect(self._on_export_payroll_excel)
        root.addWidget(btn_payroll, alignment=Qt.AlignmentFlag.AlignCenter)

        # Button 2: Bank transfer TXT
        btn_bank = QPushButton("一键生成银行网银标准代发文本 (TXT)")
        btn_bank.setMinimumHeight(60)
        btn_bank.setMinimumWidth(420)
        btn_bank.clicked.connect(self._on_export_bank_transfer)
        root.addWidget(btn_bank, alignment=Qt.AlignmentFlag.AlignCenter)

        # Button 3: E-payslip Excel
        btn_payslip = QPushButton("批量导出移动端电子工资条明细 (Excel)")
        btn_payslip.setMinimumHeight(60)
        btn_payslip.setMinimumWidth(420)
        btn_payslip.clicked.connect(self._on_export_payslip_excel)
        root.addWidget(btn_payslip, alignment=Qt.AlignmentFlag.AlignCenter)

    # ── helpers ──────────────────────────────────────────────────────

    def _get_conn(self):
        return get_connection(self._app_state.db_path)

    def _get_manager(self, conn):
        return ExportManager(conn)

    # ── export slots ─────────────────────────────────────────────────

    def _on_export_payroll_excel(self) -> None:
        month_id = self._app_state.current_month
        filepath, _ = QFileDialog.getSaveFileName(
            self,
            "导出薪资明细表",
            f"payroll_{month_id}.xlsx",
            "Excel 文件 (*.xlsx)",
        )
        if not filepath:
            return

        conn = self._get_conn()
        try:
            manager = self._get_manager(conn)
            manager.export_payroll_excel(filepath, month_id)
        except Exception as exc:
            QMessageBox.critical(self, "导出失败", f"导出时出错：{exc}")
            return
        finally:
            conn.close()

        QMessageBox.information(
            self, "导出成功", f"薪资明细表已导出到：{filepath}"
        )

    def _on_export_bank_transfer(self) -> None:
        month_id = self._app_state.current_month
        filepath, _ = QFileDialog.getSaveFileName(
            self,
            "导出银行代发文件",
            f"bank_transfer_{month_id}.txt",
            "文本文件 (*.txt)",
        )
        if not filepath:
            return

        conn = self._get_conn()
        try:
            manager = self._get_manager(conn)
            manager.export_bank_transfer(filepath, month_id)
        except Exception as exc:
            QMessageBox.critical(self, "导出失败", f"导出时出错：{exc}")
            return
        finally:
            conn.close()

        QMessageBox.information(
            self, "导出成功", f"银行代发文件已导出到：{filepath}"
        )

    def _on_export_payslip_excel(self) -> None:
        month_id = self._app_state.current_month
        filepath, _ = QFileDialog.getSaveFileName(
            self,
            "导出电子工资条",
            f"payslip_{month_id}.xlsx",
            "Excel 文件 (*.xlsx)",
        )
        if not filepath:
            return

        conn = self._get_conn()
        try:
            manager = self._get_manager(conn)
            manager.export_payslip_excel(filepath, month_id)
        except Exception as exc:
            QMessageBox.critical(self, "导出失败", f"导出时出错：{exc}")
            return
        finally:
            conn.close()

        QMessageBox.information(
            self, "导出成功", f"电子工资条已导出到：{filepath}"
        )
