"""Social insurance and housing fund calculation engine.

Computes the five social insurances and housing fund contributions
based on the employee's base salary and applicable rates.
"""
from decimal import Decimal

from src.utils.constants import (
    HOUSING_FUND,
    MEDICAL,
    PENSION,
    UNEMPLOYMENT,
)
from src.utils.money import NumberLike, multiply, to_money


class SocialInsurance:
    """Engine for social insurance and housing fund calculations."""

    def calc_five_insurances(
        self,
        base_salary: NumberLike,
        pension_rate: NumberLike = PENSION,
        medical_rate: NumberLike = MEDICAL,
        unemployment_rate: NumberLike = UNEMPLOYMENT,
    ) -> Decimal:
        """Calculate the total of five social insurance contributions.

        Formula:
          contribution = base_salary * (pension + medical + unemployment)

        Args:
            base_salary:       Monthly base salary.
            pension_rate:      Pension insurance rate (default 8%).
            medical_rate:      Medical insurance rate (default 2%).
            unemployment_rate: Unemployment insurance rate (default 0.5%).

        Returns:
            Total five insurances contribution as Decimal (4 places).
        """
        salary = to_money(base_salary)
        rate_pension = to_money(pension_rate)
        rate_medical = to_money(medical_rate)
        rate_unemployment = to_money(unemployment_rate)

        total_rate = rate_pension + rate_medical + rate_unemployment
        return multiply(salary, total_rate)

    def calc_housing_fund(
        self,
        base_salary: NumberLike,
        housing_fund_rate: NumberLike = HOUSING_FUND,
    ) -> Decimal:
        """Calculate the housing fund contribution.

        Formula:
          contribution = base_salary * housing_fund_rate

        Args:
            base_salary:       Monthly base salary.
            housing_fund_rate: Housing fund rate (default 7%).

        Returns:
            Housing fund contribution as Decimal (4 places).
        """
        salary = to_money(base_salary)
        rate = to_money(housing_fund_rate)
        return multiply(salary, rate)
