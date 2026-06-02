"""CRUD operations for the t_performance table."""

from __future__ import annotations

import sqlite3


class PerformanceModel:
    """Data-access layer for ``t_performance``."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def get_by_month(self, month_id: str) -> list[dict]:
        """Return all performance rows for the given *month_id* (YYYYMM)."""
        rows = self._conn.execute(
            "SELECT * FROM t_performance WHERE month_id = ? ORDER BY emp_id",
            (month_id,),
        ).fetchall()
        return [dict(row) for row in rows]

    def delete_by_month(self, month_id: str) -> None:
        """Delete all performance rows for *month_id* and commit."""
        self._conn.execute(
            "DELETE FROM t_performance WHERE month_id = ?", (month_id,)
        )
        self._conn.commit()

    def batch_insert(self, records: list[dict]) -> None:
        """Insert a batch of performance rows in one transaction.

        Parameters
        ----------
        records : list[dict]
            Each dict must contain keys matching ``t_performance`` columns
            (excluding ``id``, which is auto-generated).
        """
        if not records:
            return
        columns = [c for c in records[0].keys() if c != "id"]
        placeholders = ", ".join("?" for _ in columns)
        col_names = ", ".join(columns)
        sql = f"INSERT INTO t_performance ({col_names}) VALUES ({placeholders})"
        self._conn.executemany(
            sql, [tuple(r[col] for col in columns) for r in records]
        )
        self._conn.commit()
