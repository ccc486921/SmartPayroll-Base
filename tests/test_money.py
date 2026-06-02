"""Tests for money.py and sqlite_decimal.py."""

import sqlite3
from decimal import Decimal

import pytest

from src.utils.money import (
    FOUR_PLACES,
    TWO_PLACES,
    display_money,
    divide,
    multiply,
    to_money,
)
from src.utils.sqlite_decimal import adapt_decimal, convert_decimal, register


class TestToMoney:
    """Tests for to_money -- conversion + quantization to 4 places."""

    def test_from_int(self):
        assert to_money(100) == Decimal("100.0000")

    def test_from_float(self):
        assert to_money(100.50) == Decimal("100.5000")

    def test_from_string(self):
        assert to_money("100.50") == Decimal("100.5000")

    def test_from_decimal(self):
        assert to_money(Decimal("100.50")) == Decimal("100.5000")

    def test_rounding_half_up(self):
        # 5th decimal digit >= 5 -> round up
        assert to_money("100.55555") == Decimal("100.5556")
        # 5th decimal digit < 5 -> round down
        assert to_money("100.55554") == Decimal("100.5555")

    def test_negative_value(self):
        assert to_money("-100.50") == Decimal("-100.5000")

    def test_zero(self):
        assert to_money(0) == Decimal("0.0000")

    def test_float_precision_safety(self):
        # Classic float gotcha: 1.15 is not exactly representable.
        # str(1.15) gives "1.15", so to_money must produce 1.1500.
        assert to_money(1.15) == Decimal("1.1500")


class TestDisplayMoney:
    """Tests for display_money -- 2-place formatting with commas."""

    def test_simple_format(self):
        assert display_money(Decimal("1234.5678")) == "1,234.57"

    def test_rounding_up(self):
        # Third decimal digit 5 -> round up
        assert display_money(Decimal("1234.5650")) == "1,234.57"

    def test_rounding_down(self):
        # Third decimal digit 4 -> round down
        assert display_money(Decimal("1234.5649")) == "1,234.56"

    def test_large_number(self):
        assert display_money(Decimal("1234567.8900")) == "1,234,567.89"

    def test_negative(self):
        assert display_money(Decimal("-1234.5678")) == "-1,234.57"

    def test_zero(self):
        assert display_money(Decimal("0.0000")) == "0.00"

    def test_no_trailing_digits(self):
        assert display_money(Decimal("50.0000")) == "50.00"


class TestMultiply:
    """Tests for multiply -- product re-quantized to 4 places."""

    def test_basic(self):
        assert multiply(Decimal("100.0000"), Decimal("2.0000")) == Decimal("200.0000")

    def test_fractional_result(self):
        assert multiply(Decimal("100.0000"), Decimal("0.3333")) == Decimal("33.3300")

    def test_quantization_truncates(self):
        # 10.0000 * 3.3333 = 33.3330  (exactly 33.33300000, no rounding needed)
        result = multiply(Decimal("10.0000"), Decimal("3.3333"))
        assert result == Decimal("33.3330")

    def test_rounding(self):
        # 1.1111 * 1.0001 = 1.11121111 -> rounds to 1.1112
        result = multiply(Decimal("1.1111"), Decimal("1.0001"))
        assert result == Decimal("1.1112")


class TestDivide:
    """Tests for divide -- quotient re-quantized to 4 places."""

    def test_basic(self):
        assert divide(Decimal("100.0000"), Decimal("2.0000")) == Decimal("50.0000")

    def test_repeating_result(self):
        # 100 / 3 = 33.33333... -> quantized to 33.3333
        result = divide(Decimal("100.0000"), Decimal("3.0000"))
        assert result == Decimal("33.3333")

    def test_rounding(self):
        # 100 / 6 = 16.66666... -> quantized to 16.6667
        result = divide(Decimal("100.0000"), Decimal("6.0000"))
        assert result == Decimal("16.6667")

    def test_less_than_one(self):
        result = divide(Decimal("1.0000"), Decimal("3.0000"))
        assert result == Decimal("0.3333")


class TestSqliteDecimal:
    """Tests for the SQLite Decimal adapter / converter roundtrip."""

    def test_adapt_decimal(self):
        assert adapt_decimal(Decimal("100.50")) == "100.5000"
        # adapt rounds to 4 places via to_money
        assert adapt_decimal(Decimal("100.55555")) == "100.5556"

    def test_convert_decimal_from_str(self):
        assert convert_decimal("100.5000") == Decimal("100.5000")

    def test_convert_decimal_from_bytes(self):
        assert convert_decimal(b"100.5000") == Decimal("100.5000")

    def test_register(self):
        # register() must not raise
        register()
        # Call a second time to ensure idempotency
        register()

    def test_roundtrip_sqlite(self):
        register()
        conn = sqlite3.connect(":memory:", detect_types=sqlite3.PARSE_DECLTYPES)
        conn.execute("CREATE TABLE test (amount DECIMAL)")
        conn.execute("INSERT INTO test VALUES (?)", (Decimal("1234.5678"),))
        conn.commit()

        cursor = conn.execute("SELECT amount FROM test")
        result = cursor.fetchone()[0]

        assert isinstance(result, Decimal), f"Expected Decimal, got {type(result)}"
        assert result == Decimal("1234.5678")
        conn.close()

    def test_roundtrip_with_rounding(self):
        """Value with more than 4 places is rounded on storage."""
        register()
        conn = sqlite3.connect(":memory:", detect_types=sqlite3.PARSE_DECLTYPES)
        conn.execute("CREATE TABLE test (amount DECIMAL)")
        conn.execute("INSERT INTO test VALUES (?)", (Decimal("12.345678"),))
        conn.commit()

        cursor = conn.execute("SELECT amount FROM test")
        result = cursor.fetchone()[0]

        assert result == Decimal("12.3457")
        conn.close()
