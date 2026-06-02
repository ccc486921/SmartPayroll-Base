"""Payroll deduction and overtime calculation engine.

Computes daily/hourly wages, gross base pay (after leave deductions),
and overtime pay according to Chinese labour law standards.
"""
from decimal import Decimal

from src.utils.constants import (
    DEFAULT_STD_DAYS,
    DEFAULT_WORK_HOURS_PER_DAY,
    OT_MULTIPLIER,
    SICK_LEAVE_DEDUCTION_RATE,
)
from src.utils.money import NumberLike, divide, multiply, to_money


class DeductionEngine:
    """Engine for leave deductions and overtime pay calculations."""

    def calc_daily_salary(
        self,
        base_salary: NumberLike,
        std_days: NumberLike = DEFAULT_STD_DAYS,
    ) -> Decimal:
        """Calculate the daily wage from base monthly salary.

        Args:
            base_salary: Monthly base salary.
            std_days:    Standard working days per month (default 21.75).

        Returns:
            Daily salary as Decimal (4 decimal places).
        """
        salary = to_money(base_salary)
        days = to_money(std_days)
        return divide(salary, days)

    def calc_hourly_salary(
        self,
        daily_salary: NumberLike,
        hours_per_day: NumberLike = DEFAULT_WORK_HOURS_PER_DAY,
    ) -> Decimal:
        """Calculate the hourly wage from daily salary.

        Args:
            daily_salary:  Daily salary amount.
            hours_per_day: Standard work hours per day (default 8).

        Returns:
            Hourly salary as Decimal (4 decimal places).
        """
        daily = to_money(daily_salary)
        hours = to_money(hours_per_day)
        return divide(daily, hours)

    def calc_gross_base_pay(
        self,
        base_salary: NumberLike,
        std_days: NumberLike = DEFAULT_STD_DAYS,
        sick_leave: NumberLike = 0,
        compassionate_leave: NumberLike = 0,
        absent_days: NumberLike = 0,
    ) -> Decimal:
        """Calculate gross base pay after leave deductions.

        Formula:
          gross = base_salary
                - compassionate_leave * daily_salary
                - sick_leave * daily_salary * 0.4
                - absent_days * daily_salary

        Args:
            base_salary:          Monthly base salary.
            std_days:             Standard working days per month.
            sick_leave:           Number of sick leave days.
            compassionate_leave:  Number of compassionate leave days.
            absent_days:          Number of absent days.

        Returns:
            Gross base pay as Decimal (4 decimal places).
        """
        salary = to_money(base_salary)
        daily = self.calc_daily_salary(salary, std_days)

        sick = to_money(sick_leave)
        comp = to_money(compassionate_leave)
        absent = to_money(absent_days)

        comp_deduction = multiply(comp, daily)
        sick_deduction = multiply(
            multiply(sick, daily), SICK_LEAVE_DEDUCTION_RATE
        )
        absent_deduction = multiply(absent, daily)

        result = salary - comp_deduction - sick_deduction - absent_deduction
        return to_money(result)

    def calc_ot_pay(
        self,
        base_salary: NumberLike,
        std_days: NumberLike = DEFAULT_STD_DAYS,
        ot_hours: NumberLike = 0,
    ) -> Decimal:
        """Calculate overtime pay.

        Formula:
          ot_pay = ot_hours * hourly_salary * 1.5

        Args:
            base_salary: Monthly base salary.
            std_days:    Standard working days per month.
            ot_hours:    Number of overtime hours.

        Returns:
            Overtime pay as Decimal (4 decimal places).
        """
        salary = to_money(base_salary)
        hours = to_money(ot_hours)

        daily = self.calc_daily_salary(salary, std_days)
        hourly = self.calc_hourly_salary(daily)

        ot_amount = multiply(hours, hourly)
        return multiply(ot_amount, OT_MULTIPLIER)
