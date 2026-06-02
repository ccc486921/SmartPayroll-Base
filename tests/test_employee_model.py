"""Tests for EmployeeModel CRUD operations."""

import sqlite3

import pytest

from src.models.employee_model import EmployeeModel


@pytest.fixture
def model(db_conn: sqlite3.Connection) -> EmployeeModel:
    """Return an EmployeeModel wired to the in-memory database."""
    return EmployeeModel(db_conn)


class TestInsertEmployee:
    """Tests for EmployeeModel.insert()."""

    def test_insert_employee(self, model: EmployeeModel) -> None:
        """Insert an employee and verify it can be read back."""
        model.insert({
            "emp_id": "E001",
            "emp_name": "Alice Wang",
            "dept_name": "Engineering",
            "position": "Engineer",
            "base_salary": "15000",
        })

        row = model.get_by_id("E001")
        assert row is not None
        assert row["emp_id"] == "E001"
        assert row["emp_name"] == "Alice Wang"
        assert row["dept_name"] == "Engineering"
        # Default status should be 1 (active)
        assert row["status"] == 1


class TestGetAllActive:
    """Tests for EmployeeModel.get_all_active() filtering."""

    def test_get_all_active_filters_inactive(self, model: EmployeeModel) -> None:
        """get_all_active must return only employees with status=1."""
        # Insert an active employee
        model.insert({
            "emp_id": "E002",
            "emp_name": "Bob Chen",
            "dept_name": "HR",
            "base_salary": "12000",
            "status": 1,
        })
        # Insert an inactive employee
        model.insert({
            "emp_id": "E003",
            "emp_name": "Carol Liu",
            "dept_name": "Finance",
            "base_salary": "13000",
            "status": 0,
        })

        active = model.get_all_active()
        active_ids = {r["emp_id"] for r in active}

        assert "E002" in active_ids, "Active employee should be returned"
        assert "E003" not in active_ids, "Inactive employee must be excluded"


class TestUpdateEmployee:
    """Tests for EmployeeModel.update()."""

    def test_update_employee(self, model: EmployeeModel) -> None:
        """Update an employee's fields and verify the changes persist."""
        model.insert({
            "emp_id": "E004",
            "emp_name": "David Park",
            "dept_name": "Sales",
            "base_salary": "10000",
        })

        model.update("E004", {
            "dept_name": "Marketing",
            "base_salary": "11000",
        })

        row = model.get_by_id("E004")
        assert row is not None
        from decimal import Decimal

        assert row["dept_name"] == "Marketing"
        assert row["base_salary"] == Decimal("11000")
        # emp_id must not change
        assert row["emp_id"] == "E004"
        # emp_name must be unchanged (not included in update data)
        assert row["emp_name"] == "David Park"


class TestGetActiveEmpIds:
    """Tests for EmployeeModel.get_active_emp_ids()."""

    def test_get_active_emp_ids(self, model: EmployeeModel) -> None:
        """get_active_emp_ids returns a set of active employee IDs only."""
        model.insert({
            "emp_id": "E005",
            "emp_name": "Eve Zhang",
            "dept_name": "IT",
            "base_salary": "14000",
            "status": 1,
        })
        model.insert({
            "emp_id": "E006",
            "emp_name": "Frank Wu",
            "dept_name": "IT",
            "base_salary": "16000",
            "status": 1,
        })
        model.insert({
            "emp_id": "E007",
            "emp_name": "Grace Li",
            "dept_name": "Admin",
            "base_salary": "9000",
            "status": 0,
        })

        ids = model.get_active_emp_ids()

        assert isinstance(ids, set)
        assert "E005" in ids
        assert "E006" in ids
        assert "E007" not in ids, "Inactive employee should not be in the set"
