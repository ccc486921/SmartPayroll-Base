"""Decimal precision toolkit for payroll calculations.

All monetary values are stored as Decimal with 4 decimal places.
Display formatting uses 2 decimal places with thousands separators.
No float/double arithmetic is used -- all conversions go through Decimal(str(value)).
"""

from decimal import ROUND_HALF_UP, Decimal
from typing import Union

# Precision constants
FOUR_PLACES = Decimal("0.0001")
TWO_PLACES = Decimal("0.01")

# Number-like types convertible to Decimal
NumberLike = Union[int, float, str, Decimal]


def to_money(value: NumberLike) -> Decimal:
    """Convert any numeric input to Decimal quantized to 4 decimal places.

    Uses Decimal(str(value)) for float inputs to avoid binary-float precision
    loss.  Rounding is ROUND_HALF_UP (standard commercial rounding).

    Args:
        value: An int, float, str, or Decimal representing a monetary amount.

    Returns:
        Decimal quantized to exactly 4 decimal places.
    """
    if isinstance(value, Decimal):
        d = value
    elif isinstance(value, float):
        d = Decimal(str(value))
    else:
        d = Decimal(value)

    return d.quantize(FOUR_PLACES, rounding=ROUND_HALF_UP)


def display_money(d: Decimal) -> str:
    """Format a Decimal as a currency string with 2 decimal places and
    thousands separator.

    Args:
        d: A Decimal (typically 4-place) monetary value.

    Returns:
        Formatted string, e.g. ``"1,234.57"``.
    """
    rounded = d.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
    return f"{rounded:,.2f}"


def multiply(a: Decimal, b: Decimal) -> Decimal:
    """Multiply two Decimal values and re-quantize the result to 4 places.

    Args:
        a: First operand.
        b: Second operand.

    Returns:
        Product quantized to 4 decimal places (ROUND_HALF_UP).
    """
    return (a * b).quantize(FOUR_PLACES, rounding=ROUND_HALF_UP)


def divide(a: Decimal, b: Decimal) -> Decimal:
    """Divide two Decimal values and re-quantize the result to 4 places.

    Args:
        a: Numerator.
        b: Denominator.

    Returns:
        Quotient quantized to 4 decimal places (ROUND_HALF_UP).
    """
    return (a / b).quantize(FOUR_PLACES, rounding=ROUND_HALF_UP)
