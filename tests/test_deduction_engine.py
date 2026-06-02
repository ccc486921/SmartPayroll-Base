"""Tests for the DeductionEngine leave / overtime calculator."""
from decimal import Decimal

import pytest

from src.controllers.deduction_engine import DeductionEngine


@pytest.fixture
def engine() -> DeductionEngine:
    """Return a fresh DeductionEngine instance."""
    return DeductionEngine()


class TestDeductionEngine:
    """Tests for DeductionEngine methods."""

    # ── Daily salary ─────────────────────────────────────────────────

    def test_daily_salary(self, engine: DeductionEngine):
        """Daily salary = base_salary / std_days."""
        result = engine.calc_daily_salary(
            base_salary=Decimal("21750"), std_days=Decimal("21.75")
        )
        assert result == Decimal("1000.0000")

    def test_daily_salary_default_std_days(self, engine: DeductionEngine):
        """Default std_days is 21.75."""
        result = engine.calc_daily_salary(base_salary=Decimal("21750"))
        assert result == Decimal("1000.0000")

    # ── Hourly salary ────────────────────────────────────────────────

    def test_hourly_salary(self, engine: DeductionEngine):
        """Hourly salary = daily_salary / 8."""
        result = engine.calc_hourly_salary(daily_salary=Decimal("1000"))
        assert result == Decimal("125.0000")

    # ── Gross base pay ───────────────────────────────────────────────

    def test_gross_base_pay_no_absence(self, engine: DeductionEngine):
        """Full pay when no leave or absence."""
        result = engine.calc_gross_base_pay(
            base_salary=Decimal("21750"),
            std_days=Decimal("21.75"),
            sick_leave=0,
            compassionate_leave=0,
            absent_days=0,
        )
        assert result == Decimal("21750.0000")

    def test_gross_base_pay_with_sick_leave(self, engine: DeductionEngine):
        """1 day sick leave deducts daily * 0.4."""
        # daily = 21750 / 21.75 = 1000
        # sick deduction = 1 * 1000 * 0.4 = 400
        # gross = 21750 - 400 = 21350
        result = engine.calc_gross_base_pay(
            base_salary=Decimal("21750"),
            std_days=Decimal("21.75"),
            sick_leave=1,
            compassionate_leave=0,
            absent_days=0,
        )
        assert result == Decimal("21350.0000")

    def test_gross_base_pay_with_compassionate_leave(self, engine: DeductionEngine):
        """Compassionate leave deducts full daily salary."""
        # daily = 21750 / 21.75 = 1000
        # comp deduction = 2 * 1000 = 2000
        # gross = 21750 - 2000 = 19750
        result = engine.calc_gross_base_pay(
            base_salary=Decimal("21750"),
            std_days=Decimal("21.75"),
            sick_leave=0,
            compassionate_leave=2,
            absent_days=0,
        )
        assert result == Decimal("19750.0000")

    def test_gross_base_pay_with_absent(self, engine: DeductionEngine):
        """Absent days deduct full daily salary."""
        # daily = 21750 / 21.75 = 1000
        # absent deduction = 1 * 1000 = 1000
        # gross = 21750 - 1000 = 20750
        result = engine.calc_gross_base_pay(
            base_salary=Decimal("21750"),
            std_days=Decimal("21.75"),
            sick_leave=0,
            compassionate_leave=0,
            absent_days=1,
        )
        assert result == Decimal("20750.0000")

    def test_gross_base_pay_all_deductions(self, engine: DeductionEngine):
        """Combined deductions: sick, compassionate, and absent."""
        # daily = 21750 / 21.75 = 1000
        # sick: 1 * 1000 * 0.4 = 400
        # comp: 1 * 1000 = 1000
        # absent: 2 * 1000 = 2000
        # gross = 21750 - 1000 - 400 - 2000 = 18350
        result = engine.calc_gross_base_pay(
            base_salary=Decimal("21750"),
            std_days=Decimal("21.75"),
            sick_leave=1,
            compassionate_leave=1,
            absent_days=2,
        )
        assert result == Decimal("18350.0000")

    # ── Overtime pay ─────────────────────────────────────────────────

    def test_ot_pay(self, engine: DeductionEngine):
        """10 hours OT at 1.5x."""
        # daily = 21750 / 21.75 = 1000
        # hourly = 1000 / 8 = 125
        # ot = 10 * 125 * 1.5 = 1875
        result = engine.calc_ot_pay(
            base_salary=Decimal("21750"),
            std_days=Decimal("21.75"),
            ot_hours=10,
        )
        assert result == Decimal("1875.0000")

    def test_ot_pay_zero_hours(self, engine: DeductionEngine):
        """Zero OT hours -> zero OT pay."""
        result = engine.calc_ot_pay(
            base_salary=Decimal("21750"),
            std_days=Decimal("21.75"),
            ot_hours=0,
        )
        assert result == Decimal("0.0000")

    def test_ot_pay_fractional_hours(self, engine: DeductionEngine):
        """Fractional OT hours (e.g. 2.5 hours)."""
        # hourly = 1000 / 8 = 125
        # ot = 2.5 * 125 * 1.5 = 468.75
        result = engine.calc_ot_pay(
            base_salary=Decimal("21750"),
            std_days=Decimal("21.75"),
            ot_hours=Decimal("2.5"),
        )
        assert result == Decimal("468.7500")
