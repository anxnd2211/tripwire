from decimal import Decimal

import pytest

from billing import invoice_total, line_total


@pytest.mark.parametrize(
    "price, qty, tax, expected",
    [
        ("1.005", 1, "0", "1.01"),
        ("0.125", 1, "0", "0.13"),
        ("19.99", 3, "0.0825", "64.92"),
        ("-2.675", 1, "0", "-2.68"),
        ("-0.125", 1, "0", "-0.13"),
        ("0.10", 3, "0", "0.30"),
        ("1234567.895", 1, "0", "1234567.90"),
    ],
)
def test_half_up_rounding(price, qty, tax, expected):
    result = line_total(price, qty, tax)
    assert result == Decimal(expected)
    assert str(result) == expected


def test_exactly_two_decimal_places():
    assert str(line_total("10", 3)) == "30.00"
    assert str(line_total("100.00", 1, "0.2")) == "120.00"


def test_refund_invoice():
    assert invoice_total([("-2.675", 1, "0"), ("5.00", 1, "0")]) == Decimal("2.32")
