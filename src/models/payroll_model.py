"""CRUD operations for the t_payroll_result table."""

from __future__ import annotations

import sqlite3


class PayrollModel:
    """Data-access layer for ``t_payroll_result``."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    # ── basic CRUD ──────────────────────────────────────────────────

    def get_by_month(self, month_id: str) -> list[dict]:
        """Return payroll rows for *month_id*, enriched with employee info.

        Joins ``t_employee`` to include ``emp_name``, ``dept_name`` and
        ``bank_account`` alongside every payroll column.
        """
        rows = self._conn.execute(
            """
            SELECT pr.*, e.emp_name, e.dept_name, e.bank_account
            FROM t_payroll_result pr
            JOIN t_employee e ON pr.emp_id = e.emp_id
            WHERE pr.month_id = ?
            ORDER BY pr.emp_id
            """,
            (month_id,),
        ).fetchall()
        return [dict(row) for row in rows]

    def delete_by_month(self, month_id: str) -> None:
        """Delete payroll rows for *month_id* where ``is_archived = 0``."""
        self._conn.execute(
            "DELETE FROM t_payroll_result WHERE month_id = ? AND is_archived = 0",
            (month_id,),
        )
        self._conn.commit()

    def batch_insert(self, records: list[dict]) -> None:
        """Insert or replace a batch of payroll result rows.

        Parameters
        ----------
        records : list[dict]
            Each dict must contain keys matching ``t_payroll_result`` columns.
        """
        if not records:
            return
        columns = list(records[0].keys())
        placeholders = ", ".join("?" for _ in columns)
        col_names = ", ".join(columns)
        sql = (
            f"INSERT OR REPLACE INTO t_payroll_result ({col_names}) "
            f"VALUES ({placeholders})"
        )
        self._conn.executemany(
            sql, [tuple(r[col] for col in columns) for r in records]
        )
        self._conn.commit()

    # ── archive ─────────────────────────────────────────────────────

    def archive_month(self, month_id: str) -> None:
        """Mark all non-archived payroll rows for *month_id* as archived."""
        self._conn.execute(
            "UPDATE t_payroll_result SET is_archived = 1 "
            "WHERE month_id = ? AND is_archived = 0",
            (month_id,),
        )
        self._conn.commit()

    # ── query ───────────────────────────────────────────────────────

    def query(
        self,
        start_month: str,
        end_month: str,
        emp_search: str = "",
        status_filter: int | None = None,
    ) -> list[dict]:
        """Search payroll records with optional filters.

        Parameters
        ----------
        start_month : str
            Start of the month range (inclusive, YYYYMM).
        end_month : str
            End of the month range (inclusive, YYYYMM).
        emp_search : str
            Substring to match against ``emp_name`` (LIKE %...%).
        status_filter : int or None
            If provided, filter ``is_archived``.  ``None`` means no filter.
        """
        sql = (
            "SELECT pr.*, e.emp_name, e.dept_name, e.bank_account "
            "FROM t_payroll_result pr "
            "JOIN t_employee e ON pr.emp_id = e.emp_id "
            "WHERE pr.month_id BETWEEN ? AND ?"
        )
        params: list = [start_month, end_month]

        if emp_search:
            sql += " AND e.emp_name LIKE ?"
            params.append(f"%{emp_search}%")

        if status_filter is not None:
            sql += " AND pr.is_archived = ?"
            params.append(status_filter)

        sql += " ORDER BY pr.month_id, pr.emp_id"

        rows = self._conn.execute(sql, params).fetchall()
        return [dict(row) for row in rows]

    # ── adjust ──────────────────────────────────────────────────────

    def update_net_pay(
        self, payroll_id: str, new_net_pay: float, new_adjust: float
    ) -> None:
        """Update net_pay and one_time_adjust for a non-archived payroll row.

        Parameters
        ----------
        payroll_id : str
            The ``id`` of the payroll result row.
        new_net_pay : float
            The recalculated net pay.
        new_adjust : float
            The new one-time adjustment amount.
        """
        self._conn.execute(
            "UPDATE t_payroll_result SET net_pay = ?, one_time_adjust = ? "
            "WHERE id = ? AND is_archived = 0",
            (new_net_pay, new_adjust, payroll_id),
        )
        self._conn.commit()

    def is_archived(self, payroll_id: str) -> bool:
        """Return ``True`` if the payroll row with *payroll_id* is archived."""
        row = self._conn.execute(
            "SELECT is_archived FROM t_payroll_result WHERE id = ?",
            (payroll_id,),
        ).fetchone()
        if row is None:
            return False
        return bool(row["is_archived"])
