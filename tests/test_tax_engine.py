"""Tests for the TaxEngine progressive tax calculator."""
from decimal import Decimal

import pytest

from src.controllers.tax_engine import TaxEngine


@pytest.fixture
def engine() -> TaxEngine:
    """Return a fresh TaxEngine instance."""
    return TaxEngine()


class TestTaxEngine:
    """Tests for TaxEngine.calculate()."""

    def test_tax_zero_when_under_threshold(self, engine: TaxEngine):
        """Taxable income <= 0 produces zero tax."""
        # total_gross = 4000, threshold = 5000 -> taxable = -1000 <= 0
        result = engine.calculate(
            total_gross=Decimal("4000"), tax_threshold=Decimal("5000")
        )
        assert result == Decimal("0")

    def test_tax_zero_when_exactly_at_threshold(self, engine: TaxEngine):
        """Taxable income exactly 0 produces zero tax."""
        result = engine.calculate(
            total_gross=Decimal("5000"), tax_threshold=Decimal("5000")
        )
        assert result == Decimal("0")

    def test_tax_first_bracket(self, engine: TaxEngine):
        """Taxable <= 3000 taxed at 3% only."""
        # total_gross = 7000, threshold = 5000 -> taxable = 2000
        # 2000 * 0.03 = 60
        result = engine.calculate(
            total_gross=Decimal("7000"), tax_threshold=Decimal("5000")
        )
        assert result == Decimal("60.0000")

    def test_tax_second_bracket(self, engine: TaxEngine):
        """Taxable between 3000-12000: first bracket + second bracket."""
        # total_gross = 10000, threshold = 5000 -> taxable = 5000
        # Bracket 1 [0, 3000]  : 3000 * 0.03 = 90
        # Bracket 2 [3000,12000]: 2000 * 0.10 = 200
        # Total: 290
        result = engine.calculate(
            total_gross=Decimal("10000"), tax_threshold=Decimal("5000")
        )
        assert result == Decimal("290.0000")

    def test_tax_at_exact_boundary_3000(self, engine: TaxEngine):
        """Taxable = 3000 exactly -> 3000 * 0.03 = 90."""
        # total_gross = 8000, threshold = 5000 -> taxable = 3000
        result = engine.calculate(
            total_gross=Decimal("8000"), tax_threshold=Decimal("5000")
        )
        assert result == Decimal("90.0000")

    def test_tax_third_bracket(self, engine: TaxEngine):
        """Taxable between 12000-25000 spans three brackets."""
        # total_gross = 20000, threshold = 5000 -> taxable = 15000
        # Bracket 1 [0, 3000]     : 3000 * 0.03 = 90
        # Bracket 2 [3000, 12000] : 9000 * 0.10 = 900
        # Bracket 3 [12000,25000] : 3000 * 0.20 = 600
        # Total: 1590
        # Quick deduction: 15000 * 0.20 - 1410 = 3000 - 1410 = 1590
        result = engine.calculate(
            total_gross=Decimal("20000"), tax_threshold=Decimal("5000")
        )
        assert result == Decimal("1590.0000")

    def test_tax_consistency_bracket_vs_quick(self, engine: TaxEngine):
        """Both calculation methods must agree across many taxable values."""
        threshold = Decimal("5000")
        test_cases = [
            Decimal("6000"),   # taxable = 1000
            Decimal("8000"),   # taxable = 3000 (boundary)
            Decimal("10000"),  # taxable = 5000
            Decimal("15000"),  # taxable = 10000
            Decimal("20000"),  # taxable = 15000
            Decimal("30000"),  # taxable = 25000
            Decimal("40000"),  # taxable = 35000
            Decimal("60000"),  # taxable = 55000
            Decimal("90000"),  # taxable = 85000
        ]
        for gross in test_cases:
            tax = engine.calculate(total_gross=gross, tax_threshold=threshold)
            # Recompute manually to guarantee both internal methods agree
            bracket_tax = engine._calc_bracket_by_bracket(gross - threshold)
            quick_tax = engine._calc_quick_deduction(gross - threshold)
            assert bracket_tax == quick_tax, (
                f"Mismatch at gross={gross}: "
                f"bracket={bracket_tax}, quick={quick_tax}"
            )
            assert tax == bracket_tax
