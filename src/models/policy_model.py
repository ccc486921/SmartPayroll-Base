"""CRUD operations for the t_policy_config table (single-row)."""

from __future__ import annotations

import sqlite3


class PolicyModel:
    """Data-access layer for ``t_policy_config``.

    This table is designed to hold exactly one row (``id = 1``).
    """

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def get(self) -> dict:
        """Return the single policy configuration row (``id = 1``)."""
        row = self._conn.execute(
            "SELECT * FROM t_policy_config WHERE id = 1"
        ).fetchone()
        return dict(row) if row else {}

    def update(self, data: dict) -> None:
        """Update the policy configuration row with a dynamic SET clause.

        Parameters
        ----------
        data : dict
            Column-value pairs to update.  ``id`` is never modified.
        """
        data.pop("id", None)
        if not data:
            return
        set_clause = ", ".join(f"{col} = ?" for col in data)
        self._conn.execute(
            f"UPDATE t_policy_config SET {set_clause} WHERE id = 1",
            tuple(data.values()),
        )
        self._conn.commit()
