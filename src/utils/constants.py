"""Payroll system constants and configuration defaults."""

from decimal import Decimal

# ── Workday defaults ──────────────────────────────────────────────
DEFAULT_STD_DAYS = Decimal("21.75")
DEFAULT_WORK_HOURS_PER_DAY = Decimal("8")

# ── Tax configuration ─────────────────────────────────────────────
DEFAULT_TAX_THRESHOLD = Decimal("5000.0000")

# 7-tier progressive tax brackets
# Each tuple: (low, high, rate, quick_deduction)
TAX_BRACKETS = [
    (Decimal("0"),     Decimal("3000"),   Decimal("0.03"), Decimal("0")),
    (Decimal("3000"),  Decimal("12000"),  Decimal("0.10"), Decimal("210")),
    (Decimal("12000"), Decimal("25000"),  Decimal("0.20"), Decimal("1410")),
    (Decimal("25000"), Decimal("35000"),  Decimal("0.25"), Decimal("2660")),
    (Decimal("35000"), Decimal("55000"),  Decimal("0.30"), Decimal("4410")),
    (Decimal("55000"), Decimal("80000"),  Decimal("0.35"), Decimal("7160")),
    (Decimal("80000"), None,             Decimal("0.45"), Decimal("15160")),
]

# ── Social insurance & fund default rates ─────────────────────────
PENSION = Decimal("0.08")
MEDICAL = Decimal("0.02")
UNEMPLOYMENT = Decimal("0.005")
HOUSING_FUND = Decimal("0.07")

# ── Other deduction / overtime rates ──────────────────────────────
SICK_LEAVE_DEDUCTION_RATE = Decimal("0.4")
OT_MULTIPLIER = Decimal("1.5")

# ── Application constants ─────────────────────────────────────────
APP_NAME = "SmartPayroll"
DB_FILENAME = "payroll.db"
