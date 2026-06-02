"""CRUD operations for the t_employee table."""

from __future__ import annotations

import sqlite3


class EmployeeModel:
    """Data-access layer for ``t_employee``.

    Each instance is bound to a single ``sqlite3.Connection``.
    """

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    # ── read ────────────────────────────────────────────────────────

    def get_all_active(self) -> list[dict]:
        """Return all employees whose ``status`` is 1 (active)."""
        rows = self._conn.execute(
            "SELECT * FROM t_employee WHERE status = 1 ORDER BY emp_id"
        ).fetchall()
        return [dict(row) for row in rows]

    def get_all(self) -> list[dict]:
        """Return every employee row (active and inactive)."""
        rows = self._conn.execute(
            "SELECT * FROM t_employee ORDER BY emp_id"
        ).fetchall()
        return [dict(row) for row in rows]

    def get_by_id(self, emp_id: str) -> dict | None:
        """Return the employee row for *emp_id*, or ``None`` if not found."""
        row = self._conn.execute(
            "SELECT * FROM t_employee WHERE emp_id = ?", (emp_id,)
        ).fetchone()
        return dict(row) if row else None

    def get_active_emp_ids(self) -> set[str]:
        """Return a set of ``emp_id`` values for all active employees."""
        rows = self._conn.execute(
            "SELECT emp_id FROM t_employee WHERE status = 1"
        ).fetchall()
        return {row["emp_id"] for row in rows}

    # ── write ───────────────────────────────────────────────────────

    def insert(self, data: dict) -> None:
        """Insert a new employee row and commit.

        Parameters
        ----------
        data : dict
            Keys must match the column names in ``t_employee``.
            At minimum ``emp_id`` and ``emp_name`` are required.
        """
        columns = ", ".join(data.keys())
        placeholders = ", ".join("?" for _ in data)
        self._conn.execute(
            f"INSERT INTO t_employee ({columns}) VALUES ({placeholders})",
            tuple(data.values()),
        )
        self._conn.commit()

    def update(self, emp_id: str, data: dict) -> None:
        """Update an existing employee row with a dynamic SET clause.

        Parameters
        ----------
        emp_id : str
            The employee to update.
        data : dict
            Column-value pairs to set.  ``emp_id`` is never updated.
        """
        data.pop("emp_id", None)
        set_clause = ", ".join(f"{col} = ?" for col in data)
        self._conn.execute(
            f"UPDATE t_employee SET {set_clause} WHERE emp_id = ?",
            (*data.values(), emp_id),
        )
        self._conn.commit()

    def delete(self, emp_id: str) -> None:
        """Hard-delete the employee row identified by *emp_id*."""
        self._conn.execute(
            "DELETE FROM t_employee WHERE emp_id = ?", (emp_id,)
        )
        self._conn.commit()

    def batch_insert(self, records: list[dict]) -> None:
        """Insert or replace a batch of employee rows in one transaction.

        Parameters
        ----------
        records : list[dict]
            Each dict must contain all required columns for ``t_employee``.
        """
        if not records:
            return
        columns = list(records[0].keys())
        placeholders = ", ".join("?" for _ in columns)
        col_names = ", ".join(columns)
        sql = f"INSERT OR REPLACE INTO t_employee ({col_names}) VALUES ({placeholders})"
        self._conn.executemany(
            sql, [tuple(r[col] for col in columns) for r in records]
        )
        self._conn.commit()
