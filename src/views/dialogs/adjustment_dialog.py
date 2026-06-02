"""Dialog for manually adjusting an employee's net pay amount."""

from __future__ import annotations

from decimal import Decimal

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QVBoxLayout,
)

from src.utils.money import display_money, to_money


class AdjustmentDialog(QDialog):
    """Modal dialog that allows an authorised user to override the net pay
    for a single payroll record.

    The user enters a new target net pay; the dialog computes the required
    ``one_time_adjust`` adjustment amount live and returns both values to
    the caller.
    """

    def __init__(
        self,
        payroll_record: dict,
        parent: QDialog | None = None,
    ) -> None:
        """Initialise the dialog.

        Parameters
        ----------
        payroll_record : dict
            A row from ``t_payroll_result``, expected to contain at least
            ``total_gross_pay``, ``five_insurances_deduct``,
            ``housing_fund_deduct``, ``income_tax``, ``one_time_adjust``,
            and ``net_pay``.
        """
        super().__init__(parent)
        self._record = payroll_record
        self._new_net_pay: Decimal | None = None
        self._new_adjust: Decimal = Decimal("0")
        self.setWindowTitle("手动微调实发金额")
        self.resize(420, 260)
        self._build_ui()

    # ── UI construction ──────────────────────────────────────────────

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)

        form = QFormLayout()

        # Current net pay (read-only display)
        current = _d(self._record, "net_pay")
        self._lbl_current = QLabel(display_money(current))
        form.addRow("当前实发工资:", self._lbl_current)

        # New net pay input
        self._edit_new_net = QLineEdit()
        self._edit_new_net.setPlaceholderText("请输入新的实发金额")
        self._edit_new_net.textChanged.connect(self._on_net_pay_changed)
        form.addRow("调整后实发:", self._edit_new_net)

        # Computed adjustment (read-only)
        self._lbl_adjust = QLabel("0.00")
        self._lbl_adjust.setStyleSheet("font-weight: bold; color: #e74c3c;")
        form.addRow("一次性调整额:", self._lbl_adjust)

        layout.addLayout(form)

        # Button box
        button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel
        )
        button_box.accepted.connect(self._validate_and_accept)
        button_box.rejected.connect(self.reject)
        layout.addWidget(button_box)

    # ── live adjustment computation ─────────────────────────────────

    def _on_net_pay_changed(self, text: str) -> None:
        """Recompute the one-time adjustment whenever the user types."""
        text = text.strip()
        if not text:
            self._lbl_adjust.setText("—")
            return

        try:
            new_net = to_money(text)
        except Exception:
            self._lbl_adjust.setText("无效金额")
            return

        # Components of the existing calculation
        total_gross = _d(self._record, "total_gross_pay")
        five_ins = _d(self._record, "five_insurances_deduct")
        housing = _d(self._record, "housing_fund_deduct")
        income_tax = _d(self._record, "income_tax")

        # new_adjust = new_net - (gross - five_ins - housing - tax)
        base = total_gross - five_ins - housing - income_tax
        new_adjust = new_net - base

        self._lbl_adjust.setText(display_money(new_adjust))

    # ── validation & result ─────────────────────────────────────────

    def _validate_and_accept(self) -> None:
        text = self._edit_new_net.text().strip()
        if not text:
            QMessageBox.warning(self, "输入为空", "请输入调整后的实发金额。")
            return

        try:
            new_net = to_money(text)
        except Exception:
            QMessageBox.warning(self, "格式错误", "实发金额必须是有效的数字。")
            return

        total_gross = _d(self._record, "total_gross_pay")
        five_ins = _d(self._record, "five_insurances_deduct")
        housing = _d(self._record, "housing_fund_deduct")
        income_tax = _d(self._record, "income_tax")
        base = total_gross - five_ins - housing - income_tax
        new_adjust = new_net - base

        self._new_net_pay = new_net
        self._new_adjust = new_adjust
        self.accept()

    def get_result(self) -> tuple[Decimal, Decimal]:
        """Return ``(new_net_pay, new_one_time_adjust)`` as Decimals."""
        return (self._new_net_pay, self._new_adjust)


# ── helpers ────────────────────────────────────────────────────────

def _d(record: dict, key: str) -> Decimal:
    """Safely extract a Decimal from a record dict, defaulting to 0."""
    val = record.get(key, Decimal("0"))
    if isinstance(val, Decimal):
        return val
    return Decimal(str(val)) if val else Decimal("0")
