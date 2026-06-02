"""SQLite adapter for Decimal values.

Registers an adapter that stores Decimal columns as TEXT with 4 decimal
places and a converter that reconstructs Decimal on read.
"""

import sqlite3
from decimal import Decimal

from .money import to_money


def adapt_decimal(d: Decimal) -> str:
    """Convert Decimal to a TEXT string with exactly 4 decimal places.

    This is the function registered via ``sqlite3.register_adapter``.

    Args:
        d: A Decimal monetary value.

    Returns:
        String representation with 4 decimal places, e.g. ``"1234.5678"``.
    """
    return str(to_money(d))


def convert_decimal(s: bytes | str) -> Decimal:
    """Convert TEXT from SQLite back to a Decimal with 4 decimal places.

    This is the function registered via ``sqlite3.register_converter``.

    Args:
        s: The raw bytes or str value from an SQLite column.

    Returns:
        Decimal quantized to 4 decimal places.
    """
    if isinstance(s, bytes):
        s = s.decode("utf-8")
    return to_money(s)


def register() -> None:
    """Register the Decimal adapter and converter with the sqlite3 module.

    Call once at application startup, before opening any database connection.
    After registration:
    - Passing a Decimal as a bind parameter stores it as TEXT.
    - Columns declared as ``DECIMAL`` are automatically converted back to
      ``Decimal`` on read.
    """
    sqlite3.register_adapter(Decimal, adapt_decimal)
    sqlite3.register_converter("DECIMAL", convert_decimal)
