"""Shared pytest fixtures for the payroll system."""

import sqlite3
import pytest

from src.models.database import (
    get_connection,
    create_schema,
)


@pytest.fixture
def db_conn() -> sqlite3.Connection:
    """Return a connection to an in-memory SQLite database with the
    full application schema already deployed."""
    conn = get_connection(":memory:")
    create_schema(conn)
    yield conn
    conn.close()
