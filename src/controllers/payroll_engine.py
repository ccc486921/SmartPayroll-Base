"""Core payroll calculation orchestrator.

PayrollEngine ties together DeductionEngine, TaxEngine, and SocialInsurance
to compute a complete monthly payroll record for one or all employees.
"""

from decimal import Decimal
from typing import Any, Callable

from src.controllers.deduction_engine import DeductionEngine
from src.controllers.social_insurance import SocialInsurance
from src.controllers.tax_engine import TaxEngine
from src.utils.constants import DEFAULT_STD_DAYS
from src.utils.money import multiply, to_money


class PayrollEngine:
    """Orchestrate full payroll calculation.

    Creates and delegates to the three sub-engines:
      - DeductionEngine  -- gross base / OT pay
      - TaxEngine        -- progressive income tax
      - SocialInsurance  -- five insurances + housing fund
    """

    def __init__(self) -> None:
        self.deduction = DeductionEngine()
        self.tax = TaxEngine()
        self.social = SocialInsurance()

    # ── Single employee ──────────────────────────────────────────────

    def calculate_one(
        self,
        employee: dict[str, Any],
        attendance: dict[str, Any] | None,
        performance: dict[str, Any] | None,
        policy: dict[str, Any],
    ) -> dict[str, Any]:
        """Compute a complete payroll record for a single employee.

        Parameters
        ----------
        employee : dict
            Row from ``t_employee``.  Must contain ``emp_id``,
            ``base_salary``, ``perf_base``.
        attendance : dict or None
            Row from ``t_attendance`` for this employee / month, or
            ``None`` if no attendance data exists (all zeros assumed).
        performance : dict or None
            Row from ``t_performance`` for this employee / month, or
            ``None`` if no performance data exists (score 1.0, no
            adjustments assumed).
        policy : dict
            Row from ``t_policy_config`` with rates and threshold.

        Returns
        -------
        dict
            All fields for a ``t_payroll_result`` row, with
            ``is_archived=0``.
        """
        # ── Safely extract scalar values ───────────────────────────
        emp_id: str = employee["emp_id"]
        base_salary = to_money(employee.get("base_salary", 0))
        perf_base = to_money(employee.get("perf_base", 0))

        month_id: str = ""
        if attendance is not None:
            month_id = str(attendance.get("month_id", ""))
        elif performance is not None:
            month_id = str(performance.get("month_id", ""))
        # Fall back to an empty string -- caller should always supply a
        # month_id via attendance or performance.

        # Attendance fields (default all zeros)
        if attendance is not None:
            std_days = to_money(attendance.get("std_days", DEFAULT_STD_DAYS))
            sick_leave = to_money(attendance.get("sick_leave", 0))
            compassionate_leave = to_money(attendance.get("compassionate_leave", 0))
            absent_days = to_money(attendance.get("absent_days", 0))
            ot_hours = to_money(attendance.get("ot_hours", 0))
        else:
            std_days = to_money(DEFAULT_STD_DAYS)
            sick_leave = to_money(0)
            compassionate_leave = to_money(0)
            absent_days = to_money(0)
            ot_hours = to_money(0)

        # Performance fields (score 0-100, default 100 = full bonus)
        if performance is not None:
            perf_score = to_money(performance.get("perf_score", "100"))
            one_time_bonus = to_money(performance.get("one_time_bonus", 0))
            one_time_deduction = to_money(performance.get("one_time_deduction", 0))
        else:
            perf_score = to_money("100")
            one_time_bonus = to_money(0)
            one_time_deduction = to_money(0)

        # Policy fields
        tax_threshold = to_money(policy.get("tax_threshold", 5000))
        pension_rate = to_money(policy.get("pension_rate", "0.08"))
        medical_rate = to_money(policy.get("medical_rate", "0.02"))
        unemployment_rate = to_money(policy.get("unemployment_rate", "0.005"))
        housing_fund_rate = to_money(policy.get("housing_fund_rate", "0.07"))

        # ── Step 1: gross pay components ───────────────────────────
        gross_base_pay = self.deduction.calc_gross_base_pay(
            base_salary=base_salary,
            std_days=std_days,
            sick_leave=sick_leave,
            compassionate_leave=compassionate_leave,
            absent_days=absent_days,
        )

        gross_perf_pay = multiply(perf_base, perf_score / Decimal("100"))

        gross_ot_pay = self.deduction.calc_ot_pay(
            base_salary=base_salary,
            std_days=std_days,
            ot_hours=ot_hours,
        )

        total_gross_pay = to_money(gross_base_pay + gross_perf_pay + gross_ot_pay)

        # ── Step 2: social insurance & housing fund ────────────────
        five_insurances_deduct = self.social.calc_five_insurances(
            base_salary=base_salary,
            pension_rate=pension_rate,
            medical_rate=medical_rate,
            unemployment_rate=unemployment_rate,
        )

        housing_fund_deduct = self.social.calc_housing_fund(
            base_salary=base_salary,
            housing_fund_rate=housing_fund_rate,
        )

        # ── Step 3: income tax ─────────────────────────────────────
        # Taxable base = total gross minus social insurance and housing
        # fund.  TaxEngine internally subtracts tax_threshold.
        taxable_income = to_money(
            total_gross_pay - five_insurances_deduct - housing_fund_deduct
        )
        income_tax = self.tax.calculate(
            total_gross=taxable_income,
            tax_threshold=tax_threshold,
        )

        # ── Step 4: adjustments & net pay ──────────────────────────
        one_time_adjust = to_money(one_time_bonus - one_time_deduction)
        manual_adjust = to_money(0)
        manual_reason = ""
        net_pay = to_money(
            total_gross_pay
            - five_insurances_deduct
            - housing_fund_deduct
            - income_tax
            + one_time_adjust
            + manual_adjust
        )

        # ── Step 5: assemble result ────────────────────────────────
        payroll_id = f"{month_id}{emp_id}"

        return {
            "id": payroll_id,
            "month_id": month_id,
            "emp_id": emp_id,
            "gross_base_pay": gross_base_pay,
            "gross_perf_pay": gross_perf_pay,
            "gross_ot_pay": gross_ot_pay,
            "total_gross_pay": total_gross_pay,
            "five_insurances_deduct": five_insurances_deduct,
            "housing_fund_deduct": housing_fund_deduct,
            "income_tax": income_tax,
            "one_time_adjust": one_time_adjust,
            "manual_adjust": manual_adjust,
            "manual_reason": manual_reason,
            "net_pay": net_pay,
            "is_archived": 0,
        }

    # ── Batch (all employees) ──────────────────────────────────────

    def calculate_all(
        self,
        month_id: str,
        policy: dict[str, Any],
        employees: list[dict[str, Any]],
        attendances_dict: dict[str, dict[str, Any]],
        performances_dict: dict[str, dict[str, Any]],
        progress_callback: Callable[[int, int], None] | None = None,
    ) -> list[dict[str, Any]]:
        """Calculate payroll for every employee in *employees*.

        Parameters
        ----------
        month_id : str
            The target month identifier, e.g. ``"202605"``.
        policy : dict
            Row from ``t_policy_config``.
        employees : list[dict]
            Rows from ``t_employee``.
        attendances_dict : dict
            Attendance rows keyed by ``emp_id``.
        performances_dict : dict
            Performance rows keyed by ``emp_id``.
        progress_callback : callable(current, total) or None
            Invoked after each employee is processed.

        Returns
        -------
        list[dict]
            Payroll result rows, one per employee.
        """
        results: list[dict[str, Any]] = []
        total = len(employees)

        for idx, emp in enumerate(employees, start=1):
            emp_id = emp["emp_id"]
            attendance = attendances_dict.get(emp_id)
            performance = performances_dict.get(emp_id)

            record = self.calculate_one(emp, attendance, performance, policy)
            results.append(record)

            if progress_callback is not None:
                progress_callback(idx, total)

        return results
