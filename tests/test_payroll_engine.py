"""Tests for PayrollEngine orchestration and CalculationWorker."""

from decimal import Decimal

import pytest

from src.controllers.payroll_engine import PayrollEngine


# ── Test-data helpers ──────────────────────────────────────────────

def make_employee(
    emp_id: str = "1001",
    base_salary: str = "21750",
    perf_base: str = "3000",
) -> dict:
    """Return a minimal t_employee-like dict for testing."""
    return {
        "emp_id": emp_id,
        "emp_name": f"Employee {emp_id}",
        "dept_name": "Engineering",
        "position": "Developer",
        "job_grade": "P2",
        "base_salary": Decimal(base_salary),
        "perf_base": Decimal(perf_base),
        "bank_account": "1234567890",
        "hire_date": "2024-01-01",
        "status": 1,
    }


def make_attendance(
    emp_id: str = "1001",
    month_id: str = "202605",
    std_days: str = "21.75",
    sick_leave: int = 0,
    compassionate_leave: int = 0,
    absent_days: int = 0,
    ot_hours: int = 0,
) -> dict:
    """Return a minimal t_attendance-like dict for testing."""
    return {
        "month_id": month_id,
        "emp_id": emp_id,
        "std_days": Decimal(std_days),
        "act_days": Decimal("21.75"),
        "sick_leave": Decimal(str(sick_leave)),
        "compassionate_leave": Decimal(str(compassionate_leave)),
        "absent_days": Decimal(str(absent_days)),
        "ot_hours": Decimal(str(ot_hours)),
    }


def make_performance(emp_id='1001', month_id='202605'):
    return {
        'emp_id': emp_id, 'month_id': month_id,
        'perf_score': Decimal('100'),
        'one_time_bonus': Decimal('0'), 'one_time_deduction': Decimal('0')
    }


def make_policy(
    tax_threshold: str = "5000",
    pension_rate: str = "0.08",
    medical_rate: str = "0.02",
    unemployment_rate: str = "0.005",
    housing_fund_rate: str = "0.07",
) -> dict:
    """Return a minimal t_policy_config-like dict for testing."""
    return {
        "id": 1,
        "tax_threshold": Decimal(tax_threshold),
        "pension_rate": Decimal(pension_rate),
        "medical_rate": Decimal(medical_rate),
        "unemployment_rate": Decimal(unemployment_rate),
        "housing_fund_rate": Decimal(housing_fund_rate),
    }


# ── Fixtures ──────────────────────────────────────────────────────

@pytest.fixture
def engine() -> PayrollEngine:
    """Return a fresh PayrollEngine instance."""
    return PayrollEngine()


# ── Tests ─────────────────────────────────────────────────────────

class TestPayrollEngine:
    """Tests for PayrollEngine.calculate_one and calculate_all."""

    def test_calculate_single_employee_no_absence(self, engine: PayrollEngine):
        """All fields match expected values for a normal, no-leave month.

        base_salary=21750, perf_base=3000, perf_score=1.0, no leave/OT.
        """
        employee = make_employee()
        attendance = make_attendance()
        performance = make_performance()
        policy = make_policy()

        result = engine.calculate_one(employee, attendance, performance, policy)

        # Gross components
        assert result["gross_base_pay"] == Decimal("21750.0000")
        assert result["gross_perf_pay"] == Decimal("3000.0000")
        assert result["gross_ot_pay"] == Decimal("0.0000")
        assert result["total_gross_pay"] == Decimal("24750.0000")

        # Insurance & fund
        # five = 21750 * 0.105 = 2283.75
        assert result["five_insurances_deduct"] == Decimal("2283.7500")
        # housing = 21750 * 0.07 = 1522.5
        assert result["housing_fund_deduct"] == Decimal("1522.5000")

        # Tax: taxable base = 24750 - 2283.75 - 1522.5 = 20943.75
        # taxable = 20943.75 - 5000 = 15943.75
        # [0..3000]*0.03 + [3000..12000]*0.10 + [12000..15943.75]*0.20
        #   = 90 + 900 + 788.75 = 1778.75
        assert result["income_tax"] == Decimal("1778.7500")

        # Adjustments
        assert result["one_time_adjust"] == Decimal("0.0000")

        # Net
        # 24750 - 2283.75 - 1522.5 - 1778.75 = 19165
        assert result["net_pay"] == Decimal("19165.0000")

        # Metadata
        assert result["emp_id"] == "1001"
        assert result["month_id"] == "202605"
        assert result["is_archived"] == 0

    def test_calculate_all_returns_correct_count(self, engine: PayrollEngine):
        """Batch calculation returns one result per employee."""
        emp1 = make_employee("1001", "21750", "3000")
        emp2 = make_employee("1002", "15000", "2000")
        employees = [emp1, emp2]

        att1 = make_attendance("1001")
        att2 = make_attendance("1002", month_id="202605")
        attendances = {"1001": att1, "1002": att2}

        perf1 = make_performance("1001")
        perf2 = make_performance("1002")
        performances = {"1001": perf1, "1002": perf2}

        policy = make_policy()

        results = engine.calculate_all(
            month_id="202605",
            policy=policy,
            employees=employees,
            attendances_dict=attendances,
            performances_dict=performances,
        )

        assert len(results) == 2

    def test_payroll_id_format(self, engine: PayrollEngine):
        """Payroll id is month_id + emp_id."""
        employee = make_employee("1001")
        attendance = make_attendance(emp_id="1001", month_id="202605")
        performance = make_performance(emp_id="1001", month_id="202605")
        policy = make_policy()

        result = engine.calculate_one(employee, attendance, performance, policy)

        assert result["id"] == "2026051001"

    def test_net_pay_positive(self, engine: PayrollEngine):
        """Net pay is positive for a normal employee with no deductions."""
        employee = make_employee()
        attendance = make_attendance()
        performance = make_performance()
        policy = make_policy()

        result = engine.calculate_one(employee, attendance, performance, policy)

        assert result["net_pay"] > Decimal("0")

    def test_sick_leave_reduces_pay(self, engine: PayrollEngine):
        """Gross base pay is lower when the employee has sick leave."""
        employee = make_employee()
        attendance = make_attendance(sick_leave=2)
        performance = make_performance()
        policy = make_policy()

        result = engine.calculate_one(employee, attendance, performance, policy)

        # daily = 21750 / 21.75 = 1000
        # sick deduction = 2 * 1000 * 0.4 = 800
        # gross_base_pay = 21750 - 800 = 20950
        assert result["gross_base_pay"] == Decimal("20950.0000")
        # Total gross must also be lower than the no-leave case
        assert result["total_gross_pay"] < Decimal("24750.0000")

    def test_perf_score_half_reduces_perf_pay(self, engine: PayrollEngine):
        engine = PayrollEngine()
        emp = make_employee('1001', '21750', '3000')
        perf = make_performance('1001', '202605')
        perf['perf_score'] = Decimal('50')
        result = engine.calculate_one(emp, make_attendance(), perf, make_policy())
        assert result['gross_perf_pay'] == Decimal('1500.0000')

    def test_manual_adjust_fields_present(self, engine: PayrollEngine):
        engine = PayrollEngine()
        result = engine.calculate_one(
            make_employee(), make_attendance(), make_performance(), make_policy()
        )
        assert 'manual_adjust' in result
        assert 'manual_reason' in result
        assert result['manual_adjust'] == Decimal('0.0000')
        assert result['manual_reason'] == ''
