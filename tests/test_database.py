"""Tests for database schema creation and integrity constraints."""

import sqlite3
import pytest


def test_create_schema_creates_all_tables(db_conn: sqlite3.Connection):
    """Verify that all five application tables exist after schema creation."""
    cursor = db_conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
    )
    tables = [row["name"] for row in cursor.fetchall()]

    expected = [
        "t_attendance",
        "t_employee",
        "t_payroll_result",
        "t_performance",
        "t_policy_config",
    ]
    for table in expected:
        assert table in tables, f"Table '{table}' was not created"


def test_policy_config_has_default_row(db_conn: sqlite3.Connection):
    """The single-row policy config table must contain its default values."""
    row = db_conn.execute("SELECT * FROM t_policy_config WHERE id = 1").fetchone()

    assert row is not None, "Default policy_config row is missing"
    assert float(row["pension_rate"]) == 0.08
    assert float(row["medical_rate"]) == 0.02
    assert float(row["unemployment_rate"]) == 0.005
    assert float(row["housing_fund_rate"]) == 0.07
    assert float(row["tax_threshold"]) == 5000.0


def test_employee_insert_and_select(db_conn: sqlite3.Connection):
    """Insert an employee row and verify it can be read back correctly."""
    db_conn.execute(
        "INSERT INTO t_employee (emp_id, emp_name, dept_name, base_salary) "
        "VALUES (?, ?, ?, ?)",
        ("E001", "Alice Wang", "Engineering", "15000"),
    )
    db_conn.commit()

    row = db_conn.execute(
        "SELECT emp_id, emp_name, dept_name, base_salary FROM t_employee WHERE emp_id = ?",
        ("E001",),
    ).fetchone()

    assert row is not None
    assert row["emp_id"] == "E001"
    assert row["emp_name"] == "Alice Wang"
    assert row["dept_name"] == "Engineering"
    # base_salary is stored as decimal TEXT; the converter gives us a Decimal
    from decimal import Decimal

    assert row["base_salary"] == Decimal("15000")


def test_cascade_attendance_requires_employee(db_conn: sqlite3.Connection):
    """Inserting an attendance row for a non-existent employee must fail
    because of the foreign-key constraint."""
    with pytest.raises(sqlite3.IntegrityError):
        db_conn.execute(
            "INSERT INTO t_attendance (month_id, emp_id, act_days) "
            "VALUES (?, ?, ?)",
            ("2026-05", "GHOST_ID", "21"),
        )
