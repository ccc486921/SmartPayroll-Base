"""Progressive tax calculation engine.

Implements bracket-by-bracket and quick-deduction methods for
Chinese 7-tier progressive individual income tax.
"""
from decimal import Decimal
from typing import Tuple

from src.utils.constants import TAX_BRACKETS
from src.utils.money import NumberLike, to_money


class TaxEngine:
    """Calculate individual income tax using progressive tax brackets.

    Supports two equivalent calculation methods:
      - bracket-by-bracket: iterate through each bracket and accumulate
      - quick deduction:      tax = taxable * rate - quick_deduction

    Both methods are computed internally and asserted to agree.
    """

    def calculate(self, total_gross: NumberLike, tax_threshold: NumberLike) -> Decimal:
        """Compute the tax payable.

        Args:
            total_gross:   The employee's total gross salary before deductions.
            tax_threshold: The tax-exempt threshold (e.g. 5000).

        Returns:
            Tax amount as a Decimal quantized to 4 decimal places.
            Returns ``Decimal('0')`` when taxable income <= 0.
        """
        gross = to_money(total_gross)
        threshold = to_money(tax_threshold)
        taxable = gross - threshold

        if taxable <= Decimal("0"):
            return Decimal("0")

        bracket_tax = self._calc_bracket_by_bracket(taxable)
        quick_tax = self._calc_quick_deduction(taxable)

        # Both methods must produce identical results
        assert bracket_tax == quick_tax, (
            f"Tax mismatch: bracket={bracket_tax}, quick={quick_tax}"
        )
        return to_money(bracket_tax)

    # ── Private helpers ──────────────────────────────────────────────

    @staticmethod
    def _calc_bracket_by_bracket(taxable: Decimal) -> Decimal:
        """Compute tax by iterating through each tax bracket."""
        tax = Decimal("0")
        remaining = taxable

        for low, high, rate, _quick_deduction in TAX_BRACKETS:
            if remaining <= Decimal("0"):
                break

            if high is not None:
                bracket_width = high - low
                bracket_amount = min(remaining, bracket_width)
            else:
                bracket_amount = remaining

            tax += bracket_amount * rate
            remaining -= bracket_amount

        return tax

    @staticmethod
    def _calc_quick_deduction(taxable: Decimal) -> Decimal:
        """Compute tax using the quick deduction formula.

        Finds the applicable bracket and applies:
            tax = taxable * rate - quick_deduction
        """
        for low, high, rate, quick_deduction in TAX_BRACKETS:
            if high is None or (low < taxable <= high):
                return taxable * rate - quick_deduction

        # Fallback (should not reach here with valid brackets)
        return Decimal("0")
